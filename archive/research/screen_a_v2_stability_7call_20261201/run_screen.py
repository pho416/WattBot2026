import difflib,gzip,hashlib,json,sys
from decimal import Decimal
from pathlib import Path
R=Path.cwd();sys.path.insert(0,str(R));P=R/'outputs/research';O=P/'screen_a_v2_stability_7call_20261201';D=P/'p0_clean_impl_v2_20261130';B=P/'cp_full60_stability_prep_20261128'
from experiments.m1_scope_and_citation_v1.scope_prompt_v2 import make_scope_v2_request,SCOPE_V2_INSTRUCTIONS
from repro.m1_scn import auto_p3_safe_dispatch as tr,run_capability_diagnostic as provider
from repro.stage15.stage15_runner import parse_native_answer,_load_openrouter_key
from wattbot.common import digest
Q=['q009','q009','q176','q293','q086','q138','q190'];PRIOR=Decimal('.563153156');CAP=Decimal('.615');RES=Decimal('.041844736');ledger=O/'EXECUTION_LEDGER.json'
if ledger.exists():raise RuntimeError('Existing ledger: no automatic restart')
m=json.loads((D/'P0_CLEAN_IMPL_MANIFEST.json').read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
for group in ('new_or_updated_files','unchanged_baseline_files'):
 for path,h in m[group].items():
  if sha(path)!=h:raise ValueError('manifest hash mismatch: '+path)
prior=json.loads((P/'screen_a_m1_scope_v2_20261201/EXECUTION_LEDGER.json').read_text());assert len(prior['entries'])==10 and all(e['status']=='settled' for e in prior['entries']);assert Decimal(prior['starting_committed_including_q057_once'])+sum(Decimal(e['cost']) for e in prior['entries'])==PRIOR
reqs={}
with gzip.open(B/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt') as f:
 for line in f:
  if not any('"question_id": "'+q+'"' in line or '"question_id":"'+q+'"' in line for q in Q):continue
  z=json.loads(line)
  if z['question_id'] in Q:reqs[z['question_id']]=z['request']
assert set(reqs)==set(Q);built={}
for q in Q:
 old=reqs[q];b=make_scope_v2_request(old,enabled=True);orig=old['messages'][0]['content'];new=b['messages'][0]['content'];diff=''.join(difflib.unified_diff(orig.splitlines(keepends=True),new.splitlines(keepends=True),fromfile='original-system',tofile='scope-v2-system'))
 assert diff==(D/'M1_SCOPE_V2_PROMPT_DIFF.patch').read_text() and hashlib.sha256(orig.encode()).hexdigest()==m['original_system_sha256'] and hashlib.sha256(new.encode()).hexdigest()==m['v2_system_sha256'] and new==orig+'\n\n'+SCOPE_V2_INSTRUCTIONS
 assert b['messages'][1:]==old['messages'][1:] and {k:v for k,v in b.items() if k!='messages'}=={k:v for k,v in old.items() if k!='messages'}
 assert b['model']==tr.MODEL and b['temperature']==0 and b['reasoning']=={'effort':'medium'} and b['max_tokens']==8192 and b['provider']=={'only':['wafer/us'],'allow_fallbacks':False,'max_price':{'prompt':.036,'completion':.5,'request':0}} and len(json.dumps(b,ensure_ascii=False).encode())<256000
 built[q]=b
assert Decimal('1048576')*Decimal('.000000036')+Decimal('8192')*Decimal('.0000005')==RES
_load_openrouter_key();print('PREFLIGHT PASSED: exact v2 diff, manifest hashes, frozen user contents/config, cohort and spend',flush=True)
if '--preflight' in sys.argv:sys.exit(0)
st={'starting_committed_including_q057_once':str(PRIOR),'cap':str(CAP),'reservation':str(RES),'cohort':Q,'entries':[],'status':'preflight'};tr._save(ledger,st)
try:provider.endpoint()
except Exception as ex:
 st.update(status='preflight_failed',reason=type(ex).__name__+': '+str(ex));tr._save(ledger,st);print('STOP preflight',st['reason'],flush=True);sys.exit(1)
tr.LIVE_DISPATCH_ENABLED=True;st['status']='running';tr._save(ledger,st)
for call_index,q in enumerate(Q,1):
 body=built[q];spent=PRIOR+sum((Decimal(e['cost']) for e in st['entries'] if e['status']=='settled'),Decimal())
 if spent+RES>CAP:
  st.update(status='budget_interruption',reason='next reservation exceeds cap');tr._save(ledger,st);break
 try:provider.endpoint()
 except Exception as ex:
  st.update(status='endpoint_failure',reason=type(ex).__name__+': '+str(ex));tr._save(ledger,st);break
 wire=json.dumps(body,ensure_ascii=False).encode();e={'question_id':q,'call_index':call_index,'sample_idx':(call_index+1 if q=='q009' else 1),'phase':'M1_SCOPE_V2_ORIGINAL_A','status':'reserved','committed_before':str(spent),'reservation':str(RES),'wire_bytes':len(wire),'wire_sha256':hashlib.sha256(wire).hexdigest(),'canonical_sha256':digest(body),'request':body};st['entries'].append(e);tr._save(ledger,st)
 try:
  response=tr.live_transport({'request':body},title='screen-a-v2-stability-7call');e['response']=response;cost=Decimal(str(response['usage']['cost']));choices=response.get('choices',[])
  if not cost.is_finite() or cost<0 or cost>RES or response.get('provider')!='Wafer' or response.get('model')!=tr.MODEL or len(choices)!=1:raise ValueError('unverified response or cost')
  e.update(status='settled',cost=str(cost),committed_after=str(spent+cost));tr._save(ledger,st)
  if q=='q009':
   previous=json.loads((P/'screen_a_m1_scope_v2_20261201/EXECUTION_LEDGER.json').read_text());prev=next(z for z in previous['entries'] if z['question_id']=='q009');seen={prev['response'].get('id')} | {z['response'].get('id') for z in st['entries'][:-1] if z['question_id']=='q009' and 'response' in z}; rid=response.get('id')
   if not rid or rid in seen:raise ValueError('missing or duplicate q009 provider response ID')
  choice=choices[0];e['finish_reason']=choice.get('finish_reason');e['raw_content']=choice.get('message',{}).get('content','');tr._save(ledger,st)
  if e['finish_reason']!='stop':raise ValueError('non-stop finish')
  user=reqs[q]['messages'][1]['content'];question=user.split('Question: ',1)[1].split('\n\nContext:',1)[0].strip();unit=json.loads(user.split('Additional info (JSON): ',1)[1].split('\n',1)[0])['answer_unit'];e['parsed']=parse_native_answer(e['raw_content'],question,unit,deterministic_v2=True);tr._save(ledger,st)
  print(q,'settled',cost,'committed',spent+cost,'finish',e['finish_reason'],flush=True)
 except Exception as ex:
  if e['status']=='reserved':e['status']='uncertain'
  st.update(status='call_or_parse_failure',reason=type(ex).__name__+': '+str(ex));tr._save(ledger,st);print('STOP',q,st['reason'],flush=True);break
else:st['status']='completed';tr._save(ledger,st)
