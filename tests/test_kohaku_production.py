"""Synthetic production-selection and native transport contracts; no accuracy claim."""
import json

import pytest

from wattbot.api_budget import ModelLimit, SharedBudget
from wattbot.contracts import ContractError
from wattbot.kohaku_production import NativeBudget, selected_head


def test_reject_unmeasured_head(tmp_path):
    policy = tmp_path / 'policy.json'
    policy.write_text(json.dumps({'primary_backbone': 'kohaku_source_native',
                                 'answer_head': 'source_bound_scientific'}))
    with pytest.raises(ContractError, match='measured retention'):
        selected_head(policy)
    policy.write_text(json.dumps({'primary_backbone': 'kohaku_source_native', 'answer_head': 'native'}))
    assert selected_head(policy) == 'native'


def test_native_exact_replay_and_physical_bounds(tmp_path, monkeypatch):
    monkeypatch.setenv('OPENROUTER_API_KEY', 'synthetic-credential')
    budget = SharedBudget(tmp_path / 'ledger')
    raw = {'id': 'synthetic', 'usage': {'cost': '0.001'},
           'choices': [{'finish_reason': 'stop', 'message': {'content': '{}'}}]}
    original = budget.call
    paid = []

    def call(*args, **kwargs):
        paid.append(1)
        return original(*args, **kwargs, transport=lambda *unused: raw)

    monkeypatch.setattr(budget, 'call', call)
    adapter = NativeBudget(budget, 'production')
    limits = ModelLimit('vendor/model', '1', '4', 200000, max_output_tokens=1024)
    kwargs = {'model': limits.model, 'messages': [{'role': 'user', 'content': 'planner'}]}
    adapter.begin('question')
    adapter.call('kohaku_source_native', 'ignored-initial-binding', limits, kwargs, pricing_verified=True)
    adapter.begin('question')
    adapter.call('kohaku_source_native', 'ignored-initial-binding', limits, kwargs, pricing_verified=True)
    assert len(paid) == 1 and adapter.calls[0]['replayed']
    adapter.begin('question')
    with pytest.raises(ContractError, match='changed'):
        adapter.call('kohaku_source_native', 'q', limits, dict(kwargs, messages=[{'role': 'user', 'content': 'changed'}]), pricing_verified=True)
    adapter.begin('question')
    adapter.call('kohaku_source_native', 'q', limits, kwargs, pricing_verified=True)
    adapter.call('kohaku_source_native', 'q', limits, dict(kwargs, messages=[{'role': 'user', 'content': 'synthesis'}]), pricing_verified=True)
    with pytest.raises(ContractError, match='bound'):
        adapter.call('kohaku_source_native', 'q', limits, kwargs, pricing_verified=True)
