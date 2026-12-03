import json, sys, glob, csv, collections
M = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'; W = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/wt_sprint'
import os; os.chdir(M); sys.path.insert(0, M); sys.path.insert(1, M + '/outputs/research/phase2_failure_analysis_20261202')
import wattbot; wattbot.__path__.append(W + '/wattbot')
import importlib.util
spec = importlib.util.spec_from_file_location('ec', W + '/wattbot/cp_evidence_completion.py'); ec = importlib.util.module_from_spec(spec); spec.loader.exec_module(ec)
import allowlist as al, Score as sc
G = al.gold(); D = 'outputs/research/phase2_failure_analysis_20261202'
def val_ok(q, p):
    g = G[q]; return bool(sc.row_bits(g, {'answer_value': str(p.get('answer_value')), 'answer_unit': g.get('answer_unit') or '', 'ref_id': 'x'})['val'])
rows = []
A, Actx = {}, {}
for run in ('sl_run', 'sl_run2'):
    for l in open(f'{D}/{run}/sl_predictions.jsonl'): r = json.loads(l); A[r['question_id']] = r['prediction']
    for l in open(f'{D}/{run}/requests.jsonl'):
        x = json.loads(l)
        if x['stage'] == 'm1:1': Actx[x['question_id']] = x['request']
Q = {r['id']: r for r in csv.DictReader(open('data/raw/train_QA.csv', encoding='utf-8-sig')) if r['id'] in al.ALLOW}
for q in A:
    if q not in G: continue
    prof = ec.profile(Q[q]['question'], Q[q]['answer_unit'])
    s = ec.evidence_support(A[q], Actx[q], prof); rows.append(('A', q, s['supported'], val_ok(q, A[q]), s['reason']))
for f in glob.glob('outputs/research/abc_matched_20261202/B/worker_*/predictions.jsonl'):
    for l in open(f):
        r = json.loads(l); q = r['question_id']
        if q not in G or r['status'] != 'completed': continue
        prof = ec.profile(Q[q]['question'], Q[q]['answer_unit'])
        s = ec.evidence_support(r['prediction'], r['enriched_request'], prof); rows.append(('B', q, s['supported'], val_ok(q, r['prediction']), s['reason']))
for arm in ('A', 'B'):
    c = collections.Counter((sup, ok) for a, _, sup, ok, _ in rows if a == arm)
    n_sup = c[(True, True)] + c[(True, False)]; n_uns = c[(False, True)] + c[(False, False)]
    print(arm, 'supported: n', n_sup, 'acc', round(c[(True, True)] / max(1, n_sup), 3), '| unsupported: n', n_uns, 'acc', round(c[(False, True)] / max(1, n_uns), 3))
print('unsupported-correct examples', [(a, q, r) for a, q, s, ok, r in rows if not s and ok][:12])
print('supported-wrong', [(a, q, r) for a, q, s, ok, r in rows if s and not ok])
