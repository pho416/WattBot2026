"""Offline matched-budget shadow allocation on 60 previously exposed CP requests."""
from __future__ import annotations
import csv,gzip,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from repro.post_oracle.operand_organization import extract_source_grounded_operands,allocate_shadow_candidates
from wattbot.evidence.demand_manifest import build_demand_manifest
R=ROOT/'outputs/research';OUT=R/'post_cp_operand_allocation_20261128';CAP=16000
# These are evaluation labels checked AFTER candidate selection; the allocator never sees them.
TARGETS={
 'q009':[('jegham2025','1287'),('jegham2025','35000'),('jegham2025','377685')],
 'q029':[('li2025b','3.14'),('talukder2026','1.8'),('amazon2023','0.18')],
 'q150':[('jegham2025','391509'),('jegham2025','463269'),('patterson2021','1287')],
 'q149':[('luccioni2025c','3'),('jegham2025','0.42')],
 'q137':[('li2025b','43.8'),('li2025b','3.1')],
 'q156':[('strubell2019','1.58'),('patterson2021','1.10')],
 'q221':[('luccioni2025c','520'),('gao2025','433.2')],
}
def contains(ops,doc,value):
 return any(o['source_ref_id']==doc and o['value'].replace(',','')==value.replace(',','') for o in ops)
def main():
 OUT.mkdir(parents=True,exist_ok=True);source=json.loads((R/'post_oracle_cp_60q_prep_20261127/CP_60Q_MANIFEST.json').read_text());history=json.loads((R/'post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_RESULTS.json').read_text());scores={r['question_id']:r for r in history['pairs']};req={r['canonical_sha256']:r['request'] for r in map(json.loads,gzip.open(R/'post_oracle_cp_60q_prep_20261127/CP_60Q_REQUESTS.jsonl.gz','rt'))};train={r['id']:r for r in csv.DictReader((ROOT/'data/raw/train_QA.csv').open(encoding='utf-8-sig'))};hold=json.loads((R/'stage18_preflight/stage18_0_20261127/STAGE18_HOLDOUT_ACCOUNTING.json').read_text());assert not set(x['question_id'] for x in source['matched_rows']) & set(hold['strictest_all_time_repository_audit_of_41_remaining']['strict_zero_touch_remaining_ids'])
 rows=[];details={}
 for i,r in enumerate(source['matched_rows']):
  q=r['question_id'];g=train[q];body=req[r['cp_sha256']];assert hashlib.sha256(json.dumps(body,ensure_ascii=False,sort_keys=True).encode()).hexdigest()==r['cp_sha256'];before=json.dumps(body,sort_keys=True,ensure_ascii=False)
  demand=build_demand_manifest(qid=q,question=g['question'],answer_unit=g['answer_unit'],planner_queries=[],planner_status=None,planner_provenance='question-only shadow');roles=demand['shadow_operand_roles']['roles'];ex=extract_source_grounded_operands(body,question=g['question'],answer_unit=g['answer_unit'],max_operands=None);ops=ex['operands'];all_views={}
  for count in (8,16):
   for mode in ('global','role_aware'):
    key=f'{mode}_{count}';view=allocate_shadow_candidates(ops,roles,max_items=count,max_bytes=CAP,strategy=mode);assert view['serialized_candidate_bytes']<=CAP and len(view['candidates'])<=count and not view['semantic_role_assignment'];all_views[key]=view
  assert before==json.dumps(body,sort_keys=True,ensure_ascii=False)
  tests=TARGETS.get(q,[]);target_out={}
  if tests:
   reference=[contains(ops,d,v) for d,v in tests]
   target_out={'labels':[{'document_id':d,'value':v} for d,v in tests],'unbounded_hits':reference,'by_allocation':{k:[contains(v['candidates'],d,n) for d,n in tests] for k,v in all_views.items()}}
  row={'question_id':q,'cp_sha256':r['cp_sha256'],'correct_backbone':scores[q]['baseline']['answer_correct'],'correct_cp':scores[q]['cp']['answer_correct'],'role_count':len(roles),'unbounded_candidates':len(ops),'allocations':{k:{'selected':len(v['candidates']),'bytes':v['serialized_candidate_bytes'],'documents':len(set(x['source_ref_id'] for x in v['candidates'])),'unassigned':all(x['shadow_role_status']=='unassigned' for x in v['candidates'])} for k,v in all_views.items()},'diagnostic_targets':target_out}
  rows.append(row)
  if q in TARGETS or q in ('q004','q052','q183','q252','q008','q097','q190'):details[q]={'roles':roles,'unbounded_candidate_count':len(ops),'views':all_views,'targets':target_out}
  if (i+1)%15==0:print('allocation',i+1,flush=True)
 summary={}
 for k in ('global_8','role_aware_8','global_16','role_aware_16'):
  summary[k]={'mean_selected':round(sum(x['allocations'][k]['selected'] for x in rows)/60,2),'mean_bytes':round(sum(x['allocations'][k]['bytes'] for x in rows)/60),'mean_distinct_docs':round(sum(x['allocations'][k]['documents'] for x in rows)/60,2),'posthoc_targets_hit':sum(sum(x['diagnostic_targets'].get('by_allocation',{}).get(k,[])) for x in rows),'posthoc_targets_total':sum(len(x['diagnostic_targets'].get('labels',[])) for x in rows)}
 result={'status':'SHADOW_ONLY','zero_touch_overlap':0,'paid_calls':0,'question_count':len(rows),'matched_byte_budget_per_question':CAP,'item_budgets':[8,16],'metrics_scope':'Lexical source/value occurrence presence for 7 hand-audited development cases only; not verified operand binding, not outcome accuracy, and not generalization. Expected source/value labels used only after allocation.','summary':summary,'rows':rows,'details':details,'q057_reservation':'unchanged','automatic_verification':False,'production_activation':False}
 (OUT/'ALLOCATION_EVALUATION.json').write_text(json.dumps(result,indent=2,ensure_ascii=False));print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
