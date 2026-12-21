"""Synthetic tests for explicit prepaid authorization; no network calls."""
from dataclasses import asdict
import json
from types import SimpleNamespace

import pytest

from wattbot.common import file_hash
from wattbot.contracts import ContractError
from wattbot.native.kohaku_production import NativeBudget
from wattbot_research.modelapi import MODEL, ModelAPIHTTPError, ModelAPILimit
from wattbot_research.modelapi_prepaid import POLICY, PrepaidBudget
from wattbot.generation.submission_budget import ReplayBudgetView


@pytest.fixture
def setup(tmp_path):
    old = tmp_path / 'openrouter.json'
    old.write_text('{"entries":[{"question_id":"q145","status":"uncertain"}]}')
    limits = ModelAPILimit(MODEL, '12.96', '51.84', 1048576, 8192, 512000, 120)
    auth = {'policy': POLICY, 'provider': 'modelapi.vn', 'model': MODEL,
        'confirmation_source': 'explicit_user_confirmation', 'full_batch_authorized': True,
        'maximum_physical_calls_per_question': 6, 'maximum_attempts_per_request': 3,
        'question_ids': ['q147', 'q145'], 'maximum_total_calls': 13,
        'limits': asdict(limits), 'permitted_candidates': ['native', 'proof'],
        'historical_openrouter_ledger_hashes': {str(old): file_hash(old)}}
    (tmp_path / 'authorization.json').write_text(json.dumps(auth))
    calls, sleeps = [], []
    now = [1000]
    def sleep(seconds):
        sleeps.append(seconds)
        now[0] += seconds
    def request(route, **kwargs):
        calls.append(kwargs)
        return {'id': 'synthetic', 'model': MODEL,
            'choices': [{'finish_reason': 'stop', 'message': {'role': 'assistant', 'content': '{}'}}],
            'usage': {'prompt_tokens': 5, 'completion_tokens': 3}}
    client = SimpleNamespace(_request=request)
    budget = PrepaidBudget(tmp_path, client=client, clock=lambda: now[0], sleeper=sleep)
    kwargs = {'model': MODEL, 'messages': [{'role': 'user', 'content': 'evidence'}]}
    return budget, limits, kwargs, calls, sleeps, old


def test_prepaid_waiver_works_without_usd_billing_contract(setup):
    budget, limits, kwargs, calls, sleeps, old = setup
    historical = old.read_bytes()
    budget.preflight()
    budget.call('native', 'q145', limits, kwargs)
    assert len(calls) == 1 and old.read_bytes() == historical
    receipt = budget.receipt()
    assert receipt['usd_ceiling_waived'] and receipt['actual_spending_usd'] is None
    assert receipt['reported_prompt_tokens'] == 5
    assert receipt['billing_unknown_attempts'] == [1]


def test_429_backoff_bounded_recovery_keeps_rejection_billing_unknown(setup):
    budget, limits, kwargs, calls, sleeps, old = setup
    transport = budget.client._request
    def limited(route, **options):
        if not calls:
            calls.append('rate_limited')
            raise ModelAPIHTTPError(429, raw_response='{"error":"limited"}', headers={'retry-after': '180'})
        return transport(route, **options)
    budget.client._request = limited
    budget.call('native', 'q147', limits, kwargs)
    assert sleeps == [185] and len(calls) == 2
    entries = budget._read()['entries']
    assert entries[0]['status'] == 'rate_limited' and entries[0]['billing_unknown']
    assert entries[1]['status'] == 'completed'


def test_repeated_429_stops_after_three_physical_attempts(setup):
    budget, limits, kwargs, calls, sleeps, old = setup
    def limited(*args, **options):
        calls.append(1)
        raise ModelAPIHTTPError(429, raw_response='{"error":"limited"}', headers={'retry-after': '180'})
    budget.client._request = limited
    with pytest.raises(ModelAPIHTTPError):
        budget.call('native', 'q147', limits, kwargs)
    assert len(calls) == 3 and sleeps == [185, 365]
    with pytest.raises(ContractError):
        budget.call('native', 'q147', limits, kwargs)
    assert len(calls) == 3


@pytest.mark.parametrize('status', [401, 402, 403, 500])
def test_unrecoverable_provider_errors_do_not_repeat_across_restart(setup, status):
    budget, limits, kwargs, calls, sleeps, old = setup
    def failed(*args, **options):
        calls.append(1)
        raise ModelAPIHTTPError(status, raw_response='{"error":"blocked"}', headers={})
    budget.client._request = failed
    with pytest.raises(ModelAPIHTTPError):
        budget.call('native', 'q147', limits, kwargs)
    restarted = PrepaidBudget(budget.directory, client=budget.client)
    with pytest.raises(ContractError):
        restarted.call('native', 'q147', limits, kwargs)
    assert len(calls) == 1 and not sleeps


def test_completed_native_call_replays_without_another_paid_call(setup):
    budget, limits, kwargs, calls, sleeps, old = setup
    for _ in range(2):
        native = NativeBudget(ReplayBudgetView(budget), 'native')
        native.begin('q147')
        native.call('kohaku_source_native', 'ignored', limits, kwargs)
    assert native.calls[0]['replayed'] and len(calls) == 1


def test_reserved_crash_and_unknown_timeout_block_resume(setup):
    budget, limits, kwargs, calls, sleeps, old = setup
    def timeout(*args, **options):
        calls.append(1)
        raise TimeoutError('unknown completion')
    budget.client._request = timeout
    with pytest.raises(TimeoutError):
        budget.call('native', 'q147', limits, kwargs)
    data = budget._read()
    data['entries'][0]['status'] = 'reserved'
    budget.path.write_text(json.dumps(data))
    restarted = PrepaidBudget(budget.directory, client=budget.client)
    assert restarted._read()['entries'][0]['status'] == 'uncertain'
    with pytest.raises(ContractError):
        restarted.preflight()
    assert len(calls) == 1


def test_probe_has_exactly_one_physical_attempt(setup):
    budget, limits, kwargs, calls, sleeps, old = setup
    budget.call('modelapi_transport_probe', '__transport_probe__', limits, kwargs)
    with pytest.raises(ContractError, match='ceiling'):
        budget.call('modelapi_transport_probe', '__transport_probe__', limits, kwargs)
    assert len(calls) == 1


def test_wrong_scope_model_and_old_ledger_changes_are_rejected(setup):
    budget, limits, kwargs, calls, sleeps, old = setup
    with pytest.raises(ContractError):
        budget.call('native', 'not_authorized', limits, kwargs)
    with pytest.raises(ContractError):
        budget.call('native', 'q147', limits, dict(kwargs, model='deepseek-v4-pro'))
    old.write_text('{"entries":[]}')
    with pytest.raises(ContractError, match='OpenRouter ledger changed'):
        budget.call('native', 'q147', limits, kwargs)
    assert not calls
