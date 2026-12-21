import gzip,hashlib,json,sys
from pathlib import Path
from decimal import Decimal
R=Path(__file__).resolve().parents[3];P=R/'outputs/research';O=Path(__file__).parent;sys.path.insert(0,str(R))
from wattbot.common import digest
from experiments.m1_scope_and_citation_v1.scope_prompt import make_scope_request
sha=lambda b:hashlib.sha256(b).hexdigest()
pre=json.load(open(O/'PRE_DISPATCH_BLOCKER.json'));assert pre['status']=='PREFLIGHT_APPROVED_COHORT' and pre['authorized_max_calls']==26
pilot=json.load(open(P/'m1_scope_stage0_design_audit_20261130/WP4_STAGE1_DESIGN_AND_BUDGET.json'));co=pilot['cohort'];priority=['q029','q052','q183','q252','q025','q009','q004','q061','q112'];qs=sorted(set(co)|{'q009'});assert len(co)==22 and len(qs)==23 and set(priority)<=set(qs)
A={x['question_id']:x for x in map(json.loads,gzip.open(P/'cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if x['question_id'] in qs};C={x['question_id']:x for x in map(json.loads,gzip.open(P/'qwen_original_runtime_restoration_20261130/VALID_C_REQUESTS_COMPLETED.jsonl.gz','rt')) if x['question_id'] in ('q029','q252','q025')};assert len(A)==23 and len(C)==3
checks={(x['question_id'],x['arm']):x for x in pre['checks']}; schedule=[(q,'A') for q in priority]+[(q,'C') for q in ['q029','q252','q025']]+[(q,'A') for q in sorted(set(qs)-set(priority))];assert len(schedule)==26 and len(set(schedule))==26
rows=[];sched=[]
for i,(q,arm) in enumerate(schedule,1):
 z=(A if arm=='A' else C)[q];body=make_scope_request(z['request'],enabled=True);wire=json.dumps(body,ensure_ascii=False).encode();v=checks[q,arm];assert digest(body)==v['scope_canonical'] and sha(wire)==v['scope_wire']; rows.append({'question_id':q,'base_arm':arm,'request':body,'canonical_sha256':digest(body),'wire_sha256':sha(wire)});sched.append({'ordinal':i,'question_id':q,'base_arm':arm,'canonical_sha256':digest(body),'wire_sha256':sha(wire)})
archive=O/'FROZEN_REQUESTS.jsonl.gz'
with gzip.open(archive,'wt',encoding='utf8') as f:
 for r in rows:f.write(json.dumps(r,ensure_ascii=False)+'\n')
source_paths=['outputs/research/m1_scope_and_citation_impl_20261130/IMPLEMENTATION_MANIFEST.json','experiments/m1_scope_and_citation_v1/scope_prompt.py','outputs/research/m1_scope_stage0_design_audit_20261130/WP4_STAGE1_DESIGN_AND_BUDGET.json','outputs/research/qwen_original_c_s2_20261130/EXECUTION_LEDGER.json','outputs/research/cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz','outputs/research/qwen_original_runtime_restoration_20261130/VALID_C_REQUESTS_COMPLETED.jsonl.gz','outputs/research/cp_full60_stability_prep_20261128/ADAPTIVE_E5_BACKBONE_FROZEN.json','Score.py','repro/stage15/stage15_runner.py']
expected_parser='6a463c36f6a7adc761b9a156df735dc11b7c450cf54d94526f8e5a58f930058f';assert sha((R/'repro/stage15/stage15_runner.py').read_bytes())==expected_parser
manifest={'cohort':'all Stage 0 22 plus explicitly user-authorized q009; no questions dropped','A_questions':qs,'C_questions':['q029','q252','q025'],'physical_call_limit':26,'prior_including_q057':'0.431103080','cap':'0.550','reservation':'0.041844736','schedule':sched,'request_archive_sha256':sha(archive.read_bytes()),'source_sha256':{p:sha((R/p).read_bytes()) for p in source_paths},'strict_zero_touch':'all 23 are verified members of authenticated exposed-59 cohort; no protected data opened','no_retry':True,'no_e5_continuation':True,'scope':'single M1 call per schedule entry; historical baseline as exploratory comparison'}
(O/'SCREEN_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n');print('frozen 26 calls; archive SHA',manifest['request_archive_sha256'],'manifest SHA',sha((O/'SCREEN_MANIFEST.json').read_bytes()))
