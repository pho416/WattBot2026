import csv,json,re,sys
from decimal import Decimal
from pathlib import Path
R=Path.cwd();sys.path.insert(0,str(R));P=R/'outputs/research';O=P/'candidate_v2_chunked_extraction_step2_20261130'
import Score as sc
from repro.stage17.submit_pipeline import load_metadata_index,validate_and_ground_citations
Q=['q029','q252','q025','q052','q183','q009','q061'];l=json.load(open(O/'EXECUTION_LEDGER.json'));allgold=json.load(open(P/'cp_offline_review_20261128/gold_exposed_60.json'));gold={q:allgold[q] for q in Q};base={x['question_id']:x for x in json.load(open(P/'cp_full60_stability_prep_20261128/STABILITY_59_F1_RESULTS.json'))['questions'] if x['question_id'] in Q};prefix={x['question_id']:x for x in json.load(open(P/'e5_aggregation_audit_20261129/E5_BASELINE_REPRODUCTION.json'))['actual_prefixes'] if x['question_id'] in Q};s2=json.load(open(P/'qwen_original_c_s2_20261130/S2_RESULTS.json'));s1=json.load(open(P/'qwen_original_c_s1_screen_20261130/S1_RESULTS.json'))['questions'];meta=load_metadata_index();rows=[]
for q in Q:
 v=l['questions'].get(q,{});row={'question_id':q,'status':v.get('status','not_started'),'map_expected':v.get('map_expected'),'maps_processed':len(v.get('map_results',[])),'map_results':v.get('map_results',[]),'assembly':v.get('assembly'),'raw_response':v.get('raw'),'original_context_proxy':v.get('original_context_proxy'),'reduce_context_proxy':v.get('reduce_context_proxy'),'historical_s1':s1.get(q),'historical_s2':s2.get('questions',{}).get(q)}
 old=base[q]['samples'][prefix[q]['selected_index']-1];row['baseline_e5']={'answer':old['parsed']['answer_value'],'citations':old['parsed']['ref_id'],'correct':old['correct'],'precision':old['precision'],'recall':old['recall'],'f1':old['f1'],'official':old['official_score']}
 if v.get('status')=='completed':
  entry=next(e for e in l['entries'] if e['question_id']==q and e['phase'] in ('REDUCE','ORIGINAL_CP_FALLBACK'));vis=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)',entry['request']['messages'][1]['content']));p,receipt=validate_and_ground_citations(v['parsed'],visible_refs=vis,metadata_index=meta);g=gold[q];bits=sc.row_bits(g,p);pr,rc,f=sc.ref_prf(g['ref_id'],p['ref_id']);row.update({'answer':p['answer_value'],'citations':p['ref_id'],'explanation':p.get('explanation'),'answer_correct':bool(bits['val']),'precision':pr,'recall':rc,'f1':f,'official':.75*bits['val']+.2*f+.05*bits['na'],'grounding':receipt,'parsed':p,'fallback':entry['phase']=='ORIGINAL_CP_FALLBACK','false_abstention':p['answer_value']=='is_blank' and str(g['is_NA'])!='1','compression':1-v['reduce_context_proxy']/v['original_context_proxy']})
 rows.append(row)
spent=sum((Decimal(e['cost']) for e in l['entries'] if e['status']=='settled'),Decimal());out={'status':l['status'],'verdict':'HOLD_INCOMPLETE' if any(r['status']!='completed' for r in rows) else 'ASSESS_AFTER_INSPECTION','calls_settled':sum(e['status']=='settled' for e in l['entries']),'incremental_usd':str(spent),'cumulative_usd':str(Decimal(l['starting_committed_including_q057_once'])+spent),'rows':rows,'qualification':'historical controls; not contemporaneous matches; E5 comparison is not equal-budget'}
(O/'PHASE_B_7Q_RESULTS.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')
cols=['question_id','status','map_expected','maps_processed','fallback','answer','citations','answer_correct','precision','recall','f1','official','false_abstention','original_context_proxy','reduce_context_proxy','compression']
with (O/'PHASE_B_7Q_RESULTS.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=cols);w.writeheader();w.writerows({k:r.get(k) for k in cols} for r in rows)
print(json.dumps({k:v for k,v in out.items() if k!='rows'}))
