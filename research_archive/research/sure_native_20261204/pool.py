"""Zero-cost: incremental oracle coverage of SuRe candidates over ALL saved candidates for the 20-question cohort.
Harvests every answer_value in saved prediction artifacts (jsonl files listing a cohort qid; prompt/request fields removed;
records containing a 'gold' key skipped; files named gold/ledger/oracle/grade/score/result skipped). Graded via allowlist only."""
import json, re, sys
from collections import defaultdict
from pathlib import Path
M = Path('/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'); HERE = M / 'outputs/research/sure_native_20261204'
sys.path.insert(0, str(M)); sys.path.insert(1, str(M / 'outputs/research/phase2_failure_analysis_20261202')); sys.path.insert(2, str(HERE))
import allowlist as al
from eval import val_ok, to_value
C = json.load(open(HERE / 'COHORT.json')); IDS = {q for v in C.values() if isinstance(v, list) for q in v}
assert IDS <= set(al.ALLOW)
DROP = {'request', 'messages', 'body', 'prompt', 'system_addendum', 'effective', 'wire'}
AV = re.compile(r'"answer_value"\s*:\s*"((?:[^"\\]|\\.)*)"')
units = {json.loads(l)['qid']: json.loads(l)['unit'] for l in open(M / 'outputs/research/answer_audit_20261204/EXPOSED_SET.jsonl')}


def walk(o, out):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in DROP: continue
            if k == 'answer_value' and isinstance(v, (str, int, float)): out.append(str(v))
            else: walk(v, out)
    elif isinstance(o, list):
        for v in o: walk(v, out)
    elif isinstance(o, str) and '"answer_value"' in o:
        out.extend(json.loads(f'"{m}"') if '\\' in m else m for m in AV.findall(o))


pool = defaultdict(lambda: defaultdict(set))       # qid -> value -> sources
files = [Path(l.strip()) for l in open(sys.argv[1])]
for f in files:
    f = (M / 'outputs' / f).resolve()
    if 'sure_native_20261204' in str(f): continue
    src = str(f.relative_to(M / 'outputs')).split('/')[1] if 'research' in str(f) else str(f.relative_to(M / 'outputs')).split('/')[0]
    for line in open(f, errors='ignore'):
        try: d = json.loads(line)
        except Exception: continue
        if not isinstance(d, dict): continue
        q = d.get('qid') or d.get('question_id') or d.get('id')
        if q not in IDS or '"gold' in line: continue
        vals = []; walk(d, vals)
        for v in vals:
            v = v.strip()
            if v and v.lower() not in ('is_blank', 'n/a', 'none'): pool[q][v].add(src)
R = {r['qid']: r for r in json.load(open(HERE / 'RESULTS.json'))}
rep = []
for q in sorted(IDS):
    r = R[q]; vals = pool[q]
    graded = {v: val_ok(q, v) for v in vals}
    right = sorted(v for v, ok in graded.items() if ok)
    rep.append({'qid': q, 'group': r['group'], 'hist_ok': r['hist_ok'], 'n_distinct': len(vals), 'pool_oracle': bool(right),
                'pool_right_values': {v: sorted(vals[v]) for v in right}, 'pool_wrong_values': {v: sorted(vals[v]) for v, ok in graded.items() if not ok},
                'sure_oracle': r['oracle_ok'], 'sure_cands': r['cand_values'], 'sure_new_correct': r['oracle_ok'] and not right})
json.dump(rep, open(HERE / 'POOL_COVERAGE.json', 'w'), indent=1, ensure_ascii=False)
n = len(rep)
print(f"n={n} historical {sum(r['hist_ok'] for r in rep)}  all-saved-pool oracle {sum(r['pool_oracle'] for r in rep)}  "
      f"SuRe oracle {sum(r['sure_oracle'] for r in rep)}  pool+SuRe {sum(r['pool_oracle'] or r['sure_oracle'] for r in rep)}  hist+SuRe {sum(r['hist_ok'] or r['sure_oracle'] for r in rep)}")
print('SuRe-only correct (not in any saved candidate):', [r['qid'] for r in rep if r['sure_new_correct']])
for r in rep:
    print(f"{r['qid']} {r['group'][:8]:8} hist {str(r['hist_ok'])[0]} pool {str(r['pool_oracle'])[0]} sure {str(r['sure_oracle'])[0]} distinct {r['n_distinct']:3} | right: {list(r['pool_right_values'])[:3]} | sources: {sorted({s for v in r['pool_right_values'].values() for s in v})[:4]}")
