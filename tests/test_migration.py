import json
from dataclasses import asdict
from pathlib import Path

import pytest

from wattbot.generation.api_budget import SharedBudget
from wattbot.common import digest, workspace_path
from wattbot.contracts import ContractError
from wattbot.generation.reservations import BudgetSpec, BudgetedOpenRouter


@pytest.mark.parametrize('original', [
    'E:/WattBot2026/outputs/benchmark/requests.json',
    r'E:\WattBot2026\outputs\benchmark\requests.json',
    r'E:/WattBot2026/data/phase2/models/hub\models--jinaai--jina-embeddings-v3\snapshots\revision',
])
def test_windows_artifact_rebases_only_under_preserved_workspace(tmp_path, original):
    relative = original.replace('\\', '/').split('/', 2)[2]
    assert workspace_path(tmp_path, original) == tmp_path / relative


@pytest.mark.parametrize('original', [
    'E:/ref_repos/KohakuRAG', 'F:/WattBot2026/outputs/requests.json',
    'E:/WattBot2026/../other/requests.json', 'E:/WattBot2026-other/requests.json',
])
def test_foreign_or_escaping_windows_paths_are_not_guessed(tmp_path, original):
    with pytest.raises(ValueError):
        workspace_path(tmp_path, original)


def test_migrated_symlink_cannot_escape_workspace(tmp_path):
    root = tmp_path / 'workspace'
    root.mkdir()
    (root / 'outside').symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(ValueError):
        workspace_path(root, 'E:/WattBot2026/outside/requests.json')


def test_native_paths_remain_native(tmp_path):
    assert workspace_path(tmp_path, '/tmp/native-model') == Path('/tmp/native-model')
    assert workspace_path(tmp_path, 'outputs/requests.json') == tmp_path / 'outputs/requests.json'


@pytest.mark.parametrize('original', [r'outputs\research\questions\q562.json',
                                     r'outputs/research\questions/q562.json'])
def test_relative_windows_checkpoints_rebase_without_metadata_rewrites(tmp_path, original):
    assert workspace_path(tmp_path, original) == tmp_path / 'outputs/research/questions/q562.json'


@pytest.mark.parametrize('original', [r'..\outside.json', r'outputs\..\outside.json', r'\outputs\source.json'])
def test_relative_windows_paths_cannot_escape_or_guess_an_unknown_drive(tmp_path, original):
    with pytest.raises(ValueError):
        workspace_path(tmp_path, original)


def test_relative_windows_symlink_cannot_escape_workspace(tmp_path):
    root = tmp_path / 'workspace'
    root.mkdir()
    (root / 'outside').symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(ValueError):
        workspace_path(root, r'outside\requests.json')


def migrated_budget(root):
    prior = root / 'outputs/benchmark/requests.json'
    prior.parent.mkdir(parents=True)
    prior.write_text(json.dumps({'entries': [{'status': 'completed', 'actual_cost': '0.10'}]}))
    guard = SharedBudget.for_workspace(root)
    data = json.loads(guard.path.read_text())
    data['legacy'][0]['path'] = r'E:\WattBot2026\outputs\benchmark\requests.json'
    guard.path.write_text(json.dumps(data))
    return guard.path, prior


def test_migrated_budget_preserves_authenticated_ledger_and_caps(tmp_path):
    ledger, prior = migrated_budget(tmp_path)
    before = ledger.read_bytes()
    original_prior = prior.read_bytes()
    guard = SharedBudget.for_workspace(tmp_path)
    receipt = guard.receipt()
    assert receipt['charged_dollars'] == '0.10'
    assert receipt['hard_cap'] == '2.00'
    assert receipt['working_cap'] == '1.80'
    assert receipt['remaining_working_dollars'] == '1.70'
    assert ledger.read_bytes() == before
    assert prior.read_bytes() == original_prior


def test_migrated_budget_rejects_changed_or_missing_history(tmp_path):
    ledger, prior = migrated_budget(tmp_path)
    before = ledger.read_bytes()
    prior.write_text('{}')
    with pytest.raises(ContractError, match='Historical ledger changed'):
        SharedBudget.for_workspace(tmp_path)
    prior.unlink()
    with pytest.raises(ContractError, match='Historical ledger unavailable'):
        SharedBudget.for_workspace(tmp_path)
    assert ledger.read_bytes() == before


def test_migration_cannot_redirect_canonical_budget(tmp_path):
    with pytest.raises(ContractError, match='canonical workspace ledger'):
        SharedBudget(tmp_path / 'another-budget', workspace_root=tmp_path)


def test_legacy_paid_client_cannot_bypass_global_guard(tmp_path, monkeypatch):
    monkeypatch.setenv('OPENROUTER_API_KEY', 'synthetic-migration-test-key')
    monkeypatch.setattr('wattbot.generation.reservations.bounded_call',
                        lambda *args, **kwargs: pytest.fail('Unguarded paid dispatch'))
    spec = BudgetSpec()
    client = BudgetedOpenRouter(tmp_path, spec, approved_digest=digest(asdict(spec)),
                                pricing_verified=True, model_context_limit=100000)
    client.current_id = 'synthetic'
    before = (tmp_path / 'requests.json').read_bytes()
    with pytest.raises(ContractError, match='GLOBAL_BUDGET_REQUIRED'):
        client.complete('system', 'prompt')
    assert (tmp_path / 'requests.json').read_bytes() == before
    assert not list(tmp_path.glob('request-*.json'))


@pytest.mark.parametrize('present', [True, False])
def test_native_paperqa_gate_uses_migrated_index_without_rebuild(tmp_path, monkeypatch, present):
    from wattbot.native import paperqa_agent
    from wattbot.native.paperqa_sources import UPSTREAM_COMMIT

    boundary = tmp_path / 'boundary'
    boundary.mkdir()
    source = tmp_path / 'outputs/native/tantivy'
    if present:
        source.mkdir(parents=True)
        (source / 'sentinel').write_text('preserved')
    prior = {'documents': 122, 'source_chunks': 10765,
             'installed_source': {'upstream_commit': UPSTREAM_COMMIT},
             'settings': {'agent': {'index': {
                 'index_directory': r'E:\WattBot2026\outputs\native\tantivy'}}}}
    receipt = boundary / 'native_boundary.json'
    receipt.write_text(json.dumps(prior))
    before = receipt.read_bytes()
    monkeypatch.setattr(paperqa_agent, 'reference_pin', lambda *args: None)
    monkeypatch.setattr(paperqa_agent, 'installed_source_check', lambda *args: {})
    copies = []

    def stop_after_copy(source_path, destination):
        copies.append((source_path, destination))
        raise RuntimeError('Synthetic stop before any agent execution')

    monkeypatch.setattr(paperqa_agent.shutil, 'copytree', stop_after_copy)
    output = tmp_path / 'probe'
    error = RuntimeError if present else ContractError
    message = 'Synthetic stop' if present else 'index is unavailable'
    with pytest.raises(error, match=message):
        paperqa_agent.offline_check(tmp_path, output, tmp_path / 'reference', boundary)
    assert copies == ([(source, output / 'tantivy')] if present else [])
    assert receipt.read_bytes() == before
    if present:
        assert (source / 'sentinel').read_text() == 'preserved'


def encoder_versions():
    return {'sentence-transformers': '5.1.2', 'transformers': '4.57.6',
            'torch': '2.9.1+cpu', 'tokenizers': '0.22.2',
            'onnxruntime': '1.31.1', 'optimum-onnx': '0.1.0'}


def test_torch_index_does_not_require_inactive_onnx_libraries():
    from wattbot.retrieval.neural_backend import encoder_libraries_match
    indexed = encoder_versions()
    installed = indexed | {'onnxruntime': '1.32.0', 'optimum-onnx': None}
    assert encoder_libraries_match(indexed, 'torch', installed)
    assert not encoder_libraries_match(indexed, 'onnx', installed)
    assert encoder_libraries_match(indexed, 'onnx', indexed)


@pytest.mark.parametrize('library', ['sentence-transformers', 'transformers', 'torch', 'tokenizers'])
def test_migration_still_requires_exact_active_encoder_versions(library):
    from wattbot.retrieval.neural_backend import encoder_libraries_match
    indexed = encoder_versions()
    assert not encoder_libraries_match(indexed, 'torch', indexed | {library: 'different'})
    assert not encoder_libraries_match(indexed, 'torch', indexed | {library: None})
    assert not encoder_libraries_match(indexed | {library: None}, 'torch', indexed)


def test_encoder_migration_rejects_unknown_backend():
    from wattbot.retrieval.neural_backend import encoder_libraries_match
    with pytest.raises(ValueError, match='Unknown encoder backend'):
        encoder_libraries_match(encoder_versions(), 'unknown', encoder_versions())
