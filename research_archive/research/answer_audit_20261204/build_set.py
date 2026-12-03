"""Exposed evaluation set (gold-free contents): 76 answered/blank exposed questions whose M1 context and final prediction come from the
same production-equivalent run. phase2 cohort (run/requests.jsonl + run/mock_predictions.jsonl) and dev source-local run (sl_dev_run)."""
import ast, csv, json, sys
from pathlib import Path
M = Path('/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'); sys.path.insert(1, str(M / 'outputs/research/phase2_failure_analysis_20261202'))
import allowlist as al
L = lambda v: ast.literal_eval(v) if isinstance(v, str) and v[:1] in '[{(' else v
Q = {r['id']: r for r in csv.DictReader(open(M / 'data/raw/train_QA.csv', encoding='utf-8-sig')) if r['id'] in al.ALLOW}
SRC = [('cohort', M / 'outputs/research/phase2_live_eval_20261201/run/requests.jsonl', M / 'outputs/research/phase2_live_eval_20261201/run/mock_predictions.jsonl'),
       ('dev_sl', M / 'outputs/research/phase2_failure_analysis_20261202/sl_dev_run/requests.jsonl', M / 'outputs/research/phase2_failure_analysis_20261202/sl_dev_run/sl_predictions.jsonl')]
out = {}
for name, rq, pr in SRC:
    reqs = {}
    for l in open(rq):
        x = json.loads(l)
        if x['question_id'] in al.ALLOW and x['stage'].startswith('m1:'):
            reqs.setdefault(x['question_id'], {})[x['stage']] = x
    for l in open(pr):
        r = json.loads(l); q = r['question_id']
        if q not in al.ALLOW or q in out or q not in reqs or 'm1:1' not in reqs[q]:
            continue
        samples = [s.get('parsed', {}) for s in (L(r.get('samples')) or [])]
        out[q] = {'qid': q, 'source': name, 'question': Q[q]['question'], 'unit': (Q[q]['answer_unit'] or 'is_blank').strip() or 'is_blank',
                  'request': reqs[q]['m1:1']['request'], 'request_sha256': reqs[q]['m1:1']['request_sha256'],
                  'prediction': L(r['prediction']), 'samples': [{'answer_value': s.get('answer_value'), 'ref_id': s.get('ref_id')} for s in samples],
                  'selection': L(r.get('selection')), 'verifier': L(r.get('verifier')), 'layer2': L(r.get('layer2')),
                  'receipt': L(r.get('receipt')), 'raw_content': r.get('raw_content') or (L(r.get('samples')) or [{}])[0].get('raw')}
D = M / 'outputs/research/answer_audit_20261204'
with open(D / 'EXPOSED_SET.jsonl', 'w') as f:
    for q in sorted(out):
        f.write(json.dumps(out[q], ensure_ascii=False, default=str) + '\n')
print(len(out), {s: sum(1 for v in out.values() if v['source'] == s) for s in ('cohort', 'dev_sl')})
