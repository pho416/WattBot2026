"""Step 04 trust regressions using bounded synthetic packets and injected effects."""
import asyncio
import copy
from dataclasses import asdict, replace
import json
from types import SimpleNamespace

import pytest

from wattbot.contracts import ContractError, EvidenceError, Question, SourceSpan
from wattbot.evidence.chains import EvidenceChainAssembler, canonical_kohaku_evidence
from wattbot.evidence.semantic_navigation import append_navigation, claim_chain_readiness, prepare_view
from wattbot.grounding.scientific import native_packets
from test_semantic_proof_integration import (
    Completion, DOCS, QUESTION, ROOT, fixture_native, invoke, proof_contract, run,
)
from test_evidence_chains import _table_evidence, table_contract


def context(native=None):
    import hashlib
    native = native or fixture_native()
    corpus = SimpleNamespace(documents={doc: {'source_sha256': hashlib.sha256(doc.encode()).hexdigest()}
                                      for doc in DOCS})
    evidence = canonical_kohaku_evidence(native, corpus)
    contract = proof_contract(QUESTION)
    coverage = EvidenceChainAssembler().assemble(QUESTION, contract, evidence)
    return contract, coverage, evidence, native_packets(native, corpus)


def render(view, packets, question=QUESTION):
    from wattbot.generation.api_budget import ModelLimit
    limits = ModelLimit('example/model', '0.1', '0.1', 1048576, 8192, 512000)
    return append_navigation(question, packets, '{}', view, limits, 'system')


@pytest.mark.parametrize('field,value', [
    ('caption', 'Forged caption'), ('table', {'footnotes': ['forged']}),
    ('qualifiers', ['wrong study']), ('section_path', ['changed']),
    ('bboxes', [[0, 0, 1, 1]]), ('source_kind', 'changed'),
])
def test_mutation_after_view_preparation_invalidates_source_snapshot(field, value):
    contract, coverage, evidence, packets = context()
    view, reason = prepare_view(QUESTION, contract, coverage, evidence)
    assert view is not None, reason
    setattr(evidence[0].packet, field, value)
    assert render(view, packets) == '{}'


def test_partial_status_can_be_proof_ready_when_the_requested_claim_chain_is_complete():
    contract, coverage, evidence, _ = context()
    contract = replace(contract, interpretation_status="partially_resolved")
    coverage = replace(coverage, requirements_status="partially_resolved")
    view, reason = prepare_view(QUESTION, contract, coverage, evidence)
    assert view is not None, reason
    assert claim_chain_readiness(contract, view) == (True, "REQUESTED_CLAIM_CHAIN_SUPPORTED", "chain:n_count")


def test_partial_status_with_unresolved_target_operand_is_not_claim_ready():
    contract, coverage, evidence, _ = context()
    entity = replace(contract.entities[1], identity_status="alias_candidate",
                     candidate_mentions=("Model A alias",))
    entities = (contract.entities[0], entity, *contract.entities[2:])
    contract = replace(contract, entities=entities, interpretation_status="partially_resolved")
    coverage = EvidenceChainAssembler().assemble(QUESTION, contract, evidence)
    view, _ = prepare_view(QUESTION, contract, coverage, evidence)
    ready, reason, chain_id = claim_chain_readiness(contract, view)
    assert not ready
    assert reason in {"NO_AUTHENTICATED_SUPPORTED_CHAIN", "REQUESTED_CLAIM_CHAIN_NOT_SUPPORTED"}
    assert chain_id == "chain:n_count"


def test_text_mutation_outside_exact_anchor_cannot_reuse_binding():
    contract, coverage, evidence, packets = context()
    view, _ = prepare_view(QUESTION, contract, coverage, evidence)
    evidence[0].packet.text += ' An appended contradiction.'
    evidence[0].packet.spans = [SourceSpan(0, len(evidence[0].packet.text), evidence[0].packet.text)]
    packets[0].text = evidence[0].packet.text
    assert render(view, packets) == '{}'


@pytest.mark.parametrize('field,value', [
    ('doc_id', 'forged'), ('page', 2), ('chunk_id', 'other'), ('source_sha256', 'f' * 64),
    ('caption', 'Forged caption'), ('section_path', ['other']), ('table', {'rows': []}),
])
def test_actual_proof_packet_replacement_fails_closed(field, value):
    contract, coverage, evidence, packets = context()
    view, _ = prepare_view(QUESTION, contract, coverage, evidence)
    packets[0] = replace(packets[0], **{field: value})
    assert render(view, packets) == '{}'


def test_duplicate_actual_proof_ids_are_ambiguous():
    contract, coverage, evidence, packets = context()
    view, _ = prepare_view(QUESTION, contract, coverage, evidence)
    assert render(view, packets + [copy.deepcopy(packets[0])]) == '{}'


@pytest.mark.parametrize('change', ['extra_edge', 'reverse_edge', 'missing_bridge'])
def test_typed_supported_chain_cannot_change_requested_graph(change):
    contract, coverage, evidence, _ = context()
    chains = []
    for chain in coverage.chains:
        if change == 'extra_edge':
            chain = replace(chain, directed_edges=chain.directed_edges + (('e_model', 'invented', 'e_study'),))
        elif change == 'reverse_edge':
            chain = replace(chain, directed_edges=tuple((b, p, a) for a, p, b in chain.directed_edges))
        else:
            chain = replace(chain, requirement_ids=tuple(x for x in chain.requirement_ids if x != 'r_benchmark_model'),
                directed_edges=tuple(x for x in chain.directed_edges if x[1] != 'evaluates'),
                anchors=tuple(x for x in chain.anchors if x.doc_id != 'study-paper'))
        chains.append(chain)
    view, reason = prepare_view(QUESTION, contract, replace(coverage, chains=tuple(chains)), evidence)
    assert view is None and 'INVALID_CHAIN_DEPENDENCIES_OR_EDGES' in reason


@pytest.mark.parametrize('change', ['row_dict', 'chain_dict', 'string_supported'])
def test_nested_loose_claims_cannot_pass_typed_boundary(change):
    contract, coverage, evidence, _ = context()
    if change == 'row_dict':
        coverage = replace(coverage, requirements=(asdict(coverage.requirements[0]),))
    elif change == 'chain_dict':
        coverage = replace(coverage, chains=(asdict(coverage.chains[0]),))
    else:
        coverage = replace(coverage, requirements=tuple(replace(row, assessment='SUPPORTED') for row in coverage.requirements))
    assert prepare_view(QUESTION, contract, coverage, evidence)[0] is None


def test_table_navigation_retains_exact_cell_header_caption_and_footnote():
    question = Question('table', 'Using the table, what parameter count belongs to Model A?', 'parameters')
    item = _table_evidence()
    contract = table_contract(question)
    coverage = EvidenceChainAssembler().assemble(question, contract, (item,))
    view, reason = prepare_view(question, contract, coverage, (item,))
    assert view is not None, reason
    navigation = json.loads(render(view, [item.packet], question))['semantic_evidence_navigation']
    anchor = navigation['source_anchors'][0]
    assert anchor['lines'] == [2, 2]
    assert anchor['table_context']['row'] == 0
    assert anchor['table_context']['column'] == 1
    assert anchor['table_context']['column_header'] == 'Parameter count'
    assert anchor['table_context']['value_cell'] == '6 parameters'
    assert anchor['table_context']['caption'] == item.packet.caption
    assert anchor['table_context']['footnotes'] == item.packet.table['footnotes']


@pytest.mark.parametrize('field,value', [
    ('row', 1), ('column', 0), ('value_cell', '7 parameters'),
    ('column_header', 'Energy'), ('caption', 'Wrong study'),
    ('footnotes', ['wrong population']), ('cell_span', {'start': 0, 'end': 1}),
])
def test_typed_table_context_forgery_is_rejected(field, value):
    question = Question('table', 'Using the table, what parameter count belongs to Model A?', 'parameters')
    item = _table_evidence()
    contract = table_contract(question)
    coverage = EvidenceChainAssembler().assemble(question, contract, (item,))
    # The assembler shares the exact context between its row and chain anchors.
    coverage.chains[0].anchors[0].table_context[field] = value
    assert prepare_view(question, contract, coverage, (item,))[0] is None


def test_nested_table_context_mutation_after_preparation_is_detected():
    question = Question('table', 'Using the table, what parameter count belongs to Model A?', 'parameters')
    item = _table_evidence()
    contract = table_contract(question)
    coverage = EvidenceChainAssembler().assemble(question, contract, (item,))
    view, _ = prepare_view(question, contract, coverage, (item,))
    view.groups[0][3][0].table_context['caption'] = 'Changed after assembly'
    assert render(view, [item.packet], question) == '{}'


@pytest.mark.parametrize('separator', ['\r', '\r\n', '\u2028', '\u0085'])
def test_navigation_lines_match_existing_verifier_for_unicode_line_breaks(separator):
    native = fixture_native()
    native['evidence'][0]['text'] = 'Préface Ω.' + separator + DOCS['study-paper']
    contract, coverage, evidence, packets = context(native)
    view, reason = prepare_view(QUESTION, contract, coverage, evidence)
    assert view is not None, reason
    from wattbot.grounding.scientific import span
    nav = json.loads(render(view, packets))['semantic_evidence_navigation']
    for anchor in nav['source_anchors']:
        packet = next(p for p in packets if p.id == anchor['proof_packet_id'])
        citation = span(packet, anchor['lines'])
        assert citation['start'] <= anchor['start'] < anchor['end'] <= citation['end']


def test_recovered_packet_is_checked_by_actual_evaluator_and_citable(monkeypatch):
    raw = copy.deepcopy(Completion().response)
    raw['facts'].append(
        {'id': 'bridge', 'evidence_id': 'kohaku:study-paper:s1:p1:s1', 'lines': [1, 1],
         'text': DOCS['study-paper'], 'scope_rationale': 'Benchmark X evaluates this model.'})
    raw['support_facts'] = ['bridge']
    capture = []
    result, completion, _ = run(invoke(monkeypatch, semantic=True, recovery=True,
        contract=proof_contract(QUESTION), verifier_capture=capture, response=raw))
    prompt = json.loads(completion.requests[0][1])
    prompt_ids = [packet['id'] for packet in prompt['original_sources']]
    assert prompt_ids == [packet['id'] for packet in capture[0]['packets']]
    assert capture[0]['decision'] == 'accepted'
    recovered = next(packet for packet in capture[0]['packets'] if packet['doc_id'] == 'study-paper')
    assert recovered['text'] == DOCS['study-paper']
    from wattbot.retrieval.source_selection import evaluate_source_bound
    from wattbot.contracts import EvidencePacket
    packets = []
    for data in capture[0]['packets']:
        data = copy.deepcopy(data)
        data['spans'] = [SourceSpan(**span) for span in data['spans']]
        packets.append(EvidencePacket(**data))
    assert next(fact for fact in result['facts'] if fact['id'] == 'bridge')['original_quote'] == DOCS['study-paper']
    with pytest.raises(ContractError, match='[Uu]nknown original source ID'):
        evaluate_source_bound(ROOT, raw, QUESTION, [p for p in packets if p.doc_id != 'study-paper'])
    wrong = copy.deepcopy(Completion().response)
    wrong['facts'][0]['evidence_id'] = recovered['id']
    wrong['facts'][0]['value'] = '999'
    with pytest.raises((ContractError, EvidenceError)):
        evaluate_source_bound(ROOT, wrong, QUESTION, packets)
    wrong['facts'][0]['evidence_id'] = 'semantic_evidence_navigation'
    with pytest.raises((ContractError, EvidenceError)):
        evaluate_source_bound(ROOT, wrong, QUESTION, packets)
    assert json.loads(result['submission']['ref_id']) == ['model-paper', 'study-paper']


@pytest.mark.parametrize('text', [
    'Benchmark Y evaluates Model A.', 'Benchmark X evaluates Model B.',
    'Model A evaluates Benchmark X.', 'Benchmark X did not evaluate Model A.',
])
def test_wrong_recovered_bridge_never_enters_proof_or_evaluator(monkeypatch, text):
    row = copy.deepcopy(fixture_native()['evidence'][0])
    row['text'] = text
    capture = []
    result, completion, _ = run(invoke(monkeypatch, semantic=True, recovery=True,
        contract=proof_contract(QUESTION), recovered_native=row, verifier_capture=capture))
    assert result['semantic_proof_integration']['status'] == 'skipped'
    assert completion.requests == []
    assert capture == []
    assert result['submission']['answer_value'] == 'is_blank'


@pytest.mark.parametrize('change', ['characters', 'duplicate', 'provenance', 'failure', 'no_progress', 'operations', 'serialized_dict'])
def test_invalid_typed_recovery_report_is_rejected(monkeypatch, change):
    _, _, bot = run(invoke(monkeypatch, semantic=True, recovery=True, contract=proof_contract(QUESTION)))
    report = bot.last_evidence_gap_recovery_report
    if change == 'characters':
        report = replace(report, recovered_characters=0)
    elif change == 'duplicate':
        report = replace(report, recovered_evidence=report.recovered_evidence * 2,
                         recovered_evidence_ids=report.recovered_evidence_ids * 2)
    elif change == 'provenance':
        report = replace(report, rounds=tuple(replace(row, node_provenance=()) for row in report.rounds))
    elif change == 'failure':
        from wattbot.evidence.gap_recovery import RecoveryExecutionStatus
        report = replace(report, execution_status=RecoveryExecutionStatus.RETRIEVAL_FAILED)
    elif change == 'no_progress':
        report = replace(report, stop_reason='NO_COVERAGE_PROGRESS')
    elif change == 'operations':
        report = replace(report, retrieval_operations=5)
    else:
        report = report.as_dict()
    view, _ = prepare_view(QUESTION, bot.last_question_requirements,
        bot.last_semantic_evidence_coverage, tuple(bot.last_kohaku_evidence), report)
    assert view is None


def test_step3_return_value_is_typed_until_step4_consumes_it(monkeypatch):
    result, completion, bot = run(invoke(monkeypatch, semantic=True, recovery=True,
        contract=proof_contract(QUESTION)))
    from wattbot.evidence.gap_recovery import EvidenceGapRecoveryReport
    typed = bot.last_evidence_gap_recovery_report
    assert isinstance(typed, EvidenceGapRecoveryReport)
    assert typed.recovered_evidence_ids
    assert result['semantic_proof_integration']['status'] == 'applied'
    payload = json.loads(completion.requests[0][1])
    assert 'semantic_evidence_navigation' in payload
    assert set(typed.recovered_evidence_ids) <= {packet['id'] for packet in result['evidence']}
    assert result['evidence_gap_recovery']['recovered_evidence_ids'] == list(typed.recovered_evidence_ids)


def test_repeated_question_and_failure_reset_locked_state(monkeypatch):
    from wattbot.native import kohaku_live
    async def exercise():
        _, completion, bot = await invoke(monkeypatch, semantic=True, recovery=True,
            contract=proof_contract(QUESTION))
        assert bot.last_evidence_gap_recovery_report.recovered_evidence
        async def failed(*_args):
            raise RuntimeError('injected native failure')
        monkeypatch.setattr(kohaku_live, 'answer', failed)
        with pytest.raises(RuntimeError, match='injected native failure'):
            await bot.answer(QUESTION, question_requirements=proof_contract(QUESTION))
        assert bot.last_evidence_gap_recovery_report is None
        assert bot.last_semantic_proof_receipt is None
        assert bot.last_semantic_evidence_coverage is None
        assert bot.last_kohaku_evidence == ()
        bot.evidence_gap_recovery_enabled = False
        bot.requirement_planner = SimpleNamespace(plan=lambda *_args: None)
        async def full_native(*_args):
            return fixture_native()
        monkeypatch.setattr(kohaku_live, 'answer', full_native)
        result = await bot.answer(QUESTION)
        assert result['semantic_proof_integration']['status'] == 'skipped'
        assert result['submission']['answer_value'] == 'is_blank'
        assert bot.last_evidence_gap_recovery_report is None
        result = await bot.answer(QUESTION, question_requirements=proof_contract(QUESTION))
        assert result['semantic_proof_integration']['status'] == 'applied'
        assert len(completion.requests) == 2
    run(exercise())


def test_second_attempt_revalidates_replaced_packet_and_removes_orphan_recovery(monkeypatch):
    capture = []
    async def changed_packets(_pipeline, _question, _corpus, _raw, packets, _issues, *_args, **_kwargs):
        replacement = replace(next(p for p in packets if p.doc_id == 'model-paper'), page=2)
        return [replacement], {'injected_replacement': True}
    insufficient = {'status': 'insufficient', 'missing': ['An exact requested source is still missing.']}
    result, completion, _ = run(invoke(monkeypatch, semantic=True, recovery=True,
        contract=proof_contract(QUESTION), response=insufficient,
        proof_recoverer=changed_packets, verifier_capture=capture))
    first, second = [json.loads(prompt) for _, prompt in completion.requests]
    assert 'semantic_evidence_navigation' in first
    assert 'semantic_evidence_navigation' not in second
    # Model-reported gaps and new source IDs must reach the retry, while remaining
    # explicitly non-authoritative and separate from parser/provenance errors.
    feedback = ' '.join(second['previous_issues'])
    assert 'An exact requested source is still missing.' in feedback
    assert 'not a verified absence' in feedback and 'not proof of support' in feedback
    assert 'Recovery supplied source packet IDs:' in feedback
    assert [p['id'] for p in second['original_sources']] == [p['id'] for p in capture[1]['packets']]
    assert all(p['doc_id'] != 'study-paper' for p in capture[1]['packets'])
    assert [row['decision'] for row in capture] == ['insufficient', 'insufficient']
    assert result['verification'] == 'unverified_native_fallback'


@pytest.mark.parametrize('text', [
    'Model B has 6 parameters.',
    'Model A has 6 kWh.', 'Model A might have 6 parameters.',
])
def test_source_valid_numeric_distractors_do_not_complete_navigation(monkeypatch, text):
    native = fixture_native()
    native['evidence'][1]['text'] = text
    result, completion, _ = run(invoke(monkeypatch, semantic=True,
        native_override=native, contract=proof_contract(QUESTION)))
    assert completion.requests == []
    assert result['submission']['answer_value'] == 'is_blank'
    assert result['semantic_proof_integration']['status'] == 'skipped'


@pytest.mark.parametrize('dimension,requested,actual', [
    ('time', '2021', '2022'), ('population', 'adults', 'children'),
    ('model_version', 'version 1', 'version 2'),
])
def test_unresolved_scope_dependency_cannot_be_dropped(dimension, requested, actual):
    from wattbot.evidence.question_requirements import RequirementDependency, ScopeRequirement
    question = Question('scope', QUESTION.question + ' Use ' + requested + '.', 'parameters')
    contract = proof_contract(question)
    contract = replace(contract,
        scopes=(ScopeRequirement('s_scope', dimension, requested, 'e_model', True),),
        dependencies=contract.dependencies + (RequirementDependency('d_scope', 's_scope', 'n_count', 'Bind scope.'),))
    native = fixture_native()
    native['evidence'][1]['text'] = 'Model A has 6 parameters for ' + actual + '.'
    _, _, evidence, _ = context(native)
    coverage = EvidenceChainAssembler().assemble(question, contract, evidence)
    view, _ = prepare_view(question, contract, coverage, evidence)
    if view is not None:
        assert all('n_count' not in group[1] for group in view.groups)


def test_source_valid_unet_dataset_paraphrase_stays_semantically_pending():
    from test_evidence_chains import source_evidence
    from wattbot.evidence.question_requirements import RequirementEntity, RelationRequirement, RequirementTarget
    question = Question('unet', 'Was U-net trained on LIDC?', 'is_blank')
    base = proof_contract(question)
    contract = replace(base, answer_type='boolean',
        target=RequirementTarget('relationship', 'training dataset', None, None, 'r_train'),
        entities=(RequirementEntity('model', 'U-net', 'model', 'exact_mention'),
                  RequirementEntity('dataset', 'LIDC', 'dataset', 'exact_mention')),
        relations=(RelationRequirement('r_train', 'model', 'trained_on', 'dataset', True, 'resolved'),),
        facts=(), numerical_requirements=(), dependencies=())
    evidence = (source_evidence('training', 'U-net learned representations from LIDC examples.'),)
    coverage = EvidenceChainAssembler().assemble(question, contract, evidence)
    assert evidence[0].source_identity_verified
    assert prepare_view(question, contract, coverage, evidence)[0] is None


@pytest.mark.parametrize('count', [256, 257])
def test_total_source_packet_cap_is_enforced_even_for_supplied_supported_coverage(count):
    from test_evidence_chains import source_evidence
    contract, _, evidence, _ = context()
    evidence += tuple(source_evidence('extra-' + str(i), 'Unrelated original source context.')
                      for i in range(count - len(evidence)))
    coverage = EvidenceChainAssembler().assemble(QUESTION, contract, evidence)
    view, _ = prepare_view(QUESTION, contract, coverage, evidence)
    assert (view is not None) is (count == 256)


@pytest.mark.parametrize('total', [240000, 240001])
def test_total_source_character_cap_has_exact_boundary(total):
    from test_evidence_chains import source_evidence
    contract, _, evidence, _ = context()
    remaining = total - sum(len(item.packet.text) for item in evidence)
    evidence += (source_evidence('padding', 'x' * remaining),)
    coverage = EvidenceChainAssembler().assemble(QUESTION, contract, evidence)
    view, _ = prepare_view(QUESTION, contract, coverage, evidence)
    assert (view is not None) is (total == 240000)


@pytest.mark.parametrize('kind', ['parser', 'provider'])
def test_completion_failures_remain_distinct_from_proof_insufficiency(monkeypatch, kind):
    class FailedCompletion(Completion):
        def __call__(self, system, prompt):
            self.requests.append((system, prompt))
            if kind == 'provider':
                raise RuntimeError('injected provider failure')
            return {'content': '{invalid JSON', 'response_id': 'injected'}
    from wattbot.generation.llm_io import ModelResponseError
    expected = RuntimeError if kind == 'provider' else ModelResponseError
    with pytest.raises(expected):
        run(invoke(monkeypatch, semantic=True, contract=proof_contract(QUESTION),
                   completion_factory=FailedCompletion))


@pytest.mark.parametrize('binding', ['correct', 'wrong_row', 'wrong_column', 'invented_value', 'wrong_unit', 'invented_quote'])
def test_recovered_structured_packet_uses_real_table_and_operand_verifiers(monkeypatch, binding):
    from wattbot.evidence.chains import KohakuEvidence
    from test_table_geometry import adapted_fixture
    from test_pdf_tables import numeric_proof
    import hashlib
    packet = adapted_fixture(suffix='')
    question = Question('table_bridge', 'What is Alpha2B training energy?', 'kWh')
    contract = table_contract(question, column_role='energy', requested_unit='kWh')
    contract = replace(contract,
        entities=(replace(contract.entities[0], mention='Alpha2B'),),
        numerical_requirements=(replace(contract.numerical_requirements[0], measure='energy'),))
    native = fixture_native()
    native['evidence'] = [native['evidence'][1]]
    corpus = SimpleNamespace(documents={doc: {'source_sha256': hashlib.sha256(doc.encode()).hexdigest()}
                                      for doc in DOCS})
    corpus.documents[packet.doc_id] = {'source_sha256': packet.source_sha256}
    raw = numeric_proof(packet)
    if binding == 'wrong_row':
        raw['facts'][0]['cell']['row'] = 1  # Equal value, different original entity.
    elif binding == 'wrong_column':
        raw['facts'][0]['cell']['column'] = 2  # Equal value, water header.
    elif binding == 'invented_value':
        raw['facts'][0]['value'] = '999'
    elif binding == 'wrong_unit':
        raw['facts'][0]['unit'] = 'MWh'
    elif binding == 'invented_quote':
        raw['facts'][0] = {'id': 'operand', 'evidence_id': packet.id, 'lines': [1, 1],
                          'text': 'Alpha2B has a fabricated result', 'scope_rationale': 'Claim.'}
        raw['answer_type'] = 'categorical'
    capture = []
    async def exercise():
        return await invoke(monkeypatch, semantic=True, recovery=True, operand_guard=True,
            contract=contract, question=question, native_override=native, corpus_override=corpus,
            recovered_items=(KohakuEvidence(packet, source_identity_verified=True),),
            response=raw, verifier_capture=capture)
    if binding == 'correct':
        result, completion, _ = run(exercise())
        assert result['submission']['answer_value'] == '53'
        assert json.loads(result['submission']['ref_id']) == ['fixture']
        payload = json.loads(completion.requests[0][1])
        assert any(a.get('table_context', {}).get('row_header_cells') == ['Alpha2B']
                   for a in payload['semantic_evidence_navigation']['source_anchors'])
        assert next(p for p in capture[0]['packets'] if p['id'] == packet.id)['table'] == packet.table
    else:
        with pytest.raises(EvidenceError, match='operand verification unresolved'):
            run(exercise())
    assert any(p['id'] == packet.id for p in capture[0]['packets'])


def test_wrong_explicit_model_version_cannot_reuse_same_numeric_value(monkeypatch):
    question = Question('version', 'For Benchmark X, what parameter count was reported for Model A version 1?', 'parameters')
    contract = proof_contract(question, model='Model A version 1')
    native = fixture_native()
    native['evidence'][0]['text'] = 'Benchmark X evaluates Model A version 2.'
    native['evidence'][1]['text'] = 'Model A version 2 has 6 parameters.'
    result, completion, _ = run(invoke(monkeypatch, semantic=True, contract=contract,
        question=question, native_override=native))
    assert completion.requests == []
    assert result['submission']['answer_value'] == 'is_blank'
    assert result['semantic_proof_integration']['status'] == 'skipped'


def test_reviewed_passive_paraphrase_keeps_requested_relationship_direction(monkeypatch):
    native = fixture_native()
    native['evidence'][0]['text'] = 'Model A was evaluated on Benchmark X.'
    result, completion, _ = run(invoke(monkeypatch, semantic=True,
        native_override=native, contract=proof_contract(QUESTION)))
    navigation = json.loads(completion.requests[0][1])['semantic_evidence_navigation']
    assert ('e_study', 'evaluates', 'e_model') in [tuple(edge) for edge in navigation['chains'][0]['directed_edges']]
    assert result['semantic_proof_integration']['status'] == 'applied'


@pytest.mark.parametrize('nodes,characters,accepted', [(24, 48000, True), (25, 48000, False), (24, 48001, False)])
def test_recovered_packet_and_character_caps_use_actual_sources(monkeypatch, nodes, characters, accepted):
    from test_evidence_chains import source_evidence
    _, _, bot = run(invoke(monkeypatch, semantic=True, recovery=True, contract=proof_contract(QUESTION)))
    report = bot.last_evidence_gap_recovery_report
    recovered = list(report.recovered_evidence)
    for index in range(nodes - 1):
        recovered.append(source_evidence('recovered-padding-' + str(index), 'x'))
    padding = characters - sum(len(item.packet.text) for item in recovered)
    recovered[-1].packet.text += 'x' * padding
    recovered[-1].packet.spans = [SourceSpan(0, len(recovered[-1].packet.text), recovered[-1].packet.text)]
    original = tuple(bot.last_kohaku_evidence)
    final = EvidenceChainAssembler().assemble(QUESTION, bot.last_question_requirements, original + tuple(recovered))
    provenance = list(report.rounds[0].node_provenance)
    for item in recovered[1:]:
        provenance.append(dict(provenance[0], evidence_id=item.packet.id))
    report = replace(report, recovered_evidence=tuple(recovered),
        recovered_evidence_ids=tuple(item.packet.id for item in recovered), recovered_characters=characters,
        final_characters=report.initial_characters + characters, nodes_new=nodes,
        final_coverage=final, rounds=(replace(report.rounds[0], node_provenance=tuple(provenance)),))
    view, reason = prepare_view(QUESTION, bot.last_question_requirements,
        bot.last_semantic_evidence_coverage, original, report)
    assert (view is not None) is accepted, reason


def test_missing_typed_requirement_row_cannot_erase_a_bridge():
    contract, coverage, evidence, _ = context()
    rows = tuple(row for row in coverage.requirements if row.requirement_id != 'r_benchmark_model')
    coverage = replace(coverage, requirements=rows, requirement_count=len(rows))
    view, reason = prepare_view(QUESTION, contract, coverage, evidence)
    assert view is None and reason == 'INVALID_REQUIREMENT_BINDING'


def test_actual_8192_navigation_byte_boundary_keeps_only_complete_groups():
    contract, coverage, evidence, packets = context()
    view, _ = prepare_view(QUESTION, contract, coverage, evidence)
    padded = replace(view, warnings=('',))
    navigation = json.loads(render(padded, packets))['semantic_evidence_navigation']
    size = len(json.dumps(navigation, ensure_ascii=False).encode())
    padded = replace(view, warnings=('x' * (8192 - size),))
    exact = json.loads(render(padded, packets))['semantic_evidence_navigation']
    assert len(json.dumps(exact, ensure_ascii=False).encode()) == 8192
    assert len(exact['chains']) == len(view.groups)
    excess = replace(padded, warnings=(padded.warnings[0] + 'x',))
    smaller = json.loads(render(excess, packets))['semantic_evidence_navigation']
    assert len(json.dumps(smaller, ensure_ascii=False).encode()) <= 8192
    assert len(smaller['chains']) < len(exact['chains'])
    for group in smaller['chains']:
        assert set(group['anchor_ids']) <= {a['anchor_id'] for a in smaller['source_anchors']}


def test_actual_512000_serialized_request_boundary_omits_optional_navigation():
    from wattbot.generation.api_budget import ModelLimit
    contract, coverage, evidence, packets = context()
    view, _ = prepare_view(QUESTION, contract, coverage, evidence)
    limits = ModelLimit('example/model', '0.1', '0.1', 1048576, 8192, 512000)
    def request_size(prompt):
        body, _ = limits.request({'model': limits.model, 'messages': [
            {'role': 'system', 'content': 'system'}, {'role': 'user', 'content': prompt}],
            'temperature': 0, 'max_tokens': limits.max_output_tokens,
            'response_format': {'type': 'json_object'}, 'provider': {'max_price': {'request': '0'}}})
        return len(json.dumps(body, ensure_ascii=False).encode())
    prompt = json.dumps({'padding': ''})
    first = append_navigation(QUESTION, packets, prompt, view, limits, 'system')
    padding = 'x' * (512000 - request_size(first))
    prompt = json.dumps({'padding': padding})
    exact = append_navigation(QUESTION, packets, prompt, view, limits, 'system')
    assert request_size(exact) == 512000
    assert 'semantic_evidence_navigation' in json.loads(exact)
    excess = json.dumps({'padding': padding + 'x'})
    assert append_navigation(QUESTION, packets, excess, view, limits, 'system') == excess
    assert request_size(excess) < 512000


def test_mutation_between_prompt_and_evaluator_is_rejected(monkeypatch):
    from wattbot.native import kohaku_production
    original_converter = kohaku_production.native_packets
    captured = {}
    def capture_packets(*args, **kwargs):
        packets = original_converter(*args, **kwargs)
        captured.setdefault('packets', packets)
        return packets
    monkeypatch.setattr(kohaku_production, 'native_packets', capture_packets)
    class MutatingCompletion(Completion):
        def __call__(self, system, prompt):
            result = super().__call__(system, prompt)
            if len(self.requests) == 1:
                captured['packets'][0].caption = 'Changed after source construction'
            else:
                result['content'] = json.dumps({'status': 'insufficient', 'missing': ['Valid original binding']})
            return result
    result, completion, _ = run(invoke(monkeypatch, semantic=True,
        contract=proof_contract(QUESTION), completion_factory=MutatingCompletion))
    assert len(completion.requests) == 2
    assert 'changed after model-visible' in result['proof_attempts'][0]['issues'][0]
    assert 'semantic_evidence_navigation' not in json.loads(completion.requests[1][1])
    assert result['verification'] == 'unverified_native_fallback'


@pytest.mark.parametrize('semantic', [False, True])
def test_diagnostic_prompt_capture_matches_actual_completion_bytes(monkeypatch, semantic):
    class Diagnostics:
        question_id = None
        def __init__(self):
            self.prompts = []
        def begin(self, question):
            self.question_id = question.id
        def attach(self, pipeline):
            return pipeline
        def record(self, *_args, **_kwargs):
            pass
        def packed_prompt(self, question, packets, prompt):
            self.prompts.append(prompt)
        def commit(self):
            pass
    diagnostics = Diagnostics()
    _, completion, _ = run(invoke(monkeypatch, semantic=semantic,
        contract=proof_contract(QUESTION), diagnostics=diagnostics))
    assert diagnostics.prompts == [prompt for _, prompt in completion.requests]
    assert ('semantic_evidence_navigation' in json.loads(diagnostics.prompts[0])) is semantic
