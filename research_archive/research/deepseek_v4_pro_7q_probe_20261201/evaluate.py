import ast,csv,json,sys
from decimal import Decimal
from pathlib import Path
R=Path.cwd();sys.path.insert(0,str(R));P=R/'outputs/research';O=P/'deepseek_v4_pro_7q_probe_20261201'
from experiments.model_probe_v1.consensus_policy import evaluate_pro_flash_gate,should_run_layer2_citation_lock
Q=['q029','q052','q009','q252','q183','q061','q176'];ledger=json.loads((O/'EXECUTION_LEDGER.json').read_text());p1=json.loads((O/'LIVE_PREFLIGHT.json').read_text());screen=json.loads((P/'screen_a_m1_scope_v2_20261201/SCREEN_A_10Q_RESULTS.json').read_text());flash={r['question_id']:r for r in screen['rows'] if r['question_id'] in Q};stability=json.loads((P/'screen_a_v2_stability_7call_20261201/V2_STABILITY_7CALL_RESULTS.json').read_text());flash['q176']=next(r for r in stability['rows'] if r['question_id']=='q176');rows=[]
for q in Q:
 f=flash[q];base=f['baseline_e5'];fs=f['scope_v2'];e=next((e for e in ledger['entries'] if e['question_id']==q),None);r={'question_id':q,'status':'not_started','flash':fs,'baseline_e5':base}
 if e:
  r.update(status=e['status'],cost=e.get('actual_cost'),finish_reason=e.get('finish_reason'),usage=e.get('usage'),raw_response=e.get('raw_output'))
  if 'evaluation' in e:
   ev=e['evaluation'];p=ev['grounded'];pro={'answer_value':p['answer_value'],'answer':p['answer'],'citations':p['ref_id'],'explanation':p['explanation'],'citation_f1':ev['f1'],'precision':ev['precision'],'recall':ev['recall'],'official_score':ev['official_score'],'grounded':p,'grounding':ev['grounding']};gate=evaluate_pro_flash_gate(pro,fs);r.update(status='completed',pro=pro,delta_vs_e5=pro['official_score']-base['official_score'],gate=gate['decision'],layer2_trigger=should_run_layer2_citation_lock(p))
 rows.append(r)
spent=sum((Decimal(e['actual_cost']) for e in ledger['entries'] if e['status']=='settled'),Decimal());cum=Decimal(ledger['prior'])+spent;result={'status':ledger['status'],'reason':ledger.get('reason'),'prior':ledger['prior'],'spent':str(spent),'cumulative':str(cum),'uncertain':sum(e['status']=='uncertain' for e in ledger['entries']),'preflight':p1,'rows':rows};(O/'V4_PRO_7Q_RESULTS.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
cols=['question_id','status','answer_value','citations','citation_f1','official_score','delta_vs_e5','flash_answer','flash_citations','flash_f1','flash_score','baseline_answer','baseline_citations','baseline_f1','baseline_score','gate','output_tokens','cost','finish_reason']
with (O/'V4_PRO_7Q_RESULTS.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=cols);w.writeheader()
 for r in rows:
  a=r.get('pro',{});b=r['flash'];c=r['baseline_e5'];u=r.get('usage') or {};z={'question_id':r['question_id'],'status':r['status'],'answer_value':a.get('answer_value'),'citations':a.get('citations'),'citation_f1':a.get('citation_f1'),'official_score':a.get('official_score'),'delta_vs_e5':r.get('delta_vs_e5'),'flash_answer':b['answer_value'],'flash_citations':b['citations'],'flash_f1':b['citation_f1'],'flash_score':b['official_score'],'baseline_answer':c['answer_value'],'baseline_citations':c['citations'],'baseline_f1':c['citation_f1'],'baseline_score':c['official_score'],'gate':r.get('gate'),'output_tokens':u.get('completion_tokens'),'cost':r.get('cost'),'finish_reason':r.get('finish_reason')};w.writerow({k:json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v for k,v in z.items()})
for r in rows:print(r['question_id'],r['status'],r.get('pro',{}).get('answer_value'),r.get('pro',{}).get('citations'),r.get('pro',{}).get('official_score'),'gate',r.get('gate'))
print('status',ledger['status'],'reason',ledger.get('reason'),'spent',spent,'cumulative',cum)
