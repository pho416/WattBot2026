"""Eval-side (allowlisted exposed gold): independent derivation and adjudication vs historical predictions."""
import json, sys
from pathlib import Path
M = Path('/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'); sys.path.insert(0, str(M)); sys.path.insert(1, str(M / 'outputs/research/phase2_failure_analysis_20261202'))
import allowlist as al, Score as sc
from repro.stage17.submit_pipeline import parse_ref_id_list
G = al.gold()
D = Path(sys.argv[1]) if len(sys.argv) > 1 else M / 'outputs/research/answer_audit_20261204/exposed'


def grade(q, p):
    g = G[q]; rl = parse_ref_id_list(p.get('ref_id')); r = 'is_blank' if not rl else json.dumps(rl)
    bits = sc.row_bits(g, {'answer_value': str(p.get('answer_value')), 'answer_unit': g.get('answer_unit') or '', 'ref_id': r})
    f1 = float(sc.ref_prf(g['ref_id'], r)[2])
    return bool(bits['val']), 0.75 * float(bits['val']) + 0.2 * f1 + 0.05 * float(bits.get('na', 0)), f1


der = {json.loads(l)['qid']: json.loads(l) for f in D.glob('worker_*/derive.jsonl') for l in open(f) if json.loads(l).get('status') == 'completed'}
adj = {json.loads(l)['qid']: json.loads(l) for f in D.glob('worker_*/adjudicate.jsonl') for l in open(f) if json.loads(l).get('status') == 'completed'}
tot = {'hist': [0, 0.0, 0.0], 'derived': [0, 0.0, 0.0], 'adjudicated': [0, 0.0, 0.0]}
dis = []
for q, d in sorted(der.items()):
    hv, hs, hf = grade(q, d['historical']); dv, ds, df = grade(q, d['derived'])
    a = adj.get(q); chosen = a['chosen'] if a else None
    fin = d['derived'] if (not d['agree'] and chosen == 'derived') else d['historical']
    fv, fs, ff = grade(q, fin)
    for k, (v, s, f) in (('hist', (hv, hs, hf)), ('derived', (dv, ds, df)), ('adjudicated', (fv, fs, ff))):
        tot[k][0] += v; tot[k][1] += s; tot[k][2] += f
    if not d['agree']:
        dis.append((q, hv, dv, chosen, str(d['historical']['answer_value'])[:22], str(d['derived']['answer_value'])[:22], G[q]['answer_value'][:22]))
n = len(der)
print(f'n={n}')
for k, (v, s, f) in tot.items():
    print(f'  {k:12} value {v}/{n}  official {s / n:.4f}  citeF1 {f / n:.3f}')
wrong_hist = [q for q, d in der.items() if not grade(q, d['historical'])[0]]
print(f'\ndisagreements {len(dis)}; historical wrong overall {len(wrong_hist)} -> flagged by disagreement {sum(1 for x in dis if not x[1])}/{len(wrong_hist)}')
print('  qid   hist_ok derived_ok adjudicator  | historical | derived | gold')
for x in dis:
    print(f'  {x[0]} {str(x[1]):5}   {str(x[2]):5}   {str(x[3]):10} | {x[4]} | {x[5]} | {x[6]}')
