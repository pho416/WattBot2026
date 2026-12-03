"""Explicitly authorized, single-process sequential Step 2. No retries."""
import gzip,json,sys,hashlib
from pathlib import Path
from decimal import Decimal
R=Path.cwd();sys.path.insert(0,str(R));O=R/'outputs/research/candidate_v2_chunked_extraction_step2_20261130';D=R/'outputs/research/cp_full60_stability_prep_20261128'
from experiments.candidate_v2_chunked_extraction.core import chunk,make_map_request,validate_map,assemble_filtered,tokens
from repro.m1_scn import auto_p3_safe_dispatch as tr,run_capability_diagnostic as provider
from repro.stage15.stage15_runner import parse_native_answer,_load_openrouter_key
from wattbot.common import digest
PRIOR=Decimal('.469280512');CAP=Decimal('.580');RES=Decimal('.041844736');Q=['q029','q252','q025','q052','q183','q009','q061'];ledger=O/'EXECUTION_LEDGER.json'
if ledger.exists():raise RuntimeError('existing ledger; no auto-resume')
gate=json.load(open(O/'PHASE_A_GATE.json'));assert gate['maps']<=48 and gate['total']<=55 and gate['budget_estimate_pass'] and gate['prompt_names_absent']
assert json.load(open(O/'PHASE_A_TESTS.json'))['passed']
qs={r['question_id'] for r in json.load(open(D/'STABILITY_59_F1_RESULTS.json'))['questions']};assert set(Q)<=qs
requests={r['question_id']:r['request'] for r in map(json.loads,gzip.open(D/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if r['question_id'] in Q}
st={'starting_committed_including_q057_once':str(PRIOR),'cap':str(CAP),'reservation':str(RES),'entries':[],'questions':{},'status':'preflight'};tr._save(ledger,st)
try:
 _load_openrouter_key();ep=provider.endpoint();assert Decimal('1048576')*Decimal('.000000036')+Decimal('8192')*Decimal('.0000005')==RES
except Exception as e:
 st.update(status='preflight_failed',reason=type(e).__name__+': '+str(e));tr._save(ledger,st);raise
tr.LIVE_DISPATCH_ENABLED=True

def call(q,phase,body,chunk_id=None):
 spent=PRIOR+sum((Decimal(x['cost']) for x in st['entries'] if x['status']=='settled'),Decimal())
 if spent+RES>CAP:st.update(status='budget_interruption',reason='next reservation exceeds cap');tr._save(ledger,st);return None
 if len(st['entries'])>=55:raise RuntimeError('call limit')
 if body['model']!=tr.MODEL or body['max_tokens']!=8192 or body['provider']!={'only':['wafer/us'],'allow_fallbacks':False,'max_price':{'prompt':.036,'completion':.5,'request':0}}:raise ValueError('request config changed')
 wire=json.dumps(body,ensure_ascii=False).encode();assert len(wire)<256000
 provider.endpoint()
 e={'question_id':q,'phase':phase,'chunk_id':chunk_id,'status':'reserved','committed_before':str(spent),'reservation':str(RES),'wire_bytes':len(wire),'wire_sha256':hashlib.sha256(wire).hexdigest(),'canonical_sha256':digest(body),'request':body};st['entries'].append(e);tr._save(ledger,st)
 try:
  resp=tr.live_transport({'request':body},title='candidate-v2-step2'); cost=Decimal(str(resp['usage']['cost']));choices=resp.get('choices',[])
  if not cost.is_finite() or cost<0 or cost>RES or resp.get('provider')!='Wafer' or resp.get('model')!=tr.MODEL or len(choices)!=1:raise ValueError('unverified response or cost')
  e.update(status='settled',cost=str(cost),committed_after=str(spent+cost),response=resp);tr._save(ledger,st)
  print(q,phase,'cost',cost,'committed',spent+cost,flush=True);return choices[0]
 except BaseException as ex:
  if e['status']=='reserved':e['status']='uncertain'
  st.update(status='transport_or_accounting_failure',reason=type(ex).__name__+': '+str(ex));tr._save(ledger,st);raise

st['status']='running';tr._save(ledger,st)
for q in Q:
 req=requests[q];plan=chunk(req);assert plan['status']=='READY_OFFLINE';maps=[];st['questions'][q]={'map_expected':len(plan['chunks']),'map_results':[],'status':'in_progress'};tr._save(ledger,st)
 for c in plan['chunks']:
  choice=call(q,'MAP',make_map_request(req,c),c['chunk_id'])
  if choice is None:sys.exit(0)
  content=choice.get('message',{}).get('content','')
  result=validate_map(content,c) if choice.get('finish_reason')=='stop' else {'map_status':'PARSE_ERROR','cards':[],'reason':'truncated or non-stop finish'}
  maps.append(result);st['questions'][q]['map_results'].append({'chunk_id':c['chunk_id'],'result':result,'raw_content':content,'finish_reason':choice.get('finish_reason')});tr._save(ledger,st)
 assembled=assemble_filtered(req,plan,maps);body=assembled['request'];st['questions'][q]['assembly']={k:v for k,v in assembled.items() if k!='request'};st['questions'][q]['reduce_context_proxy']=tokens(body['messages'][1]['content']);st['questions'][q]['original_context_proxy']=tokens(req['messages'][1]['content']);tr._save(ledger,st)
 choice=call(q,'REDUCE' if assembled['status']=='READY_FOR_REDUCE' else 'ORIGINAL_CP_FALLBACK',body)
 if choice is None:sys.exit(0)
 raw=choice.get('message',{}).get('content','');user=req['messages'][1]['content'];question=user.split('Question: ',1)[1].split('\n\nContext:',1)[0].strip();unit=json.loads(user.split('Additional info (JSON): ',1)[1].split('\n',1)[0])['answer_unit']
 try:
  if choice.get('finish_reason')!='stop':raise ValueError('non-stop finish')
  parsed=parse_native_answer(raw,question,unit,deterministic_v2=True);st['questions'][q].update(status='completed',raw=raw,parsed=parsed)
 except Exception as ex:st['questions'][q].update(status='reduce_parse_error',raw=raw,reason=type(ex).__name__+': '+str(ex));st.update(status='reduce_parse_error');tr._save(ledger,st);sys.exit(0)
 tr._save(ledger,st)
st['status']='completed';tr._save(ledger,st)
