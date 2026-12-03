import ast,csv,json,re,sys
from decimal import Decimal
from pathlib import Path
R=Path.cwd();sys.path.insert(0,str(R));P=R/'outputs/research';O=P/'screen_a_v2_stability_7call_20261201';B=P/'cp_full60_stability_prep_20261128'
import Score as sc
from repro.stage17.submit_pipeline import load_metadata_index,validate_and_ground_citations
Q=['q009','q009','q176','q293','q086','q138','q190'];ledger=json.loads((O/'EXECUTION_LEDGER.json').read_text());v1all=json.loads((P/'m1_scope_v1_lean_screen_20261130/SCREEN_RESULTS.json').read_text());v1={r['question_id']:r for r in v1all['rows'] if r['question_id'] in Q and r['base_arm']=='A'};assert set(v1)==set(Q);gall=json.loads((P/'cp_offline_review_20261128/gold_exposed_60.json').read_text());gold={q:gall[q] for q in Q};meta=load_metadata_index()
def normalize(x):
 if isinstance(x,str) and x.startswith('['):
  try:return ast.literal_eval(x)
  except (SyntaxError,ValueError):return x
 return x
rows=[]
for call_index,q in enumerate(Q,1):
 old=v1[q];h=old['baseline_e5'];baseline={'answer_value':h['answer'],'citations':normalize(h['citations']),'citation_f1':h['f1'],'official_score':h['official']};scope1={'answer_value':old['answer'],'citations':normalize(old['citations']),'citation_f1':old['f1'],'official_score':old['official'],'explanation':old['explanation']};r={'question_id':q,'call_index':call_index,'sample_idx':(call_index+1 if q=='q009' else 1),'status':'not_started','baseline_e5':baseline,'scope_v1':scope1};e=next((x for x in ledger['entries'] if x['call_index']==call_index),None)
 if e:
  r.update(status=e['status'],finish_reason=e.get('finish_reason'),cost=e.get('cost'),raw_response=e.get('raw_content'))
  if 'parsed' in e:
   visible=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)',e['request']['messages'][1]['content']));p,receipt=validate_and_ground_citations(e['parsed'],visible_refs=visible,metadata_index=meta);g=gold[q];bits=sc.row_bits(g,p);pr,rc,f=sc.ref_prf(g['ref_id'],p['ref_id']);score=.75*bits['val']+.2*f+.05*bits['na'];s={'answer_value':p['answer_value'],'answer':p['answer'],'citations':p['ref_id'],'citation_precision':pr,'citation_recall':rc,'citation_f1':f,'official_score':score,'explanation':p['explanation'],'parsed':p,'grounding':receipt,'is_blank':p['answer_value']=='is_blank','answer_correct':bool(bits['val'])};r.update(status='completed',scope_v2=s,delta_vs_v1=score-scope1['official_score'],delta_vs_e5=score-baseline['official_score'])
 rows.append(r)
spent=sum((Decimal(e['cost']) for e in ledger['entries'] if e['status']=='settled'),Decimal());out={'status':ledger['status'],'starting_committed_usd':ledger['starting_committed_including_q057_once'],'incremental_usd':str(spent),'cumulative_settled_usd':str(Decimal(ledger['starting_committed_including_q057_once'])+spent),'uncertain_reservations':sum(e['status']=='uncertain' for e in ledger['entries']),'rows':rows};(O/'V2_STABILITY_7CALL_RESULTS.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')
cols=['question_id','call_index','sample_idx','status','v2_answer','v2_citations','v2_f1','v2_score','v1_answer','v1_citations','v1_f1','v1_score','e5_answer','e5_citations','e5_f1','e5_score','delta_vs_v1','delta_vs_e5','finish_reason','explanation']
with (O/'V2_STABILITY_7CALL_RESULTS.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=cols);w.writeheader()
 for r in rows:
  a=r.get('scope_v2',{});b=r['scope_v1'];c=r['baseline_e5'];v={'question_id':r['question_id'],'call_index':r['call_index'],'sample_idx':r['sample_idx'],'status':r['status'],'v2_answer':a.get('answer_value'),'v2_citations':a.get('citations'),'v2_f1':a.get('citation_f1'),'v2_score':a.get('official_score'),'v1_answer':b['answer_value'],'v1_citations':b['citations'],'v1_f1':b['citation_f1'],'v1_score':b['official_score'],'e5_answer':c['answer_value'],'e5_citations':c['citations'],'e5_f1':c['citation_f1'],'e5_score':c['official_score'],'delta_vs_v1':r.get('delta_vs_v1'),'delta_vs_e5':r.get('delta_vs_e5'),'finish_reason':r.get('finish_reason'),'explanation':a.get('explanation')};w.writerow({k:json.dumps(x,ensure_ascii=False) if isinstance(x,(dict,list)) else x for k,x in v.items()})
for r in rows:
 a=r.get('scope_v2',{});print(r['question_id'],r['status'],'v2',a.get('answer_value'),a.get('citations'),a.get('official_score'),'v1',r['scope_v1']['answer_value'],r['scope_v1']['citations'],r['scope_v1']['official_score'],'e5',r['baseline_e5']['answer_value'],r['baseline_e5']['citations'],r['baseline_e5']['official_score'])
print('committed',out['cumulative_settled_usd'],'status',out['status'])
