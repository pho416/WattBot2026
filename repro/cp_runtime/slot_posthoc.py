"""Post-process a FINISHED submission with the answer-slot boundary verifier (frozen, gold-independent policy; no pipeline rerun).

  python -m repro.cp_runtime.slot_posthoc --submission-dir D --out D/postproc_slot --dry-run                # free: list gated answers + proposed trims
  python -m repro.cp_runtime.slot_posthoc --submission-dir D --out D/postproc_slot --budget-usd B           # paid (<=1 call per gated answer); B must be authorized separately

Reads every shard_*/ and resume_*/ run directory (never only shard_0). The original submission directory is only read; everything is written to a NEW --out.
Policy (uniform, never tuned per answer): a categorical answer whose edge words repeat the question is offered to ONE contrastive LLM call (A = keep,
B = same answer with those edge words removed, always a contiguous substring); B is applied only if the model chooses B and every check passes. Only
prediction.answer_value of applied records changes.
Provenance per gated record: shard, question id, original request sha256 (re-derived and compared against the generation record), original and proposed
answer, model response, decision, cost. Generation fingerprint and post-processing configuration fingerprint are stored separately (POSTPROC_CONFIG.json).
"""
from __future__ import annotations

import argparse
import copy
import csv
import json
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAX_RESERVATION = Decimal('0.041845')
SCOPE_MARKER = '\n\nScope and citation discipline:'


def _digest(obj):
    from wattbot.common import digest
    return digest(obj)


def load_shards(sub: Path):
    """-> (records {qid: (record, shard_dir)}, fingerprints set). Raises on duplicate question ids."""
    recs, fps = {}, set()
    for rd in sorted(list(sub.glob('shard_*/run')) + list(sub.glob('resume_*/run'))):
        ck = rd / 'mock_predictions.jsonl'
        if ck.exists():
            for l in ck.read_text().splitlines():
                if l.strip():
                    r = json.loads(l)
                    if r['question_id'] in recs:
                        raise SystemExit(f"duplicate prediction for {r['question_id']} ({rd})")
                    recs[r['question_id']] = (r, rd)
        eff = rd / 'EFFECTIVE_CONFIG.json'
        if eff.exists():
            fps.add(json.loads(eff.read_text())['fingerprint'])
    return recs, fps


def original_request(rd: Path, qid: str, record: dict):
    """The question's first M1 request from ITS OWN shard's request log, with identity verified against the generation record."""
    rl = rd / 'requests.jsonl'
    if not rl.exists():
        return None, 'no requests.jsonl in shard'
    for l in rl.read_text().splitlines():
        if not l.strip():
            continue
        x = json.loads(l)
        if x['question_id'] == qid and x['stage'] == 'm1:1':
            req = copy.deepcopy(x['request'])
            plain = copy.deepcopy(req)
            plain['messages'][0]['content'] = plain['messages'][0]['content'].split(SCOPE_MARKER)[0]
            plain['provider'] = {'allow_fallbacks': False}
            if _digest(plain) != record['request_sha256']:
                return None, 'request identity mismatch (re-derived sha256 != generation record)'
            return req, None
    return None, 'no m1:1 request logged for this question'


def main(argv=None, transport=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--submission-dir', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--questions', default=str(ROOT / 'data/raw/test_Q.csv'))
    ap.add_argument('--budget-usd', default=None, help='separately authorized post-processing budget (required unless --dry-run)')
    ap.add_argument('--dry-run', action='store_true'); ap.add_argument('--allow-partial', action='store_true', help='dry-run only')
    a = ap.parse_args(argv)
    sys.path.insert(0, str(ROOT))
    from wattbot.cp_slot_verifier import applies, edge_trim, apply_slot_verifier
    sub, out = Path(a.submission_dir).resolve(), Path(a.out).resolve()
    if out == sub or sub in out.parents and out.name in ('run',) or (out.exists() and any(out.iterdir()) and not a.dry_run):
        raise SystemExit('--out must be a new, empty directory distinct from the original submission')
    rows = {r['id']: r for r in csv.DictReader(open(a.questions, encoding='utf-8-sig', newline=''))}
    recs, fps = load_shards(sub)
    if len(fps) != 1:
        raise SystemExit(f'generation configurations differ or are missing: {sorted(fps)}')
    missing = [q for q in rows if q not in recs]
    if missing and not (a.dry_run and a.allow_partial):
        raise SystemExit(f'{len(missing)} questions have no prediction yet (first: {missing[:5]}); finish the submission first')
    if set(recs) - set(rows):
        raise SystemExit('predictions exist for unknown question ids')
    gated = []
    for q, (r, rd) in sorted(recs.items()):
        row = rows[q]; unit = (row.get('answer_unit') or 'is_blank').strip() or 'is_blank'
        av = str((r.get('prediction') or {}).get('answer_value') or '')
        if applies(row['question'], unit) and edge_trim(row['question'], av):
            gated.append(q)
    print(f'{len(recs)} predictions from {len({str(rd) for _, rd in recs.values()})} run dirs, generation fingerprint {next(iter(fps))[:8]}, {len(gated)} gated')
    for q in gated:
        av = recs[q][0]['prediction']['answer_value']
        print('  ', q, '|', rows[q]['question'][:140], '\n      A:', av, '| B:', edge_trim(rows[q]['question'], str(av)))
    if a.dry_run:
        return 0
    if not a.budget_usd:
        raise SystemExit('--budget-usd (separately authorized) is required for paid post-processing')
    out.mkdir(parents=True, exist_ok=True)
    from repro.cp_runtime.profiles import CPProfileRun
    from repro.cp_runtime.pipeline_config import resolve_effective_config
    if transport is None:
        from repro.stage15.stage15_runner import _load_openrouter_key
        from repro.cp_runtime.run_profile import http_transport
        transport = http_transport(_load_openrouter_key())
    runner = CPProfileRun(out_dir=out / 'run', cap=Decimal(a.budget_usd) + MAX_RESERVATION, transport=transport, existing_reservation=Decimal(0))
    rp = out / 'slot_posthoc_receipts.jsonl'
    done = {json.loads(l)['question_id']: json.loads(l) for l in rp.read_text().splitlines() if l.strip()} if rp.exists() else {}
    for q in gated:
        if q in done:
            continue
        r, rd = recs[q]; row = rows[q]; unit = (row.get('answer_unit') or 'is_blank').strip() or 'is_blank'; p = r['prediction']
        req, why = original_request(rd, q, r)
        d = {'question_id': q, 'shard_run_dir': str(rd.relative_to(sub)), 'original_request_sha256': r['request_sha256'], 'generation_fingerprint': next(iter(fps)),
             'original_answer_value': p.get('answer_value'), 'proposed_answer_value': edge_trim(row['question'], str(p.get('answer_value')))}
        if req is None:
            d.update(status='skipped_identity', applied=False, reason=why)
        else:
            raw = json.dumps({'explanation': p.get('explanation'), 'answer': p.get('answer'), 'answer_value': p.get('answer_value'), 'ref_id': p.get('ref_id')})
            new_raw, rc = apply_slot_verifier(req, raw, row['question'], unit, dispatch=lambda body, q=q: runner._dispatch(body, qid=q, stage='slot:0')[0])
            d.update(status=rc['status'], applied=rc['applied'], choice=rc.get('choice'), model_response=rc.get('response'),
                     final_answer_value=json.loads(new_raw).get('answer_value') if rc['applied'] else p.get('answer_value'))
        with rp.open('a') as f:
            f.write(json.dumps(d, ensure_ascii=False) + '\n')
        done[q] = d
    led = json.loads((out / 'run' / 'mock_ledger.json').read_text())['entries']
    cost = {}
    for e in led:
        if e['status'] == 'completed':
            cost[e['question_id']] = cost.get(e['question_id'], 0) + float(e.get('actual_cost_usd') or 0)
    final = []
    for q in rows:
        r, rd = recs[q]
        d = done.get(q)
        if d and d.get('applied'):
            r = {**r, 'prediction': {**r['prediction'], 'answer_value': d['final_answer_value']}, 'slot_posthoc': {k: d[k] for k in ('original_answer_value', 'final_answer_value', 'choice', 'status')}}
        final.append(r)
    (out / 'POSTPROC_PREDICTIONS.jsonl').write_text(''.join(json.dumps(x, ensure_ascii=False, default=str) + '\n' for x in final))
    try:
        commit = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=str(ROOT), capture_output=True, text=True).stdout.strip()
    except Exception:       # noqa: BLE001
        commit = 'unknown'
    cfg = {'generation_fingerprint': next(iter(fps)), 'postprocessing_fingerprint': resolve_effective_config('candidate_v2', slot_mode='on')['fingerprint'],
           'policy': 'answer-slot boundary verifier, uniform and gold-independent; <=1 LLM call per gated answer; only answer_value changes',
           'code_commit': commit, 'gated': gated, 'applied': [q for q in gated if done.get(q, {}).get('applied')],
           'cost_usd_by_question': cost, 'total_cost_usd': round(sum(cost.values()), 9), 'budget_usd': a.budget_usd}
    (out / 'POSTPROC_CONFIG.json').write_text(json.dumps(cfg, indent=1))
    from repro.stage17.submit_pipeline import export_submission_csv, load_metadata_index
    csv_path = out / 'postproc_submission.csv'
    export_submission_csv(out / 'POSTPROC_PREDICTIONS.jsonl', list(rows.values()), csv_path, metadata_index=load_metadata_index(), strict_cp=True)
    print('applied', cfg['applied'], '| cost', cfg['total_cost_usd'], '|', csv_path)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
