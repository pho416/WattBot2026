"""Named offline acceptance fixtures; observations are fixture outcomes, not accuracy."""
import copy
from dataclasses import asdict, replace
import json
from pathlib import Path

import pytest

from wattbot.contracts import ContractError, EvidenceError, Question
from wattbot.evidence.chains import EvidenceChainAssembler
from wattbot.evidence.semantic_navigation import prepare_view
from wattbot.grounding.scientific import evaluate_proof
from wattbot.grounding.operand_verification import verify_operand_bindings
from test_evidence_chains import _table_evidence, table_contract
from test_pdf_tables import fixture_packet, numeric_proof, native_fixture
from wattbot.corpus.pdf_tables import table_packet
from test_scientific import packet, numeric_fact, answer
from test_step5_adversarial import relation_observation
from step5_cases import RELATION_CASES, NUMERIC_CASES, RelationCase
from test_semantic_proof_integration import QUESTION, DOCS, fixture_native, proof_contract, invoke, run

ROOT = Path(__file__).resolve().parents[1]


def table_observation(case):
    q = Question('table_matrix', 'Using the table, what parameter count belongs to Model A?', 'parameters')
    item = _table_evidence()
    contract = table_contract(q)
    if case == 'wrong_row':
        item = _table_evidence()
        item.packet.text = item.packet.text.replace('Model A', 'Model B')
        item.packet.table['rows'][0]['cells'][0] = 'Model B'
        item.packet.table['rows'][0]['text'] = item.packet.table['rows'][0]['text'].replace('Model A', 'Model B')
        item.packet.spans[0] = replace(item.packet.spans[0], text=item.packet.text)
    elif case == 'wrong_column':
        item = _table_evidence(column='Energy')
    if case == 'context_correct':
        item.packet.caption = 'Table 1: Model parameter counts.'
        item.packet.table['footnotes'] = ['a: counts refer to the stated model only.']
    snapshot = copy.deepcopy(asdict(item.packet))
    coverage = EvidenceChainAssembler().assemble(q, contract, (item,))
    if case in ('header_forgery', 'caption_forgery', 'footnote_forgery', 'uncertainty_forgery'):
        field = {'header_forgery': 'column_header', 'caption_forgery': 'caption',
                 'footnote_forgery': 'footnotes', 'uncertainty_forgery': 'value_cell'}[case]
        coverage.chains[0].anchors[0].table_context[field] = ['unreported'] if field == 'footnotes' else 'unreported ± 2'
    view, reason = prepare_view(q, contract, coverage, (item,))
    positive = case in ('correct', 'context_correct')
    return dict(id='table.'+case, truth=positive, supported=view is not None,
        citation_operand_correct=(view is not None) == positive,
        relevant_retained=asdict(item.packet) == snapshot, reason=reason)


TABLE_CASES = ['correct', 'context_correct', 'wrong_row', 'wrong_column', 'header_forgery', 'caption_forgery', 'footnote_forgery', 'uncertainty_forgery']


def proof_observation(case):
    p = fixture_packet()
    q = Question('proof_matrix', 'What is Alpha energy?', 'Wh')
    raw = numeric_proof(p)
    positive = case in ('table_correct', 'repeated_equal_correct', 'unit_conversion', 'equation', 'percentage', 'uncertainty_correct')
    if case in ('repeated_equal_correct', 'repeated_equal_wrong_row'):
        native = native_fixture()
        native.extract = lambda: [['Model', 'Energy (kWh)', 'Water (L)'], ['Alpha', '53', '53'], ['Beta', '53', '8']]
        p = table_packet(native, 'paper', 1, 'a'*64, 'fixture', 0)
        raw = numeric_proof(p, row=0 if case.endswith('correct') else 1)
    elif case == 'wrong_column':
        raw = numeric_proof(p, column=2)
    elif case == 'wrong_document':
        raw['facts'][0]['evidence_id'] = 'unprovided-document'
    elif case == 'wrong_page':
        p.page = 2
    elif case == 'source_hash':
        p.source_sha256 = 'b'*64
    elif case == 'mutated_packet':
        p.text = p.text.replace('53', '99')
    elif case == 'proof_packet_mismatch':
        raw['facts'][0]['value'] = '99'
    elif case in ('unit_conversion', 'invalid_dimension'):
        p = packet('Alpha energy was 2 kWh.')
        raw = answer([numeric_fact('a', '2', 'kWh')], {'fact': 'a'})
        q = Question('unit_matrix', 'What is Alpha energy?', 'Wh' if case == 'unit_conversion' else 'liters')
    elif case in ('equation', 'missing_operand'):
        p = packet('Alpha energy was 4 kWh. Beta energy was 2 kWh.')
        raw = answer([numeric_fact('a', '4', 'kWh'), numeric_fact('b', '2', 'kWh')],
            {'op': 'divide', 'args': [{'fact': 'a'}, {'fact': 'b' if case == 'equation' else 'missing'}]})
        q = Question('equation_matrix', 'Alpha energy divided by Beta energy?', 'multiplier')
    elif case in ('percentage', 'percentage_invented'):
        p = packet('Alpha efficiency was 25%.')
        raw = answer([numeric_fact('a', '25' if case == 'percentage' else '75', '%')], {'fact': 'a'})
        q = Question('percent_matrix', 'Alpha efficiency?', '%')
    elif case in ('uncertainty_correct', 'uncertainty_wrong_span'):
        p = packet('Alpha training energy was 2 kWh (uncertainty ± 0.1 kWh).')
        raw = answer([numeric_fact('a', '2', 'kWh')], {'fact': 'a'})
        q = Question('uncertainty_matrix', 'What was Alpha training energy?', 'kWh')
    snapshot = asdict(p)
    try:
        result = evaluate_proof(raw, q, [p])
        if case == 'uncertainty_wrong_span':
            result['facts'][0]['original_quote'] = 'Alpha training energy was 2 kWh (uncertainty ± 1 kWh).'
        verify_operand_bindings(q, result, [p])
        supported, reason = True, ''
        if case == 'unit_conversion':
            assert result['submission']['answer_value'] == '2000'
        if case == 'uncertainty_correct':
            assert '± 0.1 kWh' in result['facts'][0]['original_quote']
        citations = json.loads(result['submission']['ref_id']) == [p.doc_id]
    except (ContractError, EvidenceError) as exc:
        supported, reason, citations = False, str(exc), True
    return dict(id='proof.'+case, truth=positive, supported=supported,
        citation_operand_correct=citations and supported == positive,
        relevant_retained=asdict(p) == snapshot, reason=reason)


PROOF_CASES = ['table_correct', 'repeated_equal_correct', 'repeated_equal_wrong_row', 'wrong_column',
    'wrong_document', 'wrong_page', 'source_hash', 'mutated_packet', 'proof_packet_mismatch',
    'unit_conversion', 'invalid_dimension', 'equation', 'missing_operand', 'percentage', 'percentage_invented',
    'uncertainty_correct', 'uncertainty_wrong_span']


@pytest.mark.parametrize('case', TABLE_CASES)
def test_table_acceptance(case):
    observed = table_observation(case)
    assert observed['supported'] == observed['truth'], observed


@pytest.mark.parametrize('case', PROOF_CASES)
def test_proof_acceptance(case):
    observed = proof_observation(case)
    assert observed['supported'] == observed['truth'], observed
    assert observed['citation_operand_correct'] and observed['relevant_retained']


CANONICAL_CASES = ['valid_bridge', 'missing_bridge', 'reversed_bridge', 'direct_contradiction', 'unrelated_valid']


def canonical_observation(monkeypatch, case):
    native = fixture_native()
    if case == 'missing_bridge':
        native['evidence'] = native['evidence'][1:]
    elif case == 'reversed_bridge':
        native['evidence'][0]['text'] = 'Model A evaluates Benchmark X.'
    elif case == 'direct_contradiction':
        native['evidence'][0]['text'] += ' Benchmark X never evaluates Model A.'
    elif case == 'unrelated_valid':
        row = copy.deepcopy(native['evidence'][0])
        row.update(node_id='study-paper:s1:p1:s2', text='Benchmark Y evaluates Model B.')
        native['evidence'].append(row)
    before = copy.deepcopy(native)
    capture = []
    result, completion, _ = run(invoke(monkeypatch, semantic=True, native_override=native,
        contract=proof_contract(QUESTION), verifier_capture=capture))
    if not completion.requests:
        assert not capture
        assert result['semantic_proof_readiness']['reason'] in {
            'NO_AUTHENTICATED_SUPPORTED_CHAIN', 'REQUESTED_CLAIM_CHAIN_NOT_SUPPORTED'}
        return dict(id='canonical.'+case, truth=case in ('valid_bridge', 'unrelated_valid'),
            supported=False, citation_operand_correct=True, relevant_retained=native == before,
            reason=result['semantic_proof_readiness']['reason'])
    payload = json.loads(completion.requests[0][1])
    supported = bool(payload.get('semantic_evidence_navigation'))
    assert [p['id'] for p in payload['original_sources']] == [p['id'] for p in capture[0]['packets']]
    for visible, authoritative in zip(payload['original_sources'], capture[0]['packets']):
        for field in ('doc_id', 'page', 'source_kind'):
            assert visible[field] == authoritative[field]
        assert [line['text'] for line in visible['lines']] == authoritative['text'].splitlines()
    by_id = {p['id']: p for p in capture[0]['packets']}
    for anchor in payload.get('semantic_evidence_navigation', {}).get('source_anchors', []):
        source = by_id[anchor['proof_packet_id']]
        for field in ('doc_id', 'page', 'source_sha256', 'source_kind'):
            assert anchor[field] == source[field]
        assert source['text'][anchor['start']:anchor['end']]
    return dict(id='canonical.'+case, truth=case in ('valid_bridge', 'unrelated_valid'), supported=supported,
        citation_operand_correct=True, relevant_retained=native == before,
        reason=result['semantic_proof_integration']['status'])


@pytest.mark.parametrize('case', CANONICAL_CASES)
def test_canonical_bridge_acceptance(monkeypatch, case):
    observation = canonical_observation(monkeypatch, case)
    assert observation['supported'] == observation['truth'], observation
    assert observation['relevant_retained']


def fixture_metrics():
    rows = []
    for case in RELATION_CASES:
        question, contract, native, corpus = case.inputs()
        from wattbot.evidence.chains import canonical_kohaku_evidence
        evidence = canonical_kohaku_evidence(native, corpus)
        snapshot = copy.deepcopy([asdict(item.packet) for item in evidence])
        coverage = EvidenceChainAssembler().assemble(question, contract, evidence)
        view, reason = prepare_view(question, contract, coverage, evidence)
        by_id = {item.packet.id: item.packet for item in evidence}
        anchors = [anchor for row in coverage.requirements for anchor in row.support_anchors]
        anchors_valid = all(anchor.evidence_id in by_id and
            by_id[anchor.evidence_id].text[anchor.start:anchor.end] == anchor.quote and
            by_id[anchor.evidence_id].source_sha256 == anchor.source_sha256 and
            by_id[anchor.evidence_id].doc_id == anchor.doc_id and
            by_id[anchor.evidence_id].page == anchor.page for anchor in anchors)
        rows.append(dict(id='relation.'+case.name, truth=case.source_truth, supported=view is not None,
            reason=reason, citation_operand_correct=anchors_valid if anchors else None,
            relevant_retained=[asdict(item.packet) for item in evidence] == snapshot))
    rows += [table_observation(case) for case in TABLE_CASES]
    rows += [proof_observation(case) for case in PROOF_CASES]
    from test_evidence_chains import source_evidence
    from wattbot.evidence.chains import EvidenceAssessment
    for name, text, truth in NUMERIC_CASES:
        question = Question('synthetic_numeric', 'What is the parameter count of Model A?', 'parameters')
        contract = replace(proof_contract(question), facts=(), relations=(), dependencies=())
        item = source_evidence('numeric', text)
        before = copy.deepcopy(asdict(item.packet))
        coverage = EvidenceChainAssembler().assemble(question, contract, (item,))
        row = next(r for r in coverage.requirements if r.requirement_id == 'n_count')
        rows.append(dict(id='numeric.'+name, truth=truth, supported=row.assessment == EvidenceAssessment.SUPPORTED,
            citation_operand_correct=all(item.packet.text[a.start:a.end] == a.quote for a in row.support_anchors)
                if row.support_anchors else None,
            relevant_retained=asdict(item.packet) == before, reason=row.reason))
    from wattbot.evidence.question_requirements import ScopeRequirement
    for dimension, phrase, text, truth in [
        ('time', 'in 2021', 'Model A in 2021 has 6 parameters.', True),
        ('time', 'in 2021', 'Model A in 2020 was compared with Model B in 2021.', False),
        ('population', 'adults', 'Model A for adults has 6 parameters.', True),
        ('population', 'adults', 'Model A for children was compared with Model B for adults.', False)]:
        question = Question('scope', 'What is Model A parameter count '+phrase+'?', 'parameters')
        contract = replace(proof_contract(question), facts=(), relations=(), numerical_requirements=(), dependencies=(),
            scopes=(ScopeRequirement('scope', dimension, phrase, 'e_model', True),))
        item = source_evidence('scope', text)
        before = copy.deepcopy(asdict(item.packet))
        coverage = EvidenceChainAssembler().assemble(question, contract, (item,))
        row = coverage.requirements[0]
        rows.append(dict(id='scope.'+dimension+'.'+('positive' if truth else 'negative'), truth=truth,
            supported=row.assessment == EvidenceAssessment.SUPPORTED,
            citation_operand_correct=all(item.packet.text[a.start:a.end] == a.quote for a in row.support_anchors)
                if row.support_anchors else None,
            relevant_retained=asdict(item.packet) == before, reason=row.reason))
    for case in CANONICAL_CASES:
        with pytest.MonkeyPatch.context() as patch:
            rows.append(canonical_observation(patch, case))
    def metric(predicate, error, population=None):
        selected = [r for r in (rows if population is None else population) if predicate(r)]
        return dict(numerator=sum(error(r) for r in selected), denominator=len(selected),
            fixture_ids=[r['id'] for r in selected], numerator_fixture_ids=[r['id'] for r in selected if error(r)])
    families={}
    for family in sorted({r['id'].split('.')[0] for r in rows}):
        population=[r for r in rows if r['id'].split('.')[0] == family]
        families[family]=dict(
            false_supported=metric(lambda r:r['truth'] is False, lambda r:r['supported'], population),
            false_unresolved_positive=metric(lambda r:r['truth'] is True, lambda r:not r['supported'], population),
            correct_citation_operand=metric(lambda r:r['citation_operand_correct'] is not None,
                lambda r:r['citation_operand_correct'], population),
            relevant_retention=metric(lambda r:r['relevant_retained'] is not None,
                lambda r:r['relevant_retained'], population))
    return dict(fixtures=rows, families=families,
        false_supported=metric(lambda r:r['truth'] is False, lambda r:r['supported']),
        false_unresolved_positive=metric(lambda r:r['truth'] is True, lambda r:not r['supported']),
        correct_citation_operand=metric(lambda r:r['citation_operand_correct'] is not None, lambda r:r['citation_operand_correct']),
        relevant_retention=metric(lambda r:r['relevant_retained'] is not None, lambda r:r['relevant_retained']))
