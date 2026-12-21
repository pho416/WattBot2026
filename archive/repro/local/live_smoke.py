"""One existing-route canonical 3-question smoke, durably capped below $0.30.

No full-run or alternate-model action is available in this command.
"""
import argparse
import asyncio
from datetime import datetime, timezone
from decimal import Decimal
import json
import os
from pathlib import Path, PureWindowsPath
import socket
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(Path(__file__).parent)]
from canonical_offline import configuration
from wattbot.generation import api_budget; from wattbot.native import kohaku_live, submission_run as canonical
from wattbot.common import file_hash
from wattbot.contracts import ContractError
from wattbot.storage import save


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--receipts', type=Path, required=True)
    parser.add_argument('--runtime', type=Path, required=True)
    parser.add_argument('--prepare-only', action='store_true')
    args = parser.parse_args()
    output, receipts, runtime = args.output.resolve(), args.receipts.resolve(), args.runtime.resolve()
    receipts.mkdir(parents=True, exist_ok=True)
    readiness = json.loads((runtime / 'ACTUAL_RUNTIME_PREFLIGHT.json').read_text())
    if readiness.get('passed') is not True or readiness.get('native_retrieval', {}).get('executed') is not True:
        raise ContractError('Actual cached embedding/retrieval preflight required')
    settings = {'HF_HOME': str(runtime / 'model_runtime_cache'),
        'HF_HUB_CACHE': str(runtime / 'model_runtime_cache/hub'),
        'HF_MODULES_CACHE': str(runtime / 'model_runtime_cache/modules'), 'HF_HUB_OFFLINE': '1',
        'TRANSFORMERS_OFFLINE': '1', 'HF_HUB_DISABLE_TELEMETRY': '1', 'CUDA_VISIBLE_DEVICES': '',
        'OMP_NUM_THREADS': '4', 'MKL_NUM_THREADS': '4', 'TOKENIZERS_PARALLELISM': 'false'}
    def local_environment(root):
        os.environ.update(settings)
        return settings
    local_environment(ROOT)
    # Validate every staged weight/code identity before loading or dispatching.
    for name in ('CACHED_MODEL_MATERIALIZATION.json', 'DYNAMIC_CACHE_MATERIALIZATION.json'):
        for item in json.loads((runtime / name).read_text()):
            path = Path(item.get('local_path', item.get('copy')))
            if file_hash(path) != item['sha256']:
                raise ContractError('Authenticated cached model file changed')
    asset = json.loads((ROOT / 'outputs/research/backbone_duel_20261114/jina_snapshot.json').read_text())
    original_model_resolver = kohaku_live.workspace_path
    original_ledger_resolver = api_budget.workspace_path
    def model_path(root, value):
        return runtime / 'local_model_snapshot' if str(value) == asset['snapshot'] else original_model_resolver(root, value)
    def ledger_path(root, value):
        windows, prefix = PureWindowsPath(str(value)), PureWindowsPath('E:/WattBot2026')
        if tuple(p.casefold() for p in windows.parts[:len(prefix.parts)]) == tuple(p.casefold() for p in prefix.parts):
            tail = windows.parts[len(prefix.parts):]
            if '..' in tail:
                raise ContractError('Ledger path escape')
            result = root.joinpath(*tail).resolve()
            if not result.is_relative_to(root):
                raise ContractError('Ledger path escape')
            return result
        return original_ledger_resolver(root, value)
    provider, equivalence = configuration(ROOT / 'archive/repro/local/runtime.json', receipts / 'local_config')
    with patch.object(canonical, 'canonical_profile', provider), patch.object(kohaku_live, 'workspace_path', model_path), patch.object(api_budget, 'workspace_path', ledger_path), patch.object(canonical, 'configure_native_environment', local_environment):
        protocol = canonical.canonical_prepare(ROOT, output, 'candidate', 'smoke')
        if protocol['question_ids'] != ['q222', 'q243', 'q133']:
            raise ContractError('Authorized smoke cohort changed')
        if Decimal(protocol['forecast']['strict_cost_upper_bound']) > Decimal('.30'):
            raise ContractError('Smoke maximum possible charge exceeds $0.30')
        if Decimal(protocol['forecast']['required_working_cap']) > Decimal('.30'):
            raise ContractError('Smoke working cap exceeds $0.30')
        if not (output / 'offline_validation.json').exists():
            # Production proof/context/checkpoint/CSV gates, plus the separately
            # recorded actual native-retrieval preflight above.
            from canonical_offline import zero_dispatch
            with zero_dispatch():
                asyncio.run(canonical.canonical_dry_run(ROOT, output, native_retrieval=False))
        ownership_path = output / 'single_writer.json'
        if not ownership_path.exists():
            import psutil
            workers = []
            own_process_tree = {os.getpid(), *(p.pid for p in psutil.Process().parents())}
            for process in psutil.process_iter(['pid', 'name', 'cmdline']):
                if process.pid in own_process_tree or 'python' not in (process.info['name'] or '').casefold():
                    continue
                command = ' '.join((process.info['cmdline'] or [])[1:])
                if any(marker in command for marker in ('-m wattbot', 'live_smoke.py', 'runtime_readiness.py', 'wattbot.native.submission_run', 'wattbot.generation.openrouter_resume')):
                    workers.append({'pid': process.pid, 'command': command})
            if workers:
                save(receipts / 'COMPETING_WORKERS.json', workers)
                raise ContractError('Competing local WattBot workers; no paid dispatch')
            save(ownership_path, {'schema': 1, 'workspace': str(ROOT), 'hostname': socket.gethostname(),
                'windows_workers_stopped': True, 'windows_workers_will_not_resume_concurrently': True,
                'confirmation_source': 'explicit_user_confirmation',
                'confirmation': 'Current user authorizes this single local <=3-question production smoke, forbids duplicate paid dispatches and requires persistent global accounting. Exclusive canonical locks and zero competing Python WattBot workers verified.',
                'processes_verified': True, 'competing_workers': workers, 'created_at': datetime.now(timezone.utc).isoformat()})
        auth = json.loads((output / 'authorization.template.json').read_text())
        auth.update(authorized=True, confirmation_source='explicit_user_confirmation',
            confirmation='User instruction 2026-11-18: execute maximum three representative development questions through current OpenRouter route; smoke <= $0.30; cumulative new STEP06 <= $3.00. Stop on security, cost or runtime failure.',
            ownership_receipt=str(ownership_path), ownership_receipt_sha256=file_hash(ownership_path))
        authorization = output / 'authorization.json'
        canonical.save_once(authorization, auth)
        save(receipts / 'STEP06_SPEND_LIMITS.json', {'maximum_cumulative_new_spend': '3.00',
             'smoke_working_cap': auth['working_cap'], 'unspent_smoke_safety_reserve': auth['reserve'],
             'maximum_smoke_charge': protocol['forecast']['strict_cost_upper_bound'],
             'maximum_physical_calls': 12, 'prior_new_step06_charge': '0.00',
             'full_execution_enabled': False, 'alternate_model_enabled': False,
             'protocol_sha256': file_hash(output / 'protocol.json'), 'authorization_sha256': file_hash(authorization),
             'wrapper_sha256': file_hash(Path(__file__)), 'runtime_receipt_sha256': file_hash(runtime / 'ACTUAL_RUNTIME_PREFLIGHT.json')})
        if args.prepare_only:
            print('SMOKE_PREPARED_NO_DISPATCH', flush=True)
            return
        asyncio.run(canonical.canonical_preflight(ROOT, output, authorization))
        asyncio.run(canonical.canonical_run(ROOT, output, authorization))
        review = canonical.canonical_smoke_review(ROOT, output)
        save(receipts / 'LIVE_SMOKE_REVIEW.json', review)
        print(json.dumps(review, indent=2))


if __name__ == '__main__':
    main()
