"""Sharded full-submission runner for the production candidate_v2 profile.

  python -m repro.cp_runtime.submission prepare --out DIR --shards K
  python -m repro.cp_runtime.submission run-shard --out DIR --shard I --budget-usd B [--gpu N]   (paid)
  python -m repro.cp_runtime.submission status --out DIR
  python -m repro.cp_runtime.submission export --out DIR

Safety model
- Every shard has its OWN run directory, ledger and checkpoint (no shared ledger/checkpoint between processes). Shard i's ledger is
  created with cap = B/K + one maximum reservation and floor 0, so the sum of committed spend over all shards can never exceed B.
- One fresh ``wattbot cp run`` process per question (runner constraint). Completed questions are skipped (checkpoint), and a
  completed paid call is never repeated (ledger + response cache identity).
- No automatic paid retry: on the first failure the shard stops. An uncertain reservation blocks further calls in that shard's
  ledger by design; rerun the remaining ids in a fresh shard directory with ``--resume-into`` (see ``status``).
- The API key is loaded with the existing loader and passed only through the child environment; it is never printed or written.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
import time
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TEST_CSV = ROOT / 'data/raw/test_Q.csv'
RAFR_SEED = ROOT / 'outputs/research/stage18_rafr_reconciliation_20261127/v6_live_cache'
MAX_RESERVATION = Decimal('0.041845')
PY = sys.executable


def _rows():
    with TEST_CSV.open(encoding='utf-8-sig', newline='') as fh:
        rows = [{'id': r['id'].strip(), 'question': r['question'], 'answer_unit': (r.get('answer_unit') or 'is_blank').strip() or 'is_blank'}
                for r in csv.DictReader(fh)]
    ids = [r['id'] for r in rows]
    if len(ids) != len(set(ids)):
        raise SystemExit('duplicate ids in test_Q.csv')
    return rows


def _done(shard_dir: Path) -> set:
    ck = shard_dir / 'run' / 'mock_predictions.jsonl'
    if not ck.exists():
        return set()
    return {json.loads(l)['question_id'] for l in ck.read_text().splitlines() if l.strip()}


def prepare(a):
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    rows = _rows()
    plan = {'n_questions': len(rows), 'shards': a.shards, 'assignment': {}}
    for i in range(a.shards):
        sd = out / f'shard_{i}'; (sd / 'inputs').mkdir(parents=True, exist_ok=True)
        ids = [r['id'] for k, r in enumerate(rows) if k % a.shards == i]
        plan['assignment'][str(i)] = ids
        for r in rows:
            if r['id'] in ids:
                (sd / 'inputs' / f"IN_{r['id']}.json").write_text(json.dumps(
                    {'rows': [r], 'p0_queries_by_q': {}, 'visual_receipts_by_q': {r['id']: {}}, 'p1_queries_by_q': {}}))
    (out / 'PLAN.json').write_text(json.dumps(plan, indent=1))
    print(f"prepared {len(rows)} questions in {a.shards} shards under {out}")


def run_shard(a):
    out = Path(a.out); plan = json.loads((out / 'PLAN.json').read_text())
    ids = plan['assignment'][str(a.shard)] if not a.ids else a.ids.split(',')
    sd = out / (f'shard_{a.shard}' if not a.resume_into else a.resume_into)
    (sd / 'logs').mkdir(parents=True, exist_ok=True)
    src_inputs = out / f'shard_{a.shard}' / 'inputs'
    allowance = Decimal(a.budget_usd) / Decimal(plan['shards'])
    if a.resume_into:
        if not a.resume_into.startswith('resume_'):
            raise SystemExit('--resume-into must be a fresh resume_* directory name')
        # the resume shard inherits only what the original shard did not spend (uncertain reservations count as spent)
        led = out / f'shard_{a.shard}' / 'run' / 'mock_ledger.json'
        if led.exists():
            for e in json.loads(led.read_text())['entries']:
                allowance -= Decimal(e.get('actual_cost_usd') or 0) if e['status'] == 'completed' else Decimal(e['reserved_usd'])
        for other in out.glob(f'resume_{a.shard}_*/run/mock_ledger.json'):
            if other.parent.parent != sd:
                for e in json.loads(other.read_text())['entries']:
                    allowance -= Decimal(e.get('actual_cost_usd') or 0) if e['status'] == 'completed' else Decimal(e['reserved_usd'])
        if allowance <= 0:
            raise SystemExit('no remaining allowance for this shard')
    cap = allowance + MAX_RESERVATION
    sys.path.insert(0, str(ROOT))
    from repro.stage15.stage15_runner import _load_openrouter_key
    env = dict(os.environ, OPENROUTER_API_KEY=_load_openrouter_key(), PYTHONPATH=str(ROOT))
    env.setdefault('WATTBOT_VLM_ROOT', '/tmp/wattbot-vlm'); env.setdefault('WATTBOT_VLM_VENV', '/tmp/wattbot-vlm/venv-vlm')
    for var in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
        env.setdefault(var, str(max(1, (os.cpu_count() or 8) // (2 * int(plan['shards'])))))   # leave half the cores free on a shared host
    if a.gpu is not None:
        env['CUDA_VISIBLE_DEVICES'] = str(a.gpu)
    timing = sd / 'TIMING.jsonl'
    for qid in ids:
        if qid in _done(sd):
            continue
        t0 = time.time()
        cmd = [PY, '-m', 'wattbot', 'cp', 'run', '--profile', 'candidate_v2', '--input', str(src_inputs / f'IN_{qid}.json'),
               '--out', str(sd / 'run'), '--cap-usd', str(cap), '--existing-reservation-usd', '0', '--rafr-cache-seed', str(RAFR_SEED),
               '--live', '--i-authorize-paid-calls']
        with (sd / 'logs' / f'{qid}.txt').open('w') as log:
            rc = subprocess.run(cmd, cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT).returncode
        with timing.open('a') as f:
            f.write(json.dumps({'qid': qid, 'seconds': round(time.time() - t0, 1), 'rc': rc}) + '\n')
        if rc != 0 or qid not in _done(sd):
            print(f'shard {a.shard}: STOP at {qid} (exit {rc}); see {sd}/logs/{qid}.txt. No automatic retry.', flush=True)
            return 1
        print(f'shard {a.shard}: {qid} done ({time.time() - t0:.0f}s)', flush=True)
    print(f'shard {a.shard}: ALL DONE', flush=True)
    return 0


def _all_records(out: Path):
    recs = {}
    for ck in sorted(out.glob('shard_*/run/mock_predictions.jsonl')) + sorted(out.glob('resume_*/run/mock_predictions.jsonl')):
        for l in ck.read_text().splitlines():
            if l.strip():
                r = json.loads(l)
                if r['question_id'] in recs:
                    raise SystemExit(f"duplicate prediction for {r['question_id']} ({ck})")
                recs[r['question_id']] = r
    return recs


def status(a):
    out = Path(a.out); plan = json.loads((out / 'PLAN.json').read_text()); recs = _all_records(out)
    spent = Decimal(0); unresolved = 0; fps = set()
    for led in out.glob('*/run/mock_ledger.json'):
        for e in json.loads(led.read_text())['entries']:
            spent += Decimal(e.get('actual_cost_usd') or 0); unresolved += e['status'] not in ('completed', 'cancelled')
    for eff in out.glob('*/run/EFFECTIVE_CONFIG.json'):
        fps.add(json.loads(eff.read_text())['fingerprint'][:8])
    missing = [r['id'] for r in _rows() if r['id'] not in recs]
    print(json.dumps({'completed': len(recs), 'total': plan['n_questions'], 'spent_usd': str(spent), 'unresolved_reservations': unresolved,
                      'fingerprints': sorted(fps), 'missing_first_20': missing[:20], 'missing_count': len(missing)}, indent=1))


def export(a):
    sys.path.insert(0, str(ROOT))
    from repro.stage17.submit_pipeline import export_submission_csv, load_metadata_index
    out = Path(a.out); recs = _all_records(out); rows = _rows()
    fps = {json.loads(e.read_text())['fingerprint'] for e in out.glob('*/run/EFFECTIVE_CONFIG.json')}
    if len(fps) != 1:
        raise SystemExit(f'refusing export: shards ran with different effective configurations {sorted(fps)}')
    merged = out / 'MERGED_PREDICTIONS.jsonl'
    merged.write_text(''.join(json.dumps(recs[r['id']], ensure_ascii=False, default=str) + '\n' for r in rows if r['id'] in recs))
    csv_path = out / 'submission.csv'
    export_submission_csv(merged, rows, csv_path, metadata_index=load_metadata_index(), strict_cp=True)
    with csv_path.open(encoding='utf-8', newline='') as fh:
        n = sum(1 for _ in csv.DictReader(fh))
    print(f'wrote {csv_path} with {n} rows; fingerprint {next(iter(fps))[:8]}')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('prepare'); p.add_argument('--out', required=True); p.add_argument('--shards', type=int, default=4)
    r = sub.add_parser('run-shard'); r.add_argument('--out', required=True); r.add_argument('--shard', type=int, required=True)
    r.add_argument('--budget-usd', required=True, help='TOTAL submission allowance; each shard gets budget/K')
    r.add_argument('--gpu'); r.add_argument('--ids', help='comma-separated subset (for a resume shard)')
    r.add_argument('--resume-into', help='fresh sub-directory name resume_<shard>_<n> used when a shard ledger holds an uncertain reservation')
    s = sub.add_parser('status'); s.add_argument('--out', required=True)
    e = sub.add_parser('export'); e.add_argument('--out', required=True)
    a = ap.parse_args(argv)
    return {'prepare': prepare, 'run-shard': run_shard, 'status': status, 'export': export}[a.cmd](a) or 0


if __name__ == '__main__':
    raise SystemExit(main())
