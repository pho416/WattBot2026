"""ROUND 2E.2 deterministic original-page adapter and source-proof gates."""
from copy import deepcopy
import asyncio
from dataclasses import asdict, replace
import json
from pathlib import Path
from types import SimpleNamespace

import pymupdf
import pytest

from wattbot.common import digest, file_hash
from wattbot.contracts import ContractError, EvidenceError, Question, EvidencePacket, SourceSpan
from wattbot.corpus.store import Corpus
from wattbot.native.kohaku_recovery import recover_geometry_tables, PAGE_RECOVERY_LIMITS
from wattbot.grounding.operand_verification import verify_operand_bindings
from wattbot.corpus.pdf_tables import extract_table_packets
from wattbot.grounding.scientific import evaluate_proof, proof_prompt
from wattbot.retrieval.source_selection import evaluate_source_bound
from wattbot.corpus.table_geometry import geometry_packet, numeric_cell_binding, validate_geometry_packet
from test_pdf_tables import numeric_proof

ROOT = Path(__file__).resolve().parents[1]


def allowed_question(identifier):
    split = json.loads((ROOT / 'data/splits/retrieval_seed2026.json').read_text())
    locked = json.loads((ROOT / 'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json').read_text())
    assert identifier in set(split['development']) - set(locked['question_ids'])
    assert identifier not in split['validation']
    inputs = json.loads((ROOT / 'outputs/research/round2b_paired_pilot/inputs.json').read_text())
    return Question.from_dict(next(q for q in inputs if q['id'] == identifier))


def q222_proof(packet):
    rows = packet.table['rows']
    column = next(c for c, h in enumerate(packet.table['header']['cells']) if 'tCO2e' in h)
    facts = []
    for identifier, model, value in [('numerator', 'Gemma2', '1247.61'), ('denominator', 'BLOOM', '50.5')]:
        row = next(i for i, r in enumerate(rows) if r['cells'][1].strip() == model)
        facts.append({'id': identifier, 'evidence_id': packet.id, 'lines': [1, 1],
                      'cell': {'row': row, 'column': column, 'row_label_column': 1},
                      'value': value, 'unit': 'tCO2e',
                      'scope_rationale': 'Reported table training emissions, preserving table-local scope notes.'})
    return {'status': 'answer', 'answer_type': 'scalar', 'facts': facts,
            'expression': {'op': 'divide', 'args': [{'fact': 'numerator'}, {'fact': 'denominator'}]},
            'explanation': 'Ratio of the two source-bound reported emissions.'}


@pytest.fixture(scope='module')
def gao_geometry():
    allowed_question('q222')
    pdf = ROOT / 'data/papers/gao2025.pdf'
    sha = file_hash(pdf)
    assert sha == 'b9f2d340332db8ad0dcfb12ba3b3605a8801800c06df9dde51123e261bdbd2d8'
    return extract_table_packets(pdf, 'gao2025', 21, sha, geometry_adapter=True)[0]


def test_original_pinned_pdf_complete_correct_q222_proof(gao_geometry):
    packet = gao_geometry
    before = asdict(packet)
    assert packet.table['faithful_cell_grid']
    assert len(packet.table['rows']) == 6
    assert packet.table['identity_columns'] == [0, 1]
    assert packet.table['bbox'] == [90.0, 130.16998291015625, 522.0, 273.1500244140625]
    assert 'training' in packet.caption
    assert 'training' not in ' '.join(packet.table['header']['cells'])
    assert 'carbon dioxide' in packet.table['header']['cells'][5]
    annotation = numeric_cell_binding(packet, 0, 5)
    assert annotation['raw_cell_token'].strip() == '50.5a'
    assert annotation['numeric_token'] == '50.5'
    assert annotation['marker'] == 'a'
    assert 'equipment manufacturing' in annotation['linked_footnotes'][0]['original_quote']
    for field, token in [('numeric_span', '50.5'), ('marker_span', 'a')]:
        bound = annotation[field]
        assert packet.text[bound['start']:bound['end']] == token
    question = allowed_question('q222')
    proof = evaluate_source_bound(ROOT, q222_proof(packet), question, [packet])
    assessment = verify_operand_bindings(question, proof, [packet])
    assert assessment['status'] == 'source_constraints_checked'
    assert len(assessment['bindings']) == 2
    assert proof['submission']['answer_value'] == '24.70514851485148514851485148514851485149'
    assert json.loads(proof['submission']['ref_id']) == ['gao2025']
    assert asdict(packet) == before


def test_historical_wrong_model_131_30_still_rejected():
    question = allowed_question('q222')
    record = json.loads((ROOT / 'outputs/research/round2b_paired_pilot/predictions/B/q222.json').read_text())
    sources = []
    for raw in record['evidence']:
        data = deepcopy(raw)
        data['spans'] = [SourceSpan(**span) for span in data['spans']]
        sources.append(EvidencePacket(**data))
    proof = evaluate_source_bound(ROOT, record['proof_attempts'][-1]['raw_proof'], question, sources)
    with pytest.raises(EvidenceError, match='Source-bound operand verification'):
        verify_operand_bindings(question, proof, sources)


def fixture_page(*, marker='a', note=True, duplicate=False, raw='53', suffix='a',
                 multiline=True, second=False, cross_column=False, merged=False, units=True,
                 note_text='Reported measurement includes manufacturing.'):
    """Real PDF glyph spans and strokes, native grid proposal independently supplied."""
    doc = pymupdf.open()
    page = doc.new_page(width=500, height=500)
    xs, ys = [40, 160, 280, 420], [70, 115, 150, 185]
    def grid(top=0):
        for y in ys:
            for a, b in zip(xs, xs[1:]):
                page.draw_line((a, y + top), (b, y + top))
    grid()
    page.insert_text((40, 56), 'Table 1: Reported training energy and water', fontsize=10)
    for c, text in enumerate(['Model', 'Energy' if units else 'Measurement', 'Water']):
        page.insert_text((xs[c] + 5, 88), text, fontsize=11, fontname='hebo')
    if units:
        page.insert_text((165, 105 if multiline else 99), '(kWh)', fontsize=11, fontname='hebo')
        page.insert_text((285, 105), '(L)', fontsize=11, fontname='hebo')
    if merged:
        # Crosses two leaf bands; no independently edge-aligned parent exists.
        page.insert_text((245, 110), 'Shared metric', fontsize=10, fontname='hebo')
    for y, label in [(135, 'Alpha2B'), (170, 'Beta3')]:
        page.insert_text((45, y), label, fontsize=10)
        xpos = 267 if cross_column else 165
        page.insert_text((xpos, y), raw, fontsize=10)
        if suffix:
            width = pymupdf.get_text_length(raw, fontsize=10)
            page.insert_text((xpos + width, y - 3), suffix, fontsize=6)
        page.insert_text((285, y), '53', fontsize=10)
    if note:
        for n in range(2 if duplicate else 1):
            y = 198 + n * 12
            page.insert_text((40, y - 3), marker, fontsize=5)
            page.insert_text((43, y), note_text, fontsize=8)
    if second:
        page.insert_text((40, 232), 'Table 2: Neighboring measurements', fontsize=10)
        grid(180)
        for y, vals in [(268, ['Model', 'Energy (kWh)', 'Water (L)']),
                        (315, ['Other', '9', '9']), (350, ['Last', '8', '8'])]:
            for c, val in enumerate(vals):
                page.insert_text((xs[c] + 5, y), val, fontsize=10)
        page.insert_text((40, 378), 'a', fontsize=5)
        page.insert_text((43, 381), 'Neighbor table definition must not be borrowed.', fontsize=8)
    def native(top=0):
        boxes = [[(xs[c], a + top, xs[c + 1], b + top) for c in range(3)] for a, b in zip(ys, ys[1:])]
        return SimpleNamespace(bbox=(40, 70 + top, 420, 185 + top), row_count=3, col_count=3,
                               rows=[SimpleNamespace(cells=boxes) for boxes in boxes])
    natives = [native()] + ([native(180)] if second else [])
    return doc, page, natives


def adapted_fixture(**kwargs):
    doc, page, natives = fixture_page(**kwargs)
    try:
        return geometry_packet(natives[0], page, 'fixture', 1, 'f' * 64, pymupdf.VersionBind, natives)
    finally:
        doc.close()


def test_multiline_header_and_attached_marker_parse_from_real_pdf_spans():
    packet = adapted_fixture()
    assert packet.table['header']['cells'][1] == 'Energy\n(kWh)'
    annotation = numeric_cell_binding(packet, 0, 1)
    assert annotation['value'] == '53'
    proof = evaluate_proof(numeric_proof(packet), Question('fixture', 'Alpha2B energy?', 'Wh'), [packet])
    assert proof['submission']['answer_value'] == '53000'
    assert 'Alpha2B' in proof['facts'][0]['cell_binding']['row_identities'][0]['text']


@pytest.mark.parametrize('kwargs', [{'note': False}, {'marker': 'b'}, {'duplicate': True},
                                  {'suffix': 'kg'}, {'suffix': 'unknown'}])
def test_missing_ambiguous_or_incompatible_marker_never_normalized(kwargs):
    packet = adapted_fixture(**kwargs)
    with pytest.raises(EvidenceError):
        evaluate_proof(numeric_proof(packet), Question('fixture', 'Alpha2B energy?', 'kWh'), [packet])


def test_neighbor_table_note_cannot_be_borrowed():
    packet = adapted_fixture(note=False, second=True)
    assert not packet.table['footnotes']
    assert 'Neighbor' not in packet.text
    with pytest.raises(EvidenceError, match='table-local definition absent'):
        numeric_cell_binding(packet, 0, 1)


@pytest.mark.parametrize('raw,suffix,value', [('5.3e1', '', '53'), ('5.3e1', 'a', '53'),
                                            ('53', '', '53'), ('5.3E+1', 'a', '53')])
def test_scientific_notation_preserved(raw, suffix, value):
    packet = adapted_fixture(raw=raw, suffix=suffix)
    proof = evaluate_proof(numeric_proof(packet, value=value), Question('fixture', 'Alpha2B energy?', 'Wh'), [packet])
    assert proof['submission']['answer_value'] == '53000'


@pytest.mark.parametrize('raw', ['Alpha53a', 'Model2B', '53[1]', '53kg'])
def test_model_suffix_and_citation_are_not_numeric_annotations(raw):
    packet = adapted_fixture(raw=raw, suffix='')
    assert numeric_cell_binding(packet, 0, 1) is None
    with pytest.raises(EvidenceError):
        evaluate_proof(numeric_proof(packet), Question('fixture', 'Alpha2B energy?', 'Wh'), [packet])


def test_same_value_wrong_metric_cannot_borrow_unit_from_caption_or_other_header():
    packet = adapted_fixture()
    with pytest.raises(EvidenceError, match='Unit is not present'):
        evaluate_proof(numeric_proof(packet, column=2), Question('fixture', 'Alpha2B energy?', 'Wh'), [packet])


@pytest.mark.parametrize('kwargs', [{'cross_column': True}, {'merged': True}])
def test_orphans_and_ambiguous_merged_headers_explicitly_fail_closed(kwargs):
    packet = adapted_fixture(**kwargs)
    assert packet.table['unresolved']
    assert not packet.table['faithful_cell_grid']
    with pytest.raises(EvidenceError, match='Unresolved geometry associations'):
        evaluate_proof(numeric_proof(packet), Question('fixture', 'Alpha2B energy?', 'Wh'), [packet])


def test_missing_unit_cannot_be_borrowed_from_table_caption():
    packet = adapted_fixture(units=False)
    with pytest.raises(EvidenceError, match='Unit is not present'):
        evaluate_proof(numeric_proof(packet), Question('fixture', 'Alpha2B energy?', 'Wh'), [packet])


@pytest.mark.parametrize('change', ['caption', 'notes', 'bbox', 'header', 'row', 'page', 'hash'])
def test_geometry_receipt_tampering_rejected(gao_geometry, change):
    packet = deepcopy(gao_geometry)
    if change == 'caption': packet.caption += ' injected'
    elif change == 'notes': packet.table['footnotes'][2]['original_quote'] += ' injected'
    elif change == 'bbox': packet.table['bbox'][0] += 1
    elif change == 'header': packet.table['header']['cells'][5] += ' injected'
    elif change == 'row': packet.table['rows'][0]['cells'][1] = 'wrong'
    elif change == 'page': packet.page += 1
    else: packet.source_sha256 = '0' * 64
    with pytest.raises(EvidenceError, match='changed after extraction'):
        validate_geometry_packet(packet)


def test_source_note_cannot_be_hidden_for_exclusive_scope(gao_geometry):
    q = allowed_question('q222')
    q = replace(q, question=q.question.replace('reported training', 'reported exclusively training'))
    proof = evaluate_source_bound(ROOT, q222_proof(gao_geometry), q, [gao_geometry])
    with pytest.raises(EvidenceError, match='exclusive training scope'):
        verify_operand_bindings(q, proof, [gao_geometry])


def test_geometry_fallback_preserves_existing_context_and_caps(gao_geometry):
    question = allowed_question('q222')
    traces = json.loads((ROOT / 'outputs/research/round2d_operand_followup/VARIANT_TRACES.json').read_text())
    packets = []
    for source in traces['q222_A']['final_evidence']:
        data = deepcopy(source)
        data['spans'] = [SourceSpan(**span) for span in data['spans']]
        packets.append(EvidencePacket(**data))
    before = [asdict(p) for p in packets]
    documents = {p.doc_id: {'source_sha256': p.source_sha256} for p in packets}
    corpus = Corpus([], documents, ROOT / 'data/papers')
    extra, trace = recover_geometry_tables(question, corpus, packets, {})
    assert gao_geometry.id in trace['selected_ids']
    assert trace['new_prompt_bytes'] <= PAGE_RECOVERY_LIMITS['new_prompt_bytes']
    assert len(extra) <= PAGE_RECOVERY_LIMITS['packets']
    assert [asdict(p) for p in packets] == before
    # Full verifier can use the appended packet; no line rewriting or index update.
    result = evaluate_source_bound(ROOT, q222_proof(gao_geometry), question, packets + extra)
    assert verify_operand_bindings(question, result, packets + extra)['status'] == 'source_constraints_checked'
    limited, trace = recover_geometry_tables(question, corpus, packets, {},
        request_check=lambda prompt: (_ for _ in ()).throw(ContractError('request budget exceeded')))
    assert not limited
    assert trace['rejected_packets']


def test_geometry_default_off_original_native_packet_unchanged(gao_geometry):
    pdf = ROOT / 'data/papers/gao2025.pdf'
    original = extract_table_packets(pdf, 'gao2025', 21, file_hash(pdf))[0]
    saved = json.loads((ROOT / 'outputs/research/round2e1_table_parsing/NATIVE_TABLE_PACKETS.json').read_text())[0]
    assert asdict(original) == saved
    assert original.source_kind == 'original_pdf_native_table'


def test_edge_verified_merged_parent_and_multiline_leaf_headers():
    doc, page, natives = fixture_page(suffix='')
    try:
        # Add an actual partial-width rule and a spanning source text region.
        page.draw_line((160, 94), (420, 94))
        page.insert_text((240, 80), 'Resources', fontsize=9, fontname='hebo')
        native = natives[0]
        native.rows[0].cells = [(40, 70, 160, 115), (160, 70, 420, 94), None]
        packet = geometry_packet(native, page, 'fixture', 1, 'f' * 64, pymupdf.VersionBind, natives)
        assert packet.table['faithful_cell_grid']
        assert packet.table['header']['merged_headers']
        assert all('Resources' in packet.table['header']['cells'][c] for c in (1, 2))
        assert 'kWh' in packet.table['header']['cells'][1]
        assert '(L)' in packet.table['header']['cells'][2]
    finally:
        doc.close()


@pytest.mark.parametrize('failure', ['no_rules', 'misaligned_columns'])
def test_unresolved_boundaries_and_proposed_column_misalignment(failure):
    doc, page, natives = fixture_page()
    try:
        if failure == 'no_rules':
            page = doc.new_page()
        else:
            box = list(natives[0].rows[1].cells[1])
            box[2] -= 12
            natives[0].rows[1].cells[1] = box
        with pytest.raises(EvidenceError, match='Unresolved'):
            geometry_packet(natives[0], page, 'fixture', 1, 'f' * 64, pymupdf.VersionBind, natives)
    finally:
        doc.close()


def test_generic_cross_document_geometry_comparison():
    a, b = adapted_fixture(suffix=''), adapted_fixture(suffix='')
    b.doc_id = 'second_document'
    b.id = b.chunk_id = f'{b.doc_id}:pdf-geometry:p{b.page}:{digest([b.source_sha256,b.table,b.text,b.caption])[:20]}'
    first = numeric_proof(a)['facts'][0]
    second = numeric_proof(b, row=1)['facts'][0]
    first['id'], second['id'] = 'numerator', 'denominator'
    raw = {'status': 'answer', 'answer_type': 'scalar', 'facts': [first, second],
           'expression': {'op': 'divide', 'args': [{'fact': 'numerator'}, {'fact': 'denominator'}]},
           'explanation': 'Source-bound comparison across documents.'}
    q = Question('fixture', 'How many times greater is Alpha2B training energy than Beta3?', 'multiplier')
    proof = evaluate_source_bound(ROOT, raw, q, [a, b])
    assert verify_operand_bindings(q, proof, [a, b])['status'] == 'source_constraints_checked'
    assert json.loads(proof['submission']['ref_id']) == ['fixture', 'second_document']


@pytest.mark.parametrize('policy', [{'table_geometry_adapter': 'true'},
    {'table_geometry_adapter': True},
    {'table_geometry_adapter': True, 'controlled_experiment': True, 'operand_query_fallback': True}])
def test_geometry_feature_flag_requires_controlled_source_verification(tmp_path, monkeypatch, policy):
    import wattbot.native.kohaku_production as production
    monkeypatch.setattr(production, 'selected_head', lambda path: 'native')
    path = tmp_path / 'policy.json'
    path.write_text(json.dumps(policy))
    with pytest.raises(ContractError, match='Table geometry adapter'):
        production.KohakuWattBot(tmp_path, None, None, None, None, path)


def test_attached_note_excluding_requested_metric_rejected():
    packet = adapted_fixture(note_text='This is not energy consumption.')
    q = Question('fixture', 'Alpha2B training energy?', 'Wh')
    proof = evaluate_source_bound(ROOT, numeric_proof(packet), q, [packet])
    with pytest.raises(EvidenceError, match='note excludes the requested metric'):
        verify_operand_bindings(q, proof, [packet])


@pytest.mark.parametrize('enabled,recovered_count', [(False, 0), (True, 0), (True, 6), (True, 23)])
def test_opt_in_production_proof_recovery_without_inference(tmp_path, monkeypatch, gao_geometry, enabled, recovered_count):
    import wattbot.native.kohaku_production as production
    import wattbot.native.kohaku_recovery as recovery
    from wattbot.generation.api_budget import ModelLimit
    question = allowed_question('q222')
    traces = json.loads((ROOT / 'outputs/research/round2d_operand_followup/VARIANT_TRACES.json').read_text())
    saved = traces['q222_A']['final_evidence']
    corpus = Corpus([], {s['doc_id']: {'source_sha256': s['source_sha256']} for s in saved}, ROOT / 'data/papers')
    monkeypatch.setattr(production, 'selected_head', lambda path: 'source_bound_scientific')
    monkeypatch.setattr(production.Corpus, 'load', lambda path: corpus)
    async def unchanged_A(*args, **kwargs):
        assert kwargs['operand_query_fallback'] is True
        extra = []
        for s in saved[-recovered_count:] if recovered_count else []:
            data = deepcopy(s)
            data['spans'] = [SourceSpan(**span) for span in data['spans']]
            extra.append(EvidencePacket(**data))
        return extra, {'offline_saved_A': True}
    monkeypatch.setattr(recovery, 'recover_incomplete', unchanged_A)
    policy = tmp_path / 'policy.json'
    policy.write_text(json.dumps({'table_geometry_adapter': enabled, 'source_operand_verification': True,
        'controlled_experiment': True, 'operand_query_fallback': True, 'question_page_recovery': True,
        'source_span_selection': True}))
    model = production.KohakuWattBot(ROOT, None, None, None,
        ModelLimit('vendor/model', '1', '4', 1048576, max_output_tokens=8192, max_request_bytes=512000), policy)
    model.pipeline = SimpleNamespace()
    native = {'status': 'answer', 'submission': {'id': question.id, 'answer_value': '0', 'answer_unit': 'multiplier',
        'ref_id': '["gao2025"]', 'explanation': 'Offline native fixture.'}, 'evidence': [
        {'doc_id': s['doc_id'], 'node_id': s['chunk_id'], 'page': s['page'], 'text': s['text'],
         'metadata': {'source_sha256': s['source_sha256']}} for s in (saved[:-recovered_count] if recovered_count else saved)]}
    class OfflineCompletion:
        def __init__(self): self.calls = []
        def __call__(self, system, prompt):
            self.calls.append(prompt)
            raw = {'status': 'insufficient', 'missing': ['Unresolved table headers and footnote'],
                   'explanation': 'Offline test trigger.'} if len(self.calls) == 1 else q222_proof(gao_geometry)
            return {'content': json.dumps(raw)}
    completion = OfflineCompletion()
    if enabled:
        result, _ = asyncio.run(model.refine_native(question, native, complete=completion))
        assert result['operand_binding_verification']['status'] == 'source_constraints_checked'
        receipt = result['recovery_trace']['table_geometry_adapter']
        assert gao_geometry.id in receipt['selected_ids']
        assert receipt['total_recovery_packets'] <= PAGE_RECOVERY_LIMITS['packets']
        assert receipt['total_new_prompt_bytes'] <= PAGE_RECOVERY_LIMITS['new_prompt_bytes']
        if recovered_count == 6:
            assert receipt['superseded_navigation_ids']
            assert all(s['id'] in {p['id'] for p in result['evidence']} for s in saved[-6:]
                       if not s['text'].startswith('Page '))
    else:
        with pytest.raises(EvidenceError, match='unverified native answer'):
            asyncio.run(model.refine_native(question, native, complete=completion))
    assert len(completion.calls) == 2
