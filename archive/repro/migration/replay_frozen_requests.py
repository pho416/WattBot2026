"""Offline replay of frozen native evidence requests (migration / platform validation; zero provider calls).

Rebuilds the exact serialized answer requests through the REAL pinned builders (Stage 8F D_P + Stage 10A C2,
Stage 12 figure ties, Stage 13 F1 lexical fusion, verified persistent extraction cache) and compares each request
hash with the archived references. Nothing under outputs/ is written: the builder's working copy of the index and
all context traces go to --work (a scratch directory).

Sets
  representative  q222 q469 q565 q511 (native20c frozen planner)
  native20        all 20 questions of native20c_9a3eef17_3f534b73 (native20c frozen planner)
  cohort17        the 17-question frozen native cohort (Stage 13 EVAL_MANIFEST planner = A-vs-BD_C2 frozen planner)

Configurations: A, BD_C2, BD_C2_V, BD_C2_F, BD_C2_F_V. References (all request hashes = wattbot.common.digest(body)):
  native20c CANDIDATE_REQUEST_MANIFEST.json            BD_C2, BD_C2_V, BD_C2_F_V (native20 / representative)
  a_vs_bd_c2_2aeaacdc_916e0bcb CANDIDATE_REQUEST_MANIFEST.json   A, BD_C2 (cohort17 and the 4 diagnostic questions)
  stage13_20261124 INTEGRATED_OFFLINE_ABLATION.csv     BD_C2, BD_C2_V, BD_C2_F, BD_C2_F_V (61 manifest questions;
                                                        used only when the planner queries equal the manifest's)
Exit status 0 only if every available reference matched and no network attempt was made.

--trace writes every file path opened (and every sqlite database connected) during the build: the observed
runtime dependency set used for the migration manifest.
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import json
import os
from pathlib import Path
import platform
import shutil
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
R = ROOT / 'outputs/research'
NATIVE20 = R / 'native20_eval/native20c_9a3eef17_3f534b73'
NATIVE_AB = R / 'native_a_vs_bd_c2_failure_eval/a_vs_bd_c2_2aeaacdc_916e0bcb'
S13 = R / 'stage13_table_raster_research/stage13_20261124'
REPRESENTATIVE = ('q222', 'q469', 'q565', 'q511')
ALL_CONFIGS = ('A', 'BD_C2', 'BD_C2_V', 'BD_C2_F', 'BD_C2_F_V')

_TRACE: dict[str, set] = {}


def _audit(event, args):
    if event == 'open':
        p = args[0]
        mode = args[1] if len(args) > 1 else None
    elif event == 'sqlite3.connect':
        p, mode = args[0], 'sqlite'
    elif event in ('os.listdir', 'os.scandir'):
        p, mode = args[0], 'listdir'
    else:
        return
    if isinstance(p, int) or p is None:
        return
    try:
        s = os.fsdecode(p)
    except Exception:
        return
    _TRACE.setdefault(s, set()).add(str(mode))


def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8-sig'))


def _qa():
    import pandas as pd  # id/question/answer_unit only; no label columns
    f = pd.read_csv(ROOT / 'data/raw/train_QA.csv', dtype=str, usecols=['id', 'question', 'answer_unit']).fillna('')
    return {r.id: (r.question, r.answer_unit) for r in f.itertuples(index=False)}


def load_set(name):
    """-> [(qid, question, answer_unit, queries, planner_source)]"""
    if name in ('representative', 'native20'):
        man = read(NATIVE20 / 'FROZEN_QUESTION_MANIFEST.json')
        plans = {p['question_id']: p['queries'] for p in read(NATIVE20 / 'PLANNER_FREEZE.json')['plans']}
        items = {q['id']: q for q in man['questions']}
        qids = list(REPRESENTATIVE) if name == 'representative' else man['question_ids']
        return [(q, items[q]['question'], items[q]['answer_unit'], plans[q], 'native20c PLANNER_FREEZE') for q in qids]
    if name == 'cohort17':
        qa = _qa()
        out = []
        for item in read(S13 / 'EVAL_MANIFEST.json')['questions']:
            if item['in_native_cohort17']:
                q = item['question_id']
                out.append((q, qa[q][0], qa[q][1], item['planner']['queries'], 'stage13 EVAL_MANIFEST planner'))
        return out
    raise SystemExit(f'unknown set {name}')


def references():
    refs = {}  # (qid, config) -> {source: sha}
    for r in read(NATIVE20 / 'CANDIDATE_REQUEST_MANIFEST.json')['records']:
        refs.setdefault((r['question_id'], r['config']), {})['native20c'] = r['ledger_request_sha256']
    for r in read(NATIVE_AB / 'CANDIDATE_REQUEST_MANIFEST.json')['records']:
        refs.setdefault((r['question_id'], r['arm']), {})['a_vs_bd_c2'] = r['ledger_request_sha256']
    manifest_queries = {q['question_id']: q['planner']['queries'] for q in read(S13 / 'EVAL_MANIFEST.json')['questions']}
    with (S13 / 'INTEGRATED_OFFLINE_ABLATION.csv').open(encoding='utf-8') as h:
        for r in csv.DictReader(h):
            if r['arm'] in ALL_CONFIGS:
                refs.setdefault((r['question_id'], r['arm']), {})['stage13_integrated'] = r['request_sha256']
    return refs, manifest_queries


async def replay(args):
    sys.path.insert(0, str(ROOT))
    from repro.native20 import run20
    from wattbot.native import bd_c2_builder as ev
    from wattbot.visual import figure_ties
    from wattbot.corpus.extraction_cache import ExtractionCache, DEFAULT_ROOT
    from wattbot.common import digest
    from wattbot.contracts import ContractError, Question

    work = Path(args.work).resolve()
    if work.exists() and any(work.iterdir()):
        raise SystemExit(f'--work must be empty or absent: {work}')
    work.mkdir(parents=True, exist_ok=True)
    (work / 'builder').mkdir()
    shutil.copyfile(NATIVE20 / 'protocol.json', work / 'builder/protocol.json')  # limits + pinned index hash only
    refs, manifest_queries = references()
    items = load_set(args.set)
    configs = [c for c in args.configs.split(',') if c]
    cache_root = Path(args.cache_root) if args.cache_root else DEFAULT_ROOT
    rows, ok = [], True
    t_all = time.perf_counter()
    with ev.offline_guard() as guard:
        mb = run20.Multi()
        # Multi.open with an explicit cache root (identical to run20 otherwise)
        mb.b = await ev.Builder().open(work / 'builder')
        mb.xc = ExtractionCache(cache_root)
        run20.ra.install(mb.b.s8f, [16], mb.xc)
        s8d = mb.b.s8f.s8d
        mb.orig = s8d._stage13_original_search
        import sqlite3
        db = sqlite3.connect(f'file:{run20.lr.FTS.as_posix()}?mode=ro', uri=True)
        idx = run20.lr.Index(db)
        db.close()
        mb.fusion = run20.make_fusion_search(idx, mb.orig)
        try:
            for qid, text, unit, queries, psrc in items:
                q = Question(qid, text, unit)
                t0 = time.perf_counter()
                b = mb.b
                s8d._stage13_original_search = mb.orig
                base = await b.build(q, queries, work / 'ctx' / qid / 'bm25')
                s8d._stage13_original_search = mb.fusion
                try:
                    fus = await b.build(q, queries, work / 'ctx' / qid / 'fusion')
                finally:
                    s8d._stage13_original_search = mb.orig
                if digest(base['bodies']['A']) != digest(fus['bodies']['A']):
                    raise ContractError(f'Dense baseline differs between lexical configurations: {qid}')
                bodies = {'A': base['bodies']['A'], 'BD_C2': base['bodies']['BD_C2'], 'BD_C2_F': fus['bodies']['BD_C2']}
                for name, built in (('BD_C2_V', base), ('BD_C2_F_V', fus)):
                    node_ids = [s.node_id for s in built['contexts']['D_P'].snippets]
                    bodies[name], _ = figure_ties.apply(built['bodies']['BD_C2'], q.question, q.answer_unit, node_ids,
                                                        root=ROOT, parsed=b.parsed, sources=b.sources,
                                                        task_contract=b.contract)
                secs = round(time.perf_counter() - t0, 1)
                for c in configs:
                    mb.check(q, bodies[c])
                    h = digest(bodies[c])
                    ref = dict(refs.get((qid, c), {}))
                    if 'stage13_integrated' in ref and manifest_queries.get(qid) != list(queries):
                        ref.pop('stage13_integrated')  # different planner -> not comparable
                    if 'a_vs_bd_c2' in ref and args.set == 'native20' and qid not in REPRESENTATIVE:
                        ref.pop('a_vs_bd_c2')
                    verdict = {k: (v == h) for k, v in ref.items()}
                    status = 'NO_REFERENCE' if not verdict else ('MATCH' if all(verdict.values()) else 'MISMATCH')
                    ok &= status != 'MISMATCH'
                    rows.append({'question_id': qid, 'config': c, 'request_sha256': h, 'status': status,
                                 'references': ref, 'planner_source': psrc, 'build_seconds': secs})
                    print(f'{qid:5s} {c:10s} {status:12s} {h[:16]}  refs={ {k: v[:12] for k, v in ref.items()} }',
                          flush=True)
                if args.bodies:
                    with (work / 'REPLAY_BODIES.jsonl').open('a', encoding='utf-8') as fh:
                        for c in configs:
                            fh.write(json.dumps({'question_id': qid, 'config': c, 'body': bodies[c]},
                                                ensure_ascii=False, sort_keys=True) + '\n')
        finally:
            mb.close()
    import fitz
    summary = {
        'schema': 'wattbot-migration-replay-v1', 'set': args.set, 'configs': configs,
        'platform': platform.platform(), 'python': sys.version, 'pymupdf': str(getattr(fitz, 'VersionBind', None)),
        'extraction_cache_root': str(cache_root), 'extraction_cache_stats': mb.xc.stats,
        'network_attempts': guard.attempts, 'provider_calls': 0, 'wall_seconds': round(time.perf_counter() - t_all, 1),
        'counts': {s: sum(r['status'] == s for r in rows) for s in ('MATCH', 'MISMATCH', 'NO_REFERENCE')},
        'passed': ok and not guard.attempts, 'rows': rows}
    try:
        import torch
        import transformers
        summary['torch'] = torch.__version__
        summary['transformers'] = transformers.__version__
    except Exception:
        pass
    out = Path(args.out) if args.out else work / 'REPLAY_RESULT.json'
    out.write_text(json.dumps(summary, indent=1) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in summary.items() if k != 'rows'}, indent=1))
    return summary['passed']


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--set', default='representative', choices=('representative', 'native20', 'cohort17'))
    ap.add_argument('--configs', default=','.join(ALL_CONFIGS))
    ap.add_argument('--work', required=True, help='empty scratch directory (outside outputs/)')
    ap.add_argument('--cache-root', default=None, help='extraction cache root (default: WATTBOT_EXTRACTION_CACHE or '
                                                       'the Stage 13 default)')
    ap.add_argument('--out', default=None)
    ap.add_argument('--trace', default=None, help='write the observed file-dependency trace (JSON)')
    ap.add_argument('--bodies', action='store_true', help='also write REPLAY_BODIES.jsonl (for diffing mismatches)')
    args = ap.parse_args()
    if args.trace:
        sys.addaudithook(_audit)
    passed = asyncio.run(replay(args))
    if args.trace:
        Path(args.trace).write_text(json.dumps({k: sorted(v) for k, v in sorted(_TRACE.items())}, indent=0),
                                    encoding='utf-8')
    sys.exit(0 if passed else 1)


if __name__ == '__main__':
    main()
