"""Offline same-model routing and circuit tests; never send real inference."""
from decimal import Decimal
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from wattbot.generation.api_budget import ModelLimit
from wattbot.common import file_hash
from wattbot.contracts import ContractError
from wattbot.generation.llm_io import TransportError
from wattbot.generation.openrouter_resume import CircuitBudget, WaferLimit, load_openrouter
from wattbot.generation.submission_budget import SubmissionBudget


def limits():
    return dict(model='deepseek/deepseek-v4.1-flash-1017', input_per_million='.038',
        output_per_million='.5', context_tokens=1048576, max_output_tokens=8192,
        max_request_bytes=512000, deadline_seconds=120)


def test_route_preserves_model_native_payload_prices_and_no_fallback():
    kwargs = {'model': limits()['model'], 'messages': [{'role': 'user', 'content': 'evidence'}],
        'response_format': {'type': 'json_object'}, 'provider': {'max_price': {'request': '0'}}}
    original, reserve = ModelLimit(**limits()).request(kwargs)
    routed, routed_reserve = WaferLimit(**limits()).request(kwargs)
    assert routed['provider']['only'] == ['wafer']
    assert routed['provider']['allow_fallbacks'] is False
    assert routed['provider']['max_price'] == original['provider']['max_price']
    assert routed['messages'] == original['messages'] and routed['model'] == original['model']
    assert routed['reasoning'] == original['reasoning'] == {'enabled': False}
    assert routed_reserve > reserve


def test_wafer_limit_bounds_exact_transport_json_and_unicode_expansion():
    kwargs = {'model': limits()['model'],
        'messages': [{'role': 'user', 'content': '測' * 42000}],
        'max_tokens': 128, 'provider': {'max_price': {'request': '0'}}}
    wide = WaferLimit(**limits())
    body, reserve = wide.request(kwargs)
    wire_bytes = len(json.dumps(body).encode('utf-8'))
    source_bytes = len(json.dumps(body, ensure_ascii=False).encode('utf-8'))
    assert wire_bytes > source_bytes
    assert reserve > 0
    exact = {**limits(), 'max_request_bytes': wire_bytes}
    WaferLimit(**exact).request(kwargs)
    below = {**limits(), 'max_request_bytes': wire_bytes - 1}
    with pytest.raises(ContractError, match='context/byte bounds'):
        WaferLimit(**below).request(kwargs)


@pytest.mark.parametrize('request_limit', [128000, 160000])
def test_wafer_request_guard_uses_the_configured_byte_boundary(request_limit):
    kwargs = {'model': limits()['model'],
        'messages': [{'role': 'user', 'content': 'x' * (request_limit - 900)}],
        'max_tokens': 64, 'provider': {'max_price': {'request': '0'}}}
    wide = WaferLimit(**{**limits(), 'max_request_bytes': 512000})
    body, _ = wide.request(kwargs)
    size = len(json.dumps(body).encode('utf-8'))
    assert size >= request_limit - 2 * 1024
    boundary = WaferLimit(**{**limits(), 'max_request_bytes': size})
    boundary.request(kwargs)
    with pytest.raises(ContractError, match='context/byte bounds'):
        WaferLimit(**{**limits(), 'max_request_bytes': size - 1}).request(kwargs)


@pytest.fixture
def circuit(tmp_path, monkeypatch):
    output = tmp_path / 'openrouter_return'
    output.mkdir()
    route_path = output / 'route.json'
    route_path.write_text('{}')
    (tmp_path / 'active_provider.json').write_text('{"provider":"openrouter.ai"}')
    budget = object.__new__(CircuitBudget)
    budget.route_path, budget.route_hash = route_path, file_hash(route_path)
    budget.route = {'baseline_guarded_exposure': '0', 'available_new_account_exposure': '3'}
    budget.circuit_path = output / 'circuit.json'
    budget.directory = output
    budget._require_fidelity = lambda: None
    budget._require_single_writer = lambda: None
    from contextlib import nullcontext
    budget._locked = nullcontext
    data = {'entries': [], 'legacy': []}
    budget._read = lambda: data
    return budget, data


def test_open_circuit_does_not_dispatch(circuit, monkeypatch):
    budget, data = circuit
    budget.circuit_path.write_text('{"terminal":false,"not_before":9999999999}')
    def forbidden(*args, **kwargs):
        raise AssertionError('No paid retry while circuit is open')
    monkeypatch.setattr(SubmissionBudget, 'call', forbidden)
    with pytest.raises(ContractError, match='circuit open'):
        budget.call('native', 'q147', WaferLimit(**limits()), {})


def test_single_failure_opens_circuit_without_retry(circuit, monkeypatch):
    budget, data = circuit
    calls = []
    def reject(*args, **kwargs):
        calls.append(1)
        raise TransportError('HTTP429', http_status=429, raw_response='{"error":{"code":429}}')
    monkeypatch.setattr(SubmissionBudget, 'call', reject)
    kwargs = {'model': limits()['model'], 'messages': [{'role': 'user', 'content': 'evidence'}]}
    with pytest.raises(TransportError):
        budget.call('native', 'q147', WaferLimit(**limits()), kwargs)
    assert len(calls) == 1
    with pytest.raises(ContractError, match='circuit open'):
        budget.call('native', 'q152', WaferLimit(**limits()), kwargs)
    assert len(calls) == 1


def test_current_credit_bounds_account_for_old_holds(circuit, monkeypatch):
    budget, data = circuit
    budget.route['available_new_account_exposure'] = '0.000001'
    def forbidden(*args, **kwargs):
        raise AssertionError('No dispatch when current credit cannot reserve request')
    monkeypatch.setattr(SubmissionBudget, 'call', forbidden)
    with pytest.raises(ContractError, match='account credit exhausted'):
        budget.call('native', 'q147', WaferLimit(**limits()),
            {'model': limits()['model'], 'messages': [{'role': 'user', 'content': 'evidence'}]})


def test_credentials_owner_only_loaded_without_printing(tmp_path, monkeypatch):
    monkeypatch.setenv('OPENROUTER_API_KEY', 'previous-synthetic-key')
    path = tmp_path / '.env.openrouter'
    path.write_text('OPENROUTER_API_KEY=synthetic-only-key\n')
    path.chmod(0o600)
    load_openrouter(tmp_path)
    import os
    assert os.environ['OPENROUTER_API_KEY'] == 'synthetic-only-key'
    if os.name == 'nt':
        # chmod does not broaden Windows DACLs. Preserve the negative security
        # assertion by injecting a real broad ACE at the ACL inspection boundary.
        from wattbot import credentials as credential_security
        safe = credential_security.windows_acl(path)
        broad = {**safe, 'rules': [*safe['rules'],
            {'sid': 'S-1-1-0', 'type': 'Allow', 'rights': 1}]}
        monkeypatch.setattr(credential_security, 'windows_acl', lambda _path: broad)
    else:
        path.chmod(0o644)
    with pytest.raises(ContractError, match='owner-only'):
        load_openrouter(tmp_path)


def test_modelapi_revocation_preserves_all_old_accounting(tmp_path):
    from wattbot_research.modelapi_prepaid import PrepaidBudget
    scope = tmp_path / 'modelapi/prepaid'
    scope.mkdir(parents=True)
    (tmp_path / 'active_provider.json').write_text('{"provider":"openrouter.ai"}')
    budget = object.__new__(PrepaidBudget)
    budget.directory = scope
    with pytest.raises(ContractError, match='revoked'):
        budget._history()
