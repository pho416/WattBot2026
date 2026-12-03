import difflib,json,sys
from decimal import Decimal
from pathlib import Path
R=Path.cwd();sys.path.insert(0,str(R));P=R/'outputs/research';O=P/'candidate_v2_preprod_verify_20261201';D=P/'p0_clean_impl_v2_20261130'
from experiments.model_probe_v1.consensus_policy import select_e5_vote,should_run_layer2_citation_lock
from experiments.model_probe_v1.layer2_runner import run_layer2_citation_lock
from experiments.model_probe_v1.harness import load_frozen,evaluate
from experiments.m1_scope_and_citation_v1.scope_prompt_v2 import make_scope_v2_request
from repro.m1_scn import auto_p3_safe_dispatch as tr,run_capability_diagnostic as provider
from repro.stage15.stage15_runner import _load_openrouter_key
from repro.stage17.submit_pipeline import load_metadata_index
Q=['q009','q176','q171'];PRIOR=Decimal('.641726817');CAP=Decimal('.750');RES=Decimal('.041844736');path=O/'EXECUTION_LEDGER.json'
if path.exists():raise ValueError('existing ledger; no resume')
prior=json.loads((P/'deepseek_v4_pro_7q_probe_20261201/EXECUTION_LEDGER.json').read_text());assert all(e['status']=='settled' for e in prior['entries']) and Decimal(prior['prior'])+sum(Decimal(e['actual_cost']) for e in prior['entries'])==PRIOR
reqs=load_frozen(Q)
for q in Q:
 old=reqs[q];new=make_scope_v2_request(old,enabled=True);diff=''.join(difflib.unified_diff(old['messages'][0]['content'].splitlines(keepends=True),new['messages'][0]['content'].splitlines(keepends=True),fromfile='original-system',tofile='scope-v2-system'));assert diff==(D/'M1_SCOPE_V2_PROMPT_DIFF.patch').read_text() and new['messages'][1:]==old['messages'][1:]
 assert new['model']==tr.MODEL and new['max_tokens']==8192 and new['temperature']==0 and new['reasoning']=={'effort':'medium'} and new['provider']=={'only':['wafer/us'],'allow_fallbacks':False,'max_price':{'prompt':.036,'completion':.5,'request':0}}
screen=json.loads((P/'screen_a_m1_scope_v2_20261201/SCREEN_A_10Q_RESULTS.json').read_text());sr={r['question_id']:r for r in screen['rows']};stab=json.loads((P/'screen_a_v2_stability_7call_20261201/V2_STABILITY_7CALL_RESULTS.json').read_text());s9=[sr['q009']['scope_v2']]+[r['scope_v2'] for r in sorted((z for z in stab['rows'] if z['question_id']=='q009'),key=lambda z:z['sample_idx'])];s176=[next(r['scope_v2'] for r in stab['rows'] if r['question_id']=='q176')];assert [s['answer_value'] for s in s9]==['119.5','119.3','[117,129]']
q171=sr['q171'];assert should_run_layer2_citation_lock(q171['scope_v2']['parsed'],q171['scope_v2']['grounding']);meta=load_metadata_index();goldall=json.loads((P/'cp_offline_review_20261128/gold_exposed_60.json').read_text());gold={q:goldall[q] for q in Q};_load_openrouter_key();print('OFFLINE PREFLIGHT OK',flush=True)
if '--preflight' in sys.argv:sys.exit(0)
st={'prior':str(PRIOR),'cap':str(CAP),'reservation':str(RES),'status':'preflight','entries':[],'votes':{},'layer2':{}};tr._save(path,st)
try:provider.endpoint()
except Exception as ex:st.update(status='preflight_failed',reason=type(ex).__name__+': '+str(ex));tr._save(path,st);sys.exit(1)
tr.LIVE_DISPATCH_ENABLED=True;st['status']='running';tr._save(path,st)
def call(q,phase,body,sample=None):
 spent=PRIOR+sum((Decimal(e['cost']) for e in st['entries'] if e['status']=='settled'),Decimal())
 if len(st['entries'])>=7 or spent+RES>CAP:raise RuntimeError('budget or call-count guard')
 provider.endpoint()
 e={'question_id':q,'phase':phase,'sample_idx':sample,'request':body,'status':'reserved','reservation':str(RES),'committed_before':str(spent)};st['entries'].append(e);tr._save(path,st)
 try:
  response=tr.live_transport({'request':body},title='candidate-v2-preprod-verification');e['response']=response;cost=Decimal(str(response['usage']['cost']))
  if not cost.is_finite() or cost<0 or cost>RES or response.get('provider')!='Wafer' or response.get('model')!=tr.MODEL or len(response.get('choices',[]))!=1:raise ValueError('unverified provider or cost')
  e.update(status='settled',cost=str(cost),committed_after=str(spent+cost));tr._save(path,st)
  ch=response['choices'][0];e['finish_reason']=ch.get('finish_reason');e['raw_content']=ch.get('message',{}).get('content','');tr._save(path,st)
  if e['finish_reason']!='stop':raise ValueError('non-stop finish')
  print(q,phase,sample,'cost',cost,'committed',spent+cost,flush=True);return response
 except Exception:
  if e['status']=='reserved':e['status']='uncertain'
  tr._save(path,st);raise
try:
 for q,samples in [('q009',s9),('q176',s176)]:
  while select_e5_vote(samples)['decision']=='CONTINUE':
   response=call(q,'M1_SCOPE_V2',make_scope_v2_request(reqs[q],enabled=True),len(samples)+1);raw=response['choices'][0]['message']['content'];ev=evaluate(reqs[q],raw,gold[q],meta);p=ev['grounded'];sample={'answer_value':p['answer_value'],'answer':p['answer'],'citations':p['ref_id'],'explanation':p['explanation'],'official_score':ev['official_score'],'precision':ev['precision'],'recall':ev['recall'],'f1':ev['f1'],'raw_response':raw};samples.append(sample);st['entries'][-1]['evaluation']=ev;tr._save(path,st)
  selected=select_e5_vote(samples);st['votes'][q]={'samples':samples,'selection':selected};tr._save(path,st)
 raw=q171['raw_response'];user=reqs['q171']['messages'][1]['content'];question=user.split('Question: ',1)[1].split('\n\nContext:',1)[0].strip();unit=json.loads(user.split('Additional info (JSON): ',1)[1].split('\n',1)[0])['answer_unit'];before=evaluate(reqs['q171'],raw,gold['q171'],meta)
 out,receipt=run_layer2_citation_lock(reqs['q171'],raw,question,unit,metadata_index=meta,transport=lambda body:call('q171','LAYER2',body,1));after=evaluate(reqs['q171'],out,gold['q171'],meta);a=json.loads(raw);b=json.loads(out);assert all(a.get(k)==b.get(k) for k in ('answer_value','answer','explanation'))
 st['layer2']={'trigger':True,'before':before,'after':after,'receipt':receipt,'post_lock_response':out};tr._save(path,st)
 if receipt['status']=='error':raise RuntimeError('layer2: '+receipt['reason'])
 st['status']='completed';tr._save(path,st)
except Exception as ex:st.update(status='stopped',reason=type(ex).__name__+': '+str(ex));tr._save(path,st);print('STOP',st['reason'],flush=True)
