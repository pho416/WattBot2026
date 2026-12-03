import json,gzip,re,hashlib
from pathlib import Path
from repro.stage18b.demand_manifest import build_demand_manifest
from repro.stage18b.evidence_ledger import group_competing_candidates
from repro.post_oracle.operand_organization import extract_source_grounded_operands
R=Path('outputs/research');O=R/'cp_full60_stability_prep_20261128'; M=json.load(open(O/'OPERAND_CANDIDATE_EXPERIMENT_MANIFEST.json'));qs=[c['qid'] for c in M['cases']]+['q004'];assert len(qs)==10
pinned={}
with gzip.open(O/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt') as f:
 for l in f:
  d=json.loads(l)
  if d['question_id'] in qs:pinned[d['question_id']]=d['request']
oldmanifest=json.load(open(R/'post_oracle_cp_60q_prep_20261127/CP_60Q_MANIFEST.json'));olds={r['question_id']:r['cp_sha256'] for r in oldmanifest['matched_rows'] if r['question_id'] in qs};oldreq={}
with gzip.open(R/'post_oracle_cp_60q_prep_20261127/CP_60Q_REQUESTS.jsonl.gz','rt') as f:
 for l in f:
  r=json.loads(l)
  if r['canonical_sha256'] in olds.values():oldreq[r['canonical_sha256']]=r['request']
prior=json.load(open(R/'post_cp_shadow_repairs_20261128/SHADOW_EVALUATION.json'))['selected_controls'];result={}
for q in qs:
 req=pinned[q];msg=req['messages'][1]['content'];question=re.search(r'\nQuestion: (.*?)\n\nContext:',msg,re.S).group(1);unit=json.loads(re.search(r'Additional info \(JSON\): (\{[^\n]+\})',msg).group(1))['answer_unit'];base=oldreq[olds[q]]
 # Only provider routing changed; all other fields, messages and evidence match.
 assert {k:v for k,v in base.items() if k!='provider'}=={k:v for k,v in req.items() if k!='provider'}
 if q in prior:
  z=prior[q];mode='reused_preexisting_unbounded_shadow';d=z['manifest'];v=z['candidates'];groups=z['groups']
 else:
  mode='new_offline_unbounded_shadow';d=build_demand_manifest(qid=q,question=question,answer_unit=unit,planner_queries=[question],planner_status=None,planner_provenance='literal question diagnostic; no planner receipt inferred');v=extract_source_grounded_operands(req,question=question,answer_unit=unit,max_operands=None);groups=group_competing_candidates(v['operands'])
 marks=list(re.finditer(r'\[ref_id=([\w.-]+)(?:;[^\]]*)?\]',msg));bad=[]
 for x in v['operands']:
  prev=[m for m in marks if m.start()<x['prompt_value_offset']];observed=prev[-1].group(1) if prev else None
  if observed!=x['source_ref_id'] or not msg[x['prompt_value_offset']:].startswith(x['value']):bad.append({'offset':x['prompt_value_offset'],'reported':x['source_ref_id'],'observed':observed})
 result[q]={'generation_mode':mode,'manifest':d,'candidates':v,'groups':groups,'source_offset_mismatches':bad,'pinned_request_sha256':next(c['cp_request_sha256'] for c in M['cases'] if c['qid']==q) if q!='q004' else None}
O.mkdir(exist_ok=True);p=O/'PHASE_A_CANDIDATES_FROZEN.json';p.write_text(json.dumps({'status':'FROZEN_BEFORE_LABEL_EVALUATION','cases':result,'paid_calls':0},ensure_ascii=False,indent=2)+'\n');print('phase A candidates frozen',len(result),'new',sum(v['generation_mode'].startswith('new') for v in result.values()),'reused',sum(v['generation_mode'].startswith('reused') for v in result.values()),'source_bad',sum(len(v['source_offset_mismatches']) for v in result.values()),'sha256',hashlib.sha256(p.read_bytes()).hexdigest())
