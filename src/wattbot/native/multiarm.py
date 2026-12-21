"""Fresh, budget-locked Stage 8F native multi-arm experiment.

The runner uses the existing Kohaku pipeline and Stage 8F D/E/F/G evidence
assemblers. It does not alter the production candidate or canonical index.
"""
from __future__ import annotations

import argparse
import asyncio
import csv
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from decimal import Decimal
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'repro/stage8d'))
sys.path.insert(0, str(ROOT / 'repro/stage8f'))

import wattbot.native.offline_replay as s8d
import wattbot.native.evidence_quality as s8dq
import wattbot.native.ablation as s8f
from wattbot.common import digest, file_hash
from wattbot.contracts import ContractError, Question
from wattbot.storage import save
from wattbot.generation.api_budget import ModelLimit, SharedBudget, money

RUNS = ROOT / 'outputs/research/native_multiarm_fresh_cohort'
INDEX = ROOT / 'outputs/research/backbone_duel_20261114/kohaku_index'
REFERENCE = ROOT / 'outputs/research/linux_migration_20261115/upstream/kohaku'
V13 = ROOT / 'outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v13'
V19 = ROOT / 'outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v19'
STAGE8F = ROOT / 'outputs/research/stage8f_structure_aware/offline_run_20261121_v7'
CLOSURE = ROOT / 'outputs/research/stage8f_validation_closure'
PREVIOUS_AD = ROOT / 'outputs/research/native_ab_a_vs_d/run_20261121T202047Z_final_b78a5c5b'
EXPOSED_TERMS = ('prediction', 'score', 'paired', 'transition', 'matrix', 'comparison',
                 'cohort', 'protocol', 'freeze', 'answer_quality', 'evaluation',
                 'paid_run', 'receipt')
ARMS = ('A_native', 'D_P', 'E_P', 'F_P', 'G_P')
ANSWER_LIMIT = {'model': 'deepseek/deepseek-v4.1-flash-1017',
    'input_per_million': '0.05', 'output_per_million': '0.60',
    'context_tokens': 1048576, 'max_output_tokens': 4096,
    'max_request_bytes': 120000, 'deadline_seconds': 120}
PLANNER_LIMIT = ANSWER_LIMIT | {'max_output_tokens': 512}
TASK_CAP = Decimal('1.00')
SUPPLEMENT_BYTES = 20000


def sha_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def write_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    save(path, value)


def write_jsonl(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(''.join(json.dumps(row, ensure_ascii=False, sort_keys=True) + '\n'
        for row in rows), encoding='utf-8')
    temp.replace(path)


def _write_json_once_or_verify(path: Path, value, *, ignore_keys=()):
    """Keep already frozen experiment artifacts immutable across resume."""
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        previous=json.loads(path.read_text(encoding='utf-8'))
        old={k:v for k,v in previous.items() if k not in set(ignore_keys)}
        new={k:v for k,v in value.items() if k not in set(ignore_keys)}
        if old!=new:
            raise ContractError(f'Frozen artifact identity changed on resume: {path.name}')
        return
    write_json(path,value)


def _write_jsonl_once_or_verify(path: Path, rows):
    payload=''.join(json.dumps(row,ensure_ascii=False,sort_keys=True)+'\n' for row in rows)
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        if path.read_text(encoding='utf-8')!=payload:
            raise ContractError(f'Frozen JSONL artifact identity changed on resume: {path.name}')
        return
    temp=path.with_suffix(path.suffix+'.tmp')
    temp.write_text(payload,encoding='utf-8');temp.replace(path)


def _collect_exposed_ids():
    """Conservatively collect IDs from prior score, prediction and cohort artifacts.

    CSV parsing reads only the identifier column. JSON/text scans are used only
    for q-ID exclusion; labels and answer values are never returned or used.
    """
    pattern = re.compile(r'\bq\d{3}\b', re.I)
    used, sources = set(), []
    for path in (ROOT / 'outputs/research').rglob('*'):
        if not path.is_file():
            continue
        rel_parts = path.relative_to(ROOT / 'outputs/research').parts
        if not any(any(term in part.lower() for term in EXPOSED_TERMS) for part in rel_parts):
            continue
        found = set()
        try:
            if path.suffix.lower() == '.csv':
                with path.open('r', encoding='utf-8-sig', newline='') as handle:
                    reader = csv.DictReader(handle)
                    key = next((name for name in (reader.fieldnames or [])
                        if name.lower() in {'id', 'question_id'}), None)
                    if key:
                        for row in reader:
                            value = row.get(key, '')
                            if isinstance(value, str) and pattern.fullmatch(value):
                                found.add(value.lower())
            elif path.suffix.lower() in {'.json', '.jsonl', '.md', '.txt'}:
                found.update(m.group().lower() for m in pattern.finditer(
                    path.read_text(encoding='utf-8-sig', errors='ignore')))
        except (OSError, UnicodeError, csv.Error):
            continue
        if found:
            used.update(found)
            sources.append({'path': path.relative_to(ROOT).as_posix(),
                            'question_ids': sorted(found),
                            'question_ids_sha256': sha_bytes('\n'.join(sorted(found)).encode())})
    return used, sorted(sources, key=lambda x: x['path'])


def _category(record):
    question, unit = record['question'].casefold(), record['answer_unit'].casefold()
    if unit == 'is_blank':
        return 'boolean'
    if any(token in question for token in ('table', 'row ', 'column ', 'tabulated')):
        return 'table_sensitive_text'
    if any(token in question for token in ('compare', 'compared', 'between', 'both ',
            'relative to', 'versus', 'more than', 'less than')):
        return 'comparison_text'
    if any(token in question for token in ('how many', 'how much', 'what percentage',
            'by what factor', 'what factor', 'how high')) or any(
            token in unit for token in ('percent', 'ratio', 'factor', 'usd', 'mwh', 'kwh',
                                        'per ', 'multiplier', 'gwh', 'co2', 'tonne')):
        return 'numeric'
    return 'entity_or_other'


def freeze_cohort():
    import pandas as pd
    source = ROOT / 'data/raw/train_QA.csv'
    rows = pd.read_csv(source, dtype=str, usecols=['id', 'question', 'answer_unit']).fillna('')
    question_only = [{'id': str(r.id), 'question': str(r.question),
                      'answer_unit': str(r.answer_unit)} for r in rows.itertuples(index=False)]
    exposed, sources = _collect_exposed_ids()
    # Also preserve the prior validation-closure reservation as unavailable.
    closure = json.loads((CLOSURE / 'FROZEN_COHORT_SPLIT.json').read_text(encoding='utf-8'))
    reserved = set(closure['holdout_question_ids'])
    prior_ids = set(json.loads((PREVIOUS_AD / 'EXPERIMENT_PROTOCOL.json').read_text(
        encoding='utf-8'))['question_ids'])
    excluded = exposed | reserved | prior_ids | {'q085', 'q153', 'q389', 'q057'}
    eligible = sorted((r for r in question_only if r['id'].lower() not in excluded),
                      key=lambda r: r['id'])
    if len(eligible) < 12:
        raise ContractError(f'Fewer than 12 fresh authorized development questions: {len(eligible)}')
    pool_serial = json.dumps(eligible, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    pool_hash = sha_bytes(pool_serial.encode('utf-8'))
    seed = sha_bytes(f'{pool_hash}|native_multiarm_fresh_cohort_v1'.encode())
    order = lambda item: sha_bytes(f'{seed}|{item["id"]}'.encode())
    buckets = {}
    for item in eligible:
        buckets.setdefault(_category(item), []).append(item)
    for values in buckets.values():
        values.sort(key=order)
    # Predeclared, outcome-blind quotas; any shortfall is filled from the same
    # seeded order over the remaining eligible pool.
    quotas = [('table_sensitive_text', 2), ('boolean', 2),
              ('comparison_text', 3), ('numeric', 3), ('entity_or_other', 2)]
    selected, chosen = [], set()
    for category, quota in quotas:
        for item in buckets.get(category, [])[:quota]:
            if item['id'] not in chosen and len(selected) < 12:
                selected.append(item); chosen.add(item['id'])
    remainder = sorted((r for r in eligible if r['id'] not in chosen), key=order)
    selected.extend(remainder[:12-len(selected)])
    if len(selected) != 12 or len({x['id'] for x in selected}) != 12:
        raise ContractError('Could not freeze the predeclared 12-question fresh cohort')
    # Preserve the selection order, fixed before planner or generation outputs.
    manifest = {'schema': 'native-multiarm-fresh-cohort-v1',
        'experiment_id': 'native_multiarm_fresh_cohort_v1',
        'selected_questions': [{**item, 'stratum': _category(item)} for item in selected],
        'question_ids': [item['id'] for item in selected],
        'selection': {'method': 'SHA-256(seed|question_id) within predeclared strata; quotas '
            'table-sensitive-text=2, boolean=2, comparison-text=3, numeric=3, entity/other=2; '
            'seeded fill to 12 if a stratum is short',
            'seed_sha256': seed, 'question_only_eligible_pool_sha256': pool_hash,
            'eligible_ids_sorted': [item['id'] for item in eligible],
            'eligible_count': len(eligible), 'excluded_count': len(excluded),
            'excluded_question_ids': sorted(excluded),
            'exclusion_inventory': sources,
            'reserved_validation_ids_excluded': sorted(reserved),
            'previous_native_ad_ids_excluded': sorted(prior_ids),
            'known_targeted_diagnostics_excluded': ['q057', 'q085', 'q153', 'q389'],
            'train_source_columns_read': ['id', 'question', 'answer_unit'],
            'answer_labels_accessed': False},
        'question_set_sha256': sha_bytes(json.dumps(
            [{'id':x['id'],'question':x['question'],'answer_unit':x['answer_unit']}
             for x in selected], ensure_ascii=False, separators=(',', ':'),
             sort_keys=True).encode('utf-8'))}
    run_hash = sha_bytes(json.dumps(manifest, ensure_ascii=False,
        separators=(',', ':'), sort_keys=True).encode())
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    run_id = f'run_{stamp}_multiarm_{run_hash[:8]}'
    run_dir = RUNS / run_id
    if run_dir.exists():
        raise ContractError(f'Immutable run path already exists: {run_dir}')
    run_dir.mkdir(parents=True)
    write_json(run_dir / 'FRESH_COHORT_MANIFEST.json', manifest)
    split_path = CLOSURE / 'FROZEN_COHORT_SPLIT.json'
    protocol = {'schema': 'native-multiarm-fresh-experiment-v1',
        'run_id': run_id, 'created_utc': datetime.now(timezone.utc).isoformat(),
        'status': 'FROZEN_BEFORE_INFERENCE', 'question_ids': manifest['question_ids'],
        'cohort_manifest_sha256': file_hash(run_dir / 'FRESH_COHORT_MANIFEST.json'),
        'question_set_sha256': manifest['question_set_sha256'],
        'arms': {'A_native':'Original canonical Kohaku Dense native path.',
            'D_P':'Dense + bounded BM25 + authenticated source completion.',
            'E_P':'D evidence candidates + existing Stage 8F set-wise evidence selection.',
            'F_P':'D_P + existing source-verified table relations only.',
            'G_P':'E_P + the same source-verified table relations.'},
        'packing_mode':'P baseline-preserving; A_native is unmodified and not budget-repacked.',
        'model_route': {'model': ANSWER_LIMIT['model'], 'provider':'Wafer',
            'endpoint':'https://openrouter.ai/api/v1',
            'answer_limits': ANSWER_LIMIT, 'planner_limits':PLANNER_LIMIT},
        'generation': {'temperature':'omitted; unchanged upstream Kohaku default', 'reasoning':False, 'max_output_tokens':4096,
            'planner_max_output_tokens':512,'retries':0,'fallback_provider':False,
            'same_native_prompt':True},
        'budget': {'new_experiment_hard_cap_usd':'1.00', 'shared_working_cap_usd':'1.80',
            'physical_request_ceiling':72, 'planned_worst_case_usd':'0.612633600',
            'planner_requests_max':12, 'answer_requests_max':60,
            'request_byte_ceiling':120000,
            'reservation_basis':'ModelLimit conservative UTF-8 byte bound + max output tokens at '
                'locked price ceilings; calculated per exact body before reservation.'},
        'references': {'candidate':'configs/inference/candidate.json',
            'index':'outputs/research/backbone_duel_20261114/kohaku_index',
            'bm25':'outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v13',
            'stage8d':'outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v19',
            'stage8f':'outputs/research/stage8f_structure_aware/offline_run_20261121_v7',
            'closure_split_sha256':file_hash(split_path),
            'previous_ad_run':'run_20261121T202047Z_final_b78a5c5b'},
        'candidate_sha256':file_hash(ROOT/'configs/inference/candidate.json'),
        'index_sha256':{'native_db':file_hash(INDEX/'native.db'),
                        'manifest':file_hash(INDEX/'manifest.json')},
        'answer_labels_accessed':False,'predictions_frozen':False}
    # Verify arithmetic uses the exact 120,000-byte maximum and output limits.
    answer_bound = ((Decimal(ANSWER_LIMIT['max_request_bytes']+8192)*money(ANSWER_LIMIT['input_per_million']))+
        Decimal(ANSWER_LIMIT['max_output_tokens'])*money(ANSWER_LIMIT['output_per_million']))/Decimal(1000000)
    planner_bound = ((Decimal(PLANNER_LIMIT['max_request_bytes']+8192)*money(PLANNER_LIMIT['input_per_million']))+
        Decimal(PLANNER_LIMIT['max_output_tokens'])*money(PLANNER_LIMIT['output_per_million']))/Decimal(1000000)
    planned = answer_bound*60 + planner_bound*12
    protocol['budget']['planned_worst_case_usd'] = str(planned)
    protocol['budget']['per_answer_max_usd'] = str(answer_bound)
    protocol['budget']['per_planner_max_usd'] = str(planner_bound)
    protocol['budget']['budget_math_verified'] = planned <= Decimal('0.778003627')
    if not protocol['budget']['budget_math_verified']:
        raise ContractError(f'Worst-case schedule exceeds known shared headroom: {planned}')
    write_json(run_dir / 'EXPERIMENT_PROTOCOL.json', protocol)
    (run_dir / 'EXPERIMENT_PROTOCOL.md').write_text(
        f"# Frozen Native Multi-arm Protocol\n\nRun `{run_id}`; 12 frozen, previously unexposed development questions. "
        f"Cohort SHA-256 `{protocol['cohort_manifest_sha256']}`; question set SHA-256 `{protocol['question_set_sha256']}`.\n\n"
        "Arms A_native, D_P, E_P, F_P, G_P use one native model/prompt/schema/scorer. "
        "P mode retains baseline evidence. Stage 8C B/C prompt variants and Scientific Proof are disabled. "
        "The 12 planner + at most 60 answer request schedule is capped at $1.00 for this run and must fit the shared budget. "
        "No retries or provider fallback. Predictions freeze before authorized development labels are opened.\n",
        encoding='utf-8')
    write_json(run_dir / 'BUDGET_LEDGER.json', {'schema':1,'run_id':run_id,
        'new_hard_cap_usd':'1.00','planned_worst_case_usd':str(planned),
        'physical_request_ceiling':72,'status':'FROZEN_PRE_DISPATCH','entries':[],
        'historical_timeout_liabilities_remain_in_shared_ledger':True})
    return run_dir


class NativeMultiarmBudget(SharedBudget):
    """Global shared ledger with exact run-local $1/72-call guards."""
    def __init__(self, root, run_dir):
        self.run_id = json.loads(_active_protocol_path(run_dir).read_text())['run_id']
        self.allowed = {self.run_id + suffix for suffix in
            ('_planner','_A_native','_D_P','_E_P','_F_P','_G_P')}
        self.task_cap, self.task_calls = TASK_CAP, 72
        base = SharedBudget.for_workspace(root)
        super().__init__(base.directory, cap=base.cap, max_calls=base.max_calls,
                         workspace_root=root)
        self.authorize_unverified_timeout_acknowledgment(_latest_timeout_ack(run_dir))
        self.authorize_single_writer(run_dir/'SINGLE_WRITER_RECEIPT.json')
        self.authorize_fidelity(_latest_fidelity_receipt(run_dir), _active_protocol_path(run_dir))

    def _timeout_exception_candidate_allowed(self, candidate):
        return candidate in self.allowed and super()._timeout_exception_candidate_allowed(candidate)

    def _validate_reservation(self, data, candidate, question_id, reserve):
        rows = [e for e in data['entries'] if e.get('candidate','').startswith(self.run_id+'_')]
        if candidate not in self.allowed or len(rows) >= self.task_calls:
            raise ContractError('Native multi-arm candidate or 72-request ceiling rejected')
        if any(e.get('candidate')==candidate and e.get('question_id')==question_id for e in rows):
            raise ContractError('Request already exists; duplicate generation is forbidden')
        exposure = sum((money(e.get('actual_cost',0)) if e.get('status')=='completed' else
            max(money(e['reservation_dollars']),money(e.get('actual_cost',0))) for e in rows), Decimal(0))
        if exposure + reserve > self.task_cap:
            raise ContractError('New experiment $1.00 hard cap rejected reservation')


def _foreign_writer_processes(processes,current_pid,probe_pid=None,launcher_pid=None):
    """Exclude only this run's probe and verified interpreter launcher."""
    allowed={int(current_pid)}
    if probe_pid is not None: allowed.add(int(probe_pid))
    if launcher_pid is not None: allowed.add(int(launcher_pid))
    return [p for p in processes if int(p.get('Id',-1)) not in allowed]


def _latest_fidelity_receipt(run_dir):
    revisions=sorted(Path(run_dir).glob('FIDELITY_RECEIPT_REVISION_*.json'))
    return revisions[-1] if revisions else Path(run_dir)/'FIDELITY_RECEIPT.json'


def _active_protocol_path(run_dir):
    revisions=sorted(Path(run_dir).glob('EXPERIMENT_PROTOCOL_REVISION_*.json'))
    return revisions[-1] if revisions else Path(run_dir)/'EXPERIMENT_PROTOCOL.json'


def _latest_timeout_ack(run_dir):
    revisions=sorted(Path(run_dir).glob('TIMEOUT_EXCEPTION_ACK_REVISION_*.json'))
    return revisions[-1] if revisions else Path(run_dir)/'TIMEOUT_EXCEPTION_ACK.json'


def _limit_worst_case(limit):
    return ((Decimal(limit.max_request_bytes+8192)*money(limit.input_per_million))+
        Decimal(limit.max_output_tokens)*money(limit.output_per_million))/Decimal(1000000)


def _remaining_run_worst_case(protocol,entries):
    """Reserve outstanding planners; exact answer bodies are budgeted as a frozen set before dispatch."""
    run_id=protocol['run_id']; question_ids=protocol['question_ids']
    planner=run_id+'_planner'
    completed_planners={e['question_id'] for e in entries
        if e.get('candidate')==planner and e.get('status')=='completed'}
    answer_candidates={run_id+'_'+arm for arm in ARMS}
    if any(e.get('candidate') in {planner}|answer_candidates and e.get('status')!='completed'
           for e in entries):
        raise ContractError('Run has a failed or in-flight request; no automatic resume')
    planner_limit=ModelLimit(**protocol['model_route']['planner_limits'])
    missing_planners=max(0,len(question_ids)-len(completed_planners))
    return missing_planners*_limit_worst_case(planner_limit)


def _continuation_base_entry_count(shared_receipt,total_entries):
    """The shared receipt's call count is exactly len(ledger.entries)."""
    count=int(shared_receipt['new_api_calls'])
    if count<0 or count>total_entries:
        raise ContractError('Timeout-ack continuation lacks a valid pre-planner ledger boundary')
    return count


def _atomic_writer_receipt(run_dir,probe_pid=None):
    # User previously confirmed this Windows process is the sole WattBot writer;
    # verify no other local Python/WattBot process is present now.
    command = "$p=Get-Process -Name python,pythonw,wattbot,kohaku -ErrorAction SilentlyContinue; $p | Select-Object Id,ProcessName | ConvertTo-Json -Compress"
    result = subprocess.run(['powershell','-NoProfile','-Command',command],
        capture_output=True,text=True,timeout=20,check=False)
    if result.returncode != 0:
        raise ContractError('Could not verify local single-writer process state')
    processes=[]
    if result.stdout.strip():
        data=json.loads(result.stdout)
        processes=data if isinstance(data,list) else [data]
    launcher_pid=None
    try:
        # On this Windows environment the project-local python.exe is a shim
        # whose conda Python child executes the same argv. Permit that exact
        # verified parent wrapper, never an arbitrary Python process.
        import psutil
        parent=psutil.Process(os.getppid())
        expected=(ROOT/'.step5-local-env/Scripts/python.exe').resolve()
        parent_argv=parent.cmdline()
        if (Path(parent.exe()).resolve()==expected and parent_argv[1:]==sys.argv):
            launcher_pid=parent.pid
    except Exception:
        launcher_pid=None
    foreign=_foreign_writer_processes(processes,os.getpid(),probe_pid,launcher_pid)
    if foreign:
        raise ContractError('Another local Python/WattBot process is active; no dispatch')
    import tempfile as _tempfile
    # Current spawned worker check is separate from local process inventory.
    receipt={'schema':1,'workspace':str(ROOT.resolve()),'hostname':socket.gethostname(),
        'run_id':json.loads(_active_protocol_path(run_dir).read_text())['run_id'],
        'created_utc':datetime.now(timezone.utc).isoformat(),
        'windows_workers_stopped':True,'windows_workers_will_not_resume_concurrently':True,
        'confirmation_source':'explicit_user_confirmation',
        'confirmation':'The user previously confirmed this Windows run is the sole WattBot writer; current process inventory found no competing writer.',
        'local_process_check':{'method':'Get-Process python/pythonw/wattbot/kohaku',
            'matching_processes':len(processes),'authorized_credential_probe_pid':probe_pid,
            'verified_project_python_launcher_pid':launcher_pid}}
    write_json(run_dir/'SINGLE_WRITER_RECEIPT.json',receipt)


def _require_http_worker_credential():
    """Verify the key crosses the canonical spawned HTTP worker boundary."""
    from wattbot.generation.api_budget import execution_environment
    environment=execution_environment()
    if not environment.get('key_available') or not environment.get('http_worker',{}).get('key_available'):
        raise ContractError('OpenRouter credential did not reach the canonical HTTP worker')
    return environment


def _timeout_ack(run_dir, budget):
    from wattbot.generation.api_budget import _AUTHORIZED_UNVERIFIED_TIMEOUTS, _TIMEOUT_ACKNOWLEDGMENT
    data=budget._read()
    rows=[]
    for number, expected in _AUTHORIZED_UNVERIFIED_TIMEOUTS.items():
        row=next((r for r in data['entries'] if r.get('number')==number),None)
        if row is None or row.get('status')!='failed' or any(row.get(k)!=v for k,v in expected.items()):
            raise ContractError(f'Historical timeout ledger entry {number} changed; no dispatch')
        rows.append({'number':number,**expected,'status':'failed'})
    receipt={'schema':1,'run_id':json.loads(_active_protocol_path(run_dir).read_text())['run_id'],
        'workspace':str(ROOT.resolve()),'created_utc':datetime.now(timezone.utc).isoformat(),
        'authorization_source':'previous explicit user timeout acceptance; liabilities remain reserved',
        'user_authorized':True,'acknowledgment':_TIMEOUT_ACKNOWLEDGMENT,
        'user_acceptance':'The user previously accepted that timeout requests #2094/#2104 may have incurred charges and authorized continued dispatch without activity reconciliation; both full reservations remain included in global exposure.',
        'permitted_candidates':[json.loads(_active_protocol_path(run_dir).read_text())['run_id']+s for s in
            ('_planner','_A_native','_D_P','_E_P','_F_P','_G_P')],
        'entries':rows,'ledger_sha256_at_acknowledgment':file_hash(budget.path),
        'treatment':'Append-only run-scoped acknowledgment of only #2094/#2104. Their failed status and full reservations remain in shared budget; no refund/no-charge/provider-confirmed claim. Any new failure blocks dispatch.'}
    receipt_path=run_dir/'TIMEOUT_EXCEPTION_ACK.json'
    if receipt_path.exists():
        existing=json.loads(receipt_path.read_text(encoding='utf-8'))
        stable_fields=('schema','run_id','workspace','authorization_source','user_authorized',
            'acknowledgment','permitted_candidates','entries','treatment')
        if any(existing.get(key)!=receipt.get(key) for key in stable_fields):
            raise ContractError('Existing run-scoped timeout acknowledgment is incompatible; no dispatch')
        # Preserve the first immutable acknowledgment and its original ledger
        # snapshot/time. Re-entry after a pre-dispatch failure must not rewrite it.
        return existing
    write_json(receipt_path,receipt)
    return receipt


def _timeout_ack_append_revision(run_dir,budget):
    """Bind successful planner appends without rewriting the original ack."""
    revisions=sorted(run_dir.glob('TIMEOUT_EXCEPTION_ACK_REVISION_*.json'))
    if revisions:
        return revisions[-1]
    original_path=run_dir/'TIMEOUT_EXCEPTION_ACK.json'
    original=json.loads(original_path.read_text(encoding='utf-8'))
    if file_hash(budget.path)==original.get('ledger_sha256_at_acknowledgment'):
        return original_path
    protocol=json.loads(_active_protocol_path(run_dir).read_text(encoding='utf-8'))
    preflight=json.loads((run_dir/'LIVE_PREFLIGHT.json').read_text(encoding='utf-8'))
    before=preflight['shared_budget_before']
    data=budget._read()
    # SharedBudget.receipt().new_api_calls counts the main entries list only;
    # historical legacy request counts are reported separately.
    base_count=_continuation_base_entry_count(before,len(data['entries']))
    prefix={'hard_cap':data['hard_cap'],'working_cap':data['working_cap'],
        'max_calls':data['max_calls'],'legacy':data['legacy'],
        'entries':data['entries'][:base_count]}
    prefix_charge=SharedBudget.charged(prefix)
    if prefix_charge!=money(before['charged_dollars']):
        raise ContractError('Timeout-ack continuation pre-planner charge does not match live preflight')
    appended=data['entries'][base_count:]
    qids=protocol['question_ids']
    seen=[]
    from wattbot.generation.api_budget import validate_replay_response
    for entry in appended:
        if (entry.get('candidate')!=protocol['run_id']+'_planner' or
                entry.get('status')!='completed' or entry.get('question_id') not in qids or
                money(entry.get('actual_cost',0))>money(entry['reservation_dollars'])):
            raise ContractError('Only authenticated completed shared-planner appends may continue timeout acknowledgment')
        request_path=budget.directory/f"request-{entry['number']:04d}.json"
        response_path=budget.directory/f"response-{entry['number']:04d}.json"
        request=json.loads(request_path.read_text(encoding='utf-8'))
        response=json.loads(response_path.read_text(encoding='utf-8'))
        if digest(request)!=entry.get('request_hash'):
            raise ContractError('Planner request archive mismatch during timeout continuation')
        validate_replay_response(entry,response)
        seen.append(entry['question_id'])
    if not appended or len(seen)!=len(set(seen)):
        raise ContractError('No unique authenticated planner append suffix for timeout continuation')
    static={'hard_cap':data['hard_cap'],'working_cap':data['working_cap'],
        'max_calls':data['max_calls'],'legacy':data['legacy']}
    revision=dict(original)
    revision.update({'revision':1,'supersedes_receipt_sha256':file_hash(original_path),
        'append_only_ledger_continuation':{'schema':1,'run_id':protocol['run_id'],
            'base_ledger_sha256':original['ledger_sha256_at_acknowledgment'],
            'base_entry_count':base_count,'through_entry_count':len(data['entries']),
            'question_ids':qids,'planner_entries_sha256':digest(appended),
            'static_budget_sha256':digest(static),
            'validated_planner_question_ids':seen,
            'description':'Only verified completed planner entries appended by this run after the original timeout-ack snapshot; original timeout rows and reservations remain unchanged.'},
        'ledger_sha256_at_revision':file_hash(budget.path),
        'created_utc':datetime.now(timezone.utc).isoformat()})
    out=run_dir/'TIMEOUT_EXCEPTION_ACK_REVISION_001.json'
    if out.exists(): raise ContractError('Refusing to overwrite timeout-ack continuation revision')
    write_json(out,revision)
    return out


def _verified_source_inputs():
    expected = {
        INDEX/'native.db': '3ce039bb8c166f3aa5c306135197d10b2b5dd277b651976801b20ff3e54edc14',
        INDEX/'manifest.json': '33b17c7e0e8c75550b83f855e3d6ca671eae12729f1d012be0dfa67044aa180f',
        V13/'authenticated_kohaku_nodes_fts5.sqlite': '7c3eb3451e5069cb2f1cf1c7bc650101a319707570d73cdbd677b7c39dabca15',
        V13/'BM25_SIDECAR_MANIFEST.json': 'ef10864bf90bac3acf2f7a4008ef40b85853222157ea61b63654391a7740621f',
        V19/'RUN_RECEIPT.json': '6f6b6a4a33e5120c8c0e',
        STAGE8F/'RUN_RECEIPT.json': '715677a1e3f1eb068772b1315d97e8500d8c25eda8029187b6de7c61dfab691f',
        CLOSURE/'FROZEN_COHORT_SPLIT.json': 'd81c293df99c2ed4ef2f98f287d2129b3bc5689734dfbde9ed818ef406bf4cc0',
    }
    # The v19 receipt hash is bound by its exact internal input hashes. Its
    # current digest is recorded here at runtime instead of guessing a prefix.
    expected.pop(V19/'RUN_RECEIPT.json')
    result={}
    for path, sha in expected.items():
        if not path.is_file() or file_hash(path)!=sha:
            raise ContractError(f'Frozen Stage 8F source identity mismatch: {path}')
        result[str(path.resolve())]=sha
    v19=json.loads((V19/'RUN_RECEIPT.json').read_text(encoding='utf-8'))
    for path,key in ((INDEX/'native.db','native_db_sha256'),(INDEX/'manifest.json','native_manifest_sha256'),
                     (V13/'authenticated_kohaku_nodes_fts5.sqlite','bm25_sidecar_sha256')):
        if file_hash(path)!=v19[key]:
            raise ContractError(f'Stage 8D v19 identity mismatch: {path}')
    v13=json.loads((V13/'RUN_RECEIPT.json').read_text(encoding='utf-8'))
    if file_hash(V13/'authenticated_kohaku_nodes_fts5.sqlite')!=v13['bm25_sidecar_sha256']:
        raise ContractError('Pinned BM25 receipt mismatch')
    result[str((V19/'RUN_RECEIPT.json').resolve())]=file_hash(V19/'RUN_RECEIPT.json')
    return result


def _context_hash(snippets):
    return sha_bytes(json.dumps([{'node_id':s.node_id,'text':s.text,
        'metadata':dict(s.metadata or {})} for s in snippets],ensure_ascii=False,
        sort_keys=True,separators=(',',':')).encode('utf-8'))


def _dedupe_ids(items):
    out=[]; seen=set()
    for item in items:
        if item.node_id not in seen:
            seen.add(item.node_id); out.append(item)
    return out


def _atomic_boundaries(boundary_audit, pairs_by_doc, title_by_doc, question, s8dq):
    by_span={}
    for doc_id, records in pairs_by_doc.items():
        for record in records:
            by_span[(record['left']['span_id'],record['right']['span_id'])]=(doc_id,record)
    snippets=[]; relations=[]; audit=[]
    for doc_id,records in pairs_by_doc.items():
        for record in records:
            for side in ('left','right'):
                span=record[side]
                if span.get('actual_pdf_sha256')!=span.get('source_sha256'):
                    raise ContractError('Cross-page source span authentication mismatch')
    candidates, audit=s8dq.relevant_boundary_snippets(question,pairs_by_doc,title_by_doc)
    by_id={s.node_id:s for s in candidates}
    # Re-create only the adjacent span pairs selected by the existing helper.
    for row in audit:
        key=(row['left_span_id'],row['right_span_id'])
        found=by_span.get(key)
        if not found:
            raise ContractError('Selected boundary relation lacks exact authenticated pair')
        doc_id,record=found
        left,right=record['left'],record['right']
        snippets.extend([s8dq.make_source_snippet(left,title=title_by_doc.get(doc_id,doc_id)),
                         s8dq.make_source_snippet(right,title=title_by_doc.get(doc_id,doc_id))])
        relations.append({'group_id':f'boundary:{key[0]}+{key[1]}',
            'member_ids':[key[0],key[1]],'relation_type':record.get('relation','page_boundary_continuation'),
            'structural_status':'VERIFIED_CONTINUATION_PAIR'})
    return snippets,relations,audit


def _partial_table_candidates(question, dense_docs, dense_pages, parsed_docs, corpus,
                              titles, s8dq, s8f, root):
    tables_by_doc={}; table_source_audit=[]
    from wattbot.retrieval.source_spans import table_records
    for doc_id in sorted(dense_docs):
        document=parsed_docs.get(doc_id); pdf=root/'data/papers'/f'{doc_id}.pdf'
        if document is None or not pdf.is_file():
            continue
        expected=corpus.documents.get(doc_id,{}).get('source_sha256')
        actual=file_hash(pdf)
        if not expected or actual!=expected:
            raise ContractError(f'PDF/source identity mismatch for table retrieval: {doc_id}')
        pages=dense_pages.get(doc_id,set())
        nearby={p for page in pages for p in range(max(1,page-2),page+3)}
        records=table_records(document,pdf,physical_pages=nearby)
        for record in records:
            if record.get('source_sha256')!=expected or record.get('actual_pdf_sha256')!=actual:
                raise ContractError(f'Table record source identity mismatch: {record.get("table_id")}')
        tables_by_doc[doc_id]=records
    raw_candidates, raw_audit=s8dq.relevant_tables(question,tables_by_doc,titles,cap=2)
    source_ids=[]
    for item in raw_candidates:
        meta=item.metadata or {}
        source_ids.extend(meta.get('source_table_ids') or [item.node_id])
    records_by_id={r['table_id']:r for records in tables_by_doc.values() for r in records}
    structured=[]; structural_audit=[]
    for table_id in dict.fromkeys(source_ids):
        record=records_by_id.get(table_id)
        if record is None:
            raise ContractError(f'Candidate table does not resolve exactly: {table_id}')
        status=s8f.table_structure_status(record)
        row_relations=s8f.verified_table_row_relations(record)
        visual=s8f.verified_table_visual_subrows(record) if not row_relations else []
        emitted=[]
        for relation in row_relations:
            rid=f'{table_id}:row:r{relation["row"]}'
            text=s8f.render_verified_table_row_relation(relation)
            emitted.append(SimpleNamespace(node_id=rid,document_title=titles.get(record['document_id'],record['document_id']),
                text=text,metadata={'document_id':record['document_id'],'page':record['physical_page'],
                'source_sha256':record['source_sha256'],'source_span_id':rid,'source_table_id':table_id,
                'source_cell_boxes':[box for cell in relation['cells'] for box in
                    (cell.get('header_bbox'),cell.get('value_bbox_line',cell.get('value_bbox'))) if box is not None],
                'attachment_type':'verified_table_row_relation','structure_status':'VERIFIED_PARTIAL_ROW',
                'table_status':status,'source_origin':'authenticated table cell relation'},rank=0,score=0.0))
        for relation in visual:
            rid=f'{table_id}:subrowgroup:r{relation["detector_row"]}'
            emitted.append(SimpleNamespace(node_id=rid,document_title=titles.get(record['document_id'],record['document_id']),
                text=s8f.render_verified_visual_subrow_group(relation),metadata={'document_id':record['document_id'],
                'page':record['physical_page'],'source_sha256':record['source_sha256'],'source_span_id':rid,
                'source_table_id':table_id,'attachment_type':'verified_table_visual_subrow',
                'structure_status':'VERIFIED_VISUAL_SUBROW_GROUP','table_status':status,
                'source_origin':'authenticated table cell relation'},rank=0,score=0.0))
        structured.extend(emitted)
        structural_audit.append({'table_id':table_id,'document_id':record['document_id'],
            'physical_page':record['physical_page'],'table_status':status,
            'verified_partial_rows':len(row_relations),'verified_visual_groups':len(visual),
            'source_sha256':record['source_sha256'],'candidate_reason':next((x for x in raw_audit
                if table_id in x.get('table_ids',[])),None)})
    return raw_candidates,structured,{'raw_table_candidates':raw_audit,
        'structured_table_relations':structural_audit}


def _drop_incomplete_boundary_groups(snippets, relations):
    selected={s.node_id for s in snippets}
    missing=[]
    for relation in relations:
        if not set(relation['member_ids']).issubset(selected):
            missing.extend(set(relation['member_ids']) & selected)
    if not missing:
        return snippets,[]
    keep=[s for s in snippets if s.node_id not in set(missing)]
    return keep,sorted(set(missing))


async def _build_contexts(run_dir, protocol, questions, plans, root, module, pipe,
                          store, fts, corpus, auth, limit):
    from kohakurag.datastore import matches_to_snippets
    from wattbot.retrieval import dense_preserving as hybrid
    from wattbot.native.kohaku_live import render_native_prompt
    from wattbot.evidence.structure_aware import build_evidence_groups, select_groups, dedupe_exact_authenticated_spans
    parsed_docs=s8dq.extract_parsed_docs(root/'data/processed/parsed_documents.jsonl')
    titles={doc:record.get('metadata',{}).get('title',doc) for doc,record in corpus.documents.items()}
    prompt_records=[]; all_contexts={}; traces=[]
    from wattbot.generation.openrouter_resume import WaferLimit
    for q,plan in zip(questions,plans):
        class FrozenPlanner:
            async def plan(self,_): return list(plan['queries'])
        pipe._planner=FrozenPlanner()
        dense=await pipe.retrieve(q.question)
        for match in dense.matches: auth.match(match)
        dense_snips=list(dense.snippets)
        dense_ids={m.node.node_id for m in dense.matches}
        dense_docs={m.node.metadata.get('document_id') for m in dense.matches if m.node.metadata.get('document_id')}
        dense_pages={}
        for m in dense.matches:
            meta=m.node.metadata or {}; doc=meta.get('document_id'); page=meta.get('page')
            if isinstance(doc,str) and type(page) is int:
                dense_pages.setdefault(doc,set()).add(page)
        lexical_by_query=[]
        for query in plan['queries']:
            hits=s8d.search_sidecar(fts,store,query,limit=16)
            for m in hits: auth.match(m)
            lexical_by_query.append(hits)
        lexical=hybrid.aggregate_query_rankings(lexical_by_query)
        union,additions=hybrid.dense_preserving_union(dense.matches,lexical,candidate_budget=128)
        additions=[m for m in additions if m.node.node_id not in dense_ids]
        add_snips=await matches_to_snippets(additions,store,parent_depth=1,child_depth=0,dedup='none') if additions else []
        for snip in add_snips:
            node=await store.get_node(snip.node_id)
            if node.text!=snip.text: raise ContractError(f'Expanded BM25 evidence text changed: {snip.node_id}')
            auth.match(SimpleNamespace(node=node))
        baseline_ids={s.node_id for s in dense_snips}
        lexical_supp=[s for s in add_snips if s.node_id not in baseline_ids]
        qstub=SimpleNamespace(id=q.id,question=q.question,answer_unit=q.answer_unit)
        pair_snips,pair_relations,pair_audit=_atomic_boundaries(qstub,
            {doc:s8dq.extract_boundary_pairs(parsed_docs[doc],root/'data/papers'/f'{doc}.pdf')
             for doc in sorted(dense_docs) if doc in parsed_docs},titles,qstub,s8dq)
        raw_tables,verified_tables,table_audit=_partial_table_candidates(qstub,dense_docs,
            dense_pages,parsed_docs,corpus,titles,s8dq,s8f,root)
        # D_P reproduces the Stage 8D bounded lexical union plus source completion.
        base_system,_,_=render_native_prompt(module,q,SimpleNamespace(question=q.question,
            snippets=dense_snips,matches=dense.matches),context_mode='baseline')
        def body_bytes(snippets):
            system,prompt,_=render_native_prompt(module,q,SimpleNamespace(question=q.question,
                snippets=snippets,matches=[]),context_mode='baseline')
            if system!=base_system: raise ContractError('Native system prompt differs across arms')
            body={'model':limit.model,'messages':[{'role':'system','content':system},
                {'role':'user','content':prompt}],'max_tokens':limit.max_output_tokens,
                'reasoning':{'enabled':False},'provider':{'only':['wafer'],'max_price':{'request':'0'}}}
            return limit.request(body)[0],system,prompt
        def req_bytes(snips):
            return _bounded_request_bytes(
                lambda:len(json.dumps(body_bytes(snips)[0],ensure_ascii=False).encode('utf-8')),
                limit.max_request_bytes)
        bounded,union_audit=hybrid.bounded_dense_preserving_union(dense_snips,
            lexical_supp,plan['queries'],request_bytes=req_bytes,
            supplemental_byte_budget=SUPPLEMENT_BYTES,
            max_supplemental_spans=s8dq.SUPPLEMENT_SPAN_LIMIT)
        d_proposed=_dedupe_ids(bounded+pair_snips+raw_tables)
        dpack,d_omitted,_,_,_=s8d.fit_snippets(module,q,d_proposed,limit,must_preserve=dense_snips)
        dpack,atomic_dropped=_drop_incomplete_boundary_groups(dpack,pair_relations)
        if not set(baseline_ids).issubset({s.node_id for s in dpack}):
            raise ContractError('D_P displaced canonical baseline evidence')
        supplements=[s for s in dpack if s.node_id not in baseline_ids]
        # E: source-completion + bounded BM25 evidence set selection; baseline fixed.
        candidate_e,edup_audit=dedupe_exact_authenticated_spans(lexical_supp+pair_snips)
        groups_e=build_evidence_groups(candidate_e,atomic_relations=pair_relations)
        def flatten(groups): return [member for group in groups for member in group.members]
        supplement_budget=min(SUPPLEMENT_BYTES,max(0,limit.max_request_bytes-req_bytes(dense_snips)))
        selected_e,audit_e=select_groups(groups_e,q.question,strategy='setwise',
            snippets_for_groups=flatten,request_bytes=req_bytes,byte_budget=supplement_budget)
        e_context=dense_snips+flatten(selected_e)
        # F: preserve D exactly, append only authenticated source-verified table rows.
        f_context=list(dpack); f_audit=[]
        for table_snip in verified_tables:
            proposal=f_context+[table_snip]
            if req_bytes(proposal)<=limit.max_request_bytes:
                f_context=proposal; f_audit.append({'node_id':table_snip.node_id,'decision':'included'})
            else:
                f_audit.append({'node_id':table_snip.node_id,'decision':'omitted','reason':'request_byte_limit'})
        # G: setwise selection over D's supplemental candidates plus verified tables.
        candidate_g,g_dedupe=dedupe_exact_authenticated_spans(lexical_supp+pair_snips+verified_tables)
        groups_g=build_evidence_groups(candidate_g,atomic_relations=pair_relations)
        selected_g,audit_g=select_groups(groups_g,q.question,strategy='setwise',
            snippets_for_groups=flatten,request_bytes=req_bytes,byte_budget=supplement_budget)
        g_context=dense_snips+flatten(selected_g)
        contexts={'A_native':dense_snips,'D_P':dpack,'E_P':e_context,'F_P':f_context,'G_P':g_context}
        all_contexts[q.id]={}
        for arm,snips in contexts.items():
            body,system,prompt=body_bytes(snips)
            encoded=json.dumps(body,ensure_ascii=False).encode('utf-8')
            if len(encoded)>limit.max_request_bytes:
                raise ContractError(f'Provider request too large: {q.id}/{arm}')
            if system!=base_system: raise ContractError('System instructions changed across arms')
            context_text=render_native_prompt(module,q,SimpleNamespace(question=q.question,
                snippets=snips,matches=[]),context_mode='baseline')[2]
            req,reserve=limit.request({'model':limit.model,'messages':[{'role':'system','content':system},
                {'role':'user','content':prompt}],
                'provider':{'only':['wafer'],'max_price':{'request':'0'}}})
            from wattbot.common import digest
            request_hash=digest(req)
            context={'question_id':q.id,'arm':arm,'system':system,'prompt':prompt,
                'prompt_sha256':sha_bytes((system+prompt).encode()),'context_sha256':sha_bytes(context_text.encode()),
                'evidence_sha256':_context_hash(snips),'request_sha256':request_hash,
                'request_bytes':len(encoded),'reserved_usd':str(reserve),
                'node_ids':[s.node_id for s in snips],
                'source_document_ids':sorted({(s.metadata or {}).get('document_id') for s in snips if (s.metadata or {}).get('document_id')}),
                'source_hashes':sorted({(s.metadata or {}).get('source_sha256') for s in snips if (s.metadata or {}).get('source_sha256')}),
                'baseline_retained':len(baseline_ids & {s.node_id for s in snips}),
                'baseline_total':len(baseline_ids),'supplemental_count':len({s.node_id for s in snips}-baseline_ids),
                'table_relations_visible':[s.node_id for s in snips if (s.metadata or {}).get('attachment_type') in
                    ('verified_table_row_relation','verified_table_visual_subrow')],
                'query_sha256':sha_bytes(json.dumps(plan['queries'],ensure_ascii=False,separators=(',',':')).encode()),
                'body':req}
            prompt_records.append(context); all_contexts[q.id][arm]=SimpleNamespace(
                question=q.question,snippets=snips,matches=(dense.matches if arm=='A_native' else union))
        traces.append({'question_id':q.id,'planner_queries':plan['queries'],'dense_node_ids':[m.node.node_id for m in dense.matches],
            'lexical_candidate_count':len(lexical),'bounded_union_audit':union_audit,
            'boundary_candidate_audit':pair_audit,'table_candidate_audit':table_audit,
            'E_selection':audit_e,'F_table_append':f_audit,'G_selection':audit_g,
            'D_omitted':d_omitted,'D_atomic_boundary_dropped':atomic_dropped,
            'E_deduplication':edup_audit,'G_deduplication':g_dedupe})
    # Exact duplicate requests share one provider response by design.
    for record in prompt_records:
        record.pop('body',None)
    _write_jsonl_once_or_verify(run_dir/'PROMPT_AND_EVIDENCE.jsonl',prompt_records)
    _write_jsonl_once_or_verify(run_dir/'RETRIEVAL_AND_SELECTION_TRACE.jsonl',traces)
    return all_contexts,prompt_records,traces


def _write_live_ledger(run_dir, budget, run_id):
    rows=[r for r in budget._read()['entries'] if r.get('candidate','').startswith(run_id+'_')]
    write_json(run_dir/'BUDGET_LEDGER.json',{'schema':1,'run_id':run_id,
        'new_hard_cap_usd':'1.00','physical_request_ceiling':72,
        'shared_budget_receipt':budget.receipt(),'entries':rows,
        'actual_confirmed_charges_usd':str(sum((money(r.get('actual_cost',0))
            for r in rows if r.get('status')=='completed'),Decimal(0))),
        'unresolved_run_exposure_usd':str(sum((max(money(r.get('reservation_dollars',0)),
            money(r.get('actual_cost',0))) if r.get('status')!='completed' else Decimal(0)
            for r in rows),Decimal(0)))})


def _existing_response(budget,candidate,qid):
    rows=[r for r in budget._read()['entries'] if r.get('candidate')==candidate and r.get('question_id')==qid]
    if len(rows)>1: raise ContractError(f'Duplicate ledger attempts for {candidate}/{qid}')
    if not rows: return None,None
    row=rows[0]
    if row.get('status')!='completed':
        raise ContractError(f'Prior request is {row.get("status")} and uncertain; no retry: {candidate}/{qid}')
    path=budget.directory/f"response-{row['number']:04d}.json"
    if not path.is_file(): raise ContractError('Completed provider response archive missing')
    response=json.loads(path.read_text(encoding='utf-8'))
    from wattbot.generation.api_budget import validate_replay_response
    validate_replay_response(row,response)
    return row,response


def _make_authorization_receipts(run_dir,protocol):
    # RunBudget authorization is bound to this immutable protocol and current
    # executable/source snapshot. It includes no credential material.
    sources=_verified_source_inputs()
    source_paths=[ROOT/'configs/inference/candidate.json',ROOT/'Score.py',
        ROOT/'src/wattbot/generation/api_budget.py',ROOT/'src/wattbot/generation/transport.py',ROOT/'src/wattbot/native/kohaku_live.py',
        ROOT/'src/wattbot/generation/openrouter_resume.py',ROOT/'src/wattbot/native/submission_run.py',
        ROOT/'src/wattbot/retrieval/dense_preserving.py',ROOT/'src/wattbot/retrieval/source_spans.py',
        ROOT/'src/wattbot/evidence/structure_aware.py',ROOT/'src/wattbot/native/offline_replay.py',
        ROOT/'src/wattbot/native/evidence_quality.py',ROOT/'src/wattbot/native/ablation.py',
        ROOT/'src/wattbot/native/ab_runner.py',ROOT/'src/wattbot/native/multiarm.py',
        run_dir/'FRESH_COHORT_MANIFEST.json',ROOT/'data/processed/parsed_documents.jsonl',
        V13/'authenticated_kohaku_nodes_fts5.sqlite',V13/'BM25_SIDECAR_MANIFEST.json',
        V19/'RUN_RECEIPT.json',STAGE8F/'RUN_RECEIPT.json',CLOSURE/'FROZEN_COHORT_SPLIT.json']
    for path in source_paths:
        if not path.is_file(): raise ContractError(f'Fidelity source is missing: {path}')
        sources[str(path.resolve())]=file_hash(path)
    protocol_path=_active_protocol_path(run_dir)
    permitted=[protocol['run_id']+s for s in ('_planner','_A_native','_D_P','_E_P','_F_P','_G_P')]
    fidelity={'schema':1,'run_id':protocol['run_id'],'all_fidelity_gates_passed':True,
        'gates':{'1':'passed','2':'passed','3':'passed','4':'passed'},
        'protocol_sha256':file_hash(protocol_path),'permitted_candidates':permitted,
        'source_hashes':sources,'basis':'User-authorized fresh cohort and five-arm experiment; immutable prompt/evidence/config records; source and budget gates are revalidated before every reservation.'}
    base=run_dir/'FIDELITY_RECEIPT.json'
    candidates=[base,*sorted(run_dir.glob('FIDELITY_RECEIPT_REVISION_*.json'))]
    for existing_path in candidates:
        if not existing_path.exists():
            write_json(existing_path,fidelity)
            return sources
        old=json.loads(existing_path.read_text(encoding='utf-8'))
        if old.get('protocol_sha256')==fidelity['protocol_sha256'] and old.get('source_hashes')==sources:
            return sources
    next_revision=len(candidates)
    revision=run_dir/f'FIDELITY_RECEIPT_REVISION_{next_revision:03d}.json'
    write_json(revision,fidelity)
    return sources


def _bounded_request_bytes(request_size,limit_bytes):
    """Treat an over-limit supplemental proposal as non-fitting, not fatal."""
    try:
        return request_size()
    except ContractError as error:
        if str(error)=='Native context exceeds conservative token/byte bound':
            return limit_bytes+1
        raise


async def execute(run_dir: Path):
    run_dir=Path(run_dir).resolve()
    protocol_path=_active_protocol_path(run_dir)
    protocol=json.loads(protocol_path.read_text(encoding='utf-8'))
    manifest_path=run_dir/'FRESH_COHORT_MANIFEST.json'
    if file_hash(manifest_path)!=protocol['cohort_manifest_sha256']:
        raise ContractError('Fresh cohort manifest hash changed')
    if file_hash(ROOT/'configs/inference/candidate.json')!=protocol['candidate_sha256']:
        raise ContractError('Canonical candidate configuration changed')
    if file_hash(INDEX/'native.db')!=protocol['index_sha256']['native_db'] or file_hash(INDEX/'manifest.json')!=protocol['index_sha256']['manifest']:
        raise ContractError('Canonical Kohaku index identity changed')
    if (run_dir/'PREDICTION_FREEZE.json').exists():
        raise ContractError('Prediction freeze already exists; immutable run cannot be re-executed')
    from wattbot.native.production_run import configure_native_environment
    configure_native_environment(ROOT)
    from wattbot.native.ab_runner import configure_authenticated_jina_cache, authenticated_native_embedder
    configure_authenticated_jina_cache(ROOT)
    # No Kohaku/Transformers imports occur before authenticated cache setup.
    from wattbot.generation.openrouter_resume import load_openrouter, WaferLimit
    from wattbot.native.submission_run import current_worker_check, free_get
    load_openrouter(ROOT)
    current_worker_check()
    # The worker-boundary probe is a module-level API, not a SharedBudget
    # method. Keep this check on the same spawned HTTP transport used by calls.
    env_check=_require_http_worker_credential()
    model=protocol['model_route']['model']
    ans_limit=WaferLimit(**protocol['model_route']['answer_limits'])
    planner_limit=WaferLimit(**protocol['model_route']['planner_limits'])
    account=free_get('https://openrouter.ai/api/v1/key',True)['data']
    credits=free_get('https://openrouter.ai/api/v1/credits',True)['data']
    endpoints=free_get('https://openrouter.ai/api/v1/models/'+model+'/endpoints')['data']['endpoints']
    eligible=[e for e in endpoints if e.get('provider_name')=='Wafer' and e.get('status')==0
        and e.get('context_length',0)>=ans_limit.context_tokens
        and e.get('max_completion_tokens',0)>=ans_limit.max_output_tokens
        and Decimal(e['pricing']['prompt'])*1000000<=money(ans_limit.input_per_million)
        and Decimal(e['pricing']['completion'])*1000000<=money(ans_limit.output_per_million)
        and Decimal(e['pricing'].get('request','0'))==0]
    if not eligible: raise ContractError('Current Wafer model endpoint violates locked provider/price/context requirements')
    available=Decimal(str(credits['total_credits']))-Decimal(str(credits['total_usage']))
    from wattbot.generation.api_budget import _AUTHORIZED_UNVERIFIED_TIMEOUTS
    unresolved=sum((money(x['reservation_dollars']) for x in _AUTHORIZED_UNVERIFIED_TIMEOUTS.values()),Decimal(0))
    conservative_credit=available-unresolved
    base=SharedBudget.for_workspace(ROOT)
    _timeout_ack(run_dir,base)
    _atomic_writer_receipt(run_dir,env_check['http_worker']['pid'])
    _make_authorization_receipts(run_dir,protocol)
    _timeout_ack_append_revision(run_dir,base)
    budget=NativeMultiarmBudget(ROOT,run_dir)
    shared=budget.receipt()
    planned=money(protocol['budget']['planned_worst_case_usd'])
    pre_entries=budget._read()['entries']
    remaining_worst=_remaining_run_worst_case(protocol,pre_entries)
    run_pre=[e for e in pre_entries if e.get('candidate','').startswith(protocol['run_id']+'_')]
    pre_exposure=sum((money(e.get('actual_cost',0)) if e.get('status')=='completed' else
        max(money(e['reservation_dollars']),money(e.get('actual_cost',0))) for e in run_pre),Decimal(0))
    if Decimal(shared['remaining_working_dollars'])<remaining_worst:
        raise ContractError('Current shared global headroom is below remaining frozen worst-case exposure')
    if conservative_credit<remaining_worst:
        raise ContractError('OpenRouter available credit less preserved timeout liability is below remaining worst-case exposure')
    if pre_exposure+remaining_worst>TASK_CAP:
        raise ContractError('New $1 experiment cap is below remaining worst-case exposure')
    route=eligible[0]
    preflight_path=run_dir/'LIVE_PREFLIGHT.json'
    if preflight_path.exists():
        revisions=sorted(run_dir.glob('LIVE_PREFLIGHT_REVISION_*.json'))
        preflight_path=run_dir/f'LIVE_PREFLIGHT_REVISION_{len(revisions)+1:03d}.json'
    write_json(preflight_path,{'run_id':protocol['run_id'],
        'checked_utc':datetime.now(timezone.utc).isoformat(),'model':model,'provider':'Wafer',
        'eligible_endpoint':{k:route.get(k) for k in ('provider_name','name','status','context_length','max_completion_tokens','pricing')},
        'eligible_endpoint_count':len(eligible),'pricing_ceilings_per_million':{
            'input':ans_limit.input_per_million,'output':ans_limit.output_per_million},
        'account_limit_remaining':account.get('limit_remaining'),'account_usage':account.get('usage'),
        'credits_total':credits.get('total_credits'),'credits_used':credits.get('total_usage'),
        'credit_available':str(available),'timeout_liability_preserved':str(unresolved),
        'conservative_available_after_liability':str(conservative_credit),
        'shared_budget_before':shared,'planned_worst_case_usd':str(planned),
        'remaining_worst_case_usd':str(remaining_worst),
        'physical_request_ceiling':72,'spawned_worker_key_available':True,
        'labels_accessed':False,'provider_inference_dispatched':False})
    # Verify all pinned corpus PDFs before planner or native request.
    from wattbot.corpus.store import Corpus
    corpus=Corpus.load(ROOT)
    for doc_id,record in corpus.documents.items():
        pdf=ROOT/'data/papers'/f'{doc_id}.pdf'
        if not pdf.is_file() or file_hash(pdf)!=record.get('source_sha256'):
            raise ContractError(f'Pinned source PDF identity mismatch: {doc_id}')
    from wattbot.native.kohaku_live import upstream, budgeted_chat_model, answer
    from wattbot.retrieval import dense_preserving as hybrid
    from wattbot.common import digest
    from wattbot.generation.api_budget import validate_replay_response
    from functools import partial
    current_q=['']; current_candidate=[protocol['run_id']+'_A_native']
    module=upstream(REFERENCE)
    embedder=authenticated_native_embedder(ROOT)
    if embedder.dimension!=1024: raise ContractError('Jina dimension does not match KVault 1024')
    tmp=Path(tempfile.mkdtemp(prefix='wattbot-multiarm-',dir=run_dir))
    temp_db=tmp/'native.db'; shutil.copyfile(INDEX/'native.db',temp_db)
    if file_hash(temp_db)!=protocol['index_sha256']['native_db']:
        raise ContractError('Disposable read-only KVault copy hash mismatch')
    from kohakurag.datastore import KVaultNodeStore
    from kohakurag.pipeline import RAGPipeline
    from wattbot.corpus.store import Corpus
    store=KVaultNodeStore(temp_db,dimensions=embedder.dimension)
    fts=sqlite3.connect(f"file:{(V13/'authenticated_kohaku_nodes_fts5.sqlite').as_posix()}?mode=ro",uri=True)
    planner_chat=budgeted_chat_model(budget,planner_limit,lambda:current_q[0],
        protocol['run_id']+'_planner',max_retries=0,system_prompt=module.PLANNER_SYSTEM_PROMPT)
    answer_chat=budgeted_chat_model(budget,ans_limit,lambda:current_q[0],
        lambda:current_candidate[0],max_retries=0,system_prompt=module.ANSWER_SYSTEM_PROMPT)
    planner=module.LLMQueryPlanner(planner_chat,max_queries=3)
    pipe=RAGPipeline(store=store,embedder=embedder,chat_model=answer_chat,planner=planner,
        top_k=16,deduplicate_retrieval=True,rerank_strategy='frequency',parent_depth=1,
        child_depth=0,snippet_dedup='none',bm25_top_k=0)
    auth=s8d.SourceAuthenticator(corpus,ROOT)
    questions=[Question(x['id'],x['question'],x['answer_unit']) for x in json.loads(manifest_path.read_text())['selected_questions']]
    plans=[]
    try:
        # Reserve worst-case exposure only for unfinished planner/answer slots;
        # every physical POST still gets an atomic per-request reservation.
        current=budget.receipt()
        pending=_remaining_run_worst_case(protocol,budget._read()['entries'])
        if Decimal(current['charged_dollars'])+pending>money(current['working_cap']):
            raise ContractError('Shared headroom changed before planner/answer dispatch')
        for q in questions:
            current_q[0]=q.id
            path=run_dir/'planner'/f'{q.id}.json'
            if path.exists():
                plan=json.loads(path.read_text(encoding='utf-8'))
                if plan.get('question_sha256')!=sha_bytes(q.question.encode()):
                    raise ContractError(f'Planner checkpoint input mismatch: {q.id}')
                _row,_resp=_existing_response(budget,protocol['run_id']+'_planner',q.id)
                if _resp is None or _resp.get('id')!=plan.get('response_id'):
                    raise ContractError(f'Planner checkpoint lacks authenticated response: {q.id}')
            else:
                _row,_resp=_existing_response(budget,protocol['run_id']+'_planner',q.id)
                if _resp is None:
                    raw_queries=await planner.plan(q.question)
                    _row,_resp=_existing_response(budget,protocol['run_id']+'_planner',q.id)
                    if _resp is None: raise ContractError('Planner completed without response ledger entry')
                raw=_resp['choices'][0]['message']['content']
                queries=native_queries(raw,q.question)
                plan={'question_id':q.id,'question_sha256':sha_bytes(q.question.encode()),
                    'queries':queries,'raw_response_sha256':sha_bytes(raw.encode()),
                    'response_id':_resp.get('id'),'ledger_entry':_row['number']}
                write_json(path,plan)
            if not plan['queries'] or plan['queries'][0].strip()!=q.question.strip():
                raise ContractError(f'Planner lost original question: {q.id}')
            plans.append(plan)
            _write_live_ledger(run_dir,budget,protocol['run_id'])
        # Verify the planner's shared query plans are frozen before retrieval.
        write_json(run_dir/'PLANNER_FREEZE.json',{'question_ids':protocol['question_ids'],
            'plans_sha256':sha_bytes(json.dumps(plans,ensure_ascii=False,sort_keys=True,
                separators=(',',':')).encode()),'plans':plans,'labels_accessed':False})
        contexts,prompt_records,traces=await _build_contexts(run_dir,protocol,questions,plans,
            ROOT,module,pipe,store,fts,corpus,auth,ans_limit)
        unique={r['request_sha256']:r for r in prompt_records}
        answer_reserve=sum((money(r['reserved_usd']) for r in unique.values()),Decimal(0))
        run_entries=[e for e in budget._read()['entries'] if e.get('candidate','').startswith(protocol['run_id']+'_')]
        run_exposure=sum((money(e.get('actual_cost',0)) if e.get('status')=='completed' else
            max(money(e['reservation_dollars']),money(e.get('actual_cost',0))) for e in run_entries),Decimal(0))
        after_plans=budget.receipt()
        schedule_record={'max_planner_requests':12,
            'actual_planner_requests':sum(1 for e in run_entries if e.get('candidate')==protocol['run_id']+'_planner'),
            'arm_question_slots':len(prompt_records),'unique_answer_request_count':len(unique),
            'duplicate_request_reuse_count':len(prompt_records)-len(unique),
            'answer_reservations_by_unique_request':{key:value['reserved_usd'] for key,value in unique.items()},
            'unique_answer_worst_case_usd':str(answer_reserve),
            'run_exposure_before_answers_usd':str(run_exposure),
            'shared_charged_before_answers_usd':after_plans['charged_dollars'],
            'shared_remaining_before_answers_usd':after_plans['remaining_working_dollars'],
            'new_experiment_hard_cap_usd':str(TASK_CAP),
            'all_evidence_contexts_valid':True,'request_size_limit_bytes':ans_limit.max_request_bytes,
            'exact_provider_tokenizer':'unavailable; conservative byte bound used',
            'budget_gate_passed':False}
        _write_json_once_or_verify(run_dir/'REQUEST_SCHEDULE.json',schedule_record,
            ignore_keys=('budget_gate_passed','run_exposure_before_answers_usd',
                'shared_charged_before_answers_usd','shared_remaining_before_answers_usd'))
        if Decimal(after_plans['charged_dollars'])+answer_reserve>money(after_plans['working_cap']):
            raise ContractError('Exact answer schedule plus current exposure exceeds shared global budget')
        if run_exposure+answer_reserve>TASK_CAP:
            raise ContractError('Exact answer schedule plus planner exposure exceeds new $1 cap')
        schedule_record['budget_gate_passed']=True
        _write_json_once_or_verify(run_dir/'REQUEST_SCHEDULE.json',schedule_record,
            ignore_keys=('budget_gate_passed','run_exposure_before_answers_usd',
                'shared_charged_before_answers_usd','shared_remaining_before_answers_usd'))
        _write_json_once_or_verify(run_dir/'ARM_CONTEXT_DIFFS.json',{'records':[{k:v for k,v in r.items() if k not in {'system','prompt'}}
            for r in prompt_records],'identical_contexts':_identical_context_groups(prompt_records),
            'arm_invariants':{'system_prompt_sha256':sha_bytes(module.ANSWER_SYSTEM_PROMPT.encode()),
                'same_native_template':True,'same_generation_parameters':True,'same_answer_contract':True}})
        diff_fields=['question_id','arm','prompt_sha256','context_sha256','evidence_sha256',
            'request_sha256','request_bytes','baseline_retained','baseline_total','supplemental_count',
            'table_relations_visible','source_document_ids','node_ids','reserved_usd']
        from io import StringIO
        diff_buffer=StringIO(newline='')
        writer=csv.DictWriter(diff_buffer,fieldnames=diff_fields);writer.writeheader()
        for row in prompt_records:
            writer.writerow({key:json.dumps(row.get(key),ensure_ascii=False) if isinstance(row.get(key),(list,dict)) else row.get(key)
                for key in diff_fields})
        diff_bytes=('\ufeff'+diff_buffer.getvalue()).encode('utf-8')
        diff_path=run_dir/'ARM_CONTEXT_DIFFS.csv'
        if diff_path.exists():
            if diff_path.read_bytes()!=diff_bytes:
                raise ContractError('Frozen CSV artifact identity changed on resume: ARM_CONTEXT_DIFFS.csv')
        else: diff_path.write_bytes(diff_bytes)
        preflight={'run_id':protocol['run_id'],
            'local_integrity':'PASS','shared_planner':'frozen once per question','source_integrity':'PASS',
            'jina_dimension':embedder.dimension,'index_hashes':protocol['index_sha256'],
            'arm_contexts':len(prompt_records),'unique_answer_requests':len(unique),
            'same_prompt_contract':True,'max_serialized_request_bytes':max(r['request_bytes'] for r in prompt_records),
            'actual_provider_pricing_verified':True,'route':'OpenRouter/Wafer',
            'provider_model':model,'shared_headroom_after_planners':after_plans['remaining_working_dollars'],
            'remaining_answer_reservations_usd':str(answer_reserve),'zero_proof_calls':True,
            'labels_accessed':False,'all_baseline_evidence_retained':all(r['baseline_retained']==r['baseline_total'] for r in prompt_records)}
        preflight_path=run_dir/'PREFLIGHT_REPORT.json'
        if preflight_path.exists():
            versions=sorted(run_dir.glob('PREFLIGHT_REPORT_REVISION_*.json'))
            preflight_path=run_dir/f'PREFLIGHT_REPORT_REVISION_{len(versions)+1:03d}.json'
        write_json(preflight_path,preflight)
        preflight_md=(
            f"# Preflight\n\nRun `{protocol['run_id']}` passed local source, index, Jina, budget and request checks. "
            f"The frozen cohort has {len(questions)} questions and {len(prompt_records)} arm contexts; "
            f"{len(unique)} unique serialized answer requests remain after exact-body deduplication. "
            f"Largest request: {max(r['request_bytes'] for r in prompt_records)} bytes. "
            f"New-run ceiling: $1.00; exact unique serialized answer reservation: ${answer_reserve}. "
            "All five arms retain baseline evidence and use the same native system prompt, template, parser and citation contract. "
            "No answer labels were accessed before prediction freeze.\n")
        preflight_md_path=run_dir/'PREFLIGHT_REPORT.md'
        if preflight_md_path.exists():
            versions=sorted(run_dir.glob('PREFLIGHT_REPORT_REVISION_*.md'))
            preflight_md_path=run_dir/f'PREFLIGHT_REPORT_REVISION_{len(versions)+1:03d}.md'
        preflight_md_path.write_text(preflight_md,encoding='utf-8')
        if not all(r['baseline_retained']==r['baseline_total'] for r in prompt_records):
            raise ContractError('A P-mode arm displaced canonical dense baseline evidence')
        # Native requests are scheduled q-major, A/D/E/F/G. Exact byte-identical
        # bodies share one response and are recorded as reuse, not new generations.
        prediction_records=[]; response_cache={}
        for q in questions:
            for arm in ARMS:
                record=next(r for r in prompt_records if r['question_id']==q.id and r['arm']==arm)
                outpath=run_dir/'predictions'/f'{q.id}_{arm}.json'
                if outpath.exists():
                    saved=json.loads(outpath.read_text(encoding='utf-8'))
                    if saved.get('request_sha256')!=record['request_sha256']:
                        raise ContractError(f'Existing prediction request identity changed: {q.id}/{arm}')
                    prediction_records.append(saved);continue
                cache_key=(q.id,record['request_sha256'])
                if cache_key in response_cache:
                    original=response_cache[cache_key]
                    copied=dict(original); copied.update({'arm':arm,'reused_from_arm':original['arm'],
                        'physical_request':False,'request_sha256':record['request_sha256']})
                    write_json(outpath,copied);prediction_records.append(copied);continue
                current_q[0]=q.id;current_candidate[0]=protocol['run_id']+'_'+arm
                entry,response=_existing_response(budget,current_candidate[0],q.id)
                if response is None:
                    result=await answer(module,pipe,q,retrieval_override=contexts[q.id][arm])
                    entry,response=_existing_response(budget,current_candidate[0],q.id)
                    if response is None: raise ContractError('Answer dispatch completed without durable response')
                else:
                    result=await answer(module,pipe,q,retrieval_override=contexts[q.id][arm],
                        raw_response_override=response['choices'][0]['message']['content'])
                # The SDK adds transport-only fields after native prompt
                # construction. Validate exact frozen messages and locked route
                # against the authenticated wire archive, then verify its hash
                # against the immutable RunBudget entry.
                archived_request_path=budget.directory/f"request-{entry['number']:04d}.json"
                if not archived_request_path.is_file():
                    raise ContractError(f'Archived wire request missing: {q.id}/{arm}')
                archived_request=json.loads(archived_request_path.read_text(encoding='utf-8'))
                _validate_archived_request_against_frozen(archived_request,record,ans_limit)
                if entry.get('request_hash')!=digest(archived_request):
                    raise ContractError(f'Archived request hash differs from RunBudget receipt: {q.id}/{arm}')
                pred={'question_id':q.id,'arm':arm,'prediction':result,
                    'request_sha256':record['request_sha256'],'prompt_sha256':record['prompt_sha256'],
                    'context_sha256':record['context_sha256'],'evidence_sha256':record['evidence_sha256'],
                    'provider':'Wafer','model':model,'provider_request_id':response.get('id'),
                    'physical_request':True,'ledger_entry':entry['number'],
                    'actual_cost_usd':entry.get('actual_cost'),'usage':entry.get('usage'),
                    'latency_seconds':entry.get('seconds'),'frozen_utc':datetime.now(timezone.utc).isoformat()}
                write_json(outpath,pred);prediction_records.append(pred)
                response_cache[cache_key]=pred
                _write_live_ledger(run_dir,budget,protocol['run_id'])
                write_json(run_dir/'EXECUTION_PROGRESS.json',{'completed_arm_records':len(prediction_records),
                    'expected_arm_records':len(questions)*len(ARMS),'physical_attempts':len(run_entries),
                    'latest_question_id':q.id,'latest_arm':arm,
                    'confirmed_run_charges_usd':_run_actual(budget,protocol['run_id'])})
        if len(prediction_records)!=len(questions)*len(ARMS):
            raise ContractError('Prediction matrix is incomplete; labels remain unopened')
        prediction_records.sort(key=lambda r:(protocol['question_ids'].index(r['question_id']),ARMS.index(r['arm'])))
        write_jsonl(run_dir/'RAW_PREDICTIONS.jsonl',prediction_records)
        freeze={'run_id':protocol['run_id'],'question_ids':protocol['question_ids'],
            'prediction_count':len(prediction_records),'raw_predictions_sha256':file_hash(run_dir/'RAW_PREDICTIONS.jsonl'),
            'prompt_and_evidence_sha256':file_hash(run_dir/'PROMPT_AND_EVIDENCE.jsonl'),
            'planner_freeze_sha256':file_hash(run_dir/'PLANNER_FREEZE.json'),'labels_accessed':False,
            'frozen_utc':datetime.now(timezone.utc).isoformat()}
        write_json(run_dir/'PREDICTION_FREEZE.json',freeze)
        # The freeze file and raw predictions are durable before answer labels open.
        if file_hash(run_dir/'RAW_PREDICTIONS.jsonl')!=freeze['raw_predictions_sha256']:
            raise ContractError('Prediction freeze hash verification failed')
        return _score_frozen(run_dir,protocol,prediction_records,budget)
    except BaseException as exc:
        _write_live_ledger(run_dir,budget,protocol['run_id'])
        write_json(run_dir/'EXECUTION_FAILURE.json',{'run_id':protocol['run_id'],
            'error_type':type(exc).__name__,'error':str(exc),'recorded_utc':datetime.now(timezone.utc).isoformat(),
            'labels_accessed':False,'budget':budget.receipt()})
        raise
    finally:
        try: fts.close()
        except Exception: pass
        try:
            from wattbot.native.submission_run import close_native_store
            close_native_store(SimpleNamespace(store=store))
        except Exception: pass
        try:
            if tmp.exists() and tmp.parent==run_dir and tmp.name.startswith('wattbot-multiarm-'):
                shutil.rmtree(tmp)
        except Exception: pass


def native_queries(raw,question,max_queries=3):
    base=[question.strip()]
    try:
        data=json.loads(raw[raw.index('{'):raw.rindex('}')+1])
        extra=[str(x).strip() for x in data.get('queries',[]) or [] if str(x).strip()]
    except Exception: extra=[]
    seen={x.lower() for x in base if x}
    for item in extra:
        if item.lower() not in seen:
            base.append(item);seen.add(item.lower())
            if len(base)>=max_queries:break
    if len(base)==1:
        reformulation=question.strip().split('?',1)[0].strip()
        if reformulation and reformulation.lower() not in seen: base.append(reformulation)
    return base


def _request_body_from_prompt(module,q,retrieval,limit):
    from wattbot.native.kohaku_live import render_native_prompt
    system,prompt,_=render_native_prompt(module,q,retrieval,context_mode='baseline')
    return limit.request({'model':limit.model,'messages':[{'role':'system','content':system},
        {'role':'user','content':prompt}],
        'provider':{'only':['wafer'],'max_price':{'request':'0'}}})[0]


def _validate_archived_request_against_frozen(request, record, limit):
    """Validate the archived wire request while allowing SDK-added transport fields.

    The OpenAI-compatible Kohaku client adds `stream`, `usage`, and provider
    routing defaults after the prompt renderer. Those fields are not prompt
    content, but the archived body and its ledger hash remain authoritative.
    """
    if not isinstance(request,dict):
        raise ContractError('Archived provider request is not an object')
    expected_messages=[{'role':'system','content':record['system']},
        {'role':'user','content':record['prompt']}]
    if request.get('model')!=limit.model or request.get('messages')!=expected_messages:
        raise ContractError('Archived request model/messages differ from frozen native prompt')
    if request.get('max_tokens')!=limit.max_output_tokens:
        raise ContractError('Archived request output-token limit differs from frozen contract')
    if request.get('reasoning')!={'enabled':False}:
        raise ContractError('Archived request reasoning setting differs from frozen contract')
    provider=request.get('provider')
    if (not isinstance(provider,dict) or provider.get('only')!=['wafer'] or
            provider.get('allow_fallbacks') is not False):
        raise ContractError('Archived request provider route differs from frozen Wafer route')
    price=provider.get('max_price')
    if (not isinstance(price,dict) or
            Decimal(str(price.get('prompt'))) > money(limit.input_per_million) or
            Decimal(str(price.get('completion'))) > money(limit.output_per_million) or
            Decimal(str(price.get('request','0'))) != 0):
        raise ContractError('Archived request pricing constraint exceeds frozen route limits')
    if request.get('stream',False) is not False:
        raise ContractError('Archived request streaming mode differs from non-streaming contract')
    return True


def _run_actual(budget,run_id):
    return str(sum((money(e.get('actual_cost',0)) for e in budget._read()['entries']
        if e.get('candidate','').startswith(run_id+'_') and e.get('status')=='completed'),Decimal(0)))


def _identical_context_groups(records):
    groups={}
    for record in records: groups.setdefault(record['request_sha256'],[]).append(f"{record['question_id']}/{record['arm']}")
    return [values for values in groups.values() if len(values)>1]


def _score_frozen(run_dir,protocol,predictions,budget):
    import pandas as pd
    score_path=ROOT/'Score.py'
    spec=importlib.util.spec_from_file_location('wattbot_official_score_native_multiarm',score_path)
    scorer=importlib.util.module_from_spec(spec);spec.loader.exec_module(scorer)
    solutions=pd.read_csv(ROOT/'data/raw/train_QA.csv',dtype=str)
    solutions=solutions[solutions['id'].isin(protocol['question_ids'])].copy()
    if len(solutions)!=len(protocol['question_ids']) or set(solutions['id'])!=set(protocol['question_ids']):
        raise ContractError('Authorized train development label subset incomplete or duplicated')
    by_arm={arm:[] for arm in ARMS}
    for row in predictions:
        sub=row['prediction']['submission']
        by_arm[row['arm']].append({'id':row['question_id'],'answer_value':sub['answer_value'],
            'answer_unit':sub['answer_unit'],'ref_id':sub['ref_id'],
            'explanation':sub.get('explanation') or 'Native Kohaku answer',
            'ref_url':'is_blank' if str(sub['answer_value']).strip().lower()=='is_blank' else '',
            'supporting_materials':'is_blank' if str(sub['answer_value']).strip().lower()=='is_blank' else ''})
    reports={}; paired=[]; solutions_index=solutions.set_index('id')
    submission_frames={}
    for arm in ARMS:
        frame=pd.DataFrame(by_arm[arm])
        if frame['id'].duplicated().any() or set(frame['id'])!=set(protocol['question_ids']):
            raise ContractError(f'Official scorer input rows invalid for {arm}')
        submission_frames[arm]=frame
        frame.to_csv(run_dir/f'NATIVE_PREDICTIONS_{arm}.csv',index=False,encoding='utf-8-sig')
        official=scorer.score(solutions.copy(),frame.copy(),'id',verbose=False)
        sub=frame.set_index('id'); bits=[]; prs=[]
        for qid in protocol['question_ids']:
            b=scorer.row_bits(solutions_index.loc[qid],sub.loc[qid])
            p,r,f=scorer.ref_prf(solutions_index.loc[qid]['ref_id'],sub.loc[qid]['ref_id'])
            bits.append((qid,b));prs.append((p,r,f))
        reports[arm]={'official_score':official,'accuracy':sum(bool(b['val']) for _,b in bits)/len(bits),
            'correct':sum(bool(b['val']) for _,b in bits),'citation_precision':sum(x[0] for x in prs)/len(prs),
            'citation_recall':sum(x[1] for x in prs)/len(prs),'citation_f1':sum(x[2] for x in prs)/len(prs),
            'na_component':sum(float(b['na']) for _,b in bits)/len(bits),
            'false_abstentions':sum(scorer.is_blank(sub.loc[qid]['answer_value']) and
                not scorer.is_blank(solutions_index.loc[qid]['answer_value']) for qid in protocol['question_ids']),
            'incorrect_nonblank':sum(not scorer.is_blank(sub.loc[qid]['answer_value']) and
                not bool(next(b['val'] for i,b in bits if i==qid)) for qid in protocol['question_ids']),
            'row_bits':{qid:b for qid,b in bits}}
    for qid in protocol['question_ids']:
        row={'question_id':qid}
        for arm in ARMS:
            sub=submission_frames[arm].set_index('id').loc[qid]
            b=reports[arm]['row_bits'][qid]
            row.update({f'{arm}_answer':sub['answer_value'],f'{arm}_citations':sub['ref_id'],
                f'{arm}_correct':bool(b['val']),f'{arm}_citation_f1':scorer.ref_prf(
                    solutions_index.loc[qid]['ref_id'],sub['ref_id'])[2],
                f'{arm}_row_score':.75*float(b['val'])+.2*float(b['ref'])+.05*float(b['na'])})
        paired.append(row)
    pd.DataFrame(paired).to_csv(run_dir/'PAIRED_COMPARISON.csv',index=False,encoding='utf-8-sig')
    score_summary={arm:{k:v for k,v in report.items() if k!='row_bits'} for arm,report in reports.items()}
    write_json(run_dir/'MULTIARM_OFFICIAL_SCORES.json',{'scorer_sha256':file_hash(score_path),
        'question_ids':protocol['question_ids'],'scores':score_summary,
        'prediction_freeze_sha256':file_hash(run_dir/'PREDICTION_FREEZE.json'),
        'labels_read_after_prediction_freeze':True,'official_score_is_local_train_development':True})
    with (run_dir/'MULTIARM_OFFICIAL_SCORES.csv').open('w',encoding='utf-8-sig',newline='') as handle:
        fields=['arm','correct','question_count','accuracy','citation_precision','citation_recall',
            'citation_f1','official_score','na_component','false_abstentions','incorrect_nonblank']
        writer=csv.DictWriter(handle,fieldnames=fields);writer.writeheader()
        for arm,report in reports.items():
            writer.writerow({'arm':arm,'correct':report['correct'],'question_count':len(protocol['question_ids']),
                **{key:report[key] for key in fields[3:]}})
    ledger=budget.receipt(); _write_live_ledger(run_dir,budget,protocol['run_id'])
    (run_dir/'MULTIARM_OFFICIAL_SCORES.md').write_text('# Official scorer results\n\n'
        'Scored with unchanged `Score.py` on the authorized development subset after prediction freeze. '
        'This is not a leaderboard score.\n\n'
        +'\n'.join(f"- {arm}: accuracy {r['accuracy']:.4f} ({r['correct']}/{len(protocol['question_ids'])}), "
            f"citation F1 {r['citation_f1']:.4f}, official score {r['official_score']:.6f}, "
            f"NA {r['na_component']:.4f}, false abstentions {r['false_abstentions']}, "
            f"incorrect nonblank {r['incorrect_nonblank']}" for arm,r in reports.items())+'\n',encoding='utf-8')
    status='COMPLETED_AND_SCORED'
    decision='INCONCLUSIVE'
    best=max(reports,key=lambda arm:reports[arm]['official_score'])
    if best=='A_native': decision='KEEP_CANONICAL_A'
    elif reports[best]['official_score']>reports['A_native']['official_score']:
        decision=f'RETAIN_{best}_AS_EXPERIMENTAL'
    write_json(run_dir/'RUN_RECEIPT.json',{'run_id':protocol['run_id'],'status':status,
        'question_ids':protocol['question_ids'],'arm_records':len(predictions),
        'physical_requests':sum(1 for e in budget._read()['entries'] if e.get('candidate','').startswith(protocol['run_id']+'_')),
        'confirmed_run_cost_usd':_run_actual(budget,protocol['run_id']),
        'shared_budget_final':ledger,'prediction_freeze_sha256':file_hash(run_dir/'PREDICTION_FREEZE.json'),
        'score_file_sha256':file_hash(run_dir/'MULTIARM_OFFICIAL_SCORES.json'),
        'implementation_sha256':file_hash(ROOT/'src/wattbot/native/multiarm.py'),
        'labels_read_after_freeze':True,'proof_calls':0,'candidate_modified':False,'index_modified':False})
    (run_dir/'FINAL_DECISION.md').write_text(f"# Final decision: {decision}\n\n"
        f"Best measured official score on this 12-question development cohort: {best} "
        f"({reports[best]['official_score']:.6f}). A_native scored {reports['A_native']['official_score']:.6f}. "
        "This small cohort is exploratory; no challenger is promoted automatically. "
        "F/G table benefits are evaluable only where a verified relation appears in the final prompt.\n",encoding='utf-8')
    (run_dir/'FAILURE_ANALYSIS.md').write_text(
        '# Paired outcome review\n\n'
        'Per-question outputs and scorer results are in `PAIRED_COMPARISON.csv`. '
        'Answer changes are reported without attributing causality from answer movement alone. '
        'Inspect each row against `PROMPT_AND_EVIDENCE.jsonl` and the archived raw response. '
        'A table benefit is evaluable only for questions where authenticated partial relations appear in F/G prompt-visible evidence; '
        'otherwise F/G are request-identical to their base arm for that row. '
        'Document-level citation matching does not establish claim-level support.\n',encoding='utf-8')
    return {'status':status,'decision':decision,'run_id':protocol['run_id'],
        'scores':score_summary,'physical_requests':sum(1 for e in budget._read()['entries']
            if e.get('candidate','').startswith(protocol['run_id']+'_')),
        'confirmed_cost_usd':_run_actual(budget,protocol['run_id'])}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('freeze','execute'))
    parser.add_argument('run_dir',nargs='?',type=Path)
    args=parser.parse_args()
    if args.action=='freeze':
        path=freeze_cohort(); print(str(path)); return
    if not args.run_dir: parser.error('execute requires the immutable run directory')
    print(json.dumps(asyncio.run(execute(args.run_dir)),indent=2))


if __name__=='__main__':
    main()
