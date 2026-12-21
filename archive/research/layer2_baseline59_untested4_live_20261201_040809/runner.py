import copy,fcntl,gzip,json,os,sys
from decimal import Decimal
from pathlib import Path
R=Path.cwd();sys.path.insert(0,str(R));P=R/'outputs/research';O=Path(__file__).resolve().parent
from experiments.model_probe_v1 import harness as h
from experiments.model_probe_v1.layer2_runner import run_layer2_citation_lock
from experiments.m1_scope_and_citation_v1.api_verifier import CITATION_VERIFIER_SYSTEM,parse_citation_proposal
from repro.m1_scn.run_capability_diagnostic import endpoint
from repro.stage15.stage15_runner import _load_openrouter_key
from repro.stage17.submit_pipeline import load_metadata_index
import Score as sc
Q=['q056','q134','q149','q221'];PRIOR=Decimal('.647068157');CAP=Decimal('.750');RES=Decimal('.041844736');LIMIT=Decimal('.025');local=O/'EXECUTION_LEDGER.json';INV=json.loads((P/'layer2_baseline59_inventory_20261201/inventory.json').read_text()); inv={x['qid']:x for x in INV['questions']}; assert set(Q)==set(INV['untested_qids']) and all(inv[q]['bucket']=='EXACT_MATCH' and inv[q]['triggered'] for q in Q)
prot=json.loads((P/'stage18_preflight/stage18_0_20261127/STAGE18_HOLDOUT_ACCOUNTING.json').read_text());hold=set(prot['strictest_all_time_repository_audit_of_41_remaining']['strict_zero_touch_remaining_ids']);assert len(hold)==15 and not hold.intersection(Q)
prev=json.loads((P/'candidate_v2_preprod_verify_20261201/EXECUTION_LEDGER.json').read_text());assert all(e['status']=='settled' for e in prev['entries']) and Decimal(prev['prior'])+sum(Decimal(e['cost']) for e in prev['entries'])==PRIOR and h.PRIOR==PRIOR
screen=json.loads((P/'screen_b_citation_lock_20261201/EXECUTION_LEDGER.json').read_text());sb=next(e['request'] for e in screen['entries'] if e['question_id']=='q171');screen_cfg={k:v for k,v in sb.items() if k!='messages'}
assert screen_cfg['model']=='deepseek/deepseek-v4.1-flash-1017' and screen_cfg['max_tokens']==8192 and screen_cfg['temperature']==0 and screen_cfg['reasoning']=={'effort':'medium'} and screen_cfg['provider']=={'only':['wafer/us'],'allow_fallbacks':False,'max_price':{'prompt':.036,'completion':.5,'request':0}}
# User explicitly approved the 4096-token helper after the required parity check
# revealed Screen B used 8192. All other configuration fields must match.
expected=dict(screen_cfg);expected['max_tokens']=4096
base=json.loads((P/'cp_full60_stability_prep_20261128/STABILITY_59_F1_RESULTS.json').read_text());prefs=json.loads((P/'e5_aggregation_audit_20261129/E5_BASELINE_REPRODUCTION.json').read_text());idx={x['question_id']:x['selected_index']-1 for x in prefs['actual_prefixes'] if x['question_id'] in Q};samples={x['question_id']:x['samples'][idx[x['question_id']]] for x in base['questions'] if x['question_id'] in Q};assert set(samples)==set(Q)
reqs=h.load_frozen(Q);metadata=load_metadata_index();gall=json.loads((P/'cp_offline_review_20261128/gold_exposed_60.json').read_text());golds={q:gall[q] for q in Q};before={};prepared={}
for q in Q:
 req=reqs[q];raw=samples[q]['raw'];msg=req['messages'][1]['content'];question=msg.split('Question: ',1)[1].split('\n\nContext:',1)[0].strip();unit=json.loads(msg.split('Additional info (JSON): ',1)[1].split('\n',1)[0])['answer_unit'];before[q]=h.evaluate(req,raw,golds[q],metadata);assert abs(before[q]['official_score']-inv[q]['score']['total'])<1e-9
 captured=[]
 out,receipt=run_layer2_citation_lock(req,raw,question,unit,metadata_index=metadata,transport=lambda body:(captured.append(body) or {'choices':[{'finish_reason':'stop','message':{'content':'{"operations":[]}'}}]}));assert len(captured)==1 and out==raw and receipt['status']=='unchanged'
 body=captured[0];assert {k:v for k,v in body.items() if k!='messages'}==expected and body['messages'][0]['content']==CITATION_VERIFIER_SYSTEM
 prepared[q]=(question,unit,body)
assert not local.exists(), 'Existing run ledger, no retry'
state={'status':'preflight','prior':str(PRIOR),'cap':str(CAP),'reservation':str(RES),'incremental_limit':str(LIMIT),'cohort':Q,'screen_b_max_tokens':8192,'approved_helper_max_tokens':4096,'entries':[]};h._save(local,state)
try:endpoint();_load_openrouter_key()
except Exception as ex:state.update(status='preflight_failed',reason=type(ex).__name__+': '+str(ex));h._save(local,state);sys.exit(1)
budget_path=h.BUDGET_LEDGER;budget_path.parent.mkdir(parents=True,exist_ok=True);lock_path=budget_path.with_suffix(budget_path.suffix+'.lock')
with lock_path.open('a+') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX)
 try:
  if budget_path.exists():
   budget=json.loads(budget_path.read_text());assert Decimal(budget['committed'])>=PRIOR and not budget.get('pending')
  else:budget={'committed':str(PRIOR),'pending':None};h._save(budget_path,budget)
  state['status']='running';h._save(local,state)
  for q in Q:
   spent=sum((Decimal(e['cost']) for e in state['entries'] if e['status']=='settled'),Decimal(0));committed=Decimal(budget['committed'])
   if spent>LIMIT or committed+RES>CAP:
    state.update(status='budget_interruption',reason='run-local spend guard' if spent>LIMIT else 'cumulative reservation guard');h._save(local,state);break
   try:endpoint()
   except Exception as ex:state.update(status='endpoint_failure',reason=type(ex).__name__+': '+str(ex));h._save(local,state);break
   raw=samples[q]['raw'];question,unit,expected_body=prepared[q];transport_record={}
   def transport(body):
    assert body==expected_body
    e={'question_id':q,'status':'reserved','request':body,'committed_before':str(committed),'reservation':str(RES)};budget['pending']={'ledger':str(local),'question_id':q,'reservation':str(RES)};h._save(budget_path,budget);state['entries'].append(e);h._save(local,state)
    try:
     response=h.live_transport(body);e['response']=response;cost=Decimal(str(response['usage']['cost']))
     if not cost.is_finite() or cost<0 or cost>RES or response.get('provider')!='Wafer' or response.get('model')!=expected['model'] or len(response.get('choices',[]))!=1:raise ValueError('provider, response or cost invalid')
     budget.update(committed=str(committed+cost),pending=None);h._save(budget_path,budget);e.update(status='settled',cost=str(cost),committed_after=str(committed+cost));h._save(local,state);transport_record['response']=response
     print(q,'settled',cost,'committed',committed+cost,flush=True);return response
    except Exception:
     if e['status']=='reserved':e['status']='uncertain'
     h._save(local,state);raise
   try:
    output,receipt=run_layer2_citation_lock(reqs[q],raw,question,unit,metadata_index=metadata,transport=transport);e=state['entries'][-1];e['receipt']=receipt;e['post_lock_response']=output
    choice=transport_record['response']['choices'][0];e['raw_verifier_response']=choice.get('message',{}).get('content','');e['finish_reason']=choice.get('finish_reason');proposal,verdicts=parse_citation_proposal(e['raw_verifier_response']);e['parsed_proposal']=proposal;e['verdicts']=[{'operation':k[0],'source_id':k[1],'verdict':v} for k,v in verdicts.items()];e['before']=before[q];e['after']=h.evaluate(reqs[q],output,golds[q],metadata)
    first=json.loads(raw);last=json.loads(output);assert {k:v for k,v in first.items() if k!='ref_id'}=={k:v for k,v in last.items() if k!='ref_id'}
    h._save(local,state)
    if receipt['status']=='error':raise ValueError('Layer 2 output error: '+receipt['reason'])
   except Exception as ex:
    state.update(status='stopped',reason=type(ex).__name__+': '+str(ex));h._save(local,state);break
  else:state['status']='completed';h._save(local,state)
 finally:fcntl.flock(lock,fcntl.LOCK_UN)
