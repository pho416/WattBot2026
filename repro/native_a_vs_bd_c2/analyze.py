"""Post-freeze scoring for the A vs BD_C2 failure-cohort run (reads development labels only after freeze).

score     -> OFFICIAL_SCORES.json, PER_QUESTION_RESULTS.csv, PAIRED_COMPARISON.csv
finalize  -> COMPLETION_RECEIPT.json (hashes of every deliverable; run after the reports are written)
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
from decimal import Decimal
import gzip
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from wattbot.common import file_hash  # noqa: E402
from wattbot.contracts import ContractError  # noqa: E402
from repro.failure_candidate_comparison.probe_evidence import probe  # noqa: E402

SCORER_SHA = '73f3099ae1e680f71abddc5be8a6fd462c693ad021289acf3022f261c7edd5c4'
ARMS = ('A', 'BD_C2')
WEIGHTS = {'val': 0.75, 'ref': 0.20, 'na': 0.05}  # Score.score docstring weights (unit weight 0)


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def _scorer():
    if file_hash(ROOT / 'Score.py') != SCORER_SHA:
        raise ContractError('Official scorer hash changed')
    spec = importlib.util.spec_from_file_location('wattbot_official_score', ROOT / 'Score.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _frame_row(pred):
    sub = pred['prediction']['submission']
    blank = str(sub.get('answer_value', '')).strip().casefold() == 'is_blank'
    # Same submission mapping as the Stage 9 / Option C executors' _score.
    return {'id': pred['question_id'], 'answer_value': sub.get('answer_value'), 'answer_unit': sub.get('answer_unit'),
            'ref_id': sub.get('ref_id'), 'explanation': sub.get('explanation') or 'Native Kohaku answer',
            'ref_url': 'is_blank' if blank else '', 'supporting_materials': 'is_blank' if blank else ''}


def _metrics(scorer, labels, frame, qids):
    import pandas as pd
    if not qids:
        return {'n': 0}
    y = labels[labels.id.isin(qids)].copy()
    p = frame[frame.id.isin(qids)].copy()
    official = scorer.score(y.copy(), p.copy(), 'id', verbose=False)
    payload = ['answer_value', 'answer_unit', 'ref_id']  # exactly what Score.score passes to row_bits
    yi, pi = y.astype(str).set_index('id'), p[['id'] + payload].astype(str).set_index('id')
    bits = {q: scorer.row_bits(yi.loc[q][payload], pi.loc[q][payload]) for q in qids}
    prf = {q: scorer.ref_prf(yi.loc[q]['ref_id'], pi.loc[q]['ref_id']) for q in qids}
    if scorer.REF_SCORE != 'f1':
        raise ContractError('Scorer REF_SCORE changed')
    # Official overall = 0.75*mean(val) + 0.20*mean(ref F1) + 0.05*mean(na); per-row contribution:
    rows = {q: WEIGHTS['val'] * float(bits[q]['val']) + WEIGHTS['ref'] * float(prf[q][2])
            + WEIGHTS['na'] * float(bits[q]['na']) for q in qids}
    gold_blank = {q: scorer.is_blank(yi.loc[q]['answer_value']) for q in qids}
    pred_blank = {q: scorer.is_blank(pi.loc[q]['answer_value']) for q in qids}
    n = len(qids)
    out = {'n': n, 'official_score': official, 'mean_row_contribution': sum(rows.values()) / n,
           'correct': sum(bool(bits[q]['val']) for q in qids),
           'accuracy': sum(bool(bits[q]['val']) for q in qids) / n,
           'citation_precision': sum(prf[q][0] for q in qids) / n, 'citation_recall': sum(prf[q][1] for q in qids) / n,
           'citation_f1': sum(prf[q][2] for q in qids) / n,
           'correct_abstentions': sum(gold_blank[q] and pred_blank[q] for q in qids),
           'false_abstentions': sum(pred_blank[q] and not gold_blank[q] for q in qids),
           'incorrect_nonblank': sum((not pred_blank[q]) and not bool(bits[q]['val']) for q in qids)}
    if abs(out['official_score'] - out['mean_row_contribution']) > 1e-9:
        raise ContractError('Per-row contributions do not reproduce the official score')
    return out, bits, prf, rows


def score(run):
    import pandas as pd
    run = Path(run).resolve()
    freeze = read(run / 'PREDICTION_FREEZE.json')
    if file_hash(run / 'NATIVE_PREDICTIONS.jsonl') != freeze['native_predictions_sha256']:
        raise ContractError('Native predictions changed after freeze')
    if (run / 'OFFICIAL_SCORES.json').exists():
        raise ContractError('Scores already written; refusing to rescore')
    req = read(run / 'CANDIDATE_REQUEST_MANIFEST.json')
    manifest = read(run / 'FROZEN_QUESTION_MANIFEST.json')
    items = {q['id']: q for q in manifest['questions']}
    preds = [json.loads(l) for l in (run / 'NATIVE_PREDICTIONS.jsonl').read_text(encoding='utf-8').splitlines() if l]
    by = {(p['question_id'], p['arm']): p for p in preds}
    completed = [q for q in freeze['question_ids'] if all((q, a) in by for a in ARMS)]
    with gzip.open(run / 'REQUEST_BODIES.jsonl.gz', 'rt', encoding='utf-8') as handle:
        bodies = {(b['question_id'], b['arm']): b['body'] for b in map(json.loads, handle)}
    recs = {(r['question_id'], r['arm']): r for r in req['records']}
    scorer = _scorer()
    accessed = datetime.now(timezone.utc).isoformat()  # first label access in this run
    labels = pd.read_csv(ROOT / 'data/raw/train_QA.csv', dtype=str)
    labels = labels[labels.id.isin(completed)].copy()
    if len(labels) != len(completed):
        raise ContractError('Development labels incomplete for completed questions')
    frames = {a: pd.DataFrame([_frame_row(by[(q, a)]) for q in completed]) for a in ARMS}
    primary = [q for q in completed if q in manifest['primary_question_ids']]
    optional = [q for q in completed if q in manifest['optional_question_ids']]
    cohorts = {'primary': primary, 'optional': optional, 'combined': completed}
    results, detail = {}, {}
    for arm in ARMS:
        results[arm] = {}
        for name, qids in cohorts.items():
            m = _metrics(scorer, labels, frames[arm], qids)
            results[arm][name] = m[0] if isinstance(m, tuple) else m
        detail[arm] = _metrics(scorer, labels, frames[arm], completed)[1:]
    ref = {r['id']: r for r in labels.to_dict('records')}
    per_rows, pair_rows = [], []
    for q in completed:
        y = ref[q]
        pair = {'question_id': q, 'cohort': items[q]['cohort'], 'ground_truth': y['answer_value']}
        for arm in ARMS:
            p, (bits, prf, rows) = by[(q, arm)], detail[arm]
            sub = p['prediction']['submission']
            rec, body = recs[(q, arm)], bodies[(q, arm)]
            ev = probe(body, y)
            usage = p.get('usage') or {}
            blank = scorer.is_blank(sub.get('answer_value'))
            gold_blank = scorer.is_blank(y['answer_value'])
            per_rows.append({
                'question_id': q, 'cohort': items[q]['cohort'], 'arm': arm, 'question': items[q]['question'],
                'answer_unit': items[q]['answer_unit'], 'final_answer': sub.get('answer_value'),
                'final_unit': sub.get('answer_unit'), 'cited_ref_id': sub.get('ref_id'),
                'ground_truth': y['answer_value'], 'ground_truth_ref_id': y['ref_id'],
                'answer_correct': bool(bits[q]['val']), 'citation_precision': prf[q][0],
                'citation_recall': prf[q][1], 'citation_f1': prf[q][2],
                'score_val_component': float(bits[q]['val']), 'score_ref_component': float(prf[q][2]),
                'score_na_component': float(bits[q]['na']), 'official_row_contribution': rows[q],
                'false_abstention': blank and not gold_blank, 'correct_abstention': blank and gold_blank,
                'incorrect_nonblank': (not blank) and not bool(bits[q]['val']),
                'evidence_status': ev['evidence_status'], 'gold_quote_coverage': ev['quote_coverage'],
                'gold_documents_in_request': ev['gold_documents_in_request'],
                'answer_literal_in_request': ev['answer_literal_in_request'],
                'figure_based_reference': ev['figure_based_reference'],
                'table_based_reference': ev['table_based_reference'],
                'request_sha256': p['request_sha256'], 'request_wire_bytes': rec['wire_bytes'],
                'context_source_arm': rec['context_source_arm'], 'node_count': rec['node_count'],
                'c2_inserted': rec.get('c2_inserted', False),
                'c2_spans': json.dumps(rec.get('c2_spans', []), ensure_ascii=False),
                'query_source': rec['query_source'], 'execution_position': p['execution_position'],
                'response_id': p['response_id'], 'serving_model': p['serving_model'], 'provider': p['provider'],
                'prompt_tokens': usage.get('prompt_tokens'), 'completion_tokens': usage.get('completion_tokens'),
                'actual_cost_usd': p['actual_cost_usd'], 'latency_seconds': p['latency_seconds'],
                'finish_reason': p['finish_reason'], 'explanation': sub.get('explanation')})
            pair.update({f'{arm}_answer': sub.get('answer_value'), f'{arm}_correct': bool(bits[q]['val']),
                         f'{arm}_citation_f1': prf[q][2], f'{arm}_row_score': rows[q],
                         f'{arm}_evidence_status': ev['evidence_status']})
        a, b = pair['A_row_score'], pair['BD_C2_row_score']
        pair['official_row_outcome'] = 'BD_C2_WIN' if b > a else ('A_WIN' if a > b else 'TIE')
        pair['accuracy_outcome'] = ('BD_C2_FIX' if pair['BD_C2_correct'] and not pair['A_correct'] else
                                    'BD_C2_REGRESSION' if pair['A_correct'] and not pair['BD_C2_correct'] else
                                    'BOTH_CORRECT' if pair['A_correct'] else 'BOTH_WRONG')
        pair['same_answer'] = pair['A_answer'] == pair['BD_C2_answer']
        pair['c2_inserted'] = recs[(q, 'BD_C2')].get('c2_inserted', False)
        pair['requests_identical'] = recs[(q, 'A')]['ledger_request_sha256'] == recs[(q, 'BD_C2')]['ledger_request_sha256']
        pair_rows.append(pair)
    for path, rows in ((run / 'PER_QUESTION_RESULTS.csv', per_rows), (run / 'PAIRED_COMPARISON.csv', pair_rows)):
        with path.open('w', encoding='utf-8-sig', newline='') as handle:
            w = csv.DictWriter(handle, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    def tally(qids):
        rows = [r for r in pair_rows if r['question_id'] in qids]
        return {k: sum(r['official_row_outcome'] == k for r in rows) for k in ('BD_C2_WIN', 'A_WIN', 'TIE')} | {
            'accuracy_fixes': [r['question_id'] for r in rows if r['accuracy_outcome'] == 'BD_C2_FIX'],
            'accuracy_regressions': [r['question_id'] for r in rows if r['accuracy_outcome'] == 'BD_C2_REGRESSION'],
            'score_wins': [r['question_id'] for r in rows if r['official_row_outcome'] == 'BD_C2_WIN'],
            'score_regressions': [r['question_id'] for r in rows if r['official_row_outcome'] == 'A_WIN']}
    ledger = read(run / 'BUDGET_LEDGER.json')
    attempts = ledger['physical_attempts']
    out = {'scorer_sha256': SCORER_SHA, 'labels_first_accessed_at': accessed,
           'prediction_freeze_sha256': file_hash(run / 'PREDICTION_FREEZE.json'),
           'denominators': {'intended_primary': len(manifest['primary_question_ids']),
                            'intended_optional': len(manifest['optional_question_ids']),
                            'included_in_schedule': len(req['answer_schedule']),
                            'completed_pairs': len(completed), 'completed_primary': len(primary),
                            'completed_optional': len(optional),
                            'blocked_primary': req['blocked_primary'],
                            'excluded_optional': read(run / 'OPTIONAL_INCLUSION_DECISION.json')['excluded']},
           'metrics': results,
           'paired': {name: tally(qids) for name, qids in cohorts.items()},
           'spend': {'physical_requests': len(attempts),
                     'planner_requests': sum(e['candidate'].endswith('_planner') for e in attempts),
                     'answer_requests': sum(not e['candidate'].endswith('_planner') for e in attempts),
                     'actual_usd': ledger['actual_confirmed_charges_usd'],
                     'prompt_tokens': {a: sum((by[(q, a)].get('usage') or {}).get('prompt_tokens', 0) for q in completed) for a in ARMS},
                     'completion_tokens': {a: sum((by[(q, a)].get('usage') or {}).get('completion_tokens', 0) for q in completed) for a in ARMS},
                     'answer_usd': {a: str(sum((Decimal(str(by[(q, a)]['actual_cost_usd'])) for q in completed), Decimal(0))) for a in ARMS},
                     'mean_latency_seconds': {a: sum(by[(q, a)]['latency_seconds'] for q in completed) / max(1, len(completed)) for a in ARMS}}}
    out_path = run / 'OFFICIAL_SCORES.json'
    out_path.write_text(json.dumps(out, indent=2, default=str) + '\n', encoding='utf-8')
    return out


def finalize(run, decision, status):
    run = Path(run).resolve()
    scores = read(run / 'OFFICIAL_SCORES.json')
    names = ['FROZEN_QUESTION_MANIFEST.json', 'CANDIDATE_REQUEST_MANIFEST.json', 'PREFLIGHT_RECEIPT.json',
             'AUTHORIZATION_AND_BUDGET_RECEIPT.json', 'NATIVE_PREDICTIONS.jsonl', 'PER_QUESTION_RESULTS.csv',
             'PAIRED_COMPARISON.csv', 'FAILURE_ANALYSIS.md', 'CANDIDATE_DECISION.md', 'OFFICIAL_SCORES.json',
             'OPTIONAL_INCLUSION_DECISION.json', 'PLANNER_FREEZE.json', 'PREDICTION_FREEZE.json',
             'BUDGET_LEDGER.json', 'LOCAL_PREFLIGHT.json', 'protocol.json', 'authorization.json',
             'authorization.receipt.json', 'ownership_receipt.json', 'REQUEST_BODIES.jsonl.gz']
    receipt = {'schema': 'wattbot-native-a-vs-bd-c2-completion-v1', 'run_id': run.name, 'status': status,
               'decision': decision, 'completed_at': datetime.now(timezone.utc).isoformat(),
               'denominators': scores['denominators'], 'metrics': scores['metrics'], 'paired': scores['paired'],
               'spend': scores['spend'], 'proof_calls': 0, 'score_py_sha256': file_hash(ROOT / 'Score.py'),
               'candidate_json_sha256': file_hash(ROOT / 'configs/inference/candidate.json'),
               'candidate_json_unchanged': file_hash(ROOT / 'configs/inference/candidate.json') ==
                   read(run / 'protocol.json')['candidate_sha256'],
               'stage8f_runner_sha256_unchanged': file_hash(ROOT / 'repro/stage8f/native_multiarm_runner.py') ==
                   '022cda2c1eb89bdbe1cd6d737f538886ca230f314a4852231a4d2329099ce3b1',
               'git_staged_or_committed': False, 'kaggle_submission': False,
               'deliverables_sha256': {n: file_hash(run / n) for n in names if (run / n).exists()},
               'code_sha256': {p: file_hash(ROOT / p) for p in ('repro/native_a_vs_bd_c2/eval.py',
                                                                 'repro/native_a_vs_bd_c2/analyze.py',
                                                                 'repro/native_a_vs_bd_c2/table_group_fix.py',
                                                                 'tests/test_native_multiarm_visual_subrow_groups.py')}}
    (run / 'COMPLETION_RECEIPT.json').write_text(json.dumps(receipt, indent=2, default=str) + '\n', encoding='utf-8')
    return receipt


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('action', choices=('score', 'finalize'))
    ap.add_argument('--run-dir', type=Path, required=True)
    ap.add_argument('--decision')
    ap.add_argument('--status', default='COMPLETED')
    a = ap.parse_args()
    if a.action == 'score':
        r = score(a.run_dir)
        print(json.dumps({k: r[k] for k in ('denominators', 'metrics', 'paired', 'spend')}, indent=2, default=str))
    else:
        finalize(a.run_dir, a.decision, a.status)
        print('completion receipt written')


if __name__ == '__main__':
    main()
