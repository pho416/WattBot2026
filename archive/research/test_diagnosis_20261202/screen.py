"""Gold-free screen of all 317 submission predictions (read-only artifacts). Writes SCREEN.json."""
import json, glob, csv, re, collections
O = 'outputs/submission_20261202/'
test = {r['id']: r for r in csv.DictReader(open('data/raw/test_Q.csv', encoding='utf-8-sig'))}
final = {r['id']: r for r in csv.DictReader(open(O + 'final_numeric/submission_numeric.csv', encoding='utf-8'))}
recs, reqs = {}, {}
for d in glob.glob(O + 'shard_*/run') + glob.glob(O + 'resume_*/run') + ['outputs/submission_smoke_20261202/shard_0/run']:
    if 'smoke' not in d:
        for l in open(d + '/mock_predictions.jsonl'):
            r = json.loads(l); recs[r['question_id']] = r
    for l in open(d + '/requests.jsonl'):
        x = json.loads(l)
        if x['stage'] == 'm1:1': reqs.setdefault(x['question_id'], x['request']['messages'][1]['content'])
YEAR = re.compile(r'\b(19[89]\d|20[0-3]\d)\b')
STOP = set('what which when where who how does did was were are is the and for that this with from into about their there than then also only both each many much most more less have has had been being will would could should using used per its not yet any all can may such these those other according reported paper study approximately roughly total number amount value'.split())
def nums(s): 
    out = []
    for x in re.findall(r'-?\d[\d,]*\.?\d*', s or ''):
        try: out.append(float(x.replace(',', '')))
        except ValueError: pass
    return out
rows = []
for q, r in sorted(recs.items()):
    t = test[q]; qt = t['question']; unit = (t['answer_unit'] or 'is_blank').strip() or 'is_blank'
    typ = 'TF' if re.match(r'^\s*true\s+or\s+false', qt, re.I) else ('categorical' if unit == 'is_blank' else 'numeric')
    p = r['prediction']; av = final[q]['answer_value']; expl = p.get('explanation') or ''
    samples = [str((s.get('parsed') or {}).get('answer_value')) for s in r.get('samples') or []]
    ctx = reqs[q].split('Context:', 1)[-1].split('\n\nReturn STRICT JSON')[0]
    queries = (r.get('planner_repair') or {}).get('final_queries') or []
    f = {}
    f['sample_disagreement'] = len(set(samples)) > 1
    f['n_samples'] = len(samples)
    f['verifier'] = (r.get('verifier') or {}).get('status')
    f['layer2'] = (r.get('layer2') or {}).get('status')
    f['planner_repair'] = bool((r.get('planner_repair') or {}).get('repair_triggered'))
    qyears = set(YEAR.findall(qt))
    f['question_year_missing_from_queries'] = bool(qyears) and not any(y in ' '.join(queries) for y in qyears)
    qkeys = [w for w in re.findall(r'[A-Z][A-Za-z0-9\-]{2,}', qt) if w.lower() not in STOP and w not in ('True', 'False', 'What', 'Which', 'How', 'In', 'The', 'According')]
    f['named_terms_missing_from_queries'] = [w for w in qkeys if w.lower() not in ' '.join(queries).lower()]
    if typ == 'numeric' and av != 'is_blank':
        vals = nums(av)
        snips = [s for s in ctx.split('\n---\n') if vals and any(abs(c - v) <= max(abs(v) * 1e-3, 1e-9) for v in vals for c in nums(s))]
        f['value_in_context'] = bool(snips)
        derived = bool(re.search(r'(?i)\b(divid|multipl|calculat|comput|deriv|convert|sum of|total of|times|×|\*|/)', expl))
        f['unsupported_value'] = (not snips) and not derived
        f['temporal_mismatch'] = bool(qyears) and bool(snips) and not any(y in s for y in qyears for s in snips)
        f['answer_is_range_but_question_singular'] = av.startswith('[') and not re.search(r'(?i)\brange|between|from .* to\b', qt)
        f['derived'] = derived
    f['abstained'] = av == 'is_blank'
    f['cohort'] = t.get('Cohort')
    score = (2 * f['sample_disagreement'] + 2 * bool(f.get('unsupported_value')) + 2 * bool(f.get('temporal_mismatch')) + 1 * f['question_year_missing_from_queries']
             + 1 * (len(f['named_terms_missing_from_queries']) > 0) + 1 * bool(f.get('answer_is_range_but_question_singular')) + 1 * (f['verifier'] not in (None, 'keep'))
             + 1 * f['planner_repair'] + 1 * bool(f.get('derived')))
    rows.append({'qid': q, 'type': typ, 'unit': unit, 'question': qt, 'answer': av, 'refs': final[q]['ref_id'], 'queries': queries, 'samples': samples, 'flags': f, 'suspicion': score})
json.dump(rows, open('outputs/research/test_diagnosis_20261202/SCREEN.json', 'w'), indent=1)
c = collections.Counter()
for r in rows:
    for k, v in r['flags'].items():
        if k in ('n_samples', 'cohort', 'verifier', 'layer2'): continue
        if v: c[k] += 1
    c['verifier=' + str(r['flags']['verifier'])] += 1; c['layer2=' + str(r['flags']['layer2'])] += 1
print('screened', len(rows)); print(dict(sorted(c.items())))
print('suspicion distribution', sorted(collections.Counter(r['suspicion'] for r in rows).items()))
