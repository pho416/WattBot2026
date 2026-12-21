"""Stage 12D offline ablation on frozen exact requests (zero provider calls; network blocked).

Arms: BD_C2 (unchanged control), BD_C2_O (anchor co-occurrence recall), BD_C2_V (scoped figure ties),
BD_C2_OV (O then V). No T arm: the BF re-evaluation found no table capability worth integrating.

Cohorts:
  cohort17     the 17-question native A vs BD_C2 run (frozen BD_C2 bodies, genuine planners)
  independent  Option C (24) + Stage 9 B/BD/BF (10) development cohorts minus every cohort17 question;
               archived BD physical requests (hash-verified) -> C2 re-applied -> mechanisms.
Mechanisms run before any label is read; the label probe runs afterwards on the frozen outputs.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from wattbot.native.bd_c2_builder import offline_guard  # noqa: E402
from repro.stage12 import anchor_recall; from wattbot.visual import figure_ties  # noqa: E402
from wattbot.evidence import c2_requests as c2  # noqa: E402
from wattbot.common import digest, file_hash  # noqa: E402
from wattbot.contracts import ContractError  # noqa: E402

R = ROOT / 'outputs/research'
NATIVE = R / 'native_a_vs_bd_c2_failure_eval/a_vs_bd_c2_2aeaacdc_916e0bcb'
INDEPENDENT_RUNS = {
    'option_c': (R / 'full_development_evaluation/paid_runs/option_c_6e7b8f003a29',
                 R / 'backbone_api_budget/allocations/canonical_option_c_6e7b8f003a29'),
    'stage9_bdbf': (R / 'stage9_b_bd_bf_native/stage9_b_bd_bf_253cc83f_666bd47f',
                    R / 'backbone_api_budget/allocations/canonical_stage9_b_bd_bf_253cc83f_666bd47f'),
}
FTS = R / 'stage8d_hybrid_evidence/offline_run_20261121_v13/authenticated_kohaku_nodes_fts5.sqlite'
INDEX = R / 'backbone_duel_20261114/kohaku_index/native.db'
REFERENCE = R / 'linux_migration_20261115/upstream/kohaku'
ARMS = ('BD_C2', 'BD_C2_O', 'BD_C2_V', 'BD_C2_OV')


def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8-sig'))


def inputs(qids):
    import pandas as pd  # input columns only
    f = pd.read_csv(ROOT / 'data/raw/train_QA.csv', dtype=str, usecols=['id', 'question', 'answer_unit']).fillna('')
    return {r.id: (r.question, r.answer_unit) for r in f.itertuples(index=False) if r.id in qids}


def cohort17():
    man = read(NATIVE / 'CANDIDATE_REQUEST_MANIFEST.json')
    recs = {(r['question_id'], r['arm']): r for r in man['records']}
    bodies = {(b['question_id'], b['arm']): b['body'] for b in
              map(json.loads, gzip.open(NATIVE / 'REQUEST_BODIES.jsonl.gz', 'rt', encoding='utf-8'))}
    items = {q['id']: q for q in read(NATIVE / 'FROZEN_QUESTION_MANIFEST.json')['questions']}
    out = []
    for qid in man['included_questions']:
        body = bodies[(qid, 'BD_C2')]
        if digest(body) != recs[(qid, 'BD_C2')]['ledger_request_sha256']:
            raise ContractError(f'Frozen BD_C2 body hash mismatch: {qid}')
        out.append({'cohort': 'cohort17', 'question_id': qid, 'question': items[qid]['question'],
                    'answer_unit': items[qid]['answer_unit'], 'bd_c2': body,
                    'node_ids': recs[(qid, 'BD_C2')]['node_ids'], 'source': 'native run frozen BD_C2'})
    return out


def independent(parsed, sources, contract, exclude):
    out = []
    for name, (run, alloc) in INDEPENDENT_RUNS.items():
        prompts = read(run / 'PROMPT_AND_EVIDENCE_LIVE.jsonl')
        prompts = prompts['records'] if isinstance(prompts, dict) else prompts
        by_hash = {}
        for e in read(alloc / 'global_budget.json')['entries']:
            if e['status'] == 'completed':
                by_hash.setdefault(e['request_hash'], e['number'])
        qids = [x['question_id'] for x in prompts if x['arm'] == 'BD' and x['question_id'] not in exclude]
        text = inputs(set(qids))
        for rec in prompts:
            if rec['arm'] != 'BD' or rec['question_id'] in exclude:
                continue
            n = by_hash.get(rec['request_sha256'])
            if n is None:
                raise ContractError(f"Archived BD request not found: {name}/{rec['question_id']}")
            bd = read(alloc / f'request-{n:04d}.json')
            if digest(bd) != rec['request_sha256']:
                raise ContractError('Archived BD request hash mismatch')
            body, receipt = c2.prepare_native_arm_request('BD_C2', bd, root=ROOT, parsed=parsed, sources=sources,
                                                          node_ids=rec['node_ids'], task_contract=contract)
            q, unit = text[rec['question_id']]
            out.append({'cohort': f'independent:{name}', 'question_id': rec['question_id'], 'question': q,
                        'answer_unit': unit, 'bd_c2': body, 'node_ids': rec['node_ids'],
                        'source': f'{alloc.name}/request-{n:04d}.json + C2',
                        'c2_inserted_in_independent_rebuild': bool(receipt['selected_source_spans'])})
    return out


def run(out):
    out = Path(out)
    sys.path.insert(0, str(REFERENCE / 'src'))
    from wattbot.native.production_run import configure_native_environment
    configure_native_environment(ROOT)
    from kohakurag.datastore import KVaultNodeStore
    from wattbot.native.kohaku_live import NATIVE_ANSWER_CONTRACT_CLARITY_V1 as CONTRACT
    parsed, sources = c2.load_authenticated_corpus(ROOT)
    tmp = Path(tempfile.mkdtemp(prefix='kv-working-copy-', dir=out))
    rows, bodies, receipts = [], [], []
    try:
        shutil.copyfile(INDEX, tmp / 'native.db')
        if file_hash(tmp / 'native.db') != '3ce039bb8c166f3aa5c306135197d10b2b5dd277b651976801b20ff3e54edc14':
            raise ContractError('KVault working copy hash mismatch')
        store = KVaultNodeStore(tmp / 'native.db', dimensions=1024)
        fts = sqlite3.connect(f'file:{FTS.as_posix()}?mode=ro', uri=True)
        with offline_guard() as guard:
            items = cohort17()
            items += independent(parsed, sources, CONTRACT, {i['question_id'] for i in items})
            for it in items:
                arms, rec_arm, timing = {'BD_C2': it['bd_c2']}, {}, {}
                t = time.perf_counter()
                arms['BD_C2_O'], rec_arm['O'] = anchor_recall.apply(it['bd_c2'], it['question'], fts=fts, store=store,
                                                                    task_contract=CONTRACT)
                again, _ = anchor_recall.apply(it['bd_c2'], it['question'], fts=fts, store=store, task_contract=CONTRACT)
                timing['O'] = time.perf_counter() - t
                t = time.perf_counter()
                arms['BD_C2_V'], rec_arm['V'] = figure_ties.apply(it['bd_c2'], it['question'], it['answer_unit'],
                                                                  it['node_ids'], root=ROOT, parsed=parsed,
                                                                  sources=sources, task_contract=CONTRACT)
                again_v, _ = figure_ties.apply(it['bd_c2'], it['question'], it['answer_unit'], it['node_ids'],
                                               root=ROOT, parsed=parsed, sources=sources, task_contract=CONTRACT)
                timing['V'] = time.perf_counter() - t
                arms['BD_C2_OV'], rec_arm['OV'] = figure_ties.apply(arms['BD_C2_O'], it['question'], it['answer_unit'],
                                                                    it['node_ids'], root=ROOT, parsed=parsed,
                                                                    sources=sources, task_contract=CONTRACT)
                base = digest(it['bd_c2'])
                for arm, body in arms.items():
                    ident = c2.request_identity(body)
                    rows.append({'cohort': it['cohort'], 'question_id': it['question_id'], 'arm': arm,
                                 'request_sha256': ident['ledger_request_sha256'], 'wire_bytes': ident['wire_bytes'],
                                 'changed_vs_bd_c2': ident['ledger_request_sha256'] != base,
                                 'growth_bytes': ident['wire_bytes'] - len(c2.wire_bytes(it['bd_c2'])),
                                 'under_256000': ident['wire_bytes'] <= c2.MAX_REQUEST_BYTES,
                                 'baseline_prefix_preserved': body['messages'][1]['content'].split(c2.ANSWER_CONTRACT_MARKER)[0]
                                 .startswith(it['bd_c2']['messages'][1]['content'].split(c2.ANSWER_CONTRACT_MARKER)[0]),
                                 'deterministic': (digest(again) == digest(arms['BD_C2_O'])) if arm == 'BD_C2_O' else
                                 (digest(again_v) == digest(arms['BD_C2_V'])) if arm == 'BD_C2_V' else True,
                                 'mechanism_seconds': round(timing.get(arm[-1], 0.0), 3) if arm in ('BD_C2_O', 'BD_C2_V') else 0.0})
                    bodies.append({'cohort': it['cohort'], 'question_id': it['question_id'], 'arm': arm, 'body': body})
                receipts.append({'cohort': it['cohort'], 'question_id': it['question_id'], 'source': it['source'],
                                 'O': rec_arm['O'], 'V': rec_arm['V'], 'OV': rec_arm['OV']})
                print(it['cohort'], it['question_id'], 'O' if rec_arm['O']['changed'] else '-',
                      'V' if rec_arm['V']['changed'] else '-', flush=True)
        if guard.attempts:
            raise ContractError(f'Network attempted: {guard.attempts}')
        fts.close()
    finally:
        store = None
        import gc
        gc.collect()
        shutil.rmtree(tmp, ignore_errors=True)
    with gzip.open(out / 'ABLATION_BODIES.jsonl.gz', 'wt', encoding='utf-8') as h:
        for b in bodies:
            h.write(json.dumps(b, ensure_ascii=False, sort_keys=True) + '\n')
    (out / 'ABLATION_MECHANISM_RECEIPTS.json').write_text(json.dumps(receipts, indent=2, ensure_ascii=False, default=str)
                                                          + '\n', encoding='utf-8')
    with (out / 'ABLATION_STRUCTURAL.csv').open('w', encoding='utf-8', newline='') as h:
        w = csv.DictWriter(h, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return rows


if __name__ == '__main__':
    if len(sys.argv) > 2:  # post-diagnostic sensitivity run (disclosed): override the frozen DF_MAX
        anchor_recall.DF_MAX = int(sys.argv[2])
    run(sys.argv[1])
