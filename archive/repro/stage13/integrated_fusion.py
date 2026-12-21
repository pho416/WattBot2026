"""Stage 13C addendum: BD_C2_F (BM25+BM25L per-query RRF, config F1) and BD_C2_F_V (+ Stage 12 figure ties).

Rebuilds on the verified extraction cache; every BD_C2_F body must equal the F1 request hash in R_RESULTS.jsonl.
Appends rows to INTEGRATED_OFFLINE_ABLATION.csv (arms BD_C2_F, BD_C2_F_V) with differs_from_BD_C2 computed against
the existing BD_C2 rows. Zero provider calls.
"""
from __future__ import annotations

import asyncio
import csv
import json
from pathlib import Path
import re
import sqlite3
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from wattbot.native.bd_c2_builder import Builder, offline_guard  # noqa: E402
from wattbot.visual import figure_ties  # noqa: E402
from wattbot.retrieval import lexical_ranking as lr  # noqa: E402
from wattbot.retrieval import lexical_depth as ra  # noqa: E402
from wattbot.corpus.extraction_cache import ExtractionCache  # noqa: E402
from wattbot.retrieval.lexical_e2e import make_fusion_search  # noqa: E402
from wattbot.common import digest  # noqa: E402
from wattbot.contracts import ContractError, Question  # noqa: E402


def norm(t):
    return re.sub(r'\s+', ' ', t).strip().casefold()


async def run(out):
    out = Path(out)
    man = json.loads((out / 'EVAL_MANIFEST.json').read_text(encoding='utf-8'))['questions']
    ref = {(r['question_id'], r['config']): r['request_sha256'] for r in map(json.loads, (out / 'R_RESULTS.jsonl').read_text(encoding='utf-8').splitlines())}
    path = out / 'INTEGRATED_OFFLINE_ABLATION.csv'
    rows = list(csv.DictReader(path.open(encoding='utf-8')))
    rows = [r for r in rows if r['arm'] not in ('BD_C2_F', 'BD_C2_F_V')]
    base = {r['question_id']: r['request_sha256'] for r in rows if r['arm'] == 'BD_C2'}
    import pandas as pd
    qa = pd.read_csv(ROOT / 'data/raw/train_QA.csv', dtype=str, usecols=['id', 'question', 'answer_unit']).fillna('')
    text = {r.id: (r.question, r.answer_unit) for r in qa.itertuples(index=False)}
    db = sqlite3.connect(f'file:{lr.FTS.as_posix()}?mode=ro', uri=True)
    idx = lr.Index(db)
    db.close()
    xc = ExtractionCache()
    new = []
    t_all = time.perf_counter()
    with offline_guard() as guard:
        b = await Builder().open(out / 'builder_protocol')
        ra.install(b.s8f, [16], xc)
        b.s8f.s8d._stage13_original_search = make_fusion_search(idx, b.s8f.s8d._stage13_original_search)
        try:
            for item in man:
                qid = item['question_id']
                q = Question(qid, *text[qid])
                groups = item['answer_node_groups']
                judged = sorted({n for g in groups for n in g})
                node_text = {n: norm(r[0]) for n in judged
                             for r in [b.fts.execute('SELECT text FROM node_fts WHERE node_id=?', (n,)).fetchone()] if r}
                t0 = time.perf_counter()
                built = await b.build(q, item['planner']['queries'], out / 'context_assembly' / 'I_BD_C2_F' / qid)
                secs = time.perf_counter() - t0
                body = built['bodies']['BD_C2']
                if digest(body) != ref[(qid, 'F1')]:
                    raise ContractError(f'Cached F rebuild differs from F1: {qid}')
                node_ids = [s.node_id for s in built['contexts']['D_P'].snippets]
                vbody, vrec = figure_ties.apply(body, q.question, q.answer_unit, node_ids, root=ROOT, parsed=b.parsed,
                                                sources=b.sources, task_contract=b.contract)
                for name, bd, extra in (('BD_C2_F', body, ''), ('BD_C2_F_V', vbody, vrec.get('policy'))):
                    user = norm(bd['messages'][1]['content'])
                    inreq = {n: n in node_text and node_text[n] in user for n in judged}
                    refs = set(re.findall(r'\[ref_id=([A-Za-z0-9_-]+)\]', bd['messages'][1]['content']))
                    new.append({'question_id': qid, 'arm': name, 'role': item['role'], 'table_evidence': item['table_evidence'],
                                'judged': bool(judged), 'judged_in_request': any(inreq.values()),
                                'groups_covered': sum(any(inreq.get(n) for n in g) for g in groups), 'groups_total': len(groups),
                                'gold_doc_in_request': bool(set(item['gold_documents']) & refs), 'request_sha256': digest(bd),
                                'wire_bytes': len(json.dumps(bd).encode()), 'differs_from_BD_C2': digest(bd) != base[qid],
                                'build_seconds': round(secs, 1), 'v_policy': extra})
                print(qid, f'{secs:.1f}s', vrec.get('policy'), flush=True)
        finally:
            b.close()
    if guard.attempts:
        raise ContractError(f'Network attempted: {guard.attempts}')
    keys = list(rows[0].keys())
    with path.open('w', encoding='utf-8', newline='') as h:
        w = csv.DictWriter(h, fieldnames=keys, extrasaction='ignore')
        w.writeheader()
        w.writerows(rows + new)
    stats = json.loads((out / 'INTEGRATED_RUN_STATS.json').read_text())
    stats['fusion_addendum'] = {'wall_seconds': round(time.perf_counter() - t_all, 1), 'cache': xc.stats, 'builds': len(new) // 2}
    (out / 'INTEGRATED_RUN_STATS.json').write_text(json.dumps(stats, indent=1) + '\n', encoding='utf-8')
    print(stats['fusion_addendum'])


if __name__ == '__main__':
    asyncio.run(run(sys.argv[1]))
