"""Stage 13C integrated offline ablation (zero provider calls), on the verified persistent extraction cache.

Arms per manifest question:
  BD_C2      pinned build (depth 16)                       -- control
  BD_C2_V    BD_C2 + Stage 12 scoped figure ties            -- preserved Stage 12 opt-in
  BD_C2_R    depth-64 lexical sidecar (diagnostic reference; not proposed, see TABLE_RETRIEVAL_VALIDATION.md)
  BD_C2_R_V  BD_C2_R + figure ties                          -- interaction check
BM25L (L1) is reported from R_RESULTS.jsonl (rejected on q469). No raster arm (no raster method validated).
Each rebuilt BD_C2/BD_C2_R body must equal the uncached R0/R2 request hash in R_RESULTS.jsonl.
"""
from __future__ import annotations

import asyncio
import csv
import json
from pathlib import Path
import re
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from wattbot.native.bd_c2_builder import Builder, offline_guard  # noqa: E402
from wattbot.visual import figure_ties  # noqa: E402
from wattbot.retrieval import lexical_depth as ra  # noqa: E402
from wattbot.corpus.extraction_cache import ExtractionCache  # noqa: E402
from wattbot.common import digest  # noqa: E402
from wattbot.contracts import ContractError, Question  # noqa: E402

DEPTH_ARMS = {'BD_C2': ('R0', 16), 'BD_C2_R': ('R2', 64)}


def norm(t):
    return re.sub(r'\s+', ' ', t).strip().casefold()


async def run(out):
    out = Path(out)
    man = json.loads((out / 'EVAL_MANIFEST.json').read_text(encoding='utf-8'))['questions']
    ref = {(r['question_id'], r['config']): r for r in map(json.loads, (out / 'R_RESULTS.jsonl').read_text(encoding='utf-8').splitlines())}
    import pandas as pd
    qa = pd.read_csv(ROOT / 'data/raw/train_QA.csv', dtype=str, usecols=['id', 'question', 'answer_unit']).fillna('')
    text = {r.id: (r.question, r.answer_unit) for r in qa.itertuples(index=False)}
    xc = ExtractionCache()
    rows, box = [], [16]
    t_all = time.perf_counter()
    with offline_guard() as guard:
        b = await Builder().open(out / 'builder_protocol')
        ra.install(b.s8f, box, xc)
        try:
            for item in man:
                qid = item['question_id']
                q = Question(qid, *text[qid])
                groups = item['answer_node_groups']
                judged = sorted({n for g in groups for n in g})
                node_text = {}
                for n in judged:
                    row = b.fts.execute('SELECT text FROM node_fts WHERE node_id=?', (n,)).fetchone()
                    node_text[n] = norm(row[0]) if row else None
                for arm, (cfg, depth) in DEPTH_ARMS.items():
                    box[0] = depth
                    t0 = time.perf_counter()
                    built = await b.build(q, item['planner']['queries'], out / 'context_assembly' / f'I_{arm}' / qid)
                    secs = time.perf_counter() - t0
                    body = built['bodies']['BD_C2']
                    if digest(body) != ref[(qid, cfg)]['request_sha256']:
                        raise ContractError(f'Cached rebuild differs from uncached {cfg}: {qid}')
                    node_ids = [s.node_id for s in built['contexts']['D_P'].snippets]
                    t1 = time.perf_counter()
                    vbody, vrec = figure_ties.apply(body, q.question, q.answer_unit, node_ids, root=ROOT, parsed=b.parsed,
                                                    sources=b.sources, task_contract=b.contract)
                    vsecs = time.perf_counter() - t1
                    for name, bd, extra in ((arm, body, {}), (f'{arm}_V', vbody, {'v_policy': vrec.get('policy'), 'v_seconds': round(vsecs, 3)})):
                        user = norm(bd['messages'][1]['content'])
                        inreq = {n: bool(node_text[n]) and node_text[n] in user for n in judged}
                        refs = set(re.findall(r'\[ref_id=([A-Za-z0-9_-]+)\]', bd['messages'][1]['content']))
                        rows.append({'question_id': qid, 'arm': name, 'role': item['role'], 'table_evidence': item['table_evidence'],
                                     'judged': bool(judged), 'judged_in_request': any(inreq.values()),
                                     'groups_covered': sum(any(inreq.get(n) for n in g) for g in groups), 'groups_total': len(groups),
                                     'gold_doc_in_request': bool(set(item['gold_documents']) & refs),
                                     'request_sha256': digest(bd), 'wire_bytes': len(json.dumps(bd).encode()),
                                     'differs_from_BD_C2': None, 'build_seconds': round(secs, 1), **extra})
                    print(qid, arm, f'{secs:.1f}s', 'V:', vrec.get('policy'), flush=True)
        finally:
            b.close()
    if guard.attempts:
        raise ContractError(f'Network attempted: {guard.attempts}')
    base = {r['question_id']: r['request_sha256'] for r in rows if r['arm'] == 'BD_C2'}
    for r in rows:
        r['differs_from_BD_C2'] = r['request_sha256'] != base[r['question_id']]
    # BM25L reference rows (already built; uncached harness)
    for item in man:
        r = ref.get((item['question_id'], 'L1'))
        if r:
            rows.append({'question_id': r['question_id'], 'arm': 'BD_C2_L (BM25L, rejected)', 'role': r['role'],
                         'table_evidence': r['table_evidence'], 'judged': bool(r['judged_nodes']),
                         'judged_in_request': bool(r['judged_text_in_request']), 'groups_covered': r['groups_covered_in_request'],
                         'groups_total': r['groups_total'], 'gold_doc_in_request': bool(r['gold_docs_in_request']),
                         'request_sha256': r['request_sha256'], 'wire_bytes': r['wire_bytes'],
                         'differs_from_BD_C2': r['request_sha256'] != base[r['question_id']], 'build_seconds': r['build_seconds']})
    keys = sorted({k for r in rows for k in r}, key=lambda k: list(rows[0]).index(k) if k in rows[0] else 99)
    with (out / 'INTEGRATED_OFFLINE_ABLATION.csv').open('w', encoding='utf-8', newline='') as h:
        w = csv.DictWriter(h, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    stats = {'wall_seconds': round(time.perf_counter() - t_all, 1), 'cache': xc.stats}
    (out / 'INTEGRATED_RUN_STATS.json').write_text(json.dumps(stats, indent=1) + '\n', encoding='utf-8')
    print(stats)


if __name__ == '__main__':
    asyncio.run(run(sys.argv[1]))
