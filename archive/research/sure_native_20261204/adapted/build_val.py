"""Freeze the informative validation cohort for the frozen adapted-SuRe selector (S3; S2 where budget permits).

Universe: the 55 exposed questions with a saved production record (EXPOSED_SET) outside the 20-question design cohort.
Candidate pool per question (gold-free construction):
  historical final answer_value + every distinct answer_value harvested from saved prediction artifacts (pool.py walker; prompts
  removed, records containing gold skipped), deduplicated by mutual scorer-equivalence; is_blank never a candidate.
  Fairness: a non-historical candidate is kept only if it comes from the same production context (its E5 samples) or its value is
  stated verbatim in that context (every number, thousands separators removed; or the whole term, case-insensitive).
  Size: historical + up to 3 alternatives ranked by number of source experiments, then lexicographically.
Eval-side (allowlisted exposed gold): pools are labelled mixed (>=1 correct and >=1 wrong) or not; wrong alternatives are typed.
Cohort: all mixed pools (validation_mixed) + up to 15 preservation controls = multi-candidate pools whose candidates are all correct
  (deterministic order by sha256). Single-candidate questions are deterministic (= historical) and get no API calls.
Writes VAL_COHORT.json (frozen before any inference)."""
import hashlib, json, re, sys
from collections import defaultdict
from pathlib import Path
M = Path('/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'); HERE = M / 'outputs/research/sure_native_20261204'; OUT = HERE / 'adapted'
sys.path.insert(0, str(M)); sys.path.insert(1, str(M / 'outputs/research/phase2_failure_analysis_20261202')); sys.path.insert(2, str(HERE))
import allowlist as al, Score as sc
from adapted import same, to_value

C = json.load(open(HERE / 'COHORT.json')); DESIGN = {q for v in C.values() if isinstance(v, list) for q in v}
rows = {json.loads(l)['qid']: json.loads(l) for l in open(M / 'outputs/research/answer_audit_20261204/EXPOSED_SET.jsonl')}
IDS = [q for q in rows if q not in DESIGN]; assert set(IDS) <= set(al.ALLOW)
DROP = {'request', 'messages', 'body', 'prompt', 'system_addendum', 'effective', 'wire'}
AV = re.compile(r'"answer_value"\s*:\s*"((?:[^"\\]|\\.)*)"')


def walk(o, out):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in DROP: continue
            if k == 'answer_value' and isinstance(v, (str, int, float)): out.append(str(v))
            else: walk(v, out)
    elif isinstance(o, list):
        for v in o: walk(v, out)
    elif isinstance(o, str) and '"answer_value"' in o:
        for m in AV.findall(o):
            try: out.append(json.loads(f'"{m}"'))
            except Exception: out.append(m)


harv = defaultdict(lambda: defaultdict(set))
for line in open(sys.argv[1]):
    f = (M / 'outputs' / line.strip()).resolve(); parts = f.relative_to(M / 'outputs').parts
    src = parts[1] if parts[0] == 'research' else parts[0]
    for l in open(f, errors='ignore'):
        if '"gold' in l: continue
        try: d = json.loads(l)
        except Exception: continue
        if not isinstance(d, dict): continue
        q = d.get('qid') or d.get('question_id') or d.get('id')
        if q not in rows or q in DESIGN: continue
        vals = []; walk(d, vals)
        for v in vals:
            v = v.strip()
            if v and v.lower() not in ('is_blank', 'n/a', 'none', 'null'): harv[q][v].add(src)


def stated(v, ctx, unit):
    c = re.sub(r'(?<=\d),(?=\d{3})', '', ctx)
    if unit != 'is_blank':
        ns = re.findall(r'(?<![\d.])-?\d+(?:\.\d+)?', re.sub(r'(?<=\d),(?=\d{3})', '', v))
        return bool(ns) and all(re.search(rf'(?<![\d.]){re.escape(n.lstrip("-"))}(?![\d])', c) for n in ns)
    t = v.strip('()[] ').lower()
    parts = [p.strip() for p in re.split(r',|\band\b', t) if p.strip()] if v.startswith(('(', '[')) else [t]
    return all(p in c.lower() for p in parts)


def val_ok(q, v):
    g = al.gold()[q]
    return bool(sc.row_bits(g, {'answer_value': str(v), 'answer_unit': g.get('answer_unit') or '', 'ref_id': 'x'})['val'])


def wrong_type(alt, hist_like, unit):
    """Gold-free typing of a wrong alternative relative to a correct candidate."""
    a, b = alt.lower().strip('()[] '), hist_like.lower().strip('()[] ')
    if re.sub(r'[^a-z0-9]|\band\b', '', a) == re.sub(r'[^a-z0-9]|\band\b', '', b): return 'answer_format'
    if {a, b} & {'true', 'false', 'yes', 'no'} and {a, b} & {'1', '0'}: return 'answer_format'
    na = re.findall(r'\d+(?:\.\d+)?', a); nb = re.findall(r'\d+(?:\.\d+)?', b)
    if (alt.startswith(('(', '[')) != hist_like.startswith(('(', '['))) or (na and na == nb) or a in ('true', 'false', 'yes', 'no'):
        return 'answer_format'
    if unit == 'is_blank' and (a in b or b in a): return 'benchmark_convention_span'
    if unit != 'is_blank' or (na and nb): return 'measurement_binding'
    return 'semantic'


dropped = defaultdict(list)
cohort = {'mixed': [], 'controls_all_correct': [], 'single_candidate': [], 'no_correct': []}; pools = {}
for q in IDS:
    r = rows[q]; unit = r['unit']; hist = str(r['prediction'].get('answer_value')); ctx = r['request']['messages'][1]['content']
    e5 = {str(s.get('answer_value')) for s in r['samples']}
    pool = [] if hist == 'is_blank' else [hist]; srcs = {hist: ['historical']}
    cands = sorted(harv[q].items(), key=lambda kv: (-len(kv[1]), kv[0]))
    for v0, s in cands:
        v = to_value(v0, unit)
        if any(same(v, p, unit) for p in pool): continue
        if not (v0 in e5 or stated(v, ctx, unit)):
            dropped[q].append(v); continue
        if len(pool) >= 4: break
        pool.append(v); srcs[v] = sorted(s)
    ok = [val_ok(q, v) for v in pool]
    rec = {'qid': q, 'unit': unit, 'pool': pool, 'sources': srcs, 'pool_ok': ok, 'previously_run_frozen_s3': (OUT / 'worker_5' / f'{q}.json').exists() or any((OUT / f'worker_{w}' / f'{q}.json').exists() for w in (6, 7, 8))}
    if len(pool) < 2: cohort['single_candidate'].append(q)
    elif not any(ok): cohort['no_correct'].append(q)
    elif all(ok): cohort['controls_all_correct'].append(q)
    else:
        right = pool[ok.index(True)]
        rec['wrong_types'] = {v: wrong_type(v, right, unit) for v, o in zip(pool, ok) if not o}
        cohort['mixed'].append(q)
    pools[q] = rec
cohort['controls_all_correct'] = sorted(cohort['controls_all_correct'], key=lambda q: hashlib.sha256(('ctl:' + q).encode()).hexdigest())[:15]
json.dump({'rule': __doc__, 'cohort': cohort, 'pools': pools}, open(OUT / 'VAL_COHORT.json', 'w'), indent=1, ensure_ascii=False)
for k, v in cohort.items(): print(k, len(v), v[:40])
lost = {q: [v for v in vs if val_ok(q, v)] for q, vs in dropped.items()}
print('fairness filter removed', sum(len(v) for v in dropped.values()), 'candidates; questions where a removed candidate was correct and the pool had no correct alternative:', [q for q, v in lost.items() if v and not any(pools[q]['pool_ok'][1:])])
k_mixed = sum(len(pools[q]['pool']) for q in cohort['mixed']); print('mixed candidates', k_mixed)
for q in cohort['mixed']:
    p = pools[q]; print(' ', q, p['pool'], ''.join('T' if o else 'F' for o in p['pool_ok']), p['wrong_types'])
