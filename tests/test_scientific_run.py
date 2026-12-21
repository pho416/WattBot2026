"""Synthetic journal replay tests; never call the network."""
import json
import zipfile

import pytest

from wattbot.generation.api_budget import ModelLimit, SharedBudget
from wattbot.contracts import ContractError
from wattbot.native.scientific_run import ProofCompletion, frozen_system


def test_preserved_prompt_includes_all_literal_suffixes(tmp_path):
    with zipfile.ZipFile(tmp_path / 'source_snapshot.zip', 'x') as archive:
        archive.writestr('src/wattbot/grounding/scientific.py', 'SYSTEM="base"\nSYSTEM+=" schema example"\n')
    assert frozen_system(tmp_path) == 'base schema example'


def test_exact_response_resume_without_duplicate_charge(tmp_path, monkeypatch):
    monkeypatch.setenv('OPENROUTER_API_KEY', 'synthetic-credential')
    budget = SharedBudget(tmp_path / 'budget')
    limits = ModelLimit('vendor/model', '1', '4', 200000, max_output_tokens=1024)
    raw = {'id': 'synthetic-response', 'model': 'vendor/model', 'provider': 'synthetic',
           'usage': {'cost': '0.001'}, 'choices': [{'finish_reason': 'stop',
           'message': {'content': '{"status":"insufficient"}'}}]}
    original_call = budget.call
    calls = []

    def call(*args, **kwargs):
        calls.append(1)
        return original_call(*args, **kwargs, transport=lambda *unused: raw)

    monkeypatch.setattr(budget, 'call', call)
    first = ProofCompletion(budget, limits, 'head', 'q')
    result = first('system', 'prompt')
    resumed = ProofCompletion(budget, limits, 'head', 'q')
    assert resumed('system', 'prompt') == result
    assert resumed.calls[0]['replayed'] is True
    assert len(calls) == 1
    assert budget.receipt()['new_actual_dollars'] == '0.001'
    changed = ProofCompletion(budget, limits, 'head', 'q')
    with pytest.raises(ContractError, match='changed'):
        changed('system', 'other prompt')
    assert len(calls) == 1
    resumed('system', 'repair prompt')
    with pytest.raises(ContractError, match='bound'):
        resumed('system', 'third prompt')
    assert len(calls) == 2
    ledger = json.loads(budget.path.read_text())
    ledger['entries'][0]['status'] = 'failed'
    budget.path.write_text(json.dumps(ledger))
    with pytest.raises(ContractError, match='Uncertain'):
        ProofCompletion(budget, limits, 'head', 'q')('system', 'prompt')


def test_bounded_enhanced_retry_uses_distinct_restart_safe_third_request(tmp_path, monkeypatch):
    monkeypatch.setenv('OPENROUTER_API_KEY', 'synthetic-credential')
    budget = SharedBudget(tmp_path / 'budget')
    limits = ModelLimit('vendor/model', '1', '4', 200000, max_output_tokens=1024)
    actual = []
    original_call = budget.call

    def call(*args, **kwargs):
        actual.append(1)
        raw = {'id': f'synthetic-{len(actual)}', 'model': 'vendor/model', 'provider': 'synthetic',
            'usage': {'cost': '0.001'}, 'choices': [{'finish_reason': 'stop',
            'message': {'content': '{"status":"insufficient"}'}}]}
        return original_call(*args, **kwargs, transport=lambda *unused: raw)

    monkeypatch.setattr(budget, 'call', call)
    baseline = ProofCompletion(budget, limits, 'head', 'q', max_calls=3)
    baseline('system', 'baseline-1')
    baseline('system', 'baseline-2')
    retry = ProofCompletion(budget, limits, 'head', 'q', max_calls=3, call_offset=2)
    retry('system', 'enhanced-context')
    assert len(actual) == 3
    resumed_retry = ProofCompletion(budget, limits, 'head', 'q', max_calls=3, call_offset=2)
    assert resumed_retry('system', 'enhanced-context')['response_id'] == 'synthetic-3'
    assert resumed_retry.calls[0]['replayed'] is True
    assert len(actual) == 3
    with pytest.raises(ContractError, match='bound'):
        ProofCompletion(budget, limits, 'head', 'q', max_calls=3, call_offset=3)('system', 'fourth')
