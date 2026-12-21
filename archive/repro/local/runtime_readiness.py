"""Actual cached embedding and canonical retrieval, with provider dispatch denied."""
import argparse
import asyncio
import json
import os
from pathlib import Path
from shutil import copyfile
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).parent))
from canonical_offline import configuration, zero_dispatch
from hf_cache_adapter import materialize_cache_tree, resolve_cache_entry
from wattbot.native import submission_run as canonical
from wattbot.common import file_hash
from wattbot.native.production_run import configure_native_environment


def materialize_snapshot(output):
    asset = json.loads((ROOT / 'outputs/research/backbone_duel_20261114/jina_snapshot.json').read_text())
    source = ROOT / 'data/phase2/models/hub/models--jinaai--jina-embeddings-v3/snapshots' / asset['revision']
    target = output / 'local_model_snapshot'
    receipt = materialize_cache_tree(source, target, source.parent.parent)
    (output / 'CACHED_MODEL_MATERIALIZATION.json').write_text(json.dumps(receipt, indent=2), encoding='utf-8')
    return asset, target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipts', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    receipts = args.receipts.resolve()
    receipts.mkdir(parents=True, exist_ok=True)
    configure_native_environment(ROOT)
    asset, snapshot = materialize_snapshot(receipts)
    # Windows export preserved some HF snapshot symlinks as small text files.
    # Materialize their existing, hash-checked blob targets in a new local cache.
    native_cache = ROOT / 'data/phase2/models/hf_native/hub'
    working_cache = receipts / 'model_runtime_cache'
    cache_receipts = []
    for path in native_cache.rglob('*'):
        if not path.is_file() or '.locks' in path.parts:
            continue
        target = working_cache / 'hub' / path.relative_to(native_cache)
        target.parent.mkdir(parents=True, exist_ok=True)
        actual, identity = resolve_cache_entry(path, native_cache)
        copyfile(actual, target)
        copied_sha = file_hash(target)
        if copied_sha != identity['resolved_sha256']:
            raise RuntimeError('Dynamic cache materialization hash mismatch')
        cache_receipts.append({'original': str(path), 'blob': str(actual), 'copy': str(target), **identity,
                               'copy_sha256': copied_sha})
    (working_cache / 'modules').mkdir(parents=True, exist_ok=True)
    (receipts / 'DYNAMIC_CACHE_MATERIALIZATION.json').write_text(json.dumps(cache_receipts, indent=2), encoding='utf-8')
    def cache_environment(root):
        settings = {'HF_HOME': str(working_cache), 'HF_HUB_CACHE': str(working_cache / 'hub'),
                    'HF_MODULES_CACHE': str(working_cache / 'modules'), 'HF_HUB_OFFLINE': '1',
                    'TRANSFORMERS_OFFLINE': '1'}
        os.environ.update(settings)
        return settings
    cache_environment(ROOT)
    local_profile, _ = configuration(ROOT / 'archive/repro/local/runtime.json', receipts / 'local_config')
    from wattbot.native import kohaku_live
    original_resolver = kohaku_live.workspace_path
    def model_path(root, value):
        if str(value) == asset['snapshot']:
            return snapshot
        return original_resolver(root, value)
    with patch.object(canonical, 'canonical_profile', local_profile), patch.object(kohaku_live, 'workspace_path', model_path), patch.object(canonical, 'configure_native_environment', cache_environment), zero_dispatch():
        protocol = canonical.canonical_prepare(ROOT, args.output.resolve(), 'candidate', 'smoke')
        result = asyncio.run(canonical.canonical_dry_run(ROOT, args.output.resolve(), native_retrieval=True))
    (receipts / 'ACTUAL_RUNTIME_PREFLIGHT.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
