import gzip,json,re
from pathlib import Path
from repro.cp_runtime.assembly import assemble_cp,wire_bytes
from repro.stage18a.lineage import LineageRecorder
from wattbot.common import digest
R=Path('outputs/research');Q={'q004','q029','q052','q183'}
def read(p):
 with gzip.open(p,'rt') as f:
  for l in f:
   x=json.loads(l)
   if x.get('question_id') in Q:yield x
a0={}
for p in [R/'stage18_closure_20261127/built_requests_60q_A_vs_B5.jsonl.gz',R/'stage18_rafr_reconciliation_20261127/built_prod_rafr_triggered.jsonl.gz']:
 for r in read(p):
  if r['arm']=='B5':a0[r['question_id']]=r
pb={r['question_id']:r['final_request'] for r in read(R/'post_oracle_dev_20261127/built_targeted_PR_requests.jsonl.gz') if r['arm']=='P'};vis={r['question_id']:r for r in json.loads((R/'post_oracle_dev_20261127/v1_visual_receipts/v1_eval_outputs.json').read_text()) if r['question_id'] in Q};saved={r['question_id']:r for r in read(R/'post_oracle_placement_20261127/candidate_requests.jsonl.gz') if r['arm']=='child_plus_placement'};out=[]
for q,r in sorted(saved.items()):
 try:
  base=pb.get(q,a0[q]['final_request']);msg=base['messages'][1]['content'];question=re.search(r'\nQuestion: (.*?)\n\nContext:',msg,re.S).group(1);unit=json.loads(re.search(r'Additional info \(JSON\): (\{[^\n]+\})',msg).group(1))['answer_unit'];kw=dict(qid=q,question=question,answer_unit=unit,visible_node_ids=a0[q].get('node_ids') or [],visual_record=vis.get(q,{}));off,_=assemble_cp(base,**kw);on,receipt=assemble_cp(base,**kw,evidence_observer=LineageRecorder(observe_final_evidence=True));m=receipt['final_evidence_observer'];(R/'unified_evidence_organization_20261128'/f'FINAL_OBSERVER_{q}_MANIFEST.json').write_text(json.dumps(m,indent=2)+'\n');out.append({'qid':q,'matches_frozen':digest(off)==r['request_sha256'],'observer_parity':wire_bytes(on)==wire_bytes(off),'recovery_markers':sum(bool(x['emitted_recovery']) for x in m['blocks']),'authenticated_recovery_links':sum(bool(x['upstream_node_binding']) for x in m['blocks']),'status':m.get('status','ok')})
 except Exception as e:out.append({'qid':q,'error':repr(e)})
p=R/'unified_evidence_organization_20261128/FINAL_OBSERVER_REAL_ASSEMBLY_4Q.json';p.write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
