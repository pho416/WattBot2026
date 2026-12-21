"""Offline Step 04 canonical-route tests: all native/proof effects are injected."""
import asyncio
import copy
from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from wattbot.generation.api_budget import ModelLimit
from wattbot.contracts import ContractError, EvidenceError, Question
from wattbot.evidence.chains import EvidenceChainAssembler, canonical_kohaku_evidence
from wattbot.evidence.chains import ProcessingOutcome, EvidenceAssessment
from wattbot.native.kohaku_production import KohakuWattBot
from wattbot.evidence.semantic_navigation import append_navigation, prepare_view
from test_evidence_chains import count_contract


ROOT = Path(__file__).parents[1]
QUESTION = Question('q_step4_fixture', 'For Benchmark X, what parameter count was reported for Model A?', 'parameters')
DOCS = {
    'study-paper': 'Benchmark X evaluates Model A.',
    'model-paper': 'Model A has 6 parameters.',
}


def proof_contract(*args, **kwargs):
    # The positive fixture has no source-role assertion. The generic native
    # source kind cannot satisfy a requested benchmark_definition source role.
    return replace(count_contract(*args, **kwargs), source_roles=())


def fixture_native():
    rows = []
    for doc, content in DOCS.items():
        rows.append({'doc_id': doc, 'node_id': doc + ':s1:p1:s1', 'text': content, 'page': 1,
            'metadata': {'document_id': doc, 'source_sha256': hashlib.sha256(doc.encode()).hexdigest(),
                         'page': 1, 'section_id': 's1', 'paragraph_id': doc + ':s1:p1',
                         'sentence_index': 0}})
    return {'evidence': rows, 'submission': {'id': QUESTION.id, 'answer_value': '6',
        'answer_unit': 'parameters', 'ref_id': '["model-paper"]', 'explanation': 'Native control.'},
        'status': 'answer'}


class Completion:
    def __init__(self, response=None):
        self.requests = []
        self.calls = []
        self.response = response or {'status': 'answer', 'answer_type': 'scalar',
            'facts': [{'id': 'f1', 'evidence_id': 'kohaku:model-paper:s1:p1:s1',
                       'lines': [1, 1], 'value': '6', 'unit': 'parameters',
                       'scope_rationale': 'Model A has this count.'}],
            'expression': {'fact': 'f1'}, 'explanation': 'Model A has 6 parameters.'}

    def __call__(self, system, prompt):
        self.requests.append((system, prompt))
        self.calls.append({'response_id': 'injected', 'actual_dollars': '0'})
        return {'content': json.dumps(self.response), 'response_id': 'injected'}


async def invoke(monkeypatch, *, semantic=False, ordering=False, contract=None, response=None,
                 recovery=False, operand_guard=False, native_override=None, verifier_capture=None,
                 recovered_native=None, recovered_items=None, question=QUESTION, corpus_override=None,
                 proof_recoverer=None, completion_factory=Completion, diagnostics=None):
    from wattbot.native import kohaku_live
    from wattbot.native import kohaku_recovery
    from wattbot.evidence.gap_recovery import EvidenceGapRecoveryController, RecoveryBatch
    native = copy.deepcopy(native_override) if native_override is not None else fixture_native()
    if recovery and native_override is None:
        native['evidence'] = [native['evidence'][1]]
    corpus = SimpleNamespace(documents={doc: {'source_sha256': hashlib.sha256(doc.encode()).hexdigest()}
                                      for doc in DOCS})
    if corpus_override is not None:
        corpus = corpus_override
    bot = KohakuWattBot.__new__(KohakuWattBot)
    bot._answer_lock = asyncio.Lock()
    bot.root = ROOT; bot.reference = ROOT; bot.index = ROOT
    bot.budget = None; bot.limits = ModelLimit('example/model', '0.1', '0.1', 1048576, 8192, 512000)
    bot.native_budget = SimpleNamespace(begin=lambda _: None, calls=[])
    bot.head = 'source_bound_scientific'; bot.scientific_tag = 'offline'
    bot.module = None; bot.pipeline = None; bot.corpus = corpus
    bot.question_requirement_planning = True; bot.requirement_planner = None
    bot.semantic_evidence_chains_enabled = True; bot.semantic_relation_assessor = None
    bot.semantic_proof_integration_enabled = semantic
    bot.evidence_gap_recovery_enabled = recovery
    bot.evidence_gap_recovery_controller = EvidenceGapRecoveryController() if recovery else None
    async def recovered_bridge(_question, queries):
        items = recovered_items
        if items is None:
            row = recovered_native if recovered_native is not None else fixture_native()['evidence'][0]
            items = canonical_kohaku_evidence({'evidence': [row]}, corpus)
        return RecoveryBatch(evidence=items, retrieval_operations=len(queries),
            receipt={'query_to_nodes': {query.query_id: [item.packet.chunk_id for item in items] for query in queries}})
    async def no_local(*_args): return RecoveryBatch()
    bot.evidence_gap_retriever = recovered_bridge if recovery else None
    bot.evidence_gap_local_recoverer = no_local if recovery else None
    bot.evidence_selection = False; bot.source_span_selection = True
    bot.evidence_ordering = ordering; bot.question_page_recovery = False
    bot.scope_operand_selection = False; bot.operand_query_fallback = False
    bot.source_operand_verification = operand_guard; bot.table_geometry_adapter = False
    bot.diagnostics = diagnostics; bot._table_cache = {}
    bot.last_question_requirements = None; bot.last_semantic_evidence_coverage = None
    bot.last_kohaku_evidence = (); bot.last_evidence_gap_recovery_report = None
    bot.last_semantic_proof_receipt = None
    monkeypatch.setattr(kohaku_live, 'pipeline', lambda *_args: (object(), object()))
    async def fake_answer(*_args): return copy.deepcopy(native)
    monkeypatch.setattr(kohaku_live, 'answer', fake_answer)
    async def no_recovery(*_args, **_kwargs): return [], {'offline_injected': True}
    monkeypatch.setattr(kohaku_recovery, 'recover_incomplete', proof_recoverer or no_recovery)
    if verifier_capture is not None:
        from wattbot.retrieval import source_selection
        evaluator = source_selection.evaluate_source_bound
        def captured_evaluator(root, raw, q, packets):
            record = {'packets': [asdict(packet) for packet in packets], 'raw': copy.deepcopy(raw)}
            verifier_capture.append(record)
            try:
                result = evaluator(root, raw, q, packets)
                record['decision'] = 'insufficient' if result is None else 'accepted'
                return result
            except (ContractError, EvidenceError, KeyError, ValueError, TypeError) as exc:
                record['decision'] = 'rejected'
                record['error'] = str(exc)
                raise
        monkeypatch.setattr(source_selection, 'evaluate_source_bound', captured_evaluator)
    completion = completion_factory(response)
    async def injected_refine(q, record):
        return await KohakuWattBot.refine_native(bot, q, record, complete=completion)
    bot.refine_native = injected_refine
    result = await bot.answer(question, question_requirements=contract)
    return result, completion, bot


def run(coroutine):
    loop = asyncio.new_event_loop()
    async def heartbeat():
        while True:
            await asyncio.sleep(.02)
    try:
        ticker = loop.create_task(heartbeat())
        return loop.run_until_complete(coroutine)
    finally:
        ticker.cancel()
        loop.run_until_complete(asyncio.gather(ticker, return_exceptions=True))
        loop.close()


def test_four_mode_canonical_proof_request(monkeypatch):
    contract = proof_contract(QUESTION, unit='parameters')
    modes = {}
    for ordering, semantic in ((False, False), (True, False), (False, True), (True, True)):
        result, completion, _ = run(invoke(monkeypatch, semantic=semantic,
            ordering=ordering, contract=contract))
        modes[(ordering, semantic)] = (result, completion.requests)
        assert len(completion.requests) == 1
        assert result['submission']['answer_value'] == '6'
        assert result['submission']['ref_id'] == '["model-paper"]'
        assert 'source membership' in result['verification']
        payload = json.loads(completion.requests[0][1])
        assert [x['id'] for x in payload['original_sources']] == result['proof_attempts'][0]['evidence_ids'] or ordering
        assert ('semantic_evidence_navigation' in payload) is semantic
        if semantic:
            nav = payload['semantic_evidence_navigation']
            assert nav['chains'] and nav['chains'][0]['directed_edges']
            assert {a['proof_packet_id'] for a in nav['source_anchors']} <= set(result['proof_attempts'][0]['evidence_ids'])
            anchor_ids = {a['anchor_id'] for a in nav['source_anchors']}
            assert len(anchor_ids) == len(nav['source_anchors'])
            assert all(set(group['anchor_ids']) <= anchor_ids for group in nav['chains'])
            assert result['semantic_proof_integration']['status'] == 'applied'
    assert modes[(False, False)][1][0] != modes[(False, True)][1][0]
    assert modes[(False, False)][1][0][0] == modes[(False, True)][1][0][0]
    assert [x['id'] for x in modes[(False, False)][0]['evidence']] == [x['id'] for x in modes[(False, True)][0]['evidence']]
    assert modes[(False, False)][0]['submission'] == modes[(False, True)][0]['submission']
    assert modes[(True, False)][1][0] != modes[(True, True)][1][0]


def test_partial_contract_with_ambiguous_target_never_dispatches_proof(monkeypatch):
    contract = proof_contract(QUESTION)
    model = replace(contract.entities[1], identity_status="alias_candidate",
                    candidate_mentions=("Model A alternate",))
    contract = replace(contract, entities=(contract.entities[0], model, *contract.entities[2:]),
                       interpretation_status="partially_resolved")
    result, completion, bot = run(invoke(monkeypatch, semantic=True, contract=contract))
    assert completion.requests == []
    assert result['submission']['answer_value'] == 'is_blank'
    assert result['submission']['ref_id'] == 'is_blank'
    assert result['semantic_proof_readiness']['reason'] in {
        'NO_AUTHENTICATED_SUPPORTED_CHAIN', 'REQUESTED_CLAIM_CHAIN_NOT_SUPPORTED'}
    assert bot.last_semantic_proof_receipt['status'] == 'skipped'


def test_partial_global_status_does_not_block_a_complete_requested_claim(monkeypatch):
    contract = replace(proof_contract(QUESTION), interpretation_status="partially_resolved")
    result, completion, _ = run(invoke(monkeypatch, semantic=True, contract=contract))
    assert len(completion.requests) == 1
    assert result['submission']['answer_value'] == '6'
    assert result['semantic_proof_integration']['status'] == 'applied'


def test_missing_contract_skips_navigation_and_preserves_legacy_request(monkeypatch):
    off, off_completion, _ = run(invoke(monkeypatch))
    on, on_completion, _ = run(invoke(monkeypatch, semantic=True))
    assert len(off_completion.requests) == 1
    assert on_completion.requests == []
    assert on['submission']['answer_value'] == 'is_blank'
    assert on['semantic_proof_integration']['status'] == 'skipped'
    assert on['semantic_proof_readiness']['reason'] == 'REQUIREMENTS_UNAVAILABLE'


def test_injected_recovered_bridge_enters_same_prompt_and_verifier_packets(monkeypatch):
    contract = proof_contract(QUESTION)
    result, completion, bot = run(invoke(monkeypatch, semantic=True, contract=contract,
                                         recovery=True))
    assert result['evidence_gap_recovery']['execution_status'] == 'SUCCESS'
    assert bot.last_evidence_gap_recovery_report.recovered_evidence_ids == ('kohaku:study-paper:s1:p1:s1',)
    assert result['semantic_proof_integration']['status'] == 'applied'
    payload = json.loads(completion.requests[0][1])
    assert 'kohaku:study-paper:s1:p1:s1' in [x['id'] for x in payload['original_sources']]
    assert 'kohaku:study-paper:s1:p1:s1' in result['proof_attempts'][0]['evidence_ids']
    assert 'kohaku:study-paper:s1:p1:s1' in [x['id'] for x in result['evidence']]
    assert any(anchor['origin'] == 'recovered' for anchor in
               payload['semantic_evidence_navigation']['source_anchors'])
    assert result['submission']['answer_value'] == '6'


def test_same_text_node_collision_never_maps_unseen_anchor():
    native = fixture_native()
    native['evidence'].insert(0, copy.deepcopy(native['evidence'][0]) | {'node_id': 'study-paper:other'})
    corpus = SimpleNamespace(documents={doc: {'source_sha256': hashlib.sha256(doc.encode()).hexdigest()} for doc in DOCS})
    contract = proof_contract(QUESTION)
    original = canonical_kohaku_evidence(native, corpus)
    coverage = EvidenceChainAssembler().assemble(QUESTION, contract, original)
    view, _ = prepare_view(QUESTION, contract, coverage, original)
    assert view is not None
    from wattbot.grounding.scientific import native_packets
    packets = native_packets(native, corpus)
    prompt = json.dumps({'original_sources': [x.id for x in packets]})
    output = append_navigation(QUESTION, packets, prompt, view,
        ModelLimit('example/model', '0.1', '0.1', 1048576, 8192, 512000), 'system')
    if output != prompt:
        assert all(a['proof_packet_id'] in {p.id for p in packets}
                   for a in json.loads(output)['semantic_evidence_navigation']['source_anchors'])


def test_wrong_source_proof_citation_rejected_even_with_navigation(monkeypatch):
    contract = proof_contract(QUESTION)
    wrong = {'status': 'answer', 'answer_type': 'scalar',
        'facts': [{'id': 'f1', 'evidence_id': 'kohaku:forged', 'lines': [1, 1],
                   'value': '6', 'unit': 'parameters'}],
        'expression': {'fact': 'f1'}, 'explanation': 'Forged.'}
    result, completion, _ = run(invoke(monkeypatch, semantic=True,
        contract=contract, response=wrong))
    assert len(completion.requests) == 2
    assert result['verification'] == 'unverified_native_fallback'
    assert json.loads(completion.requests[0][1])['semantic_evidence_navigation']['chains']


def test_semantic_proof_rejects_source_valid_fact_outside_requested_claim_chain(monkeypatch):
    contract = proof_contract(QUESTION)
    native = fixture_native()
    distractor_hash = hashlib.sha256(b"step4-distractor-paper").hexdigest()
    native['evidence'].append({'doc_id': 'distractor-paper',
        'node_id': 'distractor-paper:s1:p1:s1', 'text': 'Model B has 9 parameters.', 'page': 1,
        'metadata': {'document_id': 'distractor-paper', 'source_sha256': distractor_hash,
                     'page': 1, 'section_id': 's1', 'paragraph_id': 'distractor-paper:s1:p1',
                     'sentence_index': 0}})
    documents = {doc: {'source_sha256': hashlib.sha256(doc.encode()).hexdigest()} for doc in DOCS}
    documents['distractor-paper'] = {'source_sha256': distractor_hash}
    wrong_target = {'status': 'answer', 'answer_type': 'scalar',
        'facts': [{'id': 'wrong', 'evidence_id': 'kohaku:distractor-paper:s1:p1:s1',
                   'lines': [1, 1], 'value': '9', 'unit': 'parameters',
                   'scope_rationale': 'A source-valid numeric fact, but about another model.'}],
        'expression': {'fact': 'wrong'}, 'explanation': 'Model B has 9 parameters.'}

    # The feature-OFF authoritative source verifier correctly establishes only
    # source membership and accepts this quote. STEP 04 must enforce claim scope.
    off, _, _ = run(invoke(monkeypatch, contract=contract, response=wrong_target,
        native_override=native, corpus_override=SimpleNamespace(documents=documents)))
    assert off['proof_attempts'][0]['issues'] == []
    assert off['submission']['answer_value'] == '9'

    from wattbot.evidence import semantic_navigation as semantic_proof_integration
    # B isolates the old behavior: it adds semantic navigation but omits the
    # newly proposed fact-to-target-chain check. The same source-valid wrong
    # target is therefore still accepted.
    with monkeypatch.context() as ablation:
        ablation.setattr(semantic_proof_integration, 'validate_proof_target_anchors',
                         lambda *_args: None)
        b, b_completion, _ = run(invoke(ablation, semantic=True, contract=contract,
            response=wrong_target, native_override=native,
            corpus_override=SimpleNamespace(documents=documents)))
    assert b['submission']['answer_value'] == '9'
    assert 'semantic_evidence_navigation' in json.loads(b_completion.requests[0][1])

    semantic, _, _ = run(invoke(monkeypatch, semantic=True, contract=contract,
        response=wrong_target, native_override=native,
        corpus_override=SimpleNamespace(documents=documents)))
    assert semantic['submission']['answer_value'] == '6'
    assert len(semantic['proof_attempts']) == 2
    assert all('not anchored in the requested claim chain' in issue
               for attempt in semantic['proof_attempts'] for issue in attempt['issues'])
    assert semantic['semantic_proof_integration']['status'] == 'applied'


def test_candidate_operand_guard_keeps_reject_native_fallback(monkeypatch):
    wrong = {'status': 'answer', 'answer_type': 'scalar',
        'facts': [{'id': 'f1', 'evidence_id': 'kohaku:forged', 'lines': [1, 1],
                   'value': '6', 'unit': 'parameters'}],
        'expression': {'fact': 'f1'}, 'explanation': 'Forged.'}
    with pytest.raises(EvidenceError, match='operand verification unresolved'):
        run(invoke(monkeypatch, semantic=True, contract=proof_contract(QUESTION),
                   response=wrong, operand_guard=True))


def test_strict_flag_profile_and_experimental_config():
    from wattbot.native.submission_run import canonical_profile
    for name in ('baseline', 'control', 'candidate'):
        _, config, _ = canonical_profile(ROOT, name)
        assert config.get('semantic_proof_integration_enabled', False) is False
    _, config, _ = canonical_profile(ROOT, 'semantic_step4')
    assert config['semantic_proof_integration_enabled'] is True
    assert config['question_requirement_planning'] and config['semantic_evidence_chains_enabled']


@pytest.mark.parametrize('profile', ['baseline', 'control', 'candidate'])
def test_canonical_profile_rejects_wrong_type_or_unmet_semantic_dependencies(monkeypatch, profile):
    from wattbot.native import submission_run
    original_read = submission_run.read
    path = ROOT / 'configs/inference' / (profile + '.json')
    original = original_read(path)
    def check(changes, valid):
        def injected_read(candidate):
            data = original_read(candidate)
            if Path(candidate) == path:
                return data | changes
            return data
        with monkeypatch.context() as patch:
            patch.setattr(submission_run, 'read', injected_read)
            if valid:
                assert submission_run.canonical_profile(ROOT, profile)[1]['semantic_proof_integration_enabled'] is True
            else:
                with pytest.raises(ContractError):
                    submission_run.canonical_profile(ROOT, profile)
    check({'semantic_proof_integration_enabled': 'false'}, False)
    check({'semantic_proof_integration_enabled': True}, False)
    check({'semantic_proof_integration_enabled': True,
           'question_requirement_planning': True,
               'semantic_evidence_chains_enabled': True,
               'semantic_runtime': json.loads((ROOT / 'configs/inference/semantic_step4.json').read_text())['semantic_runtime']},
              profile != 'baseline')


def test_raw_recovery_dict_and_stale_question_hash_are_excluded():
    native = fixture_native()
    corpus = SimpleNamespace(documents={doc: {'source_sha256': hashlib.sha256(doc.encode()).hexdigest()}
                                      for doc in DOCS})
    contract = proof_contract(QUESTION)
    evidence = canonical_kohaku_evidence(native, corpus)
    coverage = EvidenceChainAssembler().assemble(QUESTION, contract, evidence)
    assert prepare_view(QUESTION, contract, coverage, evidence,
                        {'execution_status': 'SUCCESS'})[0] is None
    assert prepare_view(QUESTION, contract, replace(coverage,
                        question_sha256='stale'), evidence)[0] is None


def test_canonical_prepare_flattens_only_opted_in_policy_in_temp_root(monkeypatch, tmp_path):
    from wattbot.native import submission_run
    original_read = submission_run.read
    _, control, _ = submission_run.canonical_profile(ROOT, 'control')
    _, experimental, _ = submission_run.canonical_profile(ROOT, 'semantic_step4')
    selection = tmp_path / 'historical_policy.json'
    selection.write_text(json.dumps({'primary_backbone': 'kohaku_source_native',
                                     'answer_head': 'source_bound_scientific'}))
    reference = tmp_path / 'reference'; reference.mkdir()
    historical = {'policy': str(selection), 'policy_sha256': hashlib.sha256(selection.read_bytes()).hexdigest(),
        'reference': str(reference), 'index': str(tmp_path / 'native_index'),
        'native_parameters': {}, 'limits': control['limits']}
    configs = {'control': control, 'semantic_step4': experimental}
    def fake_profile(root, name):
        assert root == tmp_path
        return tmp_path / (name + '.json'), configs[name], historical
    def fake_hash(path):
        path = Path(path)
        return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else '0' * 64
    def fake_read(path):
        if Path(path).name in ('policy_CANDIDATE.json', 'policy_CONTROL.json'):
            return control['features']
        return original_read(path)
    with monkeypatch.context() as patch:
        patch.setattr(submission_run, 'canonical_profile', fake_profile)
        patch.setattr(submission_run, 'canonical_inputs', lambda *_args: (
            ['id', 'question', 'answer_unit'], [{'id': 'q_fixture', 'question': 'Example?', 'answer_unit': '1'}]))
        patch.setattr(submission_run, 'file_hash', fake_hash)
        patch.setattr(submission_run, 'reference_pin', lambda *_args: None)
        patch.setattr(submission_run.Corpus, 'load', lambda *_args: SimpleNamespace(documents={}))
        patch.setattr(submission_run, 'SubmissionKohakuWattBot', lambda *_args, **_kwargs: None)
        patch.setattr(submission_run, 'read', fake_read)
        off = submission_run.canonical_prepare(tmp_path, tmp_path / 'outputs/runs/off', 'control', 'smoke')
        on = submission_run.canonical_prepare(tmp_path, tmp_path / 'outputs/runs/on', 'semantic_step4', 'smoke')
    assert 'semantic_proof_integration_enabled' not in json.loads(Path(off['policy']).read_text())
    assert json.loads(Path(on['policy']).read_text())['semantic_proof_integration_enabled'] is True
    assert off['policy_sha256'] != on['policy_sha256']
    assert not list(tmp_path.rglob('*budget*'))
    assert not list(tmp_path.rglob('*journal*'))


def test_production_constructor_flag_is_strict_and_independent(monkeypatch, tmp_path):
    from wattbot.native import kohaku_production
    policy_path = tmp_path / 'policy.json'
    limits = ModelLimit('example/model', '0.1', '0.1', 1048576)
    with monkeypatch.context() as patch:
        patch.setattr(kohaku_production, 'selected_head', lambda *_args: 'source_bound_scientific')
        patch.setattr(kohaku_production.Corpus, 'load', lambda *_args: SimpleNamespace(documents={}))
        def construct(policy):
            policy_path.write_text(json.dumps(policy))
            return KohakuWattBot(tmp_path, tmp_path, tmp_path, None, limits, policy_path)
        assert construct({}).semantic_proof_integration_enabled is False
        assert construct({'semantic_proof_integration_enabled': False}).semantic_proof_integration_enabled is False
        with pytest.raises(ContractError):
            construct({'semantic_proof_integration_enabled': 'false'})
        with pytest.raises(ContractError):
            construct({'semantic_proof_integration_enabled': True,
                       'controlled_experiment': True})
        enabled = {'semantic_proof_integration_enabled': True, 'controlled_experiment': True,
            'question_requirement_planning': True, 'semantic_evidence_chains_enabled': True}
        assert construct(enabled).semantic_proof_integration_enabled is True
        with pytest.raises(ContractError):
            construct(enabled | {'controlled_experiment': False})
        patch.setattr(kohaku_production, 'selected_head', lambda *_args: 'native')
        with pytest.raises(ContractError):
            construct(enabled)


def test_saved_real_kohaku_node_replay_maps_exact_source_without_retrieval():
    from wattbot.corpus.store import Corpus
    from wattbot.evidence.question_requirements import parse_requirement_response
    from wattbot.grounding.scientific import native_packets
    from wattbot.retrieval.source_selection import source_prompt
    receipt = json.loads((ROOT / 'outputs/research/semantic_evidence_program/step2/test_receipts/'
                          'saved_kohaku_explicit_relation.json').read_text())
    source_path = ROOT / receipt['source_record']
    assert hashlib.sha256(source_path.read_bytes()).hexdigest() == receipt['source_record_sha256']
    saved = json.loads(source_path.read_text())
    question = Question(receipt['question_id'], receipt['question'], 'is_blank')
    raw = {'schema_version': 1, 'answer_type': 'boolean',
        'target': {'kind': 'relationship', 'description': 'model use of GPUs',
                   'entity_id': None, 'quantity_id': None, 'relation_id': 'r_gpu_use'},
        'entities': [
            {'id': 'e_model', 'mention': 'model', 'role': 'model', 'identity_status': 'exact_mention', 'candidate_mentions': []},
            {'id': 'e_gpu', 'mention': 'GPUs', 'role': 'other', 'identity_status': 'exact_mention', 'candidate_mentions': []}],
        'facts': [], 'relations': [{'id': 'r_gpu_use', 'subject_entity_id': 'e_model',
            'predicate': 'uses', 'object_entity_id': 'e_gpu', 'required': True,
            'interpretation': 'resolved'}],
        'numerical_requirements': [], 'operations': [], 'comparisons': [], 'scopes': [],
        'table_requirements': [], 'source_roles': [], 'dependencies': [],
        'interpretation_status': 'resolved', 'uncertainty_notes': []}
    contract = parse_requirement_response(raw, question)
    corpus = Corpus.load(ROOT)
    native = {'evidence': saved['native_evidence']}
    original = canonical_kohaku_evidence(native, corpus)
    coverage = EvidenceChainAssembler().assemble(question, contract, original)
    view, reason = prepare_view(question, contract, coverage, original)
    assert view is not None, reason
    packets = native_packets(native, corpus)
    prompt = source_prompt(ROOT, question, packets)
    rendered = append_navigation(question, packets, prompt, view,
        ModelLimit('example/model', '0.1', '0.1', 1048576, 8192, 512000), 'system')
    assert rendered != prompt
    nav = json.loads(rendered)['semantic_evidence_navigation']
    assert any(a['source_evidence_id'] == 'kohaku:luccioni2023:sec5:p5:s93'
               for a in nav['source_anchors'])
    assert all(a['proof_packet_id'] in {packet.id for packet in packets}
               for a in nav['source_anchors'])


@pytest.mark.parametrize('change', [
    {'evidence_id': 'kohaku:forged'}, {'doc_id': 'wrong-paper'}, {'node_id': 'wrong-node'},
    {'page': 2}, {'source_sha256': '0' * 64}, {'source_kind': 'parsed_chunk'},
    {'quote': 'invented'}, {'start': 1}, {'end': 2},
    {'coordinate_space': 'wrong'}, {'section_path': ('wrong',)},
])
def test_forged_anchor_never_enters_verified_navigation(change):
    native = fixture_native()
    corpus = SimpleNamespace(documents={doc: {'source_sha256': hashlib.sha256(doc.encode()).hexdigest()}
                                      for doc in DOCS})
    contract = proof_contract(QUESTION)
    evidence = canonical_kohaku_evidence(native, corpus)
    coverage = EvidenceChainAssembler().assemble(QUESTION, contract, evidence)
    chain = next(x for x in coverage.chains if x.terminal_requirement_id == 'n_count')
    anchor = chain.anchors[0]
    bad = replace(anchor, **change)
    rows = tuple(replace(row, support_anchors=tuple(bad if a == anchor else a for a in row.support_anchors))
                 for row in coverage.requirements)
    chains = tuple(replace(c, anchors=tuple(bad if a == anchor else a for a in c.anchors))
                   for c in coverage.chains)
    modified = replace(coverage, requirements=rows, chains=chains)
    view, reason = prepare_view(QUESTION, contract, modified, evidence)
    if view is not None:
        from wattbot.grounding.scientific import native_packets
        packets = native_packets(native, corpus)
        prompt = '{}'
        rendered = append_navigation(QUESTION, packets, prompt, view,
            ModelLimit('example/model', '0.1', '0.1', 1048576, 8192, 512000), 'system')
        if rendered != prompt:
            assert all(bad not in group[3] for group in view.groups)
    else:
        assert reason


def test_technical_failure_and_contradiction_never_promote():
    native = fixture_native()
    corpus = SimpleNamespace(documents={doc: {'source_sha256': hashlib.sha256(doc.encode()).hexdigest()}
                                      for doc in DOCS})
    contract = proof_contract(QUESTION)
    evidence = canonical_kohaku_evidence(native, corpus)
    coverage = EvidenceChainAssembler().assemble(QUESTION, contract, evidence)
    assert prepare_view(QUESTION, contract, replace(coverage,
        processing_outcome=ProcessingOutcome.MODEL_UNAVAILABLE), evidence)[0] is None
    rows = list(coverage.requirements)
    rows[0] = replace(rows[0], assessment=EvidenceAssessment.CONTRADICTED)
    assert prepare_view(QUESTION, contract, replace(coverage,
        requirements=tuple(rows)), evidence)[0] is None
    assert prepare_view(QUESTION, replace(contract, answer_unit='wrong'), coverage, evidence)[0] is None


def test_candidate_source_role_blocks_otherwise_supported_chain():
    native = fixture_native()
    corpus = SimpleNamespace(documents={doc: {'source_sha256': hashlib.sha256(doc.encode()).hexdigest()}
                                      for doc in DOCS})
    contract = count_contract(QUESTION)
    evidence = canonical_kohaku_evidence(native, corpus)
    coverage = EvidenceChainAssembler().assemble(QUESTION, contract, evidence)
    assert any(row.requirement_id == 'sr_benchmark' and row.assessment == EvidenceAssessment.CANDIDATE
               for row in coverage.requirements)
    view, reason = prepare_view(QUESTION, contract, coverage, evidence)
    assert view is None and 'MISSING_SOURCE_ROLE' in reason


def test_navigation_byte_and_full_request_bounds(monkeypatch):
    native = fixture_native()
    corpus = SimpleNamespace(documents={doc: {'source_sha256': hashlib.sha256(doc.encode()).hexdigest()}
                                      for doc in DOCS})
    contract = proof_contract(QUESTION)
    evidence = canonical_kohaku_evidence(native, corpus)
    coverage = EvidenceChainAssembler().assemble(QUESTION, contract, evidence)
    view, _ = prepare_view(QUESTION, contract, coverage, evidence)
    from wattbot.grounding.scientific import native_packets
    packets = native_packets(native, corpus)
    prompt = '{}'
    allowed = ModelLimit('example/model', '0.1', '0.1', 1048576, 8192, 512000)
    rendered = append_navigation(QUESTION, packets, prompt, view, allowed, 'system')
    assert 'semantic_evidence_navigation' in rendered
    class Reject:
        model = allowed.model
        max_output_tokens = allowed.max_output_tokens
        def request(self, _kwargs): raise ContractError('full request byte cap')
    assert append_navigation(QUESTION, packets, prompt, view, Reject(), 'system') == prompt
    from wattbot.evidence import semantic_navigation as module
    navigation_bytes = len(json.dumps(json.loads(rendered)['semantic_evidence_navigation'],
                                      ensure_ascii=False).encode())
    monkeypatch.setattr(module, 'NAVIGATION_BYTE_LIMIT', navigation_bytes)
    assert append_navigation(QUESTION, packets, prompt, view, allowed, 'system') == rendered
    monkeypatch.setattr(module, 'NAVIGATION_BYTE_LIMIT', navigation_bytes - 1)
    smaller = json.loads(append_navigation(QUESTION, packets, prompt, view, allowed, 'system'))
    assert len(smaller['semantic_evidence_navigation']['chains']) == 1
    assert set(smaller['semantic_evidence_navigation']['chains'][0]['anchor_ids']) <= {
        a['anchor_id'] for a in smaller['semantic_evidence_navigation']['source_anchors']}
    monkeypatch.setattr(module, 'NAVIGATION_BYTE_LIMIT', 1)
    assert append_navigation(QUESTION, packets, prompt, view, allowed, 'system') == prompt
    monkeypatch.setattr(module, 'NAVIGATION_BYTE_LIMIT', 8192)
    body, _ = allowed.request({'model': allowed.model, 'messages': [
        {'role': 'system', 'content': 'system'}, {'role': 'user', 'content': rendered}],
        'temperature': 0, 'max_tokens': allowed.max_output_tokens,
        'response_format': {'type': 'json_object'}, 'provider': {'max_price': {'request': '0'}}})
    body_bytes = len(json.dumps(body, ensure_ascii=False).encode())
    assert append_navigation(QUESTION, packets, prompt, view,
        replace(allowed, max_request_bytes=body_bytes), 'system') == rendered
    assert append_navigation(QUESTION, packets, prompt, view,
        replace(allowed, max_request_bytes=body_bytes - 1), 'system') == prompt


def four_mode_receipt(monkeypatch):
    """Observed injected canonical requests; also used for the saved audit JSON."""
    from wattbot.grounding.scientific import native_packets
    from wattbot.retrieval.source_selection import source_prompt
    native = fixture_native()
    corpus = SimpleNamespace(documents={doc: {'source_sha256': hashlib.sha256(doc.encode()).hexdigest()}
                                      for doc in DOCS})
    original_packets = native_packets(native, corpus)
    contract = proof_contract(QUESTION)
    limits = ModelLimit('example/model', '0.1', '0.1', 1048576, 8192, 512000)
    receipt = {'schema_version': 1, 'fixture_kind': 'injected_offline',
        'question_id': QUESTION.id, 'model_calls': 0,
        'token_estimate_method': 'UTF-8 prompt bytes divided by 4; approximate, not a tokenizer',
        'original_native_node_ids': [x['node_id'] for x in native['evidence']],
        'original_proof_packet_ids': [p.id for p in original_packets], 'modes': {}}
    for label, ordering, semantic in (('baseline', False, False), ('ordering_only', True, False),
                                      ('semantic_only', False, True), ('combined', True, True)):
        verifier_capture = []
        result, completion, _ = run(invoke(monkeypatch, ordering=ordering,
                                           semantic=semantic, contract=contract,
                                           verifier_capture=verifier_capture))
        assert len(completion.requests) == 1
        system, user = completion.requests[0]
        body, _ = limits.request({'model': limits.model, 'messages': [
            {'role': 'system', 'content': system}, {'role': 'user', 'content': user}],
            'temperature': 0, 'max_tokens': limits.max_output_tokens,
            'response_format': {'type': 'json_object'}, 'provider': {'max_price': {'request': '0'}}})
        serialized = json.dumps(body, ensure_ascii=False)
        payload = json.loads(user)
        nav = payload.get('semantic_evidence_navigation', {})
        record = {'ordering': ordering, 'semantic': semantic,
            'system': system, 'user': user,
            'system_sha256': hashlib.sha256(system.encode()).hexdigest(),
            'user_sha256': hashlib.sha256(user.encode()).hexdigest(),
            'serialized_request_sha256': hashlib.sha256(serialized.encode()).hexdigest(),
            'system_bytes': len(system.encode()), 'user_bytes': len(user.encode()),
            'serialized_request_bytes': len(serialized.encode()),
            'approximate_user_tokens': (len(user.encode()) + 3) // 4,
            'prompt_source_ids': [p['id'] for p in payload['original_sources']],
            'final_proof_packet_ids': result['proof_attempts'][0]['evidence_ids'],
            'packet_source_identity': [{'proof_packet_id': p['id'], 'doc_id': p['doc_id'],
                'page': p['page'], 'source_kind': p['source_kind']} for p in payload['original_sources']],
            'verified_chain_ids': [g['chain_id'] for g in nav.get('chains', [])],
            'requirement_ids': sorted({identifier for g in nav.get('chains', [])
                                       for identifier in g['requirement_ids']}),
            'anchors': nav.get('source_anchors', []),
            'verifier_result': result['verification'],
            'answer_serialization': result['submission'],
            'citation_ids': json.loads(result['submission']['ref_id']),
            'failure_or_abstention': result['status'] != 'answer',
            'proof_attempts': len(result['proof_attempts']),
            'proof_recovery_calls': 0,
            'semantic_receipt': result.get('semantic_proof_integration')}
        record['verifier_capture'] = copy.deepcopy(verifier_capture)
        record['admitted_recovered_packet_ids'] = [anchor['proof_packet_id'] for anchor in
            nav.get('source_anchors', []) if anchor['origin'] == 'recovered']
        receipt['modes'][label] = record
    assert receipt['modes']['baseline']['user'] == source_prompt(ROOT, QUESTION, original_packets)
    assert receipt['modes']['baseline']['final_proof_packet_ids'] == receipt['original_proof_packet_ids']
    assert receipt['modes']['baseline']['user'] != receipt['modes']['semantic_only']['user']
    assert receipt['modes']['baseline']['system'] == receipt['modes']['semantic_only']['system']
    assert receipt['modes']['baseline']['answer_serialization'] == receipt['modes']['semantic_only']['answer_serialization']
    return receipt


def test_four_mode_machine_receipt_is_observed_and_serializable(monkeypatch, tmp_path):
    receipt = four_mode_receipt(monkeypatch)
    destination = tmp_path / 'four_modes.json'
    destination.write_text(json.dumps(receipt, indent=2))
    assert json.loads(destination.read_text())['modes']['combined']['anchors']
