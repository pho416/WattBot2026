"""Offline only. (1) Re-score the 60-question cohort with Score.score() (official top-level). (2) Candidate-pool oracle over saved M1 samples. Gold used only here."""
import json, csv, sys, collections, io, contextlib
sys.path.insert(0, '.')
import pandas as pd, Score as sc
from repro.stage17.submit_pipeline import parse_ref_id_list
O = 'outputs/research/phase2_live_eval_20261201/'; A = 'outputs/research/phase2_failure_analysis_20261202/'
gold = {r['id']: r for r in csv.DictReader(open('data/raw/train_QA.csv', encoding='utf-8-sig'))}
ids = json.load(open(O + 'COHORT_FROZEN.json'))['ids']
recs = {json.loads(l)['question_id']: json.loads(l) for l in open(O + 'run/mock_predictions.jsonl')}
sol = pd.DataFrame([{k: gold[q][k] for k in ('id', 'answer_value', 'answer_unit', 'ref_id', 'Quote', 'Table', 'Figure', 'Math', 'is_NA', 'CrossPaper', 'Reconcile')} for q in ids])
sub = pd.DataFrame([{'id': q, **{k: recs[q]['prediction'].get(k) for k in ('answer_value', 'answer_unit', 'ref_id', 'explanation')}} for q in ids])
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    official = sc.score(sol.copy(), sub.copy(), 'id', verbose=True)
print(buf.getvalue()); print('OFFICIAL Score.score =', round(official, 6))

def score(q, v, refs):
    g = gold[q]; r = 'is_blank' if not refs else json.dumps(list(refs))
    b = sc.row_bits(g, {'answer_value': v, 'answer_unit': g.get('answer_unit') or '', 'ref_id': r}); _, _, f1 = sc.ref_prf(g['ref_id'], r)
    return round(0.75 * float(b['val']) + 0.20 * float(f1) + 0.05 * float(b.get('na', 0)), 4), bool(b['val']), float(f1)

out = []
for q in ids:
    r = recs[q]; p = r['prediction']; final = score(q, p['answer_value'], parse_ref_id_list(p.get('ref_id')))
    cands = []
    for i, s in enumerate(r.get('samples') or []):
        parsed = s.get('parsed') or {}; gr = s.get('grounding') or {}
        v = parsed.get('answer_value'); refs = gr['kept'] if 'kept' in gr else parse_ref_id_list(parsed.get('ref_id'))
        if str(v).strip().lower() == 'is_blank': refs = []
        sv, ok, f1 = score(q, v, refs); cands.append({'i': i, 'answer_value': v, 'refs': refs, 'score': sv, 'val': ok, 'f1': round(f1, 3)})
    final_ok = final[1]
    groups = collections.defaultdict(list)
    for c in cands: groups[str(c['answer_value']).strip().lower()].append(c)
    sel_key = str(p['answer_value']).strip().lower()
    same = max([c['score'] for c in groups.get(sel_key, [])] + [final[0]])   # best representative of the selected answer cluster (or final)
    out.append({'qid': q, 'final': final[0], 'final_val': final_ok, 'n': len(cands), 'oracle': max([c['score'] for c in cands] + [final[0]]),
                'any_val': any(c['val'] for c in cands) or final_ok, 'same_answer_ceiling': same,
                'cross_answer_recoverable': (not final_ok) and any(c['val'] for c in cands),
                'all_wrong': not any(c['val'] for c in cands), 'cands': cands, 'final_answer': p['answer_value'], 'final_refs': parse_ref_id_list(p.get('ref_id')), 'gold': gold[q]['answer_value'], 'gold_refs': gold[q]['ref_id']})
n = len(out); m = lambda k: sum(x[k] for x in out) / n
print(f"n={n} current={m('final'):.4f} best_candidate_oracle={m('oracle'):.4f} answer_oracle_acc={m('any_val'):.4f} same_answer_ceiling={m('same_answer_ceiling'):.4f}")
print('cross-answer recoverable (final wrong, a sample right):', [x['qid'] for x in out if x['cross_answer_recoverable']])
print('all candidates wrong:', [x['qid'] for x in out if x['all_wrong']])
print('same-answer citation gains:', [(x['qid'], x['final'], x['same_answer_ceiling']) for x in out if x['same_answer_ceiling'] > x['final'] + 1e-9])
xa = [x['qid'] for x in out if x['cross_answer_recoverable']]
cross = sum((max([c['score'] for c in x['cands'] if c['val']]) if x['qid'] in xa else x['final']) for x in out) / n
print(f'cross-answer adjudication ceiling (fix value only where a correct sample exists, best-scoring such sample) = {cross:.4f}')
json.dump(out, open(A + 'ORACLE.json', 'w'), indent=1, default=str)
