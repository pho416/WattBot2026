"""Path relocation must preserve science and fail closed on scope changes."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path

import pytest
from wattbot.contracts import ContractError

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('local_canonical_adapter', ROOT / 'archive/repro/local/canonical_offline.py')
ADAPTER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ADAPTER)


def test_exact_mapping_preserves_numerics_features_and_model():
    config = json.loads((ROOT / 'archive/repro/local/runtime.json').read_text())
    original = {'model': 'deepseek/deepseek-v4.1-flash-1017', 'provider': 'Wafer',
                'budget': '3.00', 'temperature': 0, 'features': {'source_operand_verification': True},
                'path': config['historical_repository'] + '/data/papers',
                'note': 'not a path ' + config['historical_repository'] + '/data/papers'}
    before = deepcopy(original)
    actual = ADAPTER.relocate(original, config)
    assert original == before
    assert actual == dict(original, path=str((ROOT / 'data/papers').resolve()))


def test_mapping_rejects_escape_and_does_not_guess_foreign_prefix():
    config = json.loads((ROOT / 'archive/repro/local/runtime.json').read_text())
    with pytest.raises(ContractError, match='escapes'):
        ADAPTER.resolve(ROOT, config['historical_repository'] + '/../other', config)
    foreign = config['historical_repository'] + '-other/data'
    assert ADAPTER.resolve(ROOT, foreign, config) == foreign


def test_configuration_science_and_historical_protocol_unchanged(tmp_path):
    from wattbot.common import file_hash
    from wattbot.native.submission_run import canonical_profile
    config = ROOT / 'archive/repro/local/runtime.json'
    original_path, original_settings, original_historical = canonical_profile(ROOT, 'candidate')
    protocol = ROOT / 'outputs/submission/trial_01/protocol.json'
    before = file_hash(protocol)
    local_profile, receipt = ADAPTER.configuration(config, tmp_path)
    path, settings, historical = local_profile(ROOT, 'candidate')
    assert settings == original_settings
    assert file_hash(path) == file_hash(original_path)
    assert file_hash(protocol) == before
    changed = {k for k in historical if historical[k] != original_historical[k]}
    assert changed <= {'policy', 'policy_sha256', 'reference', 'index'}
    assert receipt['profile_settings_identical']
    semantic = json.loads((ROOT / 'configs/inference/semantic_candidate.json').read_text())
    semantic_config = tmp_path / 'semantic_runtime.json'
    semantic_runtime = json.loads((ROOT / 'archive/repro/local/runtime.json').read_text())
    semantic_runtime['profile'] = 'semantic_candidate'
    semantic_config.write_text(json.dumps(semantic_runtime))
    semantic_local, semantic_receipt = ADAPTER.configuration(semantic_config, tmp_path / 'semantic')
    _, semantic_settings, _ = semantic_local(ROOT, 'semantic_candidate')
    assert semantic_settings == semantic
    assert semantic_receipt['profile_settings_identical']
    with pytest.raises(ContractError, match='boundary'):
        local_profile(ROOT, 'semantic_step4')


def test_provider_call_and_remote_socket_rejected_without_dispatch():
    from wattbot.generation.api_budget import SharedBudget
    import socket
    with ADAPTER.zero_dispatch():
        with pytest.raises(ContractError, match='prohibits'):
            SharedBudget.call(None)
        with pytest.raises(ContractError, match='prohibits'):
            socket.socket.connect(None, ('8.8.8.8', 443))
