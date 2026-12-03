import json,gzip,re,hashlib
from pathlib import Path
import Score
O=Path('outputs/research/context_interference_ablation_20261128');P=Path('outputs/research/cp_full60_stability_prep_20261128');select=json.loads((O/'CONTEXT_SELECTION_GOLD_FREE.json').read_text());selection_sha=hashlib.sha256((O/'CONTEXT_SELECTION_GOLD_FREE.json').read_bytes()).hexdigest();gold=json.loads(Path('outputs/research/cp_offline_review_20261128/review_package/gold_exposed_60.json').read_text());cp={r['question_id']:r for r in map(json.loads,gzip.open(P/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if r['question_id'] in select};out={}
for q,x in select.items():
 refs=Score.canon_refs(gold[q]['ref_id']);a=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)\]',cp[q]['request']['messages'][1]['content']));c=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)\]',(O/(q+'_candidate_context.txt')).read_text()));out[q]={'gold_refs':refs,'full_missing':sorted(set(refs)-a),'candidate_missing':sorted(set(refs)-c)}
summary={k:{'missing':sum(len(v[k]) for v in out.values()),'total':sum(len(v['gold_refs']) for v in out.values()),'questions_affected':sum(bool(v[k]) for v in out.values())} for k in ('full_missing','candidate_missing')};(O/'GOLD_SOURCE_AVAILABILITY_AUDIT.json').write_text(json.dumps({'selection_sha256_before_gold':selection_sha,'summary':summary,'questions':out},indent=2)+'\n');print(json.dumps(summary,indent=2));
for q,v in out.items():
 if v['full_missing'] or v['candidate_missing']:print(q,v)
