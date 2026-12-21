import json
from pathlib import Path

import pytest

from wattbot.common import file_hash
from wattbot.contracts import ContractError
from wattbot.generation.run_budget import bounded_caps_valid
from wattbot.storage import save
import wattbot.native.submission_run as runner


def _bound_fixture(tmp_path, monkeypatch):
    root = tmp_path
    output = root / 'outputs/runs/pilot'
    output.mkdir(parents=True)
    protocol_path = output / 'protocol.json'
    save(protocol_path, {'frozen': True})
    protocol = {'profile': 'semantic_candidate',
        'cohort': 'development-manifest:outputs/research/pilot/selection',
        'run_id': 'pilot-1', 'question_ids': ['q1', 'q2'],
        'forecast': {'required_working_cap': '1.00', 'required_total_allocation': '1.05',
                     'maximum_physical_requests': 16}}
    save(output / 'authorization.template.json', {
        'authorized': False, 'confirmation_source': 'DRAFT_NOT_AUTHORIZED',
        'confirmation': '', 'workspace': str(root.resolve()), 'output': str(output.resolve()),
        'protocol_sha256': file_hash(protocol_path), 'question_ids': ['q1', 'q2'],
        'maximum_physical_requests': 16, 'working_cap': '1.00', 'hard_cap': '1.05',
        'reserve': '0.05'})
    save(output / 'offline_validation.json', {'passed': True,
        'protocol_sha256': file_hash(protocol_path)})
    monkeypatch.setattr(runner, 'canonical_load', lambda *_: protocol)
    return root, output


def test_bounded_incremental_caps_allow_lower_allocation_and_keep_reserve():
    forecast = {'required_working_cap': '2.60', 'required_total_allocation': '2.65'}
    assert bounded_caps_valid({'working_cap': '0.55', 'hard_cap': '0.60',
        'reserve': '0.05', 'maximum_actual_spend_usd': '0.60'}, forecast)


@pytest.mark.parametrize('approval', [
    {'working_cap': '0.56', 'hard_cap': '0.60', 'reserve': '0.05', 'maximum_actual_spend_usd': '0.60'},
    {'working_cap': '0.55', 'hard_cap': '0.61', 'reserve': '0.05', 'maximum_actual_spend_usd': '0.61'},
    {'working_cap': '0.55', 'hard_cap': '0.60', 'reserve': '0.04', 'maximum_actual_spend_usd': '0.60'},
    {'working_cap': '0.55', 'hard_cap': '0.60', 'reserve': '0.05', 'maximum_actual_spend_usd': '0.59'},
    {'working_cap': '2.60', 'hard_cap': '2.65', 'reserve': '0.05', 'maximum_actual_spend_usd': '2.65'},
])
def test_bounded_incremental_caps_reject_overrun_or_inconsistent_bounds(approval):
    forecast = {'required_working_cap': '2.60', 'required_total_allocation': '2.65'}
    assert not bounded_caps_valid(approval, forecast)


def test_supported_authorizer_creates_run_bound_capped_authorization(tmp_path, monkeypatch):
    root, output = _bound_fixture(tmp_path, monkeypatch)
    path = output / 'authorization.json'
    result = runner.canonical_authorize_bounded(root, output, path, '0.60',
        'Explicit authorization for the 20-question pilot, capped at USD 0.60.',
        'Yes, I confirm this is the sole WattBot budget writer; all other workers are stopped and will not resume.')
    auth = json.loads(path.read_text())
    assert auth['authorized'] is True
    assert auth['budget_mode'] == 'bounded_incremental'
    assert (auth['working_cap'], auth['hard_cap'], auth['reserve']) == ('0.55', '0.60', '0.05')
    assert auth['maximum_actual_spend_usd'] == '0.60'
    assert auth['ownership_receipt_sha256'] == file_hash(output / 'ownership_receipt.json')
    assert auth['maximum_physical_requests'] == 16
    assert result['paid_calls'] == 0
    assert result['authorization_sha256'] == file_hash(path)


def test_supported_authorizer_refuses_different_path_and_never_overwrites(tmp_path, monkeypatch):
    root, output = _bound_fixture(tmp_path, monkeypatch)
    with pytest.raises(ContractError, match='run-local authorization'):
        runner.canonical_authorize_bounded(root, output, output / 'other.json', '0.60',
            'Explicit authorization for the 20-question pilot, capped at USD 0.60.',
            'Yes, this is the sole WattBot budget writer.')
    path = output / 'authorization.json'
    runner.canonical_authorize_bounded(root, output, path, '0.60',
        'Explicit authorization for the 20-question pilot, capped at USD 0.60.',
        'Yes, this is the sole WattBot budget writer.')
    prior = path.read_bytes()
    with pytest.raises(ContractError, match='Immutable submission receipt changed'):
        runner.canonical_authorize_bounded(root, output, path, '0.50',
            'Different explicit authorization for a smaller pilot cap.',
            'Yes, this is the sole WattBot budget writer.')
    assert path.read_bytes() == prior


def test_supported_authorizer_rejects_failed_or_stale_no_dispatch_validation(tmp_path, monkeypatch):
    root, output = _bound_fixture(tmp_path, monkeypatch)
    save(output / 'offline_validation.json', {'passed': False,
        'protocol_sha256': file_hash(output / 'protocol.json')})
    with pytest.raises(ContractError, match='Successful canonical no-dispatch validation'):
        runner.canonical_authorize_bounded(root, output, output / 'authorization.json', '0.60',
            'Explicit authorization for the 20-question pilot, capped at USD 0.60.',
            'Yes, this is the sole WattBot budget writer.')
    assert not (output / 'authorization.json').exists()
