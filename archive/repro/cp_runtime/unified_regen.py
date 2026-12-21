"""Unified EviRAG x WattBot: full regeneration from the planner (architecture C).

  one      --qid Q --input IN.json --wd DIR --cap-file F --cap-usd C --embedder E    one question in a fresh process (paid)
  drive    --out OUT --ids FILE --worker I --workers K --cap-usd C --embedder E       sequential `one` subprocesses for this worker
  status   --out OUT
  assemble --out OUT                                                                  complete 317-row candidate

Pipeline per question: unified role-aware planner (one call) -> live P1 repair (production) -> production Stage 17 builder over ALL queries
(BM25+BM25L RRF lexical, Jina dense with EviRAG role budgets for role queries, Packer V2 with per-query top-1 protection, BD_C2, RAFR visual,
committed oversize trim) -> source-local recovery (production) -> unified answer stage (single call; graph-informed on gated questions;
extra samples only on blank answers / cross-source graph contradictions; verifier; Layer 2).
Budget: every paid call reserves MAX_RESERVATION in a lock-protected shared state (committed + in-flight + reservation <= cap) and settles
to the per-question ledger's actual cost; a transport failure settles at the reservation, fails that question only, never retried.
"""
from __future__ import annotations

import argparse
import csv
import fcntl
import json
import os
import re
import subprocess
import sys
import time
from decimal import Decimal
from pathlib import Path

ROOT = Path(os.environ.get('WATTBOT_ASSET_ROOT') or Path(__file__).resolve().parents[3])
W = Path(__file__).resolve().parents[3]
MAX_RESERVATION = Decimal('0.041845')
RAFR_SEED = ROOT / 'outputs/research/stage18_rafr_reconciliation_20261127/v6_live_cache'
MODEL = 'deepseek/deepseek-v4.1-flash-1017'


class CapReached(RuntimeError):
    pass


class SharedCap:
    def __init__(self, path, cap):
        self.path, self.cap, self.lock = Path(path), Decimal(cap), Path(str(path) + '.lock')

    def _rw(self, fn):
        with open(self.lock, 'a') as lk:
            fcntl.flock(lk, fcntl.LOCK_EX)
            try:
                st = json.loads(self.path.read_text()) if self.path.exists() else {'committed': '0', 'inflight': '0', 'calls': 0, 'uncertain': 0}
                res = fn(st)
                tmp = self.path.with_suffix('.tmp'); tmp.write_text(json.dumps(st)); os.replace(tmp, self.path)
                return res
            finally:
                fcntl.flock(lk, fcntl.LOCK_UN)

    def reserve(self, r=MAX_RESERVATION):
        def f(st):
            c, i = Decimal(st['committed']), Decimal(st['inflight'])
            if c + i + r > self.cap:
                raise CapReached(f'shared cap: committed {c} + in-flight {i} + reservation {r} > {self.cap}')
            st['inflight'] = str(i + r)
        self._rw(f)

    def settle(self, actual, r=MAX_RESERVATION, uncertain=False):
        def f(st):
            st['inflight'] = str(Decimal(st['inflight']) - r); st['committed'] = str(Decimal(st['committed']) + Decimal(actual))
            st['calls'] += 1; st['uncertain'] = st.get('uncertain', 0) + int(uncertain)
        self._rw(f)


def one(a):
    sys.path.insert(0, str(ROOT))
    import wattbot
    if str(W / 'wattbot') not in wattbot.__path__:
        wattbot.__path__.append(str(W / 'wattbot'))
    from wattbot.retrieval.role_depth import install_oversize_trim, role_dense_depth
    install_oversize_trim(ROOT)
    ev = sys.modules['wattbot.native.bd_c2_builder']
    sys.path.insert(0, str(ev.prep.REFERENCE / 'src'))
    import wattbot.generation.native_answer as s15
    from wattbot.generation.native_answer import parse_native_answer
    from wattbot.pipeline.run import http_transport
    from wattbot.pipeline.runtime import CPProfileRun, stage17_builder_with_inputs
    from wattbot.generation.planner_repair import resolve_conditional_p1_repair
    from wattbot.grounding.verifier_stage import apply_verifier
    from wattbot.pipeline.builder import validate_and_ground_citations, load_metadata_index
    from wattbot.retrieval import lexical_ranking as lr
    from wattbot.retrieval.source_local import source_local_recover
    from wattbot_research.cp_unified_planner import build_unified_planner_request, parse_unified_planner, merge_queries, ROLE_DEPTH
    from wattbot_research.cp_unified_answer import run_unified_answer_stage
    from wattbot.common import digest
    import importlib.util
    d = json.loads(Path(a.input).read_text()); row = d['rows'][0]; q = row['id']
    assert q == a.qid
    question, unit = row['question'], (row.get('answer_unit') or 'is_blank').strip() or 'is_blank'
    wd = Path(a.wd); qd = wd / 'q' / q; qd.mkdir(parents=True, exist_ok=True)
    cap = SharedCap(a.cap_file, Decimal(a.cap_usd))
    runner = CPProfileRun(out_dir=qd, cap=Decimal(a.cap_usd) + MAX_RESERVATION, transport=http_transport(s15._load_openrouter_key()),
                          existing_reservation=Decimal(0))
    n = {'n': 0}

    def paid(body, stage):
        n['n'] += 1
        before = Decimal(runner.ledger.summary()['total_committed_usd'])
        cap.reserve()
        try:
            out = runner._dispatch(body, qid=q, stage=f"{stage}:{n['n']}")
        except BaseException:
            cap.settle(MAX_RESERVATION, uncertain=True); raise
        cap.settle(Decimal(runner.ledger.summary()['total_committed_usd']) - before)
        return out
    t0 = time.time()
    resp, _ = paid(build_unified_planner_request(MODEL, question), 'planner')
    ch = (resp.get('choices') or [{}])[0]
    plan = parse_unified_planner((ch.get('message') or {}).get('content') or '', question)
    queries_p1, repair = resolve_conditional_p1_repair(qid=q, question=question, answer_unit=unit, p0_queries=plan['queries'],
                                                       send_p1=lambda body: (200, json.dumps(paid(body, 'planner_p1')[0])))
    queries, role_of = merge_queries(queries_p1, plan['role_queries'])
    build = stage17_builder_with_inputs(row, visual_record=d['visual_receipts_by_q'][q], build_dir=qd / 'build', p1_queries_by_q={},
                                        rafr_cache_seed_dir=RAFR_SEED, packer_top1=True)
    with role_dense_depth({rq: ROLE_DEPTH[role] for rq, role in role_of.items()}):
        request, provenance = build(queries)
    request, sl_receipt = source_local_recover(request, queries, fts_db_path=lr.FTS)
    t_build = time.time() - t0
    embed_box = {}

    def embed(texts):
        if 'fn' not in embed_box:
            spec = importlib.util.spec_from_file_location('graph_embedder', a.embedder); mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod); embed_box['fn'] = mod.get_embed(ROOT)
        return embed_box['fn'](texts)
    meta = load_metadata_index()

    def vfn(eff, raw):
        return apply_verifier(eff, raw, question, unit, parse_native_answer=parse_native_answer, validate_and_ground_citations=validate_and_ground_citations,
                              visible=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', eff['messages'][1]['content'])), metadata_index=meta)
    from wattbot.grounding.citation_packet import CITATION_VERIFIER_SYSTEM
    res = run_unified_answer_stage(request, question, unit, metadata_index=meta,
                                   dispatch=lambda body: paid(body, 'layer2' if body['messages'][0]['content'] == CITATION_VERIFIER_SYSTEM else 'm1')[0],
                                   parse_native_answer=parse_native_answer, validate_and_ground_citations=validate_and_ground_citations, verifier=vfn, embed=embed)
    ctx = request['messages'][1]['content']
    rec = {'question_id': q, 'status': 'completed', 'prediction': res['output'], 'architecture': 'unified_evirag_wattbot_C',
           'planner': {'decomposition': plan['queries'], 'role_queries': plan['role_queries'], 'status': plan['planner_status'],
                       'p1_repair': {k: repair.get(k) for k in ('execution_source', 'repair_triggered', 'added_queries', 'final_queries') if k in repair},
                       'final_queries': queries, 'role_of_query': role_of},
           'retrieval': {'visible_ref_ids': provenance.get('visible_ref_ids'), 'context_bytes': len(ctx.encode('utf-8')), 'blocks': ctx.count('[ref_id='),
                         'source_local': {k: sl_receipt.get(k) for k in ('status', 'admitted_node_ids', 'added_bytes')},
                         'cp_recovery': (provenance.get('cp') or {}).get('recovery'), 'request_sha256': digest(request)},
           'selection': res['selection'], 'samples': [{k: s[k] for k in ('strategy', 'parsed')} for s in res['samples']], 'layer2': res['layer2'],
           'verifier': res['verifier'], 'graph': res['graph'], 'final_grounding': res['final_grounding'], 'request': request,
           'receipt': {'visible_ref_ids': sorted(set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', ctx)))},
           'cost_usd': runner.ledger.summary()['total_committed_usd'], 'seconds': {'retrieval': round(t_build, 1), 'total': round(time.time() - t0, 1)}}
    with (wd / 'predictions.jsonl').open('a') as f:
        f.write(json.dumps(rec, ensure_ascii=False, default=str) + '\n'); f.flush()
    print(q, rec['prediction'].get('answer_value'), rec['cost_usd'], rec['seconds'], flush=True)


def drive(a):
    out = Path(a.out); wd = out / f'worker_{a.worker}'; wd.mkdir(parents=True, exist_ok=True)
    items = [l.split() for l in Path(a.ids).read_text().splitlines() if l.strip()]
    items = [it for k, it in enumerate(items) if k % a.workers == a.worker]
    env = dict(os.environ)
    for var in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
        env[var] = str(max(1, (os.cpu_count() or 8) // (2 * a.workers)))
    done = lambda: {json.loads(l)['question_id'] for f in out.glob('worker_*/predictions.jsonl') for l in f.read_text().splitlines() if l.strip()}  # noqa: E731
    failed = wd / 'FAILED.jsonl'
    tried = {json.loads(l)['qid'] for l in failed.read_text().splitlines() if l.strip()} if failed.exists() else set()
    for qid, inp in items:
        if qid in done() or qid in tried:
            continue
        cf = Path(a.cap_file)
        st = json.loads(cf.read_text()) if cf.exists() else {'committed': '0', 'inflight': '0'}
        if Decimal(st['committed']) + Decimal(st['inflight']) + MAX_RESERVATION > Decimal(a.cap_usd):
            print('worker', a.worker, 'CAP REACHED', flush=True); break
        t0 = time.time()
        cmd = [sys.executable, str(Path(a.self_script)), 'one', '--qid', qid, '--input', inp, '--wd', str(wd), '--cap-file', str(a.cap_file),
               '--cap-usd', a.cap_usd, '--embedder', a.embedder]
        (wd / 'logs').mkdir(exist_ok=True)
        with (wd / 'logs' / f'{qid}.txt').open('w') as log:
            rc = subprocess.run(cmd, cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT).returncode
        if rc != 0 or qid not in done():
            tail = (wd / 'logs' / f'{qid}.txt').read_text(errors='replace').strip().splitlines()[-1:]
            with failed.open('a') as f:
                f.write(json.dumps({'qid': qid, 'rc': rc, 'last': tail}) + '\n')
            print('worker', a.worker, qid, 'FAILED', rc, tail, flush=True)
            if tail and 'CapReached' in tail[0]:
                break
            continue
        print('worker', a.worker, qid, 'done', round(time.time() - t0), 's', flush=True)
    print('worker', a.worker, 'DONE', flush=True)


def status(a):
    out = Path(a.out)
    st = json.loads((out / 'SHARED_CAP.json').read_text()) if (out / 'SHARED_CAP.json').exists() else {}
    recs = [json.loads(l) for f in out.glob('worker_*/predictions.jsonl') for l in f.read_text().splitlines() if l.strip()]
    fails = [json.loads(l) for f in out.glob('worker_*/FAILED.jsonl') for l in f.read_text().splitlines() if l.strip()]
    print(json.dumps({'shared': st, 'done': len(recs), 'failed': len(fails), 'failed_ids': [x['qid'] for x in fails]}))


def assemble(a):
    """Every question with a unified-architecture record uses it; a question whose run failed keeps the scored 0.889 prediction (receipt)."""
    sys.path.insert(0, str(ROOT))
    import importlib.util as iu

    def load(nm, p):
        s = iu.spec_from_file_location(nm, p); m = iu.module_from_spec(s); s.loader.exec_module(m); return m
    pa = load('pa', W / 'wattbot/cp_primary_attribution.py'); nn = load('nn', W / 'src/wattbot/submission/numeric_normalize.py')
    from wattbot.retrieval import lexical_ranking as lr
    from wattbot.pipeline.builder import export_submission_csv, load_metadata_index
    out = Path(a.out)
    rows = list(csv.DictReader(open(ROOT / 'data/raw/test_Q.csv', encoding='utf-8-sig', newline='')))
    base = {json.loads(l)['question_id']: json.loads(l) for l in open(ROOT / 'outputs/submission_20261202/MERGED_PREDICTIONS.jsonl')}
    new = {}
    for f in out.glob('worker_*/predictions.jsonl'):
        for l in f.read_text().splitlines():
            if l.strip():
                r = json.loads(l)
                if r['question_id'] in new:
                    raise SystemExit(f"duplicate {r['question_id']}")
                new[r['question_id']] = r
    res = pa.Resolver(str(ROOT / 'data/raw/metadata.csv'), ROOT / lr.FTS.relative_to(lr.ROOT))
    merged, source = [], {}
    for r in rows:
        q = r['id']
        if q in new:
            p2, rc = pa.add_primary_sources(new[q]['request'], new[q]['prediction'], res)
            merged.append({**base[q], 'prediction': p2, 'architecture': 'C', 'primary_attribution': rc if rc['added'] else None}); source[q] = 'C'
        else:
            merged.append(base[q]); source[q] = 'fallback_0.889'
    (out / 'FINAL_PREDICTIONS.jsonl').write_text(''.join(json.dumps(m, ensure_ascii=False, default=str) + '\n' for m in merged))
    (out / 'SOURCE.json').write_text(json.dumps(source, indent=1))
    export_submission_csv(out / 'FINAL_PREDICTIONS.jsonl', rows, out / 'submission_raw.csv', metadata_index=load_metadata_index(), strict_cp=True)
    nn.main(['--in', str(out / 'submission_raw.csv'), '--questions', str(ROOT / 'data/raw/test_Q.csv'), '--out', str(out / 'submission_unified.csv'),
             '--log', str(out / 'numeric_changes.json')])
    print('architecture C', sum(v == 'C' for v in source.values()), '| fallback 0.889', sum(v != 'C' for v in source.values()))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = ap.add_subparsers(dest='cmd', required=True)
    o = s.add_parser('one')
    for k in ('--qid', '--input', '--wd', '--cap-file', '--cap-usd', '--embedder'):
        o.add_argument(k, required=True)
    d = s.add_parser('drive')
    for k in ('--out', '--ids', '--cap-usd', '--embedder', '--self-script', '--cap-file'):
        d.add_argument(k, required=True)
    d.add_argument('--worker', type=int, required=True); d.add_argument('--workers', type=int, required=True)
    t = s.add_parser('status'); t.add_argument('--out', required=True)
    e = s.add_parser('assemble'); e.add_argument('--out', required=True)
    a = ap.parse_args(argv)
    return {'one': one, 'drive': drive, 'status': status, 'assemble': assemble}[a.cmd](a) or 0


if __name__ == '__main__':
    raise SystemExit(main())
