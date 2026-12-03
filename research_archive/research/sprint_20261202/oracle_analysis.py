"""Paired M1-stage analysis of the oracle ladder. A from v1 (production context, unchanged); B/C from v1 only for questions whose request had no
tail evidence (uncontaminated), otherwise from v2; D from v2 (focus subset). Scores per (question, replicate), averaged per question, paired
differences with standard errors ACROSS QUESTIONS. M1-stage: single raw sample per arm, no E5/verifier/Layer 2."""
import os, sys, json, re, glob, statistics as st
M = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'
os.chdir(M); sys.path.insert(0, M); sys.path.insert(1, M + '/outputs/research/phase2_failure_analysis_20261202'); sys.path.insert(2, M + '/data/raw')
import allowlist as al, Score as sc
from repro.stage15.stage15_runner import parse_native_answer
from repro.stage17.submit_pipeline import parse_ref_id_list
G = al.gold(); R = 'outputs/research/sprint_20261202/'
TYPES = ('Quote', 'Table', 'Figure', 'Math', 'CrossPaper', 'Reconcile')
def score(q, content):
    g = G[q]
    try: p = parse_native_answer(content or '', g['question'], g.get('answer_unit') or 'is_blank', deterministic_v2=True)
    except Exception: p = {'answer_value': 'is_blank', 'ref_id': 'is_blank'}
    rl = parse_ref_id_list(p.get('ref_id')); blank = str(p.get('answer_value')) == 'is_blank'; rr = 'is_blank' if (blank or not rl) else json.dumps(rl)
    b = sc.row_bits(g, {'answer_value': str(p.get('answer_value')), 'answer_unit': g.get('answer_unit') or '', 'ref_id': rr,
                        'ref_url': 'is_blank' if blank else 'x', 'supporting_materials': 'is_blank' if blank else 'x'})
    return 0.75 * float(b['val']) + 0.20 * sc.ref_prf(g['ref_id'], rr)[2] + 0.05 * float(b.get('na', 0)), float(b['val'])
v1 = [json.loads(l) for f in glob.glob(R + 'oracle_ladder/shard_*/results.jsonl') for l in open(f)]
v2 = [json.loads(l) for f in glob.glob(R + 'oracle_ladder2/shard_*/results.jsonl') for l in open(f)]
contaminated = {r['qid'] for r in v2 if r['arm'] in 'BC'}
meta = {r['qid']: r['meta'] for r in v2}
cell = {}
for r in v1:
    if r['arm'] == 'A' or r['qid'] not in contaminated: cell[(r['qid'], r['arm'], r['rep'])] = score(r['qid'], r['content'])
for r in v2: cell[(r['qid'], r['arm'], r['rep'])] = score(r['qid'], r['content'])
qs = sorted({k[0] for k in cell})
def paired(a, b, subset=None, field=0):
    diffs = []; inc = 0
    for q in (subset or qs):
        reps = [rep for rep in (0, 1) if (q, a, rep) in cell and (q, b, rep) in cell]
        if not reps:
            if (q, a, 0) in cell or (q, b, 0) in cell: inc += 1
            continue
        diffs.append(st.mean(cell[(q, b, rep)][field] - cell[(q, a, rep)][field] for rep in reps))
    if not diffs: return 'n/a'
    se = st.stdev(diffs) / len(diffs) ** 0.5 if len(diffs) > 1 else float('nan')
    return f"{b}-{a}: {st.mean(diffs):+.4f} (s.e. {se:.4f}, n_questions={len(diffs)}, incomplete={inc}, better {sum(d>1e-9 for d in diffs)} worse {sum(d<-1e-9 for d in diffs)})"
def mean_arm(arm, subset):
    vals = [st.mean(cell[(q, arm, r)][0] for r in (0, 1) if (q, arm, r) in cell) for q in subset if any((q, arm, r) in cell for r in (0, 1))]
    return f"{st.mean(vals):.4f} (n={len(vals)})" if vals else 'n/a'
print('M1-STAGE ORACLE LADDER (diagnostic ceiling, not production). questions', len(qs), '| B/C re-run (decontaminated) for', len(contaminated))
for a in 'ABC': print('  arm', a, 'mean', mean_arm(a, qs))
print(' ', paired('A', 'B')); print(' ', paired('A', 'C')); print(' ', paired('B', 'C'))
print('  value-only:', paired('A', 'B', field=1), '|', paired('A', 'C', field=1))
for c in ('2026', '2025'):
    sub = [q for q in qs if G[q].get('Cohort') == c]; print(f'  cohort {c}:', paired('A', 'B', sub), '|', paired('A', 'C', sub))
for t in TYPES:
    sub = [q for q in qs if str(G[q].get(t, '0')).strip() in ('1', '1.0')]
    if sub: print(f'  {t:10}', paired('A', 'B', sub), '|', paired('A', 'C', sub))
filt = [q for q in qs if meta.get(q, {}).get('c_filtered')]; fb = [q for q in qs if q in meta and not meta[q].get('c_filtered')]
print('  C actually filters (v2 meta known):', len(filt), paired('B', 'C', filt), '| C falls back to B:', len(fb))
foc = sorted({r['qid'] for r in v2 if r['arm'] == 'D'})
print('FOCUS subset (arm D, complete-evidence oracle):', len(foc), 'questions')
for a in 'ABCD': print('  arm', a, mean_arm(a, foc))
print(' ', paired('A', 'D', foc)); print(' ', paired('B', 'D', foc))
for q in foc:
    m = meta[q]; print(f"   {q} gold {G[q]['answer_value']!r:24} " + ' '.join(f"{a}={st.mean(cell[(q,a,r)][0] for r in (0,1) if (q,a,r) in cell):.2f}" for a in 'ABCD' if any((q,a,r) in cell for r in (0,1))) + f" | ops in B {len(m['ops_in_B'])}/{len(m['ops'])} D {len(m['ops_in_D'])}/{len(m['ops'])}")
