"""Post-freeze scoring for the native20 run (development labels are read only here, after PREDICTION_FREEZE).

Reuses the official-score machinery of archive/repro/native_a_vs_bd_c2/analyze.py (_scorer, _frame_row, _metrics,
probe). Cohorts: diagnostic (4) and untouched (16), reported separately. Pairs: BD_C2_V vs BD_C2 (figure ties),
BD_C2_F_V vs BD_C2_V (lexical fusion), BD_C2_F_V vs BD_C2. Writes OFFICIAL_SCORES.json, PER_QUESTION_RESULTS.csv,
PAIRED_COMPARISON.csv, CHANGE_ATTRIBUTION.csv, SELECTION_DECISION.json.
"""
from __future__ import annotations

import csv
from datetime import datetime, timezone
from decimal import Decimal
import gzip
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from repro.native_a_vs_bd_c2.analyze import _frame_row, _metrics, _scorer, probe, read  # noqa: E402
from wattbot.common import file_hash  # noqa: E402
from wattbot.contracts import ContractError  # noqa: E402

CONFIGS = ('BD_C2', 'BD_C2_V', 'BD_C2_F_V')
PAIRS = (('BD_C2', 'BD_C2_V', 'figure_ties'), ('BD_C2_V', 'BD_C2_F_V', 'lexical_fusion'), ('BD_C2', 'BD_C2_F_V', 'combined'))


def score(run):
    import pandas as pd
    run = Path(run).resolve()
    freeze = read(run / 'PREDICTION_FREEZE.json')
    if file_hash(run / 'NATIVE_PREDICTIONS.jsonl') != freeze['native_predictions_sha256']:
        raise ContractError('Predictions changed after freeze')
    if (run / 'OFFICIAL_SCORES.json').exists():
        raise ContractError('Already scored; refusing to rescore')
    manifest = read(run / 'FROZEN_QUESTION_MANIFEST.json')
    req = read(run / 'CANDIDATE_REQUEST_MANIFEST.json')
    recs = {(r['question_id'], r['config']): r for r in req['records']}
    preds = [json.loads(l) for l in (run / 'NATIVE_PREDICTIONS.jsonl').read_text(encoding='utf-8').splitlines() if l]
    by = {(p['question_id'], p['config']): p for p in preds}
    with gzip.open(run / 'REQUEST_BODIES.jsonl.gz', 'rt', encoding='utf-8') as h:
        bodies = {(b['question_id'], b['config']): b['body'] for b in map(json.loads, h)}
    qids = freeze['question_ids']
    cohorts = {'diagnostic': manifest['diagnostic_question_ids'], 'untouched': manifest['untouched_question_ids']}
    scorer = _scorer()
    accessed = datetime.now(timezone.utc).isoformat()
    labels = pd.read_csv(ROOT / 'data/raw/train_QA.csv', dtype=str)
    labels = labels[labels.id.isin(qids)].copy()
    if len(labels) != len(qids):
        raise ContractError('Labels incomplete')
    frames = {c: pd.DataFrame([_frame_row(by[(q, c)]) for q in qids]) for c in CONFIGS}
    metrics, detail = {}, {}
    for c in CONFIGS:
        metrics[c] = {name: _metrics(scorer, labels, frames[c], qs)[0] for name, qs in cohorts.items()}
        detail[c] = _metrics(scorer, labels, frames[c], qids)[1:]
    ref = {r['id']: r for r in labels.to_dict('records')}
    cohort_of = {q: n for n, qs in cohorts.items() for q in qs}
    per, evid = [], {}
    for q in qids:
        y = ref[q]
        for c in CONFIGS:
            p, (bits, prf, rows) = by[(q, c)], detail[c]
            sub = p['prediction']['submission']
            ev = probe(bodies[(q, c)], y)
            evid[(q, c)] = ev
            blank = scorer.is_blank(sub.get('answer_value'))
            usage = p.get('usage') or {}
            per.append({'question_id': q, 'cohort': cohort_of[q], 'config': c, 'final_answer': sub.get('answer_value'),
                        'final_unit': sub.get('answer_unit'), 'cited_ref_id': sub.get('ref_id'),
                        'ground_truth': y['answer_value'], 'ground_truth_ref_id': y['ref_id'],
                        'answer_correct': bool(bits[q]['val']), 'citation_precision': prf[q][0],
                        'citation_recall': prf[q][1], 'citation_f1': prf[q][2], 'official_row_contribution': rows[q],
                        'false_abstention': blank and not scorer.is_blank(y['answer_value']),
                        'incorrect_nonblank': (not blank) and not bool(bits[q]['val']),
                        'evidence_status': ev['evidence_status'], 'gold_quote_coverage': ev['quote_coverage'],
                        'gold_documents_in_request': ev['gold_documents_in_request'],
                        'answer_literal_in_request': ev['answer_literal_in_request'],
                        'request_sha256': p['request_sha256'], 'request_wire_bytes': p['request_wire_bytes'],
                        'lexical': recs[(q, c)]['lexical'], 'c2_inserted': recs[(q, c)]['c2_inserted'],
                        'v_policy': recs[(q, c)]['v_policy'], 'shared_response_configs': '|'.join(p['shared_response_configs']),
                        'unit_source': p['unit_source'], 'response_id': p['response_id'],
                        'prompt_tokens': usage.get('prompt_tokens'), 'completion_tokens': usage.get('completion_tokens'),
                        'actual_cost_usd': p['actual_cost_usd'], 'latency_seconds': p['latency_seconds'],
                        'finish_reason': p['finish_reason'], 'explanation': sub.get('explanation')})
    row = {(r['question_id'], r['config']): r for r in per}
    pairs, attrib = [], []
    for a, b, mech in PAIRS:
        for q in qids:
            ra_, rb = row[(q, a)], row[(q, b)]
            same_req = ra_['request_sha256'] == rb['request_sha256']
            ds = rb['official_row_contribution'] - ra_['official_row_contribution']
            out = 'WIN' if ds > 1e-12 else ('LOSS' if ds < -1e-12 else 'TIE')
            pairs.append({'pair': f'{b}_vs_{a}', 'mechanism': mech, 'question_id': q, 'cohort': cohort_of[q],
                          'requests_identical': same_req, f'answer_{a}': ra_['final_answer'], f'answer_{b}': rb['final_answer'],
                          'correct_a': ra_['answer_correct'], 'correct_b': rb['answer_correct'],
                          'citation_f1_a': ra_['citation_f1'], 'citation_f1_b': rb['citation_f1'],
                          'row_a': ra_['official_row_contribution'], 'row_b': rb['official_row_contribution'],
                          'row_delta': ds, 'outcome': out})
            if same_req or (ra_['final_answer'] == rb['final_answer'] and ra_['cited_ref_id'] == rb['cited_ref_id']):
                continue
            ea, eb = evid[(q, a)], evid[(q, b)]
            evidence_changed = (ea['evidence_status'], ea['answer_literal_in_request'], ea['quote_coverage']) != \
                               (eb['evidence_status'], eb['answer_literal_in_request'], eb['quote_coverage'])
            if ra_['final_answer'] == rb['final_answer']:
                origin = 'citation behavior'
            elif evidence_changed:
                origin = {'figure_ties': 'vector evidence', 'lexical_fusion': 'lexical fusion'}.get(mech, 'lexical fusion and/or vector evidence')
            else:
                origin = f'model reasoning (gold-evidence probe unchanged; request differs via {mech})'
            attrib.append({'pair': f'{b}_vs_{a}', 'question_id': q, 'cohort': cohort_of[q], 'answer_a': ra_['final_answer'],
                           'answer_b': rb['final_answer'], 'ref_a': ra_['cited_ref_id'], 'ref_b': rb['cited_ref_id'],
                           'evidence_a': ea['evidence_status'], 'evidence_b': eb['evidence_status'],
                           'answer_literal_a': ea['answer_literal_in_request'], 'answer_literal_b': eb['answer_literal_in_request'],
                           'row_delta': ds, 'automatic_origin': origin})
    for path, rows_ in ((run / 'PER_QUESTION_RESULTS.csv', per), (run / 'PAIRED_COMPARISON.csv', pairs),
                        (run / 'CHANGE_ATTRIBUTION.csv', attrib)):
        with path.open('w', encoding='utf-8-sig', newline='') as h:
            keys = sorted({k for r in rows_ for k in r}, key=lambda k: list(rows_[0]).index(k) if rows_ and k in rows_[0] else 99) if rows_ else ['none']
            w = csv.DictWriter(h, fieldnames=keys)
            w.writeheader()
            w.writerows(rows_)

    def tally(pair, qs):
        rs = [r for r in pairs if r['pair'] == pair and r['question_id'] in qs]
        return {'wins': [r['question_id'] for r in rs if r['outcome'] == 'WIN'],
                'losses': [r['question_id'] for r in rs if r['outcome'] == 'LOSS'],
                'ties': sum(r['outcome'] == 'TIE' for r in rs),
                'accuracy_fixes': [r['question_id'] for r in rs if r['correct_b'] and not r['correct_a']],
                'accuracy_regressions': [r['question_id'] for r in rs if r['correct_a'] and not r['correct_b']],
                'identical_requests': sum(r['requests_identical'] for r in rs)}
    paired = {f'{b}_vs_{a}': {n: tally(f'{b}_vs_{a}', qs) for n, qs in cohorts.items()} for a, b, _ in PAIRS}
    u = paired['BD_C2_F_V_vs_BD_C2_V']['untouched']
    v = paired['BD_C2_V_vs_BD_C2']['untouched']
    adopt_f = not u['losses'] and len(u['wins']) >= 1
    decision = {'rule': read(run / 'protocol.json')['selection_rule'], 'applied_to': 'untouched cohort (16), official row score',
                'BD_C2_F_V_vs_BD_C2_V_untouched': u, 'BD_C2_V_vs_BD_C2_untouched': v,
                'selected': 'BD_C2_F_V' if adopt_f else ('BD_C2_V' if not v['losses'] else 'BD_C2'),
                'no_post_hoc_threshold_change': True}
    ledger = read(run / 'BUDGET_LEDGER.json')
    att = ledger['physical_attempts']
    spend = {'physical_requests': len(att), 'planner_requests': sum(e['candidate'].endswith('_planner') for e in att),
             'answer_requests': sum(not e['candidate'].endswith('_planner') for e in att),
             'actual_usd': ledger['actual_confirmed_charges_usd'],
             'reused_prior_run_responses': sorted({p['question_id'] for p in preds if p['unit_source'] == 'REUSE_PRIOR_RUN'})}
    for c in CONFIGS:
        for n, qs in cohorts.items():
            ps = [by[(q, c)] for q in qs]
            spend.setdefault('per_config', {}).setdefault(c, {})[n] = {
                'median_wire_bytes': sorted(p['request_wire_bytes'] for p in ps)[len(ps) // 2],
                'prompt_tokens': sum((p.get('usage') or {}).get('prompt_tokens', 0) for p in ps),
                'completion_tokens': sum((p.get('usage') or {}).get('completion_tokens', 0) for p in ps),
                'mean_latency_seconds': round(sum(p['latency_seconds'] or 0 for p in ps) / len(ps), 2),
                'attributed_cost_usd_if_unshared': str(sum((Decimal(str(p.get('original_cost_usd') or p['actual_cost_usd'] or 0))
                                                            for p in ps), Decimal(0)))}
    out = {'scorer_sha256': file_hash(ROOT / 'Score.py'), 'labels_first_accessed_at': accessed,
           'prediction_freeze_sha256': file_hash(run / 'PREDICTION_FREEZE.json'), 'cohorts': cohorts,
           'metrics': metrics, 'paired': paired, 'spend': spend, 'selection': decision,
           'evidence_coverage': {c: {n: {s: sum(evid[(q, c)]['evidence_status'] == s for q in qs)
                                         for s in sorted({evid[(q, c)]['evidence_status'] for q in qids for c in CONFIGS})}
                                     for n, qs in cohorts.items()} for c in CONFIGS}}
    (run / 'OFFICIAL_SCORES.json').write_text(json.dumps(out, indent=2, default=str) + '\n', encoding='utf-8')
    (run / 'SELECTION_DECISION.json').write_text(json.dumps(decision, indent=2, default=str) + '\n', encoding='utf-8')
    return out


if __name__ == '__main__':
    r = score(sys.argv[1])
    print(json.dumps({k: r[k] for k in ('metrics', 'paired', 'spend', 'selection', 'evidence_coverage')}, indent=1, default=str))
