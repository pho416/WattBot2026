"""Selective answer-stage regeneration of a finished submission (planner / retrieval / build NOT rerun).

  python -m repro.cp_runtime.answer_regen plan   --submission-dir SUB --out OUT
  python -m repro.cp_runtime.answer_regen run    --out OUT --worker I --workers K --budget-usd B      (paid; B = TOTAL for all workers)
  python -m repro.cp_runtime.answer_regen status --out OUT
  python -m repro.cp_runtime.answer_regen export --submission-dir SUB --out OUT

For every question whose saved M1 request has evidence after the answer-format contract, the request is transformed by
wattbot_research.cp_evidence_placement.relocate_trailing_evidence (verbatim move into the Context block) and the production answer stage
(candidate_v2: Scope v2 request as saved, tolerance E5, deterministic verifier, Layer 2) is run again. Every other question keeps its original
prediction (its request would be byte-identical). Each worker has its own ledger/checkpoint (budget B/K + one reservation); completed
questions are skipped on restart; no automatic paid retry. Provenance: original request sha, transformed request sha, receipt per question.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MAX_RESERVATION = Decimal('0.041845')


def _records(sub: Path):
    recs, reqs = {}, {}
    for rd in sorted(list(sub.glob('shard_*/run')) + list(sub.glob('resume_*/run'))):
        for l in (rd / 'mock_predictions.jsonl').read_text().splitlines():
            if l.strip():
                r = json.loads(l); recs[r['question_id']] = r
        for l in (rd / 'requests.jsonl').read_text().splitlines():
            if l.strip():
                x = json.loads(l)
                if x['stage'] == 'm1:1': reqs.setdefault(x['question_id'], x['request'])
    smoke = sub.parent / 'submission_smoke_20261202/shard_0/run/requests.jsonl'
    if smoke.exists():
        for l in smoke.read_text().splitlines():
            if l.strip():
                x = json.loads(l)
                if x['stage'] == 'm1:1': reqs.setdefault(x['question_id'], x['request'])
    return recs, reqs


def plan(a):
    sys.path.insert(0, str(ROOT))
    from wattbot_research.cp_evidence_placement import relocate_trailing_evidence
    from wattbot.common import digest
    sub, out = Path(a.submission_dir), Path(a.out)
    out.mkdir(parents=True, exist_ok=False)
    recs, reqs = _records(sub)
    rows = list(csv.DictReader(open(ROOT / 'data/raw/test_Q.csv', encoding='utf-8-sig', newline='')))
    items = []
    for r in rows:
        q = r['id']; req = reqs[q]
        new, rc = (req, {'status': 'not_applied'}) if a.no_relocation else relocate_trailing_evidence(req)
        if rc['status'] == 'moved' or a.all:
            items.append({'qid': q, 'question': r['question'], 'answer_unit': (r.get('answer_unit') or 'is_blank').strip() or 'is_blank',
                          'original_request_sha256': digest(req), 'request': new, 'request_sha256': digest(new), 'placement': rc, 'stage': a.stage})
    (out / 'PLAN.jsonl').write_text(''.join(json.dumps(i, ensure_ascii=False) + '\n' for i in items))
    print(f'{len(items)} of {len(rows)} questions need the answer stage re-run; others keep their predictions')


def run(a):
    sys.path.insert(0, str(ROOT))
    import wattbot.generation.native_answer as s15
    from wattbot.generation.native_answer import parse_native_answer
    from wattbot.pipeline.run import http_transport
    from wattbot.pipeline.runtime import CPProfileRun
    from wattbot.pipeline.builder import validate_and_ground_citations, load_metadata_index
    from wattbot.grounding.verifier_stage import apply_verifier
    from wattbot.generation.answer_stage import run_cp_answer_stage
    from wattbot.grounding.citation_packet import CITATION_VERIFIER_SYSTEM
    out = Path(a.out)
    items = [json.loads(l) for l in (out / 'PLAN.jsonl').read_text().splitlines() if l.strip()][a.worker::a.workers]
    wd = out / f'worker_{a.worker}'; wd.mkdir(parents=True, exist_ok=True)
    allowance = Decimal(a.budget_usd) / Decimal(a.workers)
    runner = CPProfileRun(out_dir=wd, cap=allowance + MAX_RESERVATION, transport=http_transport(s15._load_openrouter_key()), existing_reservation=Decimal(0))
    meta = load_metadata_index()
    ck = wd / 'predictions.jsonl'
    done = {json.loads(l)['question_id'] for l in ck.read_text().splitlines() if l.strip()} if ck.exists() else set()
    for it in items:
        q = it['qid']
        if q in done: continue
        unit = it['answer_unit']; n = {'n': 0}
        def dispatch(body, q=q):
            n['n'] += 1; l2 = body['messages'][0]['content'] == CITATION_VERIFIER_SYSTEM
            return runner._dispatch(body, qid=q, stage=f"{'layer2' if l2 else 'm1'}:{n['n']}")[0]
        def vfn(eff, raw, it=it):
            return apply_verifier(eff, raw, it['question'], it['answer_unit'], parse_native_answer=parse_native_answer,
                                  validate_and_ground_citations=validate_and_ground_citations,
                                  visible=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', eff['messages'][1]['content'])), metadata_index=meta)
        if it.get('stage') in ('evirag', 'evirag_graph'):
            from wattbot.grounding.strategy_vote import run_evirag_answer_stage
            graph = it.get('stage') == 'evirag_graph'
            if graph and '_EMBED' not in globals():
                import importlib.util
                spec = importlib.util.spec_from_file_location('graph_embedder', a.embedder); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
                globals()['_EMBED'] = mod.get_embed(Path(a.asset_root))
            res = run_evirag_answer_stage(it['request'], it['question'], unit, metadata_index=meta, dispatch=dispatch,
                                          parse_native_answer=parse_native_answer, validate_and_ground_citations=validate_and_ground_citations,
                                          serialize=lambda x: x, verifier=vfn, graph_lite=graph, embed=globals().get('_EMBED') if graph else None)
        else:
            res = run_cp_answer_stage(it['request'], it['question'], unit, candidate_v2=True, metadata_index=meta, dispatch=dispatch,
                                      parse_native_answer=parse_native_answer, validate_and_ground_citations=validate_and_ground_citations,
                                      serialize=lambda x: x, verifier=vfn)
        visible = sorted(set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', it['request']['messages'][1]['content'])))
        rec = {'question_id': q, 'status': 'completed', 'prediction': res['output'], 'request_sha256': it['request_sha256'], 'stage': it.get('stage', 'production'), 'graph': res.get('graph_lite'),
               'original_request_sha256': it['original_request_sha256'], 'placement': it['placement'], 'selection': res['selection'],
               'layer2': res['layer2'], 'verifier': res.get('verifier'), 'samples': res['samples'], 'receipt': {'visible_ref_ids': visible}}
        with ck.open('a') as f:
            f.write(json.dumps(rec, ensure_ascii=False, default=str) + '\n'); f.flush()
        print(a.worker, q, res['output'].get('answer_value'), flush=True)
    print('worker', a.worker, 'DONE', json.dumps(runner.ledger.summary()), flush=True)


def status(a):
    out = Path(a.out); planned = sum(1 for l in (out / 'PLAN.jsonl').read_text().splitlines() if l.strip())
    done = sum(1 for f in out.glob('worker_*/predictions.jsonl') for l in f.read_text().splitlines() if l.strip())
    spent = Decimal(0); unresolved = 0
    for led in out.glob('worker_*/mock_ledger.json'):
        for e in json.loads(led.read_text())['entries']:
            spent += Decimal(e.get('actual_cost_usd') or 0); unresolved += e['status'] not in ('completed', 'cancelled')
    print(json.dumps({'planned': planned, 'done': done, 'spent_usd': str(spent), 'unresolved': unresolved}))


def export(a):
    sys.path.insert(0, str(ROOT))
    from wattbot.pipeline.builder import export_submission_csv, load_metadata_index
    sub, out = Path(a.submission_dir), Path(a.out)
    recs, _ = _records(sub)
    new = {}
    for f in out.glob('worker_*/predictions.jsonl'):
        for l in f.read_text().splitlines():
            if l.strip():
                r = json.loads(l)
                if r['question_id'] in new: raise SystemExit(f"duplicate regenerated prediction {r['question_id']}")
                new[r['question_id']] = r
    planned = {json.loads(l)['qid'] for l in (out / 'PLAN.jsonl').read_text().splitlines() if l.strip()}
    if planned - set(new): raise SystemExit(f'{len(planned - set(new))} planned questions not regenerated yet')
    rows = list(csv.DictReader(open(ROOT / 'data/raw/test_Q.csv', encoding='utf-8-sig', newline='')))
    merged = []
    for r in rows:
        q = r['id']; base = recs[q]
        merged.append({**base, 'prediction': new[q]['prediction'], 'regenerated': True} if q in new else base)
    (out / 'MERGED_PREDICTIONS.jsonl').write_text(''.join(json.dumps(m, ensure_ascii=False, default=str) + '\n' for m in merged))
    export_submission_csv(out / 'MERGED_PREDICTIONS.jsonl', rows, out / 'submission_raw.csv', metadata_index=load_metadata_index(), strict_cp=True)
    print('wrote', out / 'submission_raw.csv', '| regenerated', len(new), 'of', len(rows))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = ap.add_subparsers(dest='cmd', required=True)
    p = s.add_parser('plan'); p.add_argument('--submission-dir', required=True); p.add_argument('--out', required=True)
    p.add_argument('--all', action='store_true', help='plan every question (saved request unchanged unless placement relocation applies)')
    p.add_argument('--stage', choices=['production', 'evirag'], default='production', help='answer stage used by run')
    p.add_argument('--no-relocation', action='store_true', help='keep the saved request byte-identical (no evidence relocation)')
    r = s.add_parser('run'); r.add_argument('--out', required=True); r.add_argument('--worker', type=int, required=True)
    r.add_argument('--workers', type=int, required=True); r.add_argument('--budget-usd', required=True)
    r.add_argument('--embedder', help='python file with get_embed(root) (evirag_graph stage)'); r.add_argument('--asset-root', help='repo root holding the model assets')
    t = s.add_parser('status'); t.add_argument('--out', required=True)
    e = s.add_parser('export'); e.add_argument('--submission-dir', required=True); e.add_argument('--out', required=True)
    a = ap.parse_args(argv)
    return {'plan': plan, 'run': run, 'status': status, 'export': export}[a.cmd](a) or 0


if __name__ == '__main__':
    raise SystemExit(main())
