"""Eval-side (allowlisted exposed gold only) for the adapted-SuRe selector experiment (S0 historical E5 final, S1 native SuRe,
S2 question-conditioned validity/ranking on native summaries, S3 question-conditioned + provenance-preserving summaries).
Citation rule, identical for every arm: selected historical candidate -> historical ref_id; other candidate -> the context ref_ids
quoted in its provenance-preserving (S3) summary, else the historical ref_id."""
import json, re, sys
from decimal import Decimal
from pathlib import Path
M = Path('/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'); sys.path.insert(0, str(M)); sys.path.insert(1, str(M / 'outputs/research/phase2_failure_analysis_20261202'))
import allowlist as al, Score as sc
from repro.stage17.submit_pipeline import parse_ref_id_list
HERE = M / 'outputs/research/sure_native_20261204'; OUT = HERE / 'adapted'
G = al.gold(); C = json.load(open(HERE / 'COHORT.json')); COH = {q: k for k, v in C.items() if isinstance(v, list) for q in v}
rows = {json.loads(l)['qid']: json.loads(l) for l in open(M / 'outputs/research/answer_audit_20261204/EXPOSED_SET.jsonl')}


def grade(q, v, ref):
    g = G[q]; rl = parse_ref_id_list(ref) if not isinstance(ref, list) else ref; r = 'is_blank' if not rl else json.dumps(rl)
    b = sc.row_bits(g, {'answer_value': str(v), 'answer_unit': g.get('answer_unit') or '', 'ref_id': r})
    f1 = float(sc.ref_prf(g['ref_id'], r)[2])
    return bool(b['val']), 0.75 * float(b['val']) + 0.2 * f1 + 0.05 * float(b.get('na', 0)), f1


recs = {}
for f in OUT.glob('worker_*/q*.json'):
    if f.name.endswith('.failed.json'): continue
    d = json.load(open(f)); recs[d['qid']] = d
ARMS = ['S0', 'S1', 'S2', 'S3']; out = []
for q, d in sorted(recs.items()):
    r = rows[q]; visible = set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', r['request']['messages'][1]['content']))
    pool = d['pool']; pok = [grade(q, v, 'x')[0] for v in pool]
    res = {'qid': q, 'set': 'design' if q in COH else 'validation', 'group': COH.get(q, 'validation'), 'pool': pool, 'pool_ok': pok,
           'oracle': any(pok) or grade(q, d['historical'], 'x')[0], 'k': len(pool)}
    for arm in ARMS:
        if arm != 'S0' and 'arms' in d and arm not in d['arms']:
            res[arm] = None; continue
        if arm == 'S0' or 'arms' not in d:
            v, ref = d['historical'], d['historical_ref']; sel = 0 if pool and pool[0] == d['historical'] else None
        else:
            sel = d['arms'][arm]['selected']; v = pool[sel]
            if v == d['historical']: ref = d['historical_ref']
            else:
                cited = [x for x in dict.fromkeys(re.findall(r'\[([A-Za-z0-9_.-]+)\]', d['summaries_pp'][sel])) if x in visible]
                ref = cited or d['historical_ref']
        ok, s, f1 = grade(q, v, ref); res[arm] = {'value': v, 'ok': ok, 'score': s, 'f1': f1}
    res['order'] = {arm: [x[0].split()[-1] == x[1].split()[-1] if x[0] and x[1] else None for x in d['arms'][arm]['ranks_raw'].values()]
                    for arm in ARMS[1:] if arm in d['arms']} if 'arms' in d else {}
    res['verdicts'] = {arm: d['arms'][arm]['verdicts'] for arm in ARMS[1:] if arm in d['arms']} if 'arms' in d else {}
    out.append(res)
json.dump(out, open(OUT / 'RESULTS.json', 'w'), indent=1, ensure_ascii=False)


def table(sub, name):
    n = len(sub)
    if not n: return
    print(f'\n== {name}: n={n}  candidate oracle {sum(r["oracle"] for r in sub)}  multi-candidate {sum(r["k"] >= 2 for r in sub)}')
    one = [r for r in sub if r['k'] >= 2 and sum(r['pool_ok']) == 1]; mixed = [r for r in sub if r['k'] >= 2 and any(r['pool_ok']) and not all(r['pool_ok'])]
    print(f'   {"arm":4} {"value":>7} {"official":>9} {"citeF1":>7} {"exactly-one-correct":>20} {"mixed-pool":>11} {"wins":>5} {"regr":>5}')
    arms_here = [a_ for a_ in ARMS if all(r[a_] is not None for r in sub)]
    for arm in arms_here:
        w = [r['qid'] for r in sub if r[arm]['ok'] and not r['S0']['ok']]; g = [r['qid'] for r in sub if r['S0']['ok'] and not r[arm]['ok']]
        print(f'   {arm:4} {sum(r[arm]["ok"] for r in sub):3}/{n:<3} {sum(r[arm]["score"] for r in sub) / n:9.4f} {sum(r[arm]["f1"] for r in sub) / n:7.3f}'
              f' {sum(r[arm]["ok"] for r in one):>9}/{len(one):<10} {sum(r[arm]["ok"] for r in mixed):>5}/{len(mixed):<5} {len(w):5} {len(g):5}  wins {w} regr {g}')
    for arm in arms_here[1:]:
        o = [x for r in sub for x in r['order'].get(arm, []) if x is not None]
        print(f'   order-inconsistent pair rankings {arm}: {sum(o)}/{len(o)}', end='')
        vv = [v for r in sub for v in r['verdicts'].get(arm, [])]
        tr = [v for r, okl in ((r, r['pool_ok']) for r in sub) for v, ok in zip(r['verdicts'].get(arm, []), okl) if ok]
        fa = [v for r, okl in ((r, r['pool_ok']) for r in sub) for v, ok in zip(r['verdicts'].get(arm, []), okl) if not ok]
        print(f'   | validity True on correct {sum("True" in v for v in tr)}/{len(tr)}, on wrong {sum("True" in v for v in fa)}/{len(fa)}')


table([r for r in out if r['set'] == 'design'], 'DESIGN cohort (20)')
table([r for r in out if r['set'] == 'validation'], 'VALIDATION (independent exposed)')
cost = Decimal(0); calls = 0
for f in OUT.glob('worker_*/calls.jsonl'):
    for l in open(f):
        x = json.loads(l); calls += 1; cost += Decimal(x.get('cost') or 0)
print(f'\nprovider cost {cost} over {calls} calls; cap file {json.load(open(OUT / "SHARED_CAP.json"))}')
print('\nper question (design + validation with multi-candidate pools):')
for r in out:
    if r['k'] >= 2:
        print(f"  {r['qid']} {r['group'][:10]:10} pool {[p[:18] for p in r['pool']]} ok {''.join('T' if x else 'F' for x in r['pool_ok'])} | " +
              ' '.join(f"{a}={'T' if r[a]['ok'] else 'F'}" for a in ARMS if r[a] is not None))
