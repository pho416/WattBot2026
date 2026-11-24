"""Stage 13A experiment family R: lexical recall depth through the REAL BD_C2 build (offline, zero provider calls).

Only the per-query sidecar depth changes (pinned runner calls search_sidecar(..., limit=16)); dense retrieval,
the 128-candidate dense-preserving union, the 20,000-byte / 16-span bounded selection, packing, the Stage 9
contract and C2 are unchanged, so the final supplement budget cannot grow. The override is installed in
process (experiment-scoped) after verifying the pinned runner hash. Table records / boundary pairs are
memoised across configurations (pure functions of the source PDF), which does not alter outputs.
Resumable: one JSONL record per (question, depth).
"""
from __future__ import annotations

import asyncio
from copy import deepcopy
import functools
import gzip
import json
from pathlib import Path
import re
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from repro.native_a_vs_bd_c2.eval import Builder, offline_guard  # noqa: E402
from repro.native_a_vs_bd_c2 import table_group_fix  # noqa: E402
from wattbot.common import digest, file_hash  # noqa: E402
from wattbot.contracts import ContractError, Question  # noqa: E402

NATIVE = ROOT / 'outputs/research/native_a_vs_bd_c2_failure_eval/a_vs_bd_c2_2aeaacdc_916e0bcb'
DEPTHS = {'R0': 16, 'R1': 32, 'R2': 64, 'R3': 96}


def norm(t):
    return re.sub(r'\s+', ' ', t).strip().casefold()


def install(runner, depth_box, xcache=None):
    if file_hash(Path(runner.__file__)) != table_group_fix.PINNED_RUNNER_SHA256:
        raise ContractError('Pinned runner changed')
    s8d = runner.s8d
    if not hasattr(s8d, '_stage13_original_search'):
        s8d._stage13_original_search = s8d.search_sidecar

        def search(conn, store, query, *, limit):
            if limit != 16:
                raise ContractError('Unexpected pinned sidecar limit')
            return s8d._stage13_original_search(conn, store, query, limit=depth_box[0])
        s8d.search_sidecar = search
        if xcache is not None:  # persistent, verified extraction cache replaces the in-memory memo
            xcache.install(runner)
            return
        import wattbot.stage8d_sources as src
        orig_tables = src.table_records
        cache = {}

        def table_records(document, pdf, *, physical_pages=None, **kw):
            key = (document.get('doc_id'), str(pdf), tuple(sorted(physical_pages or ())), tuple(sorted(kw.items())))
            if key not in cache:
                cache[key] = orig_tables(document, pdf, physical_pages=physical_pages, **kw)
            return deepcopy(cache[key])
        src.table_records = table_records


async def run(out, only=None, xcache=None, results='R_RESULTS.jsonl', bodies='R_BODIES.jsonl.gz'):
    out = Path(out)
    manifest = json.loads((out / 'EVAL_MANIFEST.json').read_text(encoding='utf-8'))
    frozen = {(r['question_id'], r['arm']): r['ledger_request_sha256']
              for r in json.loads((NATIVE / 'CANDIDATE_REQUEST_MANIFEST.json').read_text())['records']}
    import pandas as pd
    qa = pd.read_csv(ROOT / 'data/raw/train_QA.csv', dtype=str, usecols=['id', 'question', 'answer_unit']).fillna('')
    text = {r.id: (r.question, r.answer_unit) for r in qa.itertuples(index=False)}
    res_path = out / results
    done = set()
    if res_path.exists():
        done = {(json.loads(l)['question_id'], json.loads(l)['config']) for l in res_path.read_text(encoding='utf-8').splitlines() if l}
    proto = out / 'builder_protocol'
    proto.mkdir(exist_ok=True)
    if not (proto / 'protocol.json').exists():
        (proto / 'protocol.json').write_bytes((NATIVE / 'protocol.json').read_bytes())
    depth_box = [16]
    bodies_out = gzip.open(out / bodies, 'at', encoding='utf-8')
    with offline_guard() as guard:
        builder = await Builder().open(proto)
        install(builder.s8f, depth_box, xcache)
        try:
            for item in manifest['questions']:
                qid = item['question_id']
                if only and qid not in only:
                    continue
                q = Question(qid, *text[qid])
                judged = sorted({n for g in item['answer_node_groups'] for n in g})
                for cfg, depth in DEPTHS.items():
                    if (qid, cfg) in done:
                        continue
                    depth_box[0] = depth
                    t0 = time.perf_counter()
                    built = await builder.build(q, item['planner']['queries'], out / 'context_assembly' / cfg / qid)
                    secs = time.perf_counter() - t0
                    tr = built['trace']
                    audit = tr['bounded_union_audit']['audit']
                    union_ids = {a['node_id'] for a in audit}
                    included = {a['node_id'] for a in audit if a['decision'] == 'included'}
                    dense = set(tr['dense_node_ids'])
                    a_ids = {s.node_id for s in built['contexts']['A_native'].snippets}
                    d_ids = [s.node_id for s in built['contexts']['D_P'].snippets]
                    body = built['bodies']['BD_C2']
                    user = norm(body['messages'][1]['content'])
                    import sqlite3
                    node_text = {}
                    for n in judged:
                        row = builder.fts.execute('SELECT text FROM node_fts WHERE node_id=?', (n,)).fetchone()
                        node_text[n] = norm(row[0]) if row else None
                    in_request = {n: bool(node_text[n]) and node_text[n] in user for n in judged}
                    groups = item['answer_node_groups']
                    rec = {'question_id': qid, 'config': cfg, 'depth': depth, 'role': item['role'],
                           'table_evidence': item['table_evidence'], 'judgment_method': item['judgment_method'],
                           'lexical_candidates': tr['lexical_candidate_count'],
                           'judged_nodes': judged,
                           'judged_in_dense': sorted(set(judged) & dense),
                           'judged_in_union_candidates': sorted(set(judged) & union_ids),
                           'judged_selected': sorted(set(judged) & included),
                           'judged_text_in_request': sorted(n for n, v in in_request.items() if v),
                           'groups_covered_in_request': sum(any(in_request.get(n) for n in g) for g in groups),
                           'groups_total': len(groups),
                           'gold_docs_in_request': sorted(set(item['gold_documents']) & set(re.findall(r'\[ref_id=([A-Za-z0-9_-]+)\]', body['messages'][1]['content']))),
                           'supplements': sorted(set(d_ids) - a_ids), 'request_sha256': digest(body),
                           'wire_bytes': len(json.dumps(body).encode()),
                           'supplemental_request_bytes': tr['bounded_union_audit']['supplemental_request_bytes'],
                           'matches_native_frozen_bd_c2': (frozen.get((qid, 'BD_C2')) == digest(body)) if (qid, 'BD_C2') in frozen else None,
                           'c2_spans': len(built['c2_receipt']['selected_source_spans']), 'build_seconds': round(secs, 1)}
                    with res_path.open('a', encoding='utf-8') as h:
                        h.write(json.dumps(rec, ensure_ascii=False) + '\n')
                    bodies_out.write(json.dumps({'question_id': qid, 'config': cfg, 'body': body}, ensure_ascii=False) + '\n')
                    bodies_out.flush()
                    print(qid, cfg, f'{secs:.0f}s', 'groups', rec['groups_covered_in_request'], '/', rec['groups_total'], flush=True)
        finally:
            builder.close()
            bodies_out.close()
    if guard.attempts:
        raise ContractError(f'Network attempted: {guard.attempts}')


if __name__ == '__main__':
    asyncio.run(run(sys.argv[1], set(sys.argv[2].split(',')) if len(sys.argv) > 2 else None))
