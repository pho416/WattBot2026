"""Offline: find historical per-question predictions for the 60 cohort ids and score them with Score.py on matched ids."""
import json, csv, os, sys, collections, re
sys.path.insert(0, '.'); import Score as sc
A = 'outputs/research/phase2_failure_analysis_20261202/'
gold = {r['id']: r for r in csv.DictReader(open('data/raw/train_QA.csv', encoding='utf-8-sig'))}
ids = set(json.load(open('outputs/research/phase2_live_eval_20261201/COHORT_FROZEN.json'))['ids'])
cur = {r['qid']: r['score'] for r in json.load(open('outputs/research/phase2_live_eval_20261201/PHASE2_RESULTS.json')) if r['in_cohort']}
def sc_(q, v, ref):
    g = gold[q]; ref = ref if isinstance(ref, str) else json.dumps(ref or [])
    b = sc.row_bits(g, {'answer_value': str(v), 'answer_unit': g['answer_unit'], 'ref_id': ref}); f1 = sc.ref_prf(g['ref_id'], ref)[2]
    return round(0.75 * float(b['val']) + 0.2 * float(f1) + 0.05 * float(b.get('na', 0)), 4)
def rows_of(p):
    if p.endswith('.csv'):
        for r in csv.DictReader(open(p, encoding='utf-8-sig', errors='ignore')):
            q = r.get('id') or r.get('question_id') or r.get('qid')
            if q in ids and 'answer_value' in r and 'ref_id' in r: yield q, r['answer_value'], r['ref_id']
    elif p.endswith('.jsonl'):
        for l in open(p, encoding='utf-8', errors='ignore'):
            try: r = json.loads(l)
            except Exception: continue
            if not isinstance(r, dict): continue
            q = r.get('question_id') or r.get('id') or r.get('qid')
            pr = r.get('prediction') if isinstance(r.get('prediction'), dict) else r
            if q in ids and isinstance(pr, dict) and 'answer_value' in pr and 'ref_id' in pr: yield q, pr['answer_value'], pr['ref_id']
res = {}
for root, ds, fs in os.walk('outputs'):
    if 'phase2_' in root: ds[:] = []; continue
    for f in fs:
        if not f.endswith(('.csv', '.jsonl')): continue
        p = os.path.join(root, f)
        try:
            if os.path.getsize(p) > 50e6: continue
            got = {}
            for q, v, ref in rows_of(p): got[q] = sc_(q, v, ref)
        except Exception: continue
        if len(got) >= 3: res[p] = got
json.dump(res, open(A + 'HISTORICAL_MATCHED.json', 'w'), indent=1)
by_n = sorted(res.items(), key=lambda x: -len(x[1]))
for p, got in by_n[:40]:
    n = len(got); h = sum(got.values()) / n; c = sum(cur[q] for q in got) / n
    print(f'{n:3d} hist={h:.4f} cur={c:.4f} d={c-h:+.4f} {p}')
cov = set().union(*[set(g) for g in res.values()]) if res else set()
print('cohort ids with any historical prediction:', len(cov), 'missing:', sorted(ids - cov))
