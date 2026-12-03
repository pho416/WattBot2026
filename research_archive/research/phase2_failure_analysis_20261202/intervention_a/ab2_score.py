"""Official-scorer A/B: saved Phase 2 baseline vs packer-top1-on live results. Gold only for allowlisted exposed ids."""
import json, sys, collections
sys.path.insert(0, '.'); sys.path.insert(0, 'outputs/research/phase2_failure_analysis_20261202')
import Score as sc, allowlist as al
from repro.stage17.submit_pipeline import parse_ref_id_list
A = 'outputs/research/phase2_failure_analysis_20261202/intervention_a/'; P = 'outputs/research/phase2_live_eval_20261201/'
G = al.gold()
base = {r['qid']: r for r in json.load(open(P + 'PHASE2_RESULTS.json')) if r['in_cohort']}
bpred = {json.loads(l)['question_id']: json.loads(l) for l in open(P + 'run/mock_predictions.jsonl')}
ab = {json.loads(l)['question_id']: json.loads(l) for l in open(A + 'ab_run2/mock_predictions.jsonl')}
def score(q, v, refs):
    g = G[q]; rl = list(refs); r = 'is_blank' if not rl else json.dumps(rl)
    b = sc.row_bits(g, {'answer_value': v, 'answer_unit': g.get('answer_unit') or '', 'ref_id': r}); f1 = sc.ref_prf(g['ref_id'], r)[2]
    return round(0.75 * float(b['val']) + 0.20 * float(f1) + 0.05 * float(b.get('na', 0)), 4), bool(b['val']), float(f1)
frozen = json.load(open(A + 'AB_SET_FROZEN.json'))['ids']
rows = []
for q in ab:
    p = ab[q]['prediction']; s, ok, f1 = score(q, p.get('answer_value'), parse_ref_id_list(p.get('ref_id')))
    b = base[q]; bp = bpred[q]
    pq = (ab[q].get('planner_repair') or {}).get('final_queries'); bq = (bp.get('planner_repair') or {}).get('final_queries')
    vals = [str(x['parsed'].get('answer_value')) for x in ab[q].get('samples') or []]; bvals = [str(x['parsed'].get('answer_value')) for x in bp.get('samples') or []]
    rows.append({'qid': q, 'type': b['type'], 'gold': G[q]['answer_value'], 'base_answer': b['answer'], 'new_answer': p.get('answer_value'), 'base_score': b['score'], 'new_score': s,
                 'base_val': b['val'], 'new_val': ok, 'base_f1': round(b['f1'], 4), 'new_f1': round(f1, 4), 'delta': round(s - b['score'], 4),
                 'same_planner_queries': pq == bq, 'base_samples': bvals, 'new_samples': vals, 'e5': ab[q]['selection'].get('decision'),
                 'layer2': (ab[q].get('layer2') or {}).get('status'), 'verifier': (ab[q].get('verifier') or {}).get('status')})
json.dump(rows, open(A + 'AB2_RESULTS.json', 'w'), indent=1)
for r in rows: print(r['qid'], r['type'], 'gold', repr(r['gold']), '| base', repr(r['base_answer']), r['base_score'], '-> new', repr(r['new_answer']), r['new_score'], f"({r['delta']:+.4f})", '| val', r['base_val'], '->', r['new_val'], '| f1', r['base_f1'], '->', r['new_f1'], '| same planner queries', r['same_planner_queries'], '| samples', r['base_samples'], '->', r['new_samples'])
n = len(rows); print(f"N={n} base mean {sum(r['base_score'] for r in rows)/n:.4f} -> new mean {sum(r['new_score'] for r in rows)/n:.4f} | net {sum(r['delta'] for r in rows):+.4f} | wins {sum(r['delta']>1e-9 for r in rows)} ties {sum(abs(r['delta'])<=1e-9 for r in rows)} losses {sum(r['delta']<-1e-9 for r in rows)} | acc {sum(r['base_val'] for r in rows)}/{n} -> {sum(r['new_val'] for r in rows)}/{n} | citation F1 {sum(r['base_f1'] for r in rows)/n:.4f} -> {sum(r['new_f1'] for r in rows)/n:.4f}")
led = json.load(open(A + 'ab_run2/mock_ledger.json'))['entries']
print('real spend this A/B: USD', round(sum(float(e.get('actual_cost_usd') or 0) for e in led), 6), '| calls', len(led), collections.Counter(e['arm_id'] for e in led), '| non-completed', [e['status'] for e in led if e['status'] != 'completed'])
