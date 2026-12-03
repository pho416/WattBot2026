import json, glob, sys, os, collections
M = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'; os.chdir(M); sys.path.insert(0, M); sys.path.insert(1, M + '/outputs/research/phase2_failure_analysis_20261202')
import allowlist as al, Score as sc
from repro.stage17.submit_pipeline import parse_ref_id_list
G = al.gold(); E = 'outputs/research/evidence_recovery_20261203'
def official(q, p):
    g = G[q]; rl = parse_ref_id_list(p.get('ref_id')); r = 'is_blank' if not rl else json.dumps(rl)
    bits = sc.row_bits(g, {'answer_value': str(p.get('answer_value')), 'answer_unit': g.get('answer_unit') or '', 'ref_id': r})
    return 0.75 * float(bits['val']) + 0.20 * float(sc.ref_prf(g['ref_id'], r)[2]) + 0.05 * float(bits.get('na', 0)), bool(bits['val'])
B = {json.loads(l)['question_id']: json.loads(l) for f in glob.glob('outputs/research/abc_matched_20261202/B/worker_*/predictions.jsonl') for l in open(f)}
R = {json.loads(l)['question_id']: json.loads(l) for f in glob.glob(f'{E}/exposed/worker_*/predictions.jsonl') for l in open(f)}
t = collections.Counter(); rows = []
for q in sorted(R):
    if q not in G or R[q]['status'] != 'completed': print(q, R[q]['status'], R[q].get('error')); continue
    sb, vb = official(q, B[q]['prediction']); sr, vr = official(q, R[q]['prediction']); sup = R[q]['support']['supported']
    t['n'] += 1; t['B'] += sb; t['R'] += sr; t['vB'] += vb; t['vR'] += vr; t[('sup', sup, vr)] += 1
    adm = R[q]['admission']; rows.append(q)
    print(f"{q} B {sb:.3f} {str(B[q]['prediction'].get('answer_value'))[:16]!r:18} R {sr:.3f} {str(R[q]['prediction'].get('answer_value'))[:16]!r:18} sup {sup!s:5} "
          f"adm {len(adm.get('admitted') or [])}/{adm.get('pool_new')} gated {adm.get('gated_out')} sl {R[q]['source_local'].get('status')} vis {(R[q].get('visual') or {}).get('status')}"
          + ('  DIFF' if abs(sb - sr) > 1e-9 else ''))
n = t['n']
print(f"n={n} official B {t['B']/n:.4f} -> R(unconditional) {t['R']/n:.4f} | value acc {t['vB']}/{n} -> {t['vR']}/{n}")
print('recovered & supported: correct', t[('sup', True, True)], 'wrong', t[('sup', True, False)], '| unsupported: correct', t[('sup', False, True)], 'wrong', t[('sup', False, False)])
cost = sum(float(json.load(open(f))['total_committed_usd']) if False else 0 for f in [])
