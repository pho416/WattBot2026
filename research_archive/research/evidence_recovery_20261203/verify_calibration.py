import json, sys, glob, collections, csv, importlib.util, os
M = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'; W = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/wt_sprint'
os.chdir(M); sys.path.insert(0, M); sys.path.insert(1, M + '/outputs/research/phase2_failure_analysis_20261202')
import wattbot; wattbot.__path__.append(W + '/wattbot')
s = importlib.util.spec_from_file_location('ec', W + '/wattbot/cp_evidence_completion.py'); ec = importlib.util.module_from_spec(s); s.loader.exec_module(ec)
import allowlist as al, Score as sc
G = al.gold(); D = 'outputs/research/phase2_failure_analysis_20261202'
ok = lambda q, p: bool(sc.row_bits(G[q], {'answer_value': str(p.get('answer_value')), 'answer_unit': G[q].get('answer_unit') or '', 'ref_id': 'x'})['val'])
Q = {r['id']: r for r in csv.DictReader(open('data/raw/train_QA.csv', encoding='utf-8-sig')) if r['id'] in al.ALLOW}
items = []
A, Actx = {}, {}
for run in ('sl_run', 'sl_run2'):
    for l in open(f'{D}/{run}/sl_predictions.jsonl'): r = json.loads(l); A[r['question_id']] = r['prediction']
    for l in open(f'{D}/{run}/requests.jsonl'):
        x = json.loads(l)
        if x['stage'] == 'm1:1': Actx[x['question_id']] = x['request']
items += [('A', q, A[q], Actx[q]) for q in A if q in G]
for f in glob.glob('outputs/research/abc_matched_20261202/B/worker_*/predictions.jsonl'):
    for l in open(f):
        r = json.loads(l); items.append(('B', r['question_id'], r['prediction'], r['enriched_request']))
for f in glob.glob('outputs/research/evidence_recovery_20261203/exposed/worker_*/predictions.jsonl'):
    for l in open(f):
        r = json.loads(l); items.append(('R', r['question_id'], r['prediction'], r['enriched_request']))
T = collections.Counter(); wrong_verified = []
for arm, q, p, req in items:
    v = ec.verify_answer(p, req, ec.profile(Q[q]['question'], Q[q]['answer_unit'])); c = ok(q, p)
    T[(v['type'], v['verified'], c)] += 1
    if v['verified'] and not c: wrong_verified.append((arm, q, v['type'], str(p.get('answer_value'))[:30]))
for typ in sorted({k[0] for k in T}):
    vc, vw, uc, uw = T[(typ, True, True)], T[(typ, True, False)], T[(typ, False, True)], T[(typ, False, False)]
    print(f'{typ:15} verified: {vc} correct / {vw} wrong | unverified: {uc} correct / {uw} wrong')
print('verified-but-wrong:', wrong_verified)
