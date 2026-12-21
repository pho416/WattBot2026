import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from wattbot.generation.api_budget import ContractError, digest
from wattbot.generation.openrouter_resume import WaferLimit
from wattbot.native.answer_contract_runner import RunBudgetNativeAdapter, append_live_preflight_receipt, append_live_route_receipt, bind_run_authorization, serialize_prediction, serialized_request_sizes, validate_exact_schedule_budget
from wattbot.generation.run_budget import expected_run_candidates, latest_live_preflight, latest_offline_validation, valid_authorization_successor
from wattbot.contracts import Question


class FakeRunBudget:
    def __init__(self, directory, entries=None):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.protocol = {'question_ids': ['q001']}
        self.entries = list(entries or [])
        self.dispatches = 0

    def _read(self):
        return {'entries': self.entries}

    def call(self, candidate, question_id, limits, kwargs, *, pricing_verified=False):
        self.dispatches += 1
        raise AssertionError('Test path must not dispatch')


def limit():
    return WaferLimit(model='deepseek/deepseek-v4.1-flash-1017',
        input_per_million='0.038000000', output_per_million='0.5000000',
        context_tokens=1048576, max_output_tokens=4096,
        max_request_bytes=128000, deadline_seconds=120)


def test_native_only_run_budget_does_not_eagerly_require_proof_fields():
    candidates, limits = expected_run_candidates({
        'permitted_candidates': ['stage9_shared_planner', 'stage9_A_native', 'stage9_B_candidate'],
        'candidate_call_limits': {'stage9_shared_planner': 20,
                                  'stage9_A_native': 20,
                                  'stage9_B_candidate': 20},
    })
    assert candidates == ['stage9_shared_planner', 'stage9_A_native', 'stage9_B_candidate']
    assert limits['stage9_A_native'] == 20


def test_legacy_run_budget_candidate_defaults_remain_unchanged():
    candidates, limits = expected_run_candidates({'native_tag': 'native', 'scientific_tag': 'proof'})
    assert candidates == ['native', 'proof']
    assert limits == {'native': 2, 'proof': 2}


def test_authorization_protocol_rebind_is_append_only_and_scope_locked(tmp_path, monkeypatch):
    import wattbot.native.answer_contract_runner as runner
    monkeypatch.setattr(runner, 'RUN', tmp_path)
    base = tmp_path / 'authorization.json'
    original = {'protocol_sha256': 'old', 'question_ids': ['q001'],
        'hard_cap': '0.60', 'maximum_physical_requests': 3}
    base.write_text(json.dumps(original), encoding='utf-8')
    original_bytes = base.read_bytes()
    revised = dict(original, protocol_sha256='new')
    active = bind_run_authorization(base, revised)
    assert active.name == 'AUTHORIZATION_REVISION_001.json'
    saved = json.loads(active.read_text(encoding='utf-8'))
    assert saved['protocol_sha256'] == 'new'
    assert saved['_revision']['previous_authorization_sha256'] == hashlib.sha256(original_bytes).hexdigest()
    assert base.read_bytes() == original_bytes
    with pytest.raises(ContractError, match='scope/cap mismatch'):
        bind_run_authorization(base, dict(revised, hard_cap='0.99'))


def test_run_budget_accepts_only_hash_linked_request_bound_authorization_revision(tmp_path):
    base = {'protocol_sha256': 'p1', 'question_ids': ['q001'],
        'hard_cap': '0.60', 'working_cap': '0.55', 'maximum_physical_requests': 60,
        'limits': {'max_request_bytes': 128000, 'context_tokens': 1048576}}
    base_path = tmp_path / 'authorization.json'
    base_path.write_text(json.dumps(base), encoding='utf-8')
    base_hash = hashlib.sha256(base_path.read_bytes()).hexdigest()
    first_amendment = dict(base, protocol_sha256='p2', limits={'max_request_bytes': 160000,
        'context_tokens': 1048576})
    first_amendment['_revision'] = {'previous_authorization_sha256': base_hash,
        'request_bound_amendment': {'old_bytes': 128000, 'new_bytes': 160000,
            'physical_request_ceiling': 60}}
    first = tmp_path / 'AUTHORIZATION_REVISION_001.json'
    first.write_text(json.dumps(first_amendment), encoding='utf-8')
    first_hash = hashlib.sha256(first.read_bytes()).hexdigest()
    amended = dict(base, protocol_sha256='p3', limits={'max_request_bytes': 256000,
        'context_tokens': 1048576})
    amended['_revision'] = {'previous_authorization_sha256': first_hash,
        'request_bound_amendment': {'old_bytes': 160000, 'new_bytes': 256000,
            'physical_request_ceiling': 60}}
    second = tmp_path / 'AUTHORIZATION_REVISION_002.json'
    second.write_text(json.dumps(amended), encoding='utf-8')
    second_hash = hashlib.sha256(second.read_bytes()).hexdigest()
    assert valid_authorization_successor(tmp_path, base_hash, second_hash)
    assert not valid_authorization_successor(tmp_path, 'unrelated-anchor', second_hash)

    unsafe = dict(amended, hard_cap='0.99')
    unsafe['_revision'] = dict(amended['_revision'])
    unsafe_path = tmp_path / 'AUTHORIZATION_REVISION_003.json'
    unsafe_path.write_text(json.dumps(unsafe), encoding='utf-8')
    assert not valid_authorization_successor(tmp_path, base_hash,
        hashlib.sha256(unsafe_path.read_bytes()).hexdigest())


def test_stage9_serialized_request_size_reports_exact_transport_encoding():
    body = {'messages': [{'role': 'user', 'content': '測' * 100}]}
    guard_bytes, wire_bytes = serialized_request_sizes(body)
    assert guard_bytes < wire_bytes
    assert wire_bytes == len(json.dumps(body).encode('utf-8'))


def test_exact_remaining_schedule_must_fit_every_budget_ceiling():
    result = validate_exact_schedule_budget(charged='0.10', pending='0.20',
        working_cap='0.55', hard_cap='0.60', shared_headroom='0.50', account_headroom='0.40')
    assert result['projected_total_run_exposure_usd'] == '0.30'
    assert result['passed'] is True
    for key, value in (('working_cap', '0.25'), ('hard_cap', '0.25'),
                       ('shared_headroom', '0.15'), ('account_headroom', '0.15')):
        kwargs = {'charged': '0.10', 'pending': '0.20', 'working_cap': '0.55',
            'hard_cap': '0.60', 'shared_headroom': '0.50', 'account_headroom': '0.40'}
        kwargs[key] = value
        with pytest.raises(ContractError, match='exceeds run/shared/account'):
            validate_exact_schedule_budget(**kwargs)


def test_route_receipts_append_fresh_check_but_reject_identity_change(tmp_path, monkeypatch):
    import wattbot.native.answer_contract_runner as runner
    monkeypatch.setattr(runner, 'RUN', tmp_path)
    route = {'model': 'locked-model', 'provider': 'Wafer', 'checked_at': 't1',
        'pricing': {'prompt': '0.038', 'completion': '0.5'}}
    base = append_live_route_receipt(route)
    fresh = append_live_route_receipt(dict(route, checked_at='t2'))
    assert base.name == 'LIVE_ROUTE_RECEIPT.json'
    assert fresh.name == 'LIVE_ROUTE_RECEIPT_REVISION_001.json'
    with pytest.raises(ContractError, match='route identity changed'):
        append_live_route_receipt(dict(route, pricing={'prompt': '0.066', 'completion': '0.5'}, checked_at='t3'))


def test_live_preflight_rebind_is_append_only_and_preserves_allocation(tmp_path, monkeypatch):
    import wattbot.native.answer_contract_runner as runner
    monkeypatch.setattr(runner, 'RUN', tmp_path)
    old = {'protocol_sha256': 'p1', 'authorization_sha256': 'a1',
        'remaining_allocation_required': '0.60', 'metadata_gets': 3, 'inference_requests': 0}
    base = append_live_preflight_receipt(old)
    original_bytes = base.read_bytes()
    fresh = dict(old, protocol_sha256='p2', authorization_sha256='a2')
    active = append_live_preflight_receipt(fresh)
    assert active.name == 'LIVE_PREFLIGHT_REVISION_001.json'
    assert base.read_bytes() == original_bytes
    assert json.loads(active.read_text(encoding='utf-8'))['protocol_sha256'] == 'p2'
    with pytest.raises(ContractError, match='allocation'):
        append_live_preflight_receipt(dict(fresh, remaining_allocation_required='0.90'))


def test_run_budget_resolves_and_verifies_append_only_preflight_chain(tmp_path, monkeypatch):
    import wattbot.native.answer_contract_runner as runner
    monkeypatch.setattr(runner, 'RUN', tmp_path)
    append_live_preflight_receipt({'protocol_sha256': 'p1', 'authorization_sha256': 'a1',
        'remaining_allocation_required': '0.60', 'metadata_gets': 3, 'inference_requests': 0})
    latest = append_live_preflight_receipt({'protocol_sha256': 'p2', 'authorization_sha256': 'a2',
        'remaining_allocation_required': '0.60', 'metadata_gets': 3, 'inference_requests': 0})
    assert latest_live_preflight(tmp_path) == latest
    latest.write_text(json.dumps(dict(json.loads(latest.read_text()), previous_receipt_sha256='bad')),
        encoding='utf-8')
    with pytest.raises(ContractError, match='revision chain'):
        latest_live_preflight(tmp_path)


def test_run_budget_accepts_valid_offline_protocol_revision_without_overwrite(tmp_path):
    base = tmp_path / 'offline_validation.json'
    original = {'passed': True, 'protocol_sha256': 'p1', 'labels_read': False,
        'provider_calls': 0, 'native_evidence_identical': True}
    base.write_text(json.dumps(original), encoding='utf-8')
    base_hash = hashlib.sha256(base.read_bytes()).hexdigest()
    revised = dict(original, protocol_sha256='p2')
    item = {'schema': 1, 'revision': 1, 'previous_receipt_sha256': base_hash,
        'updated_receipt': revised}
    (tmp_path / 'OFFLINE_VALIDATION_REVISION_001.json').write_text(
        json.dumps(item), encoding='utf-8')
    assert latest_offline_validation(tmp_path) == revised
    assert json.loads(base.read_text(encoding='utf-8')) == original


def test_completed_stage9_call_replays_authenticated_response_without_dispatch(tmp_path):
    limits = limit()
    candidate = 'stage9_A_native'
    qid = 'q001'
    kwargs = {'model': limits.model,
        'messages': [{'role': 'system', 'content': 'S'}, {'role': 'user', 'content': 'U'}]}
    pinned = dict(kwargs, temperature=0, reasoning={'enabled': False}, max_tokens=4096,
        provider={'max_price': {'request': '0'}})
    body, _ = limits.request(pinned)
    response = {'id': 'gen-test', 'provider': 'Wafer', 'model': limits.model,
        'usage': {'cost': '0.001', 'prompt_tokens': 10, 'completion_tokens': 3},
        'choices': [{'finish_reason': 'stop', 'message': {'content': '{"answer_value":"1"}'}}]}
    entry = {'number': 1, 'candidate': candidate, 'question_id': qid,
        'status': 'completed', 'request_hash': digest(body), 'usage': response['usage'],
        'response_digest': digest(response), 'actual_cost': '0.001'}
    fake = FakeRunBudget(tmp_path, [entry])
    (tmp_path / 'request-0001.json').write_text(json.dumps(body), encoding='utf-8')
    (tmp_path / 'response-0001.json').write_text(json.dumps(response), encoding='utf-8')
    adapter = RunBudgetNativeAdapter(fake, {'planner': 'stage9_shared_planner', 'A': candidate,
        'B': 'stage9_B_candidate'})
    adapter.begin(qid, 'A')
    actual = adapter.call(candidate, qid, limits, kwargs, pricing_verified=True)
    assert actual == response
    assert adapter.calls[-1]['replayed'] is True
    assert fake.dispatches == 0


def test_failed_stage9_request_is_not_retried(tmp_path):
    candidate = 'stage9_A_native'
    fake = FakeRunBudget(tmp_path, [{'number': 1, 'candidate': candidate,
        'question_id': 'q001', 'status': 'failed'}])
    adapter = RunBudgetNativeAdapter(fake, {'planner': 'stage9_shared_planner', 'A': candidate,
        'B': 'stage9_B_candidate'})
    adapter.begin('q001', 'A')
    with pytest.raises(ContractError, match='Uncertain Stage 9 request; no retry'):
        adapter.call(candidate, 'q001', limit(), {'model': limit().model,
            'messages': [{'role': 'user', 'content': 'U'}]}, pricing_verified=True)
    assert fake.dispatches == 0


def test_only_challenger_normalizes_embedded_boolean_marker():
    q = Question('q001', 'For the stated claim, True or False: the source says yes.', 'is_blank')
    result = {'submission': {'id': q.id, 'answer_value': 'False', 'answer_unit': 'is_blank',
        'ref_id': ['doc'], 'explanation': 'same explanation'}}
    a = serialize_prediction(q, result, 'A')
    b = serialize_prediction(q, result, 'B')
    assert a['submission']['answer_value'] == 'False'
    assert b['submission']['answer_value'] == '0'
    for record in (a, b):
        assert record['submission']['ref_id'] == ['doc']
        assert record['submission']['explanation'] == 'same explanation'
