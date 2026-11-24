"""Freeze the Stage 13 20-question native evaluation manifest (preparation only; NO provider calls).

Diagnostics (4, reported separately): q222, q469, q565, q511.
Untouched (16): drawn from the 19 training questions whose only appearance anywhere in outputs/research is the
eligible-pool listing of native_multiarm_fresh_cohort/run_20261121T211524Z_multiarm_9539c7dc (never selected, planned,
answered or used in Stages 12-13). Strata from metadata flags only (no answers read): figure (Figure=1),
table/numerical (Table=1 or Math=1, Figure=0), general (rest). All figure and table/numerical questions are taken;
general questions are ordered by SHA-256('stage13-native20|'+id) and the first (16 - others) are taken.
Configurations and request reuse are recorded from the offline builds; untouched questions need planner calls first.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DIAGNOSTIC = ['q222', 'q469', 'q565', 'q511']
UNTOUCHED_POOL = ['q052', 'q053', 'q063', 'q088', 'q387', 'q390', 'q436', 'q438', 'q439', 'q445', 'q452', 'q454',
                  'q510', 'q522', 'q546', 'q566', 'q571', 'q573', 'q574']
POOL_SOURCE = 'outputs/research/native_multiarm_fresh_cohort/run_20261121T211524Z_multiarm_9539c7dc/FRESH_COHORT_MANIFEST.json'
COST = {'planner_mean_usd': 0.000039, 'answer_mean_usd': 0.001026, 'answer_max_usd': 0.002275,
        'answer_reservation_usd': 0.008663,
        'source': 'outputs/research/native_a_vs_bd_c2_failure_eval/a_vs_bd_c2_2aeaacdc_916e0bcb/BUDGET_LEDGER.json (6 planner, 34 answer calls)'}


def main(out, configs_json):
    out = Path(out)
    configs = json.loads(configs_json)  # {name: description}; first is the control
    meta = pd.read_csv(ROOT / 'data/raw/train_QA.csv', dtype=str,
                       usecols=['id', 'question', 'answer_unit', 'Table', 'Figure', 'Math']).fillna('')
    meta = meta.set_index('id')
    strata = {}
    for q in UNTOUCHED_POOL:
        r = meta.loc[q]
        strata[q] = 'figure' if r.Figure == '1' else ('table_numerical' if '1' in (r.Table, r.Math) else 'general')
    fixed = [q for q in UNTOUCHED_POOL if strata[q] != 'general']
    general = sorted((q for q in UNTOUCHED_POOL if strata[q] == 'general'),
                     key=lambda q: hashlib.sha256(f'stage13-native20|{q}'.encode()).hexdigest())
    untouched = sorted(fixed + general[:16 - len(fixed)])
    ev = {q['question_id']: q for q in json.loads((out / 'EVAL_MANIFEST.json').read_text(encoding='utf-8'))['questions']}
    integ = {}
    import csv
    for r in csv.DictReader((out / 'INTEGRATED_OFFLINE_ABLATION.csv').open(encoding='utf-8')):
        integ[(r['question_id'], r['arm'])] = r['request_sha256']
    rres = {}
    for l in (out / 'R_RESULTS.jsonl').read_text(encoding='utf-8').splitlines():
        r = json.loads(l)
        rres[(r['question_id'], r['config'])] = r['request_sha256']

    def req(qid, arm):
        return integ.get((qid, arm))
    native = json.loads((ROOT / 'outputs/research/native_a_vs_bd_c2_failure_eval/a_vs_bd_c2_2aeaacdc_916e0bcb/CANDIDATE_REQUEST_MANIFEST.json').read_text())
    answered = {r['ledger_request_sha256'] for r in native['records']}
    diag = []
    for q in DIAGNOSTIC:
        hashes = {a: req(q, a) for a in configs}
        distinct = sorted({h for h in hashes.values() if h})
        diag.append({'question_id': q, 'role': 'diagnostic', 'planner': 'frozen (EVAL_MANIFEST.json)',
                     'planner_source_sha256': ev[q]['planner']['source_sha256'], 'request_sha256': hashes,
                     'distinct_requests': len(distinct),
                     'byte_identical_to_control': [a for a, h in hashes.items() if h == hashes[next(iter(configs))]],
                     'already_answered_in_native_run': sorted(h for h in distinct if h in answered),
                     'new_answer_calls': len([h for h in distinct if h not in answered])})
    unt = [{'question_id': q, 'role': 'untouched', 'stratum': strata[q], 'planner': 'NOT YET FROZEN (1 paid planner call)',
            'question_sha256': hashlib.sha256(meta.loc[q].question.encode()).hexdigest()} for q in untouched]
    n_cfg = len(configs)
    diag_answers = sum(d['new_answer_calls'] for d in diag)
    unt_answers_max = len(unt) * n_cfg
    est = {'planner_calls': len(unt), 'diagnostic_answer_calls': diag_answers,
           'untouched_answer_calls_upper_bound': unt_answers_max,
           'untouched_answer_calls_note': 'byte-identical requests across configurations are sent once; the true count is '
                                          'known only after planner freeze + offline build',
           'expected_usd': round(len(unt) * COST['planner_mean_usd'] + (diag_answers + unt_answers_max) * COST['answer_mean_usd'], 4),
           'worst_case_usd': round(len(unt) * COST['planner_mean_usd'] * 3 + (diag_answers + unt_answers_max) * COST['answer_max_usd'], 4),
           'reservation_usd': round((diag_answers + unt_answers_max) * COST['answer_reservation_usd'] + len(unt) * 0.000613, 4),
           'cost_basis': COST}
    m = {'schema': 'wattbot-stage13-native20-manifest-v1', 'status': 'FROZEN_PREPARATION_ONLY_NO_PAID_CALLS',
         'configurations': configs, 'diagnostic': diag, 'untouched': unt,
         'untouched_selection': {'pool': UNTOUCHED_POOL, 'pool_source': POOL_SOURCE, 'strata': strata,
                                 'rule': __doc__.strip().split('\n\n')[0]},
         'reporting': 'diagnostic and untouched results must be reported separately; diagnostics never count as validation',
         'estimate': est}
    body = json.dumps(m, indent=1, ensure_ascii=False)
    m['manifest_sha256'] = hashlib.sha256(body.encode()).hexdigest()
    (out / 'NATIVE20_EVALUATION_MANIFEST.json').write_text(json.dumps(m, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print(json.dumps({'untouched': untouched, 'strata': {q: strata[q] for q in untouched}, 'estimate': est,
                      'diagnostic': [(d['question_id'], d['distinct_requests']) for d in diag]}, indent=1))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
