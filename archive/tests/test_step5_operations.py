"""Noninteractive CLI, durable accounting and restart tests with injected effects."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from wattbot.generation.api_budget import ModelLimit, SharedBudget
from wattbot.contracts import ContractError
from wattbot.native.kohaku_production import NativeBudget
from wattbot.native.scientific_run import ProofCompletion
from wattbot.generation.llm_io import TransportError

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def offline_budget(tmp_path, monkeypatch):
    monkeypatch.setenv('OPENROUTER_API_KEY', 'step5-synthetic-credential')
    budget = SharedBudget(tmp_path / 'journal')
    limits = ModelLimit('vendor/model', '1', '4', 200000, max_output_tokens=1024)
    original_call = budget.call
    calls = []
    def transport(body, timeout):
        calls.append(body)
        assert budget._read()['entries'][-1]['status'] == 'reserved'
        return {'id': 'step5-injected', 'model': limits.model, 'usage': {'cost': '0.001'},
                'choices': [{'finish_reason': 'stop', 'message': {'content': '{"status":"insufficient","missing":["source"]}'}}]}
    def call(*args, **kwargs):
        return original_call(*args, **kwargs, transport=transport)
    monkeypatch.setattr(budget, 'call', call)
    return budget, limits, calls


def adapter_call(mode, budget, limits, *, changed=False):
    if mode == 'native':
        adapter = NativeBudget(budget, 'native')
        adapter.begin('synthetic')
        return adapter.call('kohaku_source_native', 'synthetic', limits,
            {'model': limits.model, 'messages': [{'role': 'user', 'content': 'changed' if changed else 'original source'}]},
            pricing_verified=True)
    return ProofCompletion(budget, limits, 'proof', 'synthetic')('system', 'changed' if changed else 'original source')


@pytest.mark.parametrize('mode', ['native', 'proof'])
@pytest.mark.parametrize('field', ['content', 'id', 'model', 'usage', 'provider', 'finish_reason', 'tool_calls'])
def test_completed_response_tamper_blocks_resume_without_duplicate_dispatch(offline_budget, mode, field):
    budget, limits, calls = offline_budget
    adapter_call(mode, budget, limits)
    path = budget.directory / 'response-0001.json'
    response = json.loads(path.read_text())
    if field == 'content':
        response['choices'][0]['message']['content'] = '{"forged":"scientific answer"}'
    elif field == 'usage':
        response['usage']['cost'] = '0.002'
    elif field == 'finish_reason':
        response['choices'][0]['finish_reason'] = 'length'
    elif field == 'tool_calls':
        response['choices'][0]['message']['tool_calls'] = [{'forged': True}]
    else:
        response[field] = 'forged'
    path.write_text(json.dumps(response))
    with pytest.raises(ContractError, match='response.*changed'):
        adapter_call(mode, budget, limits)
    assert len(calls) == 1
    assert len(budget._read()['entries']) == 1


@pytest.mark.parametrize('mode', ['native', 'proof'])
@pytest.mark.parametrize('mutation', ['legacy', 'digest', 'usage', 'request_hash', 'status'])
def test_replay_journal_integrity_and_legacy_accounting(offline_budget, mode, mutation):
    budget, limits, calls = offline_budget
    adapter_call(mode, budget, limits)
    ledger = budget._read()
    entry = ledger['entries'][0]
    if mutation == 'legacy':
        del entry['response_digest']
    elif mutation == 'usage':
        entry['usage'] = {'cost': '0.002'}
    elif mutation == 'status':
        entry['status'] = 'reserved'
    else:
        entry['response_digest' if mutation == 'digest' else 'request_hash'] = '0' * 64
    budget.path.write_text(json.dumps(ledger))
    assert budget.receipt()['new_api_calls'] == 1
    with pytest.raises(ContractError, match='REPLAY_INTEGRITY_UNAVAILABLE' if mutation == 'legacy' else 'changed|Uncertain'):
        adapter_call(mode, budget, limits)
    assert len(calls) == 1


def test_windows_compatible_process_peak_measurement():
    from wattbot.native.submission_run import peak_memory_mib
    assert peak_memory_mib() > 0


def test_atomic_json_bytes_match_completion_time_integrity_encoding(tmp_path):
    from wattbot.storage import save
    value = {'source': 'Unicode source Ω', 'nested': {'count': 6}}
    target = tmp_path / 'checkpoint.json'
    save(target, value)
    assert target.read_bytes() == json.dumps(value, ensure_ascii=False, indent=2).encode('utf-8')


@pytest.mark.parametrize('mode', ['native', 'proof'])
def test_restart_replays_exact_response_and_rejects_changed_request(offline_budget, mode):
    budget, limits, calls = offline_budget
    first = adapter_call(mode, budget, limits)
    second = adapter_call(mode, budget, limits)
    assert first == second
    assert len(calls) == 1
    with pytest.raises(ContractError, match='changed'):
        adapter_call(mode, budget, limits, changed=True)
    assert len(calls) == 1


def test_missing_credentials_fail_before_reservation_or_dispatch(tmp_path, monkeypatch):
    monkeypatch.delenv('OPENROUTER_API_KEY', raising=False)
    budget = SharedBudget(tmp_path / 'missing-key')
    limits = ModelLimit('vendor/model', '1', '4', 200000, max_output_tokens=1024)
    with pytest.raises(ContractError, match='KEY_NOT_AVAILABLE'):
        budget.call('proof', 'synthetic', limits, {'model': limits.model,
            'messages': [{'role': 'user', 'content': 'source'}]}, pricing_verified=True,
            transport=lambda *_args: pytest.fail('Credential failure must precede dispatch'))
    assert budget._read()['entries'] == []


def test_request_exhaustion_and_transport_failure_are_fail_closed(tmp_path, monkeypatch):
    monkeypatch.setenv('OPENROUTER_API_KEY', 'step5-synthetic-credential')
    budget = SharedBudget(tmp_path / 'failure', max_calls=1)
    limits = ModelLimit('vendor/model', '1', '4', 200000, max_output_tokens=1024)
    calls = []
    def failure(*_args):
        calls.append(True)
        raise TransportError('injected HTTP 503', http_status=503)
    kwargs = {'model': limits.model, 'messages': [{'role': 'user', 'content': 'source'}]}
    with pytest.raises(TransportError):
        budget.call('proof', 'synthetic', limits, kwargs, pricing_verified=True, transport=failure)
    with pytest.raises(ContractError):
        budget.call('proof', 'synthetic', limits, kwargs, pricing_verified=True, transport=failure)
    assert len(calls) == 1
    assert budget._read()['entries'][0]['status'] == 'failed'
    assert budget.receipt()['charged_dollars'] != '0'


@pytest.mark.parametrize('args,exit_code', [(['--help'], 0),
    (['inference', '--help'], 0), (['inference', 'run'], 2), (['inference', 'unknown'], 2)])
def test_wattbot_cli_is_noninteractive_without_dispatch(args, exit_code):
    environment = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1')
    environment.pop('OPENROUTER_API_KEY', None)
    environment['PYTHONPATH'] = os.pathsep.join([str(ROOT / 'archive'), str(ROOT / 'src'), str(ROOT)])
    result = subprocess.run([sys.executable, '-B', '-m', 'wattbot_research.cli', *args], cwd=ROOT,
        input='', text=True, capture_output=True, timeout=5, env=environment)
    assert result.returncode == exit_code
    assert 'Traceback' not in result.stderr


def test_real_cli_requires_explicit_authorization_before_runtime(monkeypatch):
    from wattbot_research.cli import main
    from wattbot.native import submission_run
    monkeypatch.setattr(submission_run, 'canonical_load', lambda *_args: {'profile': 'candidate'})
    monkeypatch.setattr(submission_run, 'canonical_run', lambda *_args: pytest.fail('Missing authorization dispatched runtime'))
    with pytest.raises(ContractError, match='authorization'):
        main(['inference', 'run', '--output', str(ROOT/'outputs/runs/step5_cli_fixture')])
