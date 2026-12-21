"""Fixed A1 C1 A2 C2 C3 offline replay of authenticated factorial streams."""
import collections,gzip,hashlib,json,re,sys
from pathlib import Path
R=Path(__file__).resolve().parents[4];P=R/'outputs/research';O=Path(__file__).parent;F=P/'qwen_three_arm_staged_20261129';sys.path[:0]=[str(R),str(F)]
from run_experiment import decision,frozen
from repro.stage15.stage15_runner import parse_native_answer
from repro.stage17.submit_pipeline import load_metadata_index,validate_and_ground_citations
import Score as sc
assert hashlib.sha256((O/'FROZEN_SCHEDULE.json').read_bytes()).hexdigest()=='a52915b4ab409bdbb15974edda675da9cc0e2500915840b6c7816b74777a068b'
manifest,requests=frozen(); ledger=json.load(open(F/'EXECUTION_LEDGER.json'));events=ledger['entries']; prior=json.load(open(F/'OFFLINE_EVALUATION_RESULTS.json'));gold=json.load(open(P/'cp_offline_review_20261128/gold_exposed_60.json'));meta=load_metadata_index();results={}; ids=set()
assert len(events)==45 and all(x['status']=='completed' for x in events)
for q in manifest['cohort']:
 streams={}; reqs=[requests[q,a]['request'] for a in 'AC']; assert all({k:v for k,v in x.items() if k!='messages'}=={k:v for k,v in reqs[0].items() if k!='messages'} and x['messages'][0]==reqs[0]['messages'][0] for x in reqs)
 for a in 'AC':
  req=requests[q,a];body=req['request'];seen=[e for e in events if e['question_id']==q and e['arm']==a];assert len(seen)>=3;assert [e['replicate'] for e in seen]==list(range(1,len(seen)+1));assert len({e['ordinal'] for e in seen})==len(seen)
  obs=[]; vis=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)',body['messages'][1]['content']))
  for e in seen:
   r=e['response']; assert e['canonical_sha256']==req['canonical_sha256'] and e['wire_sha256']==req['wire_sha256'] and r['model']==body['model'] and r['provider']=='Wafer' and r['id'] and r['id'] not in ids and r['choices'][0]['finish_reason']=='stop';ids.add(r['id'])
   p=parse_native_answer(r['choices'][0]['message']['content'],gold[q]['question'],gold[q]['answer_unit'],deterministic_v2=True);p,_=validate_and_ground_citations(p,visible_refs=vis,metadata_index=meta);assert e['answer_value']==p['answer_value'];bits=sc.row_bits(gold[q],p);pr,rc,f1=sc.ref_prf(gold[q]['ref_id'],p['ref_id']);score=.75*bits['val']+.2*f1+.05*bits['na'];old=prior['questions'][q][a]['observations'][e['replicate']-1];assert p['answer_value']==old['answer'] and p['ref_id']==old['refs'] and abs(score-old['official'])<1e-12 and abs(f1-old['f1'])<1e-12
   obs.append({'arm':a,'replicate':e['replicate'],'response_id':r['id'],'answer':p['answer_value'],'citations':p['ref_id'],'official':score,'correct':bool(bits['val']),'answerability':float(bits['na']),'false_abstention':sc.is_blank(p['answer_value']) and not sc.is_blank(gold[q]['answer_value']),'precision':pr,'recall':rc,'f1':f1,'actual_historical_cost':str(e['cost'])})
  streams[a]=obs
 consumed=[];de=None;missing=None
 for a,k in [('A',1),('C',1),('A',2),('C',2),('C',3)]:
  if len(streams[a])<k:missing=f'{a}{k}';break
  consumed.append(streams[a][k-1]);de=decision([x['answer'] for x in consumed]);
  if de['complete']:break
 de=de or {'complete':False,'used':0,'selected_index':None}; row={'streams':{'A':len(streams['A']),'C':len(streams['C'])},'mixed_consumed':consumed,'decision':de,'vote_counts':dict(collections.Counter(x['answer'] for x in consumed)),'missing_required_sample':missing,'historical_A':prior['questions'][q]['A']['e5'],'historical_A_stopping':prior['questions'][q]['A']['e5_decision'],'historical_C':prior['questions'][q]['C']['e5'],'historical_C_stopping':prior['questions'][q]['C']['e5_decision']}
 if de['complete']:
  s=consumed[de['selected_index']];orc=max(x['official'] for x in consumed[:de['used']]);row.update(selected=s,oracle=orc,selection_loss=orc-s['official'])
 results[q]=row
complete=[q for q,r in results.items() if r['decision']['complete'] and 'selected' in r and r['historical_A_stopping']['complete'] and r['historical_C_stopping']['complete']]
metrics={}
for label in ['A','C','AC']:
 def selected(r):return r['selected'] if label=='AC' else r['historical_'+label]['selected']
 def oracle(r):return r['oracle'] if label=='AC' else r['historical_'+label]['oracle_prefix']
 metrics[label]={k:sum(float(selected(results[q])[k]) for q in complete)/len(complete) for k in ('official','correct','precision','recall','f1','answerability','false_abstention')};metrics[label]['mean_oracle']=sum(oracle(results[q]) for q in complete)/len(complete);metrics[label]['mean_selection_loss']=sum(oracle(results[q])-selected(results[q])['official'] for q in complete)/len(complete);metrics[label]['responses_consumed']=sum(results[q]['decision']['used'] if label=='AC' else results[q]['historical_'+label+'_stopping']['used'] for q in complete)
out={'frozen_schedule':['A1','C1','A2','C2','C3'],'scope':'original four factorial questions only; other original A/C streams unavailable in authenticated experiment inventory','source_files_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [F/'FROZEN_REQUESTS.jsonl.gz',F/'EXECUTION_LEDGER.json',F/'OFFLINE_EVALUATION_RESULTS.json']},'questions':results,'complete_comparable_questions':complete,'aggregate':metrics,'q004_guard':'UNMEASURED: no matched original C downstream stream','na_guard':'UNMEASURED: no authenticated original C stream for NA control','retrospective_not_prospective':True,'physical_new_calls':0,'inference':0,'qwen_cost':'not zero if prospectively run; cached scores may offset but not free by assumption'}
(O/'MIXED_E5_RESULTS.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps({'aggregate':metrics,'questions':{q:{'consumed':[(x['arm'],x['answer'],x['citations']) for x in r['mixed_consumed']],'selected':r.get('selected',{}).get('answer'),'score':r.get('selected',{}).get('official'),'used':r['decision']['used'],'loss':r.get('selection_loss')} for q,r in results.items()}},indent=2))
