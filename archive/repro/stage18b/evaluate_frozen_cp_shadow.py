import csv,gzip,json,re,hashlib,sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from wattbot.evidence.demand_manifest import build_demand_manifest
from repro.stage18b.evidence_ledger import group_competing_candidates,ledger_metrics
from repro.post_oracle.operand_organization import extract_source_grounded_operands
R=ROOT/'outputs/research';P=R/'post_cp_shadow_repairs_20261128';P.mkdir(exist_ok=True);m=json.load(open(R/'post_oracle_cp_60q_prep_20261127/CP_60Q_MANIFEST.json'));f=json.load(open(R/'post_oracle_placement_20261127/provisional_backbone_freeze.json'));req={r['canonical_sha256']:r['request'] for r in map(json.loads,gzip.open(R/'post_oracle_cp_60q_prep_20261127/CP_60Q_REQUESTS.jsonl.gz','rt'))};train={r['id']:r for r in csv.DictReader(open(ROOT/'data/raw/train_QA.csv',encoding='utf-8-sig'))}; hold=json.load(open(R/'stage18_preflight/stage18_0_20261127/STAGE18_HOLDOUT_ACCOUNTING.json'));assert not set(r['question_id'] for r in m['matched_rows']) & set(hold['strictest_all_time_repository_audit_of_41_remaining']['strict_zero_touch_remaining_ids'])
old=json.load(open(R/'post_cp_attribution_20261128/GOLD_FREE_CAPABILITY_PROBE.json'));priortrace={r['qid']:r for r in map(json.loads,open(R/'stage17_finalization/stage17_20261126/gate3_ind_val_60q/failure_audit/EVIDENCE_TRACE.jsonl'))};from repro.stage18b.evidence_ledger import lineage_from_historical_trace,build_evidence_ledger
records=[];full={};errors=[];n=0;count=0
for row in m['matched_rows']:
 q=row['question_id'];g=train[q];obj=req[row['cp_sha256']];assert hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False).encode()).hexdigest()==row['cp_sha256'];assert row['baseline_sha256']==f['question_request_sha256'][q];msg=obj['messages'][1]['content'];trace=priortrace.get(q);plan=trace['stage_outputs']['planner']['queries'] if trace else [g['question']];d=build_demand_manifest(qid=q,question=g['question'],answer_unit=g['answer_unit'],planner_queries=plan,planner_status=None,planner_provenance='historical planner trace when present, otherwise literal question; shadow only');v=extract_source_grounded_operands(obj,question=g['question'],answer_unit=g['answer_unit'],max_operands=None);tag=re.compile(r'\[ref_id=([\w.-]+)(?:;[^\]]*)?\]');marks=list(tag.finditer(msg));bad=[]
 for x in v['operands']:
  before=[z for z in marks if z.start()<x['prompt_value_offset']];observed=before[-1].group(1) if before else None
  if observed!=x['source_ref_id'] or not msg[x['prompt_value_offset']:].startswith(x['value']) or x['verbatim_quote'] not in msg:bad.append({'value':x['value'],'reported':x['source_ref_id'],'nearest_tag':observed})
 count+=len(v['operands']);n+=1
 if bad:errors.append({'question_id':q,'bad':bad})
 values=group_competing_candidates(v['operands']);rowout={'question_id':q,'cp_sha256':row['cp_sha256'],'baseline_sha256':row['baseline_sha256'],'roles':d['shadow_operand_roles'],'geography':d['demands'][0]['required_scope']['geography'],'candidate_count':v['operand_count'],'candidate_limit_applied':v['truncated'],'bad_source_count':len(bad),'group_count':len(values['groups']),'groups_unassessed':all(x['semantic_relation']=='not_assessed' and x['role_assignment']=='unknown' for x in values['groups']),'selection_enabled':values['automatic_selection'],'legacy_metric_if_available':old.get(q,{}).get('historical_ledger_metrics')}
 if trace and q in ('q009','q029'):
  line=lineage_from_historical_trace(trace);new=build_evidence_ledger(lineage=line,manifest=d,lineage_provenance='same saved partial historical lineage')['metrics'];rowout['historical_ledger_metrics_repaired']=new
 records.append(rowout)
 if q in ('q009','q029','q150','q052','q183','q004','q137','q221','q252','q008','q097','q190'):
  full[q]={'manifest':d,'candidates':v,'groups':values}
 if n%15==0:print('shadow',n,flush=True)
# Expected source/value pairs are evaluation labels only, never provided to components.
def hit(q,doc,val):return any(x['source_ref_id']==doc and x['value'].replace(',','')==val.replace(',','') for x in full[q]['candidates']['operands'])
tests={'q009_training_energy':hit('q009','jegham2025','1287'),'q009_household_energy':hit('q009','jegham2025','377685'),'q009_household_count':hit('q009','jegham2025','35000'),'q029_li':hit('q029','li2025b','3.14'),'q029_talukder':hit('q029','talukder2026','1.8'),'q029_aws':hit('q029','amazon2023','0.18'),'q150_gpt4o_low':hit('q150','jegham2025','391509'),'q150_gpt4o_high':hit('q150','jegham2025','463269'),'q150_gpt3':hit('q150','patterson2021','1287')}
ledger=json.load(open(R/'post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_EXECUTION_LEDGER.json'));u=[e for e in ledger['entries'] if e['status']=='uncertain'];assert len(u)==1 and u[0]['reserved_usd']=='0.008842312'
out={'status':'OFFLINE_SHADOW_ONLY','paid_calls':0,'frozen_cp_requests_verified':n,'candidate_source_offsets_checked':count,'source_boundary_failures':errors,'posthoc_expected_pair_checks':tests,'expectation_note':'evaluation labels used only after extraction; no gold values or sources passed to components','automatic_selection':False,'strict_verification':False,'citation_rewriting':False,'numeric_canonicalization':False,'q057_reservation_usd':u[0]['reserved_usd'],'zero_touch_overlap':0,'records':records,'selected_controls':full};(P/'SHADOW_EVALUATION.json').write_text(json.dumps(out,indent=2,ensure_ascii=False));print(json.dumps({k:v for k,v in out.items() if k not in ('records','selected_controls')},indent=2),flush=True)
