"""Opt-in run-local HF cache materialization using the verified resolver."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
from unittest.mock import patch

from wattbot.common import file_hash
from wattbot.native.production_run import configure_native_environment as _configure_native_environment


def prepare(root, output):
    # Reuse the established pointer resolver; do not interpret pointers here.
    from repro.local.hf_cache_adapter import materialize_cache_tree
    root, output = Path(root).resolve(), Path(output).resolve()
    receipt_dir = output / 'runtime3_cache'
    cache_source = root / 'data/phase2/models/hf_native/hub'
    cache_target = receipt_dir / 'model_runtime_cache' / 'hub'
    cache_records = materialize_cache_tree(cache_source, cache_target, cache_source)
    asset = json.loads((root / 'outputs/research/backbone_duel_20261114/jina_snapshot.json').read_text())
    snapshot_source = root / 'data/phase2/models/hub/models--jinaai--jina-embeddings-v3/snapshots' / asset['revision']
    snapshot_target = receipt_dir / 'local_model_snapshot'
    snapshot_records = materialize_cache_tree(snapshot_source, snapshot_target, snapshot_source.parent.parent)
    (receipt_dir / 'model_runtime_cache' / 'modules').mkdir(parents=True, exist_ok=True)
    cache_env = {'HF_HOME': str(receipt_dir / 'model_runtime_cache'),
        'HF_HUB_CACHE': str(cache_target),
        'HF_MODULES_CACHE': str(receipt_dir / 'model_runtime_cache' / 'modules'),
        'HF_HUB_OFFLINE': '1', 'TRANSFORMERS_OFFLINE': '1',
        'HF_HUB_DISABLE_TELEMETRY': '1', 'CUDA_VISIBLE_DEVICES': '',
        'OMP_NUM_THREADS': '4', 'MKL_NUM_THREADS': '4', 'TOKENIZERS_PARALLELISM': 'false'}
    manifest = {'schema': 1, 'source_cache': str(cache_source), 'run_cache': str(cache_target),
        'source_cache_file_count': len(cache_records), 'snapshot_file_count': len(snapshot_records),
        'records': cache_records + snapshot_records, 'original_index_sha256': file_hash(
            root / 'outputs/research/backbone_duel_20261114/kohaku_index/native.db')}
    from wattbot.storage import save
    save(receipt_dir / 'MATERIALIZATION.json', manifest)
    return receipt_dir, asset, snapshot_target, cache_env


@contextmanager
def activate(root, output, *, step01_guard=False, deny_network=False):
    from wattbot.native import submission_run, kohaku_live
    receipt_dir, asset, snapshot, env = prepare(root, output)
    original_configure = submission_run.configure_native_environment
    original_resolver = kohaku_live.workspace_path
    def configure(workspace):
        settings = original_configure(workspace)
        settings.update(env)
        os.environ.update(env)
        return settings
    def model_path(workspace, value):
        if str(value) == asset['snapshot']:
            return snapshot
        return original_resolver(workspace, value)
    with patch.object(submission_run, 'configure_native_environment', configure), \
         patch.object(kohaku_live, 'workspace_path', model_path):
        if step01_guard:
            from wattbot.evidence import semantic_runtime
            from wattbot_research.semantic_runtime_guard import guard_adapters
            with patch.object(semantic_runtime, 'build_semantic_adapters',
                              guard_adapters(semantic_runtime.build_semantic_adapters)):
                if deny_network:
                    from repro.local.canonical_offline import zero_dispatch
                    with zero_dispatch():
                        yield receipt_dir
                else:
                    yield receipt_dir
        else:
            if deny_network:
                from repro.local.canonical_offline import zero_dispatch
                with zero_dispatch():
                    yield receipt_dir
            else:
                yield receipt_dir
