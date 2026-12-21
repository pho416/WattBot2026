import csv,gzip,hashlib,json,re,sys
from decimal import Decimal
from pathlib import Path
R=Path.cwd();sys.path.insert(0,str(R));P=R/'outputs/research';O=P/'candidate_v2_v2f_reduce_replay_20261130';A=P/'candidate_v2_reparse_audit_20261130';S=P/'candidate_v2_chunked_extraction_step2_20261130';D=P/'cp_full60_stability_prep_20261128'
from experiments.candidate_v2_chunked_extraction.core import chunk,validate_map,assemble_filtered
from repro.m1_scn import auto_p3_safe_dispatch as tr,run_capability_diagnostic as provider
from repro.stage15.stage15_runner import parse_native_answer,_load_openrouter_key
from wattbot.common import digest
Q=['q029','q252','q025','q052','q183','q009','q061'];PRIOR=Decimal('.528327436');CAP=Decimal('.580');RES=Decimal('.041844736');path=O/'EXECUTION_LEDGER.json'
if path.exists():raise RuntimeError('Existing execution ledger: no automatic restart')
rows=[json.loads(s) for s in (A/'REPARSED_V2F_REQUESTS.jsonl').read_text().splitlines()];assert [r['question_id'] for r in rows]==Q
old=json.loads((S/'EXECUTION_LEDGER.json').read_text());assert all(e['status']=='settled' for e in old['entries']);assert Decimal(old['starting_committed_including_q057_once'])+sum(Decimal(e['cost']) for e in old['entries'])==PRIOR
saved=json.loads((A/'REPARSED_MAP_RESULTS.json').read_text()); orig={}
with gzip.open(D/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt') as f:
 for line in f:
  if not any('"question_id": "'+q+'"' in line or '"question_id":"'+q+'"' in line for q in Q):continue
  x=json.loads(line)
  if x['question_id'] in Q:orig[x['question_id']]=x['request']
assert set(orig)==set(Q)
for row in rows:
 q=row['question_id'];body=row['request'];p=chunk(orig[q]);zs=[x for x in saved if x['question_id']==q];assert [c['chunk_id'] for c in p['chunks']]==[z['chunk_id'] for z in zs]
 for c,z,raw in zip(p['chunks'],zs,old['questions'][q]['map_results']):assert validate_map(raw['raw_content'],c)==z['result']
 out=assemble_filtered(orig[q],p,[z['result'] for z in zs]);assert out['status']=='READY_FOR_REDUCE' and out['request']==body
 assert body['model']==tr.MODEL and body['temperature']==0 and body['reasoning']=={'effort':'medium'} and body['max_tokens']==8192 and body['provider']=={'only':['wafer/us'],'allow_fallbacks':False,'max_price':{'prompt':.036,'completion':.5,'request':0}} and len(json.dumps(body,ensure_ascii=False).encode())<256000
 assert body.keys()==orig[q].keys() and len(body['messages'])==2 and all(body['messages'][i]['role']==orig[q]['messages'][i]['role'] for i in (0,1))
assert Decimal('1048576')*Decimal('.000000036')+Decimal('8192')*Decimal('.0000005')==RES
_load_openrouter_key()
print('OFFLINE PREFLIGHT PASSED: seven exact READY_FOR_REDUCE requests, frozen config and contract, prior reconciled',flush=True)
if '--preflight' in sys.argv:sys.exit(0)
st={'starting_committed_including_q057_once':str(PRIOR),'cap':str(CAP),'reservation':str(RES),'cohort':Q,'entries':[],'status':'preflight'};tr._save(path,st)
try:provider.endpoint()
except Exception as ex:
 st.update(status='preflight_failed',reason=type(ex).__name__+': '+str(ex));tr._save(path,st);print('STOP preflight',st['reason'],flush=True);sys.exit(1)
tr.LIVE_DISPATCH_ENABLED=True;st['status']='running';tr._save(path,st)
for row in rows:
 q=row['question_id'];body=row['request'];spent=PRIOR+sum((Decimal(e['cost']) for e in st['entries'] if e['status']=='settled'),Decimal())
 if spent+RES>CAP:
  st.update(status='budget_interruption',reason='next reservation exceeds cap');tr._save(path,st);break
 try:provider.endpoint()
 except Exception as ex:
  st.update(status='endpoint_failure',reason=type(ex).__name__+': '+str(ex));tr._save(path,st);break
 wire=json.dumps(body,ensure_ascii=False).encode();e={'question_id':q,'phase':'V2-F_REDUCE','status':'reserved','committed_before':str(spent),'reservation':str(RES),'wire_bytes':len(wire),'wire_sha256':hashlib.sha256(wire).hexdigest(),'canonical_sha256':digest(body),'request':body};st['entries'].append(e);tr._save(path,st)
 try:
  resp=tr.live_transport({'request':body},title='candidate-v2-v2f-reduce-replay');e['response']=resp
  cost=Decimal(str(resp['usage']['cost']));choices=resp.get('choices',[])
  if not cost.is_finite() or cost<0 or cost>RES or resp.get('provider')!='Wafer' or resp.get('model')!=tr.MODEL or len(choices)!=1:raise ValueError('unverified response or cost')
  e.update(status='settled',cost=str(cost),committed_after=str(spent+cost));tr._save(path,st)
  choice=choices[0];e['finish_reason']=choice.get('finish_reason');e['raw_content']=choice.get('message',{}).get('content','')
  user=orig[q]['messages'][1]['content'];question=user.split('Question: ',1)[1].split('\n\nContext:',1)[0].strip();unit=json.loads(user.split('Additional info (JSON): ',1)[1].split('\n',1)[0])['answer_unit']
  if e['finish_reason']!='stop':raise ValueError('non-stop finish')
  e['parsed']=parse_native_answer(e['raw_content'],question,unit,deterministic_v2=True);tr._save(path,st)
  print(q,'settled',cost,'committed',spent+cost,'finish',e['finish_reason'],flush=True)
 except Exception as ex:
  if e['status']=='reserved':e['status']='uncertain'
  st.update(status='call_or_parse_failure',reason=type(ex).__name__+': '+str(ex));tr._save(path,st);print('STOP',q,st['reason'],flush=True);break
else:st['status']='completed';tr._save(path,st)
