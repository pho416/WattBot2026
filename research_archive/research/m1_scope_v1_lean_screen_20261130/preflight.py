import collections,gzip,hashlib,json,sys
from pathlib import Path
from decimal import Decimal
R=Path(__file__).resolve().parents[3];P=R/'outputs/research';O=Path(__file__).parent;sys.path[:0]=[str(R),str(P/'qwen_continuous_signal_audit_20261129')]
from experiments.m1_scope_and_citation_v1.scope_prompt import make_scope_request
from offline_policy import _parse_main
from wattbot.common import digest
pilot=json.load(open(P/'m1_scope_stage0_design_audit_20261130/WP4_STAGE1_DESIGN_AND_BUDGET.json'));cohort=pilot['cohort'];assert len(cohort)==22 and len(set(cohort))==22
priority=['q029','q052','q183','q252','q025','q009','q004','q061','q112'];missing=sorted(set(priority)-set(cohort));stage0=json.load(open(P/'m1_scope_stage0_design_audit_20261130/WP1_M1_PROMPT_INVENTORY.json'));assert missing==['q009']
complete=sorted(set(cohort)|set(priority));baselines=json.load(open(P/'cp_full60_stability_prep_20261128/STABILITY_59_F1_RESULTS.json'))['questions'];exposed={x['question_id'] for x in baselines};assert set(complete)<=exposed and 'q057' not in exposed
A={r['question_id']:r for r in map(json.loads,gzip.open(P/'cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if r['question_id'] in complete};C={r['question_id']:r for r in map(json.loads,gzip.open(P/'qwen_original_runtime_restoration_20261130/VALID_C_REQUESTS_COMPLETED.jsonl.gz','rt')) if r['question_id'] in ('q029','q252','q025')};assert set(A)==set(complete) and len(C)==3
inventory=json.load(open(P/'original_c_multiview_derivation_20261130/wp1/ORIGINAL_C_59_INVENTORY.json'))['questions'];scope=json.load(open(P/'m1_scope_and_citation_impl_20261130/wp2_m1_scope/M1_SCOPE_V1_CONFIG.json'));expected_prompt=scope['scope_system_sha256'];ref_prompt=scope['original_system_sha256'];H=lambda s:hashlib.sha256(s.encode()).hexdigest();checks=[]
for arm, records in [('A',A),('C',C)]:
 for q,x in records.items():
  b=x['request'];wire=json.dumps(b,ensure_ascii=False).encode();assert digest(b)==x['canonical_sha256'] and hashlib.sha256(wire).hexdigest()==(x['wire_sha256'] if arm=='C' else inventory[q]['A_wire_sha256']) and len(wire)<256000
  assert H(b['messages'][0]['content'])==ref_prompt and {k:v for k,v in b.items() if k!='messages'}==scope['generation_configuration'];n=make_scope_request(b,enabled=True);assert H(n['messages'][0]['content'])==expected_prompt and n['messages'][1:]==b['messages'][1:] and all(n[k]==b[k] for k in b if k!='messages')
  msg=b['messages'][1]['content'];a,bb,c,pre,blocks,gaps=_parse_main(msg)
  if arm=='C':
   am=A[q]['request']['messages'][1]['content'];aa,ab,ac,ap,bs,gs=_parse_main(am);assert (a,bb,c,pre,gaps)==(aa,ab,ac,ap,gs) and collections.Counter(blocks)==collections.Counter(bs) and msg[:a]==am[:aa] and msg[bb:]==am[ab:]
  checks.append({'question_id':q,'arm':arm,'original_canonical':x['canonical_sha256'],'scope_canonical':digest(n),'scope_wire':hashlib.sha256(json.dumps(n,ensure_ascii=False).encode()).hexdigest(),'strict_parser':True,'context_unchanged_vs_arm':True,'generation_unchanged':True})
ledger=json.load(open(P/'qwen_original_c_s2_20261130/EXECUTION_LEDGER.json'));v=Decimal(ledger['prior_including_q057'])+sum((Decimal(e['cost']) for e in ledger['entries'] if e['status']=='completed'),Decimal());assert len(ledger['entries'])==32 and all(e['status']=='completed' for e in ledger['entries']) and v==Decimal('0.431103080')
output={'status':'PREFLIGHT_APPROVED_COHORT','reason':'User explicitly approved adding q009 as question 23 and increasing max physical calls to 26; all original 22 retained','frozen_stage0_cohort':cohort,'required_priority_not_in_cohort':missing,'requested_unique_A_questions_if_union':len(complete),'possible_physical_calls_if_union':len(complete)+len(C),'authorized_max_calls':26,'checks_count':len(checks),'checks':checks,'exposed_pool_membership_verified_for_all_checked':True,'strict_zero_touch_note':'all checked questions belong to authenticated exposed 59; no zero-touch material opened','committed_usd_including_q057_once':str(v),'first_reservation_usd':'0.041844736','first_peak_usd':str(v+Decimal('.041844736')),'physical_calls_dispatched':0,'new_expenditure_usd':0,'manifest_status':'preflight only; execution manifest to be frozen separately'}
(O/'PRE_DISPATCH_BLOCKER.json').write_text(json.dumps(output,indent=2)+'\n');print('checks passed',len(checks),'frozen cohort',len(cohort),'requested union',len(complete),'missing',missing,'physical calls',0)
