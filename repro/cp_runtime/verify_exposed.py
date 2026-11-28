import gzip,json,re,collections
from pathlib import Path
from repro.cp_runtime.assembly import assemble_cp
from wattbot.common import digest
R=Path('outputs/research')
def read(p):
 with gzip.open(p,'rt') as f:
  for line in f: yield json.loads(line)
a0={}
for p in [R/'stage18_closure_20261127/built_requests_60q_A_vs_B5.jsonl.gz',R/'stage18_rafr_reconciliation_20261127/built_prod_rafr_triggered.jsonl.gz']:
 for r in read(p):
  if r['arm']=='B5': a0[r['question_id']]=r
pb={r['question_id']:r['final_request'] for r in read(R/'post_oracle_dev_20261127/built_targeted_PR_requests.jsonl.gz') if r['arm']=='P'}
vis={r['question_id']:r for r in json.loads((R/'post_oracle_dev_20261127/v1_visual_receipts/v1_eval_outputs.json').read_text())}
saved={r['question_id']:r for r in read(R/'post_oracle_placement_20261127/candidate_requests.jsonl.gz') if r['arm']=='child_plus_placement'}
results=[]
for q,r in sorted(saved.items()):
 try:
  base=pb.get(q,a0[q]['final_request']); msg=base['messages'][1]['content']; question=re.search(r'\nQuestion: (.*?)\n\nContext:',msg,re.S).group(1); unit=json.loads(re.search(r'Additional info \(JSON\): (\{[^\n]+\})',msg).group(1))['answer_unit']
  final,receipt=assemble_cp(base,qid=q,question=question,answer_unit=unit,visible_node_ids=a0[q].get('node_ids') or [],visual_record=vis.get(q,{}))
  results.append({'id':q,'match':digest(final)==r['request_sha256'],'actual':digest(final),'expected':r['request_sha256']})
 except Exception as e: results.append({'id':q,'error':repr(e)})
out={'n':len(results),'exact_matches':sum(r.get('match',False) for r in results),'nonmatches':[r for r in results if not r.get('match',False)]}
Path('outputs/research/cp_readiness_stage19_protocol_20261128/CP_ASSEMBLY_EXPOSED_EQUIVALENCE.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
