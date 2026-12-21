"""Synthetic billing contracts and responses only; never dispatch real inference."""
from dataclasses import asdict, replace
from decimal import Decimal
import json
from types import SimpleNamespace

import pytest

from wattbot.common import file_hash
from wattbot.contracts import ContractError
from wattbot.native.kohaku_production import NativeBudget
from wattbot_research.modelapi import MODEL, ModelAPIHTTPError, ModelAPILimit
from wattbot_research.modelapi_budget import ModelAPIBudget
from wattbot.generation.submission_budget import ReplayBudgetView


def request():
    return {'model': MODEL, 'messages': [{'role': 'user', 'content': 'Scientific evidence'}],
        'max_tokens': 4096}


@pytest.fixture
def setup(tmp_path):
    old = tmp_path / 'openrouter.json'
    old.write_text('{"entries":[{"question_id":"q145","status":"uncertain"}]}')
    limit = ModelAPILimit(MODEL, '12.96', '51.84', 1048576, 8192, 512000, 120)
    auth = {'provider': 'modelapi.vn', 'model': MODEL, 'confirmation_source': 'explicit_user_confirmation',
        'question_ids': ['q147', 'q152'], 'full_batch_authorized': False,
        'hard_cap': '10', 'working_cap': '9', 'reserve': '1', 'limits': asdict(limit),
        'permitted_candidates': ['native', 'proof'], 'maximum_physical_calls_per_question': 6,
        'maximum_unknown_attempts_per_question': 1,
        'historical_openrouter_ledger_hashes': {str(old): file_hash(old)}}
    (tmp_path / 'authorization.json').write_text(json.dumps(auth))
    evidence = tmp_path / 'synthetic_billing_evidence.json'
    evidence.write_text('{"synthetic":true}')
    finance = {'provider': 'modelapi.vn', 'model': MODEL,
        'verification_source': 'authenticated_provider_receipt',
        'effective_price_ceiling_verified': True, 'credit_conversion_verified': True,
        'available_balance_verified': True, 'max_tokens_includes_reasoning_verified': True,
        'text_input_bound_verified': True, 'zero_other_fees_verified': True,
        'evidence_hashes': {str(evidence): file_hash(evidence)}, 'valid_until_epoch': 10000,
        'available_balance_usd_lower_bound': '100',
        'input_usd_per_million_upper_bound': '12.96', 'output_usd_per_million_upper_bound': '51.84'}
    (tmp_path / 'billing_contract.json').write_text(json.dumps(finance))
    calls = []
    def transport(route, **options):
        calls.append((route, options))
        return {'id': 'synthetic-response', 'model': MODEL,
            'choices': [{'finish_reason': 'stop', 'message': {'role': 'assistant', 'content': '{}'}}],
            'usage': {'prompt_tokens': 10, 'completion_tokens': 5}}
    budget = ModelAPIBudget(tmp_path, client=SimpleNamespace(_request=transport), clock=lambda: 1000)
    return budget, limit, calls, old


def test_missing_finance_blocks_before_reservation(setup):
    budget, limit, calls, old = setup
    (budget.directory / 'billing_contract.json').unlink()
    with pytest.raises(ContractError, match='BILLING_BOUND_UNVERIFIED'):
        budget.call('native', 'q147', limit, request())
    assert calls == [] and budget.receipt()['new_api_calls'] == 0


@pytest.mark.parametrize('field,value', [
    ('credit_conversion_verified', False), ('available_balance_verified', False),
    ('max_tokens_includes_reasoning_verified', False), ('zero_other_fees_verified', False),
    ('available_balance_usd_lower_bound', '8'), ('valid_until_epoch', 999),
    ('input_usd_per_million_upper_bound', '13'), ('output_usd_per_million_upper_bound', '52'),
])
def test_inadequate_finance_never_dispatches(setup, field, value):
    budget, limit, calls, old = setup
    path = budget.directory / 'billing_contract.json'
    contract = json.loads(path.read_text())
    contract[field] = value
    path.write_text(json.dumps(contract))
    with pytest.raises(ContractError, match='BILLING_BOUND_UNVERIFIED'):
        budget.call('native', 'q147', limit, request())
    assert not calls


def test_completed_call_reserves_before_transport_and_preserves_history(setup):
    budget, limit, calls, old = setup
    original = old.read_bytes()
    transport = budget.client._request
    def check_reservation(route, **options):
        assert budget._read()['entries'][-1]['status'] == 'reserved'
        return transport(route, **options)
    budget.client._request = check_reservation
    budget.call('native', 'q147', limit, request())
    entry = budget._read()['entries'][0]
    assert entry['status'] == 'completed' and entry['unresolved'] is False
    assert Decimal(entry['actual_cost']) == Decimal(entry['reservation_dollars']) > 0
    assert budget.receipt()['actual_spending_usd'] is None
    assert old.read_bytes() == original
    restarted = ModelAPIBudget(budget.directory, client=budget.client, clock=lambda: 1000)
    assert restarted.receipt()['new_api_calls'] == 1


def test_rate_limit_retains_liability_and_cooldown_across_restart(setup):
    budget, limit, calls, old = setup
    def reject(*args, **kwargs):
        calls.append(1)
        raise ModelAPIHTTPError(429, raw_response='{"error":"rate limited"}', headers={'retry-after': '180'})
    budget.client._request = reject
    with pytest.raises(ModelAPIHTTPError):
        budget.call('native', 'q147', limit, request())
    entry = budget._read()['entries'][0]
    assert entry['status'] == 'rate_limited' and entry['unresolved']
    assert budget.receipt()['not_before'] == 1185
    resumed = ModelAPIBudget(budget.directory, client=budget.client, clock=lambda: 2000)
    with pytest.raises(ContractError, match='unresolved liabilities'):
        resumed.call('native', 'q147', limit, request())
    assert len(calls) == 1


@pytest.mark.parametrize('error', [TimeoutError('unknown'), KeyboardInterrupt()])
def test_uncertain_interruptions_never_retry_or_release(setup, error):
    budget, limit, calls, old = setup
    def fail(*args, **kwargs):
        calls.append(1)
        raise error
    budget.client._request = fail
    with pytest.raises(type(error)):
        budget.call('native', 'q147', limit, request())
    before = budget.receipt()['conservative_exposure_usd']
    resumed = ModelAPIBudget(budget.directory, clock=lambda: 2000)
    with pytest.raises(ContractError, match='unresolved liabilities'):
        resumed.call('native', 'q147', limit, request())
    assert resumed.receipt()['conservative_exposure_usd'] == before and len(calls) == 1


def test_crash_reserved_state_becomes_uncertain(setup):
    budget, limit, calls, old = setup
    budget.call('native', 'q147', limit, request())
    data = budget._read()
    data['entries'][0]['status'] = 'reserved'
    budget.path.write_text(json.dumps(data))
    resumed = ModelAPIBudget(budget.directory, clock=lambda: 1000)
    assert resumed._read()['entries'][0]['status'] == 'uncertain'
    with pytest.raises(ContractError, match='unresolved liabilities'):
        resumed.preflight()


def test_cap_and_retry_ceiling_cannot_be_widened(setup):
    budget, limit, calls, old = setup
    large = dict(request(), messages=[{'role': 'user', 'content': 'a' * 500000}])
    budget.call('native', 'q147', limit, large)
    with pytest.raises(ContractError, match='operational cap'):
        budget.call('native', 'q147', limit, large)
    assert len(calls) == 1 and Decimal(budget.receipt()['conservative_exposure_usd']) < 9
    path = budget.authorization_path
    auth = json.loads(path.read_text())
    auth['maximum_physical_calls_per_question'] = 8
    path.write_text(json.dumps(auth))
    with pytest.raises(ContractError, match='bounded'):
        ModelAPIBudget(budget.directory)


def test_physical_attempt_bound_and_q152_success_gate(setup):
    budget, limit, calls, old = setup
    with pytest.raises(ContractError, match='q147 must pass'):
        budget.call('native', 'q152', limit, request())
    for _ in range(6):
        budget.call('native', 'q147', limit, request())
    with pytest.raises(ContractError, match='physical attempt ceiling'):
        budget.call('native', 'q147', limit, request())
    assert len(calls) == 6


def test_native_restart_replays_exact_completed_call_without_charging(setup):
    budget, limit, calls, old = setup
    native = NativeBudget(ReplayBudgetView(budget), 'native')
    native.begin('q147')
    native.call('kohaku_source_native', 'ignored', limit, request(), pricing_verified=True)
    restarted = ModelAPIBudget(budget.directory, client=budget.client, clock=lambda: 1000)
    native = NativeBudget(ReplayBudgetView(restarted), 'native')
    native.begin('q147')
    native.call('kohaku_source_native', 'ignored', limit, request(), pricing_verified=True)
    assert native.calls[0]['replayed'] and len(calls) == 1
    native.begin('q147')
    with pytest.raises(ContractError, match='request changed'):
        native.call('kohaku_source_native', 'ignored', limit,
            dict(request(), messages=[{'role': 'user', 'content': 'changed'}]))


def test_changed_old_ledger_and_model_fail_closed(setup):
    budget, limit, calls, old = setup
    with pytest.raises(ContractError, match='contract changed'):
        budget.call('native', 'q147', replace(limit, input_per_million='1'), request())
    with pytest.raises(ContractError, match='outside authorized'):
        budget.call('native', 'q145', limit, request())
    old.write_text('{"entries":[]}')
    with pytest.raises(ContractError, match='Historical OpenRouter'):
        budget.call('native', 'q147', limit, request())
    assert not calls


@pytest.mark.parametrize('changes', [
    {'model': 'deepseek-v4-pro'}, {'usage': {}},
    {'usage': {'prompt_tokens': 10, 'completion_tokens': 8193}},
    {'choices': []},
])
def test_invalid_paid_response_keeps_full_reservation(setup, changes):
    budget, limit, calls, old = setup
    transport = budget.client._request
    budget.client._request = lambda *args, **kwargs: dict(transport(*args, **kwargs), **changes)
    with pytest.raises(ContractError, match='outside verified billing'):
        budget.call('native', 'q147', limit, request())
    assert budget.receipt()['unresolved_requests'] == [1]
    assert Decimal(budget.receipt()['conservative_exposure_usd']) > 0


def test_verified_q147_checkpoint_allows_q152_without_erasing_history(setup):
    budget, limit, calls, old = setup
    target = budget.directory / 'q147.json'
    target.write_text('{"status":"answer"}')
    success = {'question_id': 'q147', 'status': 'answer', 'checkpoint_path': str(target),
        'checkpoint_sha256': file_hash(target), 'csv_contract_validated': True}
    (budget.directory / 'q147_success.json').write_text(json.dumps(success))
    budget.call('proof', 'q152', limit, request())
    assert budget._read()['entries'][0]['question_id'] == 'q152'
    target.write_text('{"status":"changed"}')
    with pytest.raises(ContractError, match='checkpoint validation changed'):
        budget.call('proof', 'q152', limit, request())
    assert len(calls) == 1


def test_completed_response_tamper_cannot_replay_or_dispatch(setup):
    budget, limit, calls, old = setup
    budget.call('native', 'q147', limit, request())
    (budget.directory / 'response-0001.json').write_text('{}')
    with pytest.raises(ContractError, match='response changed'):
        budget.call('native', 'q147', limit, request())
    assert len(calls) == 1


def test_pilot_gate_blocks_before_pipeline_creation(tmp_path, monkeypatch):
    import asyncio
    from wattbot_research import modelapi_submission
    scope = tmp_path / 'outputs/submission/trial_01/modelapi/pilot'
    scope.mkdir(parents=True)
    class BlockedBudget:
        authorization = {}
        def preflight(self):
            raise ContractError('MODELAPI_BILLING_BOUND_UNVERIFIED')
        def receipt(self):
            return {'new_api_calls': 0}
    monkeypatch.setattr(modelapi_submission, 'ModelAPIBudget', lambda value: BlockedBudget())
    monkeypatch.setattr(modelapi_submission, 'current_worker_check', lambda: {})
    monkeypatch.setattr(modelapi_submission, 'verify_preserved', lambda *args: ({}, [], [], {}))
    def forbidden(*args, **kwargs):
        raise AssertionError('Pipeline must not initialize or dispatch before financial gate')
    monkeypatch.setattr(modelapi_submission, 'production_entry', forbidden)
    with pytest.raises(ContractError, match='BILLING_BOUND_UNVERIFIED'):
        asyncio.run(modelapi_submission.pilot(tmp_path))
    progress = json.loads((scope / 'progress.json').read_text())
    assert progress['state'] == 'blocked_before_inference' and progress['budget']['new_api_calls'] == 0
    assert not (scope.parent.parent / '.running.lock').exists()
