"""Assemble one build input for the 119 exposed ids from SAVED planner outputs (no gold, no network).
Queries = recorded effective final_queries (planner_repair.final_queries) from the run that produced each question's production request."""
import json, glob, csv, sys
sys.path.insert(0, 'outputs/research/phase2_failure_analysis_20261202'); import allowlist as al
V = 'outputs/research/final_verifier_integration_20261201/'; D = 'outputs/research/canonical_candidate_v2_59q_dev_20261201/'; P = 'outputs/research/phase2_live_eval_20261201/'
q_of, src = {}, {}
for l in open(P + 'run/mock_predictions.jsonl'):
    r = json.loads(l)
    if r['question_id'] in al.COHORT: q_of[r['question_id']] = r['planner_repair']['final_queries']; src[r['question_id']] = 'phase2_run'
for l in open(D + 'mock_predictions.jsonl'):
    r = json.loads(l); q = r['question_id']
    if q in al.DEV and (r.get('planner_repair') or {}).get('final_queries'): q_of[q] = r['planner_repair']['final_queries']; src[q] = 'dev_run'
for f in sorted(glob.glob(V + 'IN_q*.json')):
    d = json.load(open(f))
    for q, qs in (d.get('p0_queries_by_q') or {}).items():
        if q in al.DEV and q not in q_of and qs: q_of[q] = qs; src[q] = 'verifier_integration_IN'
for l in open('outputs/research/canonical_candidate_v2_5q_smoke_20261201/mock_predictions.jsonl'):
    r = json.loads(l); q = r['question_id']
    if q in al.DEV and q not in q_of and (r.get('planner_repair') or {}).get('final_queries'): q_of[q] = r['planner_repair']['final_queries']; src[q] = 'dev_5q_smoke_run'
missing = sorted((set(al.COHORT) | set(al.DEV)) - set(q_of))
print('have', len(q_of), 'missing', missing)
# question text / unit come from the public question file fields in train_QA but only for allowlisted ids (gold columns not touched)
rows = []
for r in csv.DictReader(open('data/raw/train_QA.csv', encoding='utf-8-sig')):
    if r['id'] in q_of: rows.append({'id': r['id'], 'question': r['question'], 'answer_unit': r['answer_unit'] or 'is_blank'})
rows.sort(key=lambda x: x['id'])
inp = {'rows': rows, 'p0_queries_by_q': {r['id']: q_of[r['id']] for r in rows}, 'visual_receipts_by_q': {r['id']: {} for r in rows}, 'p1_queries_by_q': {}}
json.dump(inp, open('outputs/research/phase2_failure_analysis_20261202/intervention_a/IN_119.json', 'w'))
json.dump(src, open('outputs/research/phase2_failure_analysis_20261202/intervention_a/QUERY_SOURCES.json', 'w'), indent=1)
print(len(rows), 'rows', {s: list(src.values()).count(s) for s in set(src.values())})
