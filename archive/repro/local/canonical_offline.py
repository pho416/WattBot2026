"""Local path-only configuration adapter for the unchanged canonical offline runner.

The sole configuration hook is canonical_profile, scoped with patch.object.
No scientific function, verifier, budget, transport or pipeline is substituted.
Supported actions cannot enable paid dispatch or load embedding model weights.
"""
import argparse
import asyncio
import gc
from contextlib import contextmanager
from copy import deepcopy
import importlib.metadata
import ipaddress
import json
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from wattbot.common import file_hash
from wattbot.contracts import ContractError
from wattbot.storage import save
from wattbot.native import submission_run as canonical


def resolve(root, value, config):
    """Map only exact documented workspace prefixes; reject escape components."""
    normalized = str(value).replace('\\', '/')
    bases = [(config['historical_repository'], root),
             (config['historical_helpers'], root.parent / 'research_upstream')]
    for prefix, target in bases:
        if normalized == prefix or normalized.startswith(prefix + '/'):
            tail = normalized[len(prefix):].lstrip('/')
            if '..' in tail.split('/'):
                raise ContractError('Local path mapping escapes its verified root')
            result = (target / tail).resolve()
            if not result.is_relative_to(target.resolve()):
                raise ContractError('Local path mapping follows an escaping link')
            return str(result)
    return value


def relocate(value, config):
    if isinstance(value, dict):
        return {resolve(ROOT, k, config): relocate(v, config) for k, v in value.items()}
    if isinstance(value, list):
        return [relocate(v, config) for v in value]
    return resolve(ROOT, value, config) if isinstance(value, str) else value


def configuration(config_path, generated):
    config = json.loads(config_path.read_text(encoding='utf-8'))
    if config['schema'] != 1 or config['profile'] not in {'candidate', 'semantic_candidate'}:
        raise ContractError('Local adapter supports only the frozen candidate profiles')
    original_profile = canonical.canonical_profile
    profile_path, settings, historical = original_profile(ROOT, config['profile'])
    policy_path = ROOT / config['policy']
    if file_hash(policy_path) != historical['policy_sha256']:
        raise ContractError('Original production policy bytes differ from historical protocol')
    policy = json.loads(policy_path.read_text(encoding='utf-8'))
    local_policy = relocate(policy, config)
    # Structural equality is checked independently in the path-change receipt.
    changes = []
    def compare(before, after, location='$'):
        if before == after:
            return
        if isinstance(before, dict) and isinstance(after, dict):
            for key, val in before.items():
                mapped = resolve(ROOT, key, config)
                if mapped not in after:
                    raise ContractError('Non-path policy key changed')
                if mapped != key:
                    changes.append({'field': location + '.<key>', 'before': key, 'after': mapped})
                compare(val, after[mapped], location + '.' + str(key))
            if len(before) != len(after):
                raise ContractError('Policy key count changed')
        elif isinstance(before, list) and isinstance(after, list) and len(before) == len(after):
            for index, (a, b) in enumerate(zip(before, after)):
                compare(a, b, location + '[' + str(index) + ']')
        elif isinstance(before, str) and resolve(ROOT, before, config) == after and before != after:
            changes.append({'field': location, 'before': before, 'after': after})
        else:
            raise ContractError('Non-path scientific setting changed at ' + location)
    compare(policy, local_policy)
    generated.mkdir(parents=True, exist_ok=True)
    local_policy_path = generated / 'production_selection.local.json'
    local_profile_path = generated / (config['profile'] + '.local.json')
    save(local_policy_path, local_policy)
    # Preserve even byte-level profile identity (formatting and newline included).
    shutil.copyfile(profile_path, local_profile_path)
    local_historical = deepcopy(historical)
    for field in ('policy', 'reference', 'index'):
        expected = resolve(ROOT, historical[field], config)
        actual = str((ROOT / config[field]).resolve())
        if expected != actual or not Path(actual).exists():
            raise ContractError('Local asset missing or differs from historical path mapping: ' + field)
        local_historical[field] = actual
    local_historical['policy'] = str(local_policy_path)
    local_historical['policy_sha256'] = file_hash(local_policy_path)
    if json.loads(local_profile_path.read_text()) != json.loads(profile_path.read_text()):
        raise ContractError('Local profile changed scientific settings')
    for item in changes:
        if not Path(item['after']).exists():
            raise ContractError('BLOCKED_BY_MISSING_ASSET: ' + item['after'])
    proof = {'original_policy': str(policy_path), 'original_policy_sha256': file_hash(policy_path),
             'local_policy': str(local_policy_path), 'local_policy_sha256': file_hash(local_policy_path),
             'original_profile': str(profile_path), 'profile_settings_identical': True,
             'profile_original_sha256': file_hash(profile_path),
             'profile_local_sha256': file_hash(local_profile_path), 'policy_path_changes': changes,
             'unchanged_model': settings['model'], 'unchanged_provider': settings['provider'],
             'unchanged_features': settings['features'], 'unchanged_limits': settings['limits'],
             'scope': 'Path relocation only; canonical_prepare still pins current code as designed',
             'configuration_provider_hook': 'wattbot.native.submission_run.canonical_profile',
             'original_protocol_sha256': file_hash(ROOT / config['protocol']),
             'configuration_sha256': file_hash(config_path), 'wrapper_sha256': file_hash(Path(__file__))}
    save(generated / 'PATH_ONLY_EQUIVALENCE.json', proof)
    def local_profile(root, name):
        if Path(root).resolve() != ROOT or name != config['profile']:
            raise ContractError('Local profile boundary changed')
        # Re-run the original configuration validator on every load.
        current_path, current_settings, current_historical = original_profile(root, name)
        if current_path != profile_path or current_settings != settings or current_historical != historical:
            raise ContractError('Historical profile/protocol changed')
        if file_hash(policy_path) != proof['original_policy_sha256']:
            raise ContractError('Original policy changed')
        if file_hash(local_policy_path) != proof['local_policy_sha256']:
            raise ContractError('Local policy changed')
        return local_profile_path, deepcopy(settings), deepcopy(local_historical)
    return local_profile, proof


@contextmanager
def zero_dispatch():
    def forbidden(*args, **kwargs):
        raise ContractError('Offline preflight prohibits provider dispatch and network connections')
    from wattbot.generation.api_budget import SharedBudget
    original_connect, original_connect_ex = socket.socket.connect, socket.socket.connect_ex
    def local_only(method):
        def connect(instance, address):
            # Windows asyncio requires its local socketpair. Permit only literal
            # loopback addresses; DNS names and every remote address fail closed.
            try:
                allowed = isinstance(address, tuple) and ipaddress.ip_address(address[0]).is_loopback
            except ValueError:
                allowed = False
            if not allowed:
                forbidden()
            return method(instance, address)
        return connect
    with patch.object(SharedBudget, 'call', forbidden), patch.object(socket.socket, 'connect', local_only(original_connect)), patch.object(socket.socket, 'connect_ex', local_only(original_connect_ex)):
        yield


def verify_loader(protocol, receipts):
    from wattbot.native.kohaku_live import upstream
    from wattbot.native.backbone_protocol import reference_pin, KOHAKU_COMMIT
    reference = Path(protocol['reference'])
    pin = reference_pin(reference, KOHAKU_COMMIT)
    module = upstream(reference)
    from kohakurag.datastore import KVaultNodeStore
    index = Path(protocol['index']) / 'native.db'
    before = file_hash(index)
    manifest = json.loads((index.parent / 'manifest.json').read_text())
    if manifest['upstream_commit'] != pin or manifest['embedding_dimension'] != 1024:
        raise ContractError('Native index metadata differs')
    # Original opened exclusively through SQLite URI read-only/immutable mode.
    with sqlite3.connect(index.as_uri() + '?mode=ro&immutable=1', uri=True) as connection:
        tables = connection.execute("select name from sqlite_master where type='table'").fetchall()
        kv_table = connection.execute("select sql from sqlite_master where name='rag_nodes_kv'").fetchone()
    # The pinned constructor writes its META_KEY. It must never see original DB.
    with tempfile.TemporaryDirectory() as temporary:
        copied = Path(temporary) / 'native.db'
        shutil.copyfile(index, copied)
        if file_hash(copied) != before:
            raise ContractError('Native working-copy identity differs')
        store = KVaultNodeStore(copied, dimensions=manifest['embedding_dimension'])
        info = store._vectors.info()
        meta = store._kv.get(store.META_KEY)
        if meta['dimensions'] != manifest['embedding_dimension'] or info.get('count', 0) <= 0:
            raise ContractError('Native index metadata/count invalid')
        store._executor.shutdown(wait=True)
        # Explicit native close before Windows temporary directory cleanup.
        for name in ('_kv', '_vectors', '_para_full_vectors', '_image_vectors', '_bm25'):
            table = getattr(store, name, None)
            if table is not None and hasattr(table, 'close'):
                table.close()
        table = None
        del store
        gc.collect()
    if file_hash(index) != before:
        raise ContractError('Original native database changed')
    result = {'passed': True, 'upstream_commit': pin, 'loader_file': module.__file__,
              'kohakuvault_version': importlib.metadata.version('kohakuvault'),
              'original_native_db_sha256': before, 'original_read_only_sqlite_access': True,
              'pinned_store_constructor_on_authenticated_copy': True, 'vector_info': info,
              'native_metadata': meta, 'sqlite_tables': len(tables), 'kv_table_sql': kv_table,
              'embedding_model_loaded': False, 'native_model_inference': False, 'provider_calls': 0}
    save(receipts / 'KOHAKU_LOADER_AND_INDEX.json', result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'dry-run', 'verify-loader'])
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--receipts', type=Path, required=True)
    parser.add_argument('--cohort', choices=['smoke', 'development-singleton:q243'], default='smoke')
    parser.add_argument('--config', type=Path, default=ROOT / 'archive/repro/local/runtime.json')
    parser.add_argument('--skip-native-retrieval', action='store_true',
        help='Structural offline checks only; do not load cached embedding assets')
    args = parser.parse_args()
    args.receipts.mkdir(parents=True, exist_ok=True)
    os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1',
                      PYTHONDONTWRITEBYTECODE='1')
    os.environ.pop('OPENROUTER_API_KEY', None)
    os.environ.pop('OPENAI_API_KEY', None)
    provider, proof = configuration(args.config.resolve(), args.receipts / 'local_config')
    with patch.object(canonical, 'canonical_profile', provider), zero_dispatch():
        if args.action == 'prepare':
            # Actual canonical CLI dispatcher and production prepare function.
            from types import SimpleNamespace
            result = canonical.canonical_main(ROOT, SimpleNamespace(action='prepare', output=args.output,
                profile=json.loads(args.config.read_text(encoding='utf-8'))['profile'],
                cohort=args.cohort, authorization=None))
        else:
            protocol = canonical.canonical_load(ROOT, args.output)
            if args.action == 'verify-loader':
                result = verify_loader(protocol, args.receipts)
            else:
                # Offline guards prohibit provider calls while canonical dry-run
                # performs the real cached native embedding/index retrieval.
                result = asyncio.run(canonical.canonical_dry_run(ROOT, args.output,
                    native_retrieval=not args.skip_native_retrieval))
                result['native_embedding_inference_excluded_by_user'] = args.skip_native_retrieval
                save(args.receipts / 'CANONICAL_OFFLINE_VALIDATION.json', result)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
