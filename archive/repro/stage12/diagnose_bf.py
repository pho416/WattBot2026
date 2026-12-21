"""Stage 12B: offline BD / BF / BD_C2 comparison with genuine frozen planners (zero provider calls).

Reuses the unchanged native-run ``Builder`` (src/wattbot/native/bd_c2_builder.py), which runs the
pinned Stage 8F ``_build_contexts`` (+ the experiment-scoped q389 visual-subrow fix) and Stage 10A C2.
BD = D_P + Stage 9 contract; BF = F_P + Stage 9 contract (the Stage 9 executor mapping);
BD_C2 = C2 applied to BD. Network is blocked and counted.
"""
from __future__ import annotations

import asyncio
import gzip
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from wattbot.native.bd_c2_builder import Builder, offline_guard  # noqa: E402
from wattbot.common import digest, file_hash  # noqa: E402
from wattbot.contracts import ContractError, Question  # noqa: E402

NATIVE_RUN = ROOT / 'outputs/research/native_a_vs_bd_c2_failure_eval/a_vs_bd_c2_2aeaacdc_916e0bcb'
OPTION_C = ROOT / 'outputs/research/full_development_evaluation/paid_runs/option_c_6e7b8f003a29'
STAGE8_TYPES = {'verified_table_row_relation', 'verified_table_visual_subrow', 'table_cells', 'verified_table_cells'}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8-sig'))


def question_inputs(qids):
    import pandas as pd  # input columns only
    f = pd.read_csv(ROOT / 'data/raw/train_QA.csv', dtype=str, usecols=['id', 'question', 'answer_unit']).fillna('')
    return {r.id: (r.question, r.answer_unit) for r in f.itertuples(index=False) if r.id in qids}


def genuine_plan(qid, question):
    path = NATIVE_RUN / 'planner' / f'{qid}.json'
    if path.is_file():
        p = read(path)
        src = str(path.relative_to(ROOT))
    else:
        p = next(x for x in read(OPTION_C / 'PLANNER_FREEZE.json')['plans'] if x['question_id'] == qid)
        src = str((OPTION_C / 'PLANNER_FREEZE.json').relative_to(ROOT))
    if p['question_sha256'] != sha(question.encode()) or not p.get('response_id'):
        raise ContractError(f'Genuine planner identity failure: {qid}')
    return p['queries'], src


def norm(text):
    return re.sub(r'\s+', ' ', text).strip().casefold()


def snippet_rows(snips):
    return [{'node_id': s.node_id, 'document_id': (s.metadata or {}).get('document_id'),
             'page': (s.metadata or {}).get('page'), 'attachment_type': (s.metadata or {}).get('attachment_type'),
             'structure_status': (s.metadata or {}).get('structure_status'), 'bytes': len(s.text.encode()),
             'text_sha256': sha(s.text.encode())} for s in snips]


async def run(out, qids, probes):
    out = Path(out)
    proto_dir = out / 'builder_protocol'
    proto_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(NATIVE_RUN / 'protocol.json', proto_dir / 'protocol.json')
    inputs = question_inputs(set(qids))
    frozen = {(r['question_id'], r['arm']): r['ledger_request_sha256']
              for r in read(NATIVE_RUN / 'CANDIDATE_REQUEST_MANIFEST.json')['records']}
    results, bodies = [], []
    with offline_guard() as guard:
        builder = await Builder().open(proto_dir)
        try:
            for qid in qids:
                question, unit = inputs[qid]
                q = Question(qid, question, unit)
                queries, src = genuine_plan(qid, question)
                t0 = time.perf_counter()
                built = await builder.build(q, queries, out / 'context_assembly' / qid)
                ctx = built['contexts']
                bf_body = builder.native_body(q, ctx['F_P'])
                arms = {'BD': built['bd_body'], 'BF': bf_body, 'BD_C2': built['bodies']['BD_C2']}
                d_ids = [s.node_id for s in ctx['D_P'].snippets]
                f_snips = ctx['F_P'].snippets
                bd_prompt = norm(arms['BD']['messages'][1]['content'])
                added = [s for s in f_snips if s.node_id not in set(d_ids)]
                removed = [n for n in d_ids if n not in {s.node_id for s in f_snips}]
                add_rows = snippet_rows(added)
                for row, s in zip(add_rows, added):
                    # duplicate = every numeric/value token of the addition already visible in BD
                    nums = set(re.findall(r'\d[\d,.]*', s.text))
                    row['numeric_tokens'] = len(nums)
                    row['numeric_tokens_already_in_bd'] = sum(n in bd_prompt for n in nums)
                    row['text_excerpt'] = s.text[:600]
                rec = {'question_id': qid, 'question': question, 'planner_source': src, 'queries': queries,
                       'build_seconds': round(time.perf_counter() - t0, 1),
                       'dense_documents': sorted({(s.metadata or {}).get('document_id') for s in ctx['A_native'].snippets}),
                       'bd_documents': sorted({(s.metadata or {}).get('document_id') for s in ctx['D_P'].snippets}),
                       'table_candidate_audit': built['trace']['table_candidate_audit'],
                       'F_table_append': built['trace']['F_table_append'],
                       'raw_tables_in_bd': [r for r in snippet_rows(ctx['D_P'].snippets)
                                            if 'table' in str(r['node_id']) or r['attachment_type'] in STAGE8_TYPES],
                       'bf_additions_over_bd': add_rows, 'bf_removals_from_bd': removed,
                       'c2_spans': built['c2_receipt']['selected_source_spans'], 'arms': {}}
                for arm, body in arms.items():
                    user = body['messages'][1]['content']
                    rec['arms'][arm] = {'ledger_request_sha256': digest(body),
                                        'wire_bytes': len(json.dumps(body).encode()),
                                        'approx_tokens': round(len(json.dumps(body).encode()) / 3.6),
                                        'matches_native_run_frozen': (frozen.get((qid, arm)) == digest(body))
                                        if (qid, arm) in frozen else None,
                                        'probes': {p: (norm(p) in norm(user)) for p in probes.get(qid, [])}}
                    bodies.append({'question_id': qid, 'arm': arm, 'body': body})
                rec['bf_identical_to_bd'] = digest(arms['BF']) == digest(arms['BD'])
                results.append(rec)
                print(qid, 'built', rec['build_seconds'], 's; BF==BD:', rec['bf_identical_to_bd'], flush=True)
        finally:
            builder.close()
    if guard.attempts:
        raise ContractError(f'Network attempted: {guard.attempts}')
    with gzip.open(out / 'BF_DIAGNOSTIC_BODIES.jsonl.gz', 'wt', encoding='utf-8') as h:
        for b in bodies:
            h.write(json.dumps(b, ensure_ascii=False, sort_keys=True) + '\n')
    (out / 'BF_DIAGNOSTIC.json').write_text(json.dumps({'provider_calls': 0, 'network_attempts': guard.attempts,
        'table_group_fix': builder.fix_receipt, 'records': results}, indent=2, ensure_ascii=False) + '\n',
        encoding='utf-8')
    return results


if __name__ == '__main__':
    out = Path(sys.argv[1])
    # Offline diagnostic probes (known source strings, used only to verify presence, never at runtime).
    probes = {'q222': ['Gemma2 Not availableb August 2024 Not availableb 1,247.61', 'BLOOM 176 July 2022 433.2 50.5a'],
              'q389': ['g6e.xlarge'], 'q085': ['GShard-600B'], 'q214': ['552.1', '11,390']}
    asyncio.run(run(out, ['q222', 'q085', 'q389', 'q214', 'q496', 'q511'], probes))
