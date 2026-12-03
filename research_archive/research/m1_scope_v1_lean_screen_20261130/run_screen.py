"""Explicitly authorized 26-call sequential scope screen; no retries."""
import fcntl,gzip,hashlib,json,sys
from decimal import Decimal
from pathlib import Path
R=Path(__file__).resolve().parents[3];O=Path(__file__).parent;sys.path.insert(0,str(R))
from wattbot.common import digest
from repro.m1_scn import auto_p3_safe_dispatch as transport
from repro.m1_scn import run_capability_diagnostic as provider
from repro.stage15.stage15_runner import parse_native_answer,_load_openrouter_key
PRIOR=Decimal('.431103080');CAP=Decimal('.550');RES=Decimal('.041844736');LEDGER=O/'EXECUTION_LEDGER.json';MANIFEST_SHA='360db7d9b115e5c258846cd10d23ebdc4553055edf276f464cbb17789a4cf590'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def verify():
 assert sha(O/'SCREEN_MANIFEST.json')==MANIFEST_SHA
 m=json.load(open(O/'SCREEN_MANIFEST.json'));assert m['physical_call_limit']==26 and len(m['schedule'])==26 and Decimal(m['prior_including_q057'])==PRIOR and Decimal(m['cap'])==CAP and Decimal(m['reservation'])==RES
 for p,h in m['source_sha256'].items():
  if sha(R/p)!=h:raise RuntimeError('authenticated source changed: '+p)
 archive=O/'FROZEN_REQUESTS.jsonl.gz';assert sha(archive)==m['request_archive_sha256'];rows=list(map(json.loads,gzip.open(archive,'rt')));assert len(rows)==26
 for i,(r,s) in enumerate(zip(rows,m['schedule']),1):
  b=r['request'];wire=json.dumps(b,ensure_ascii=False).encode();assert s['ordinal']==i and r['question_id']==s['question_id'] and r['base_arm']==s['base_arm'] and digest(b)==r['canonical_sha256']==s['canonical_sha256'] and hashlib.sha256(wire).hexdigest()==r['wire_sha256']==s['wire_sha256'];assert b['model']==transport.MODEL and b['max_tokens']==8192 and b['temperature']==0 and b['reasoning']=={'effort':'medium'} and b['provider']=={'only':['wafer/us'],'allow_fallbacks':False,'max_price':{'prompt':.036,'completion':.5,'request':0}} and len(wire)<256000
 hist=json.load(open(R/'outputs/research/qwen_original_c_s2_20261130/EXECUTION_LEDGER.json'));assert len(hist['entries'])==32 and all(e['status']=='completed' for e in hist['entries']);assert Decimal(hist['prior_including_q057'])+sum((Decimal(e['cost']) for e in hist['entries']),Decimal())==PRIOR
 return m,rows

def main():
 if sys.argv[1:]!=['--authorized-26']:raise RuntimeError('explicit authorization required')
 verify();_load_openrouter_key();transport.LIVE_DISPATCH_ENABLED=True
 while True:
  with (O/'EXECUTION_LEDGER.lock').open('a+') as lock:
   fcntl.flock(lock,fcntl.LOCK_EX);m,rows=verify();st=json.load(open(LEDGER)) if LEDGER.exists() else {'prior_including_q057':str(PRIOR),'cap':str(CAP),'reservation':str(RES),'entries':[]}; es=st['entries']
   if Decimal(st['prior_including_q057'])!=PRIOR or Decimal(st['cap'])!=CAP or Decimal(st['reservation'])!=RES or any(e['status']!='completed' or e.get('output_status')!='valid' for e in es):raise RuntimeError('unresolved previous call; no retry')
   for i,e in enumerate(es):
    if any(e[k]!=m['schedule'][i][k] for k in ('ordinal','question_id','base_arm','canonical_sha256','wire_sha256')):raise RuntimeError('schedule mismatch')
   if len(es)==26:print('COMPLETE 26',flush=True);return
   if len(es)>26:raise RuntimeError('call limit exceeded')
   spent=PRIOR+sum((Decimal(e['cost']) for e in es),Decimal())
   if spent+RES>CAP:print('INCOMPLETE budget stop',flush=True);return
   ent=m['schedule'][len(es)];body=rows[len(es)]['request'];provider.endpoint()
   es.append(dict(ent,status='reserved',reservation=str(RES),committed_before=str(spent)));transport._save(LEDGER,st)
   try:
    response=transport.live_transport({'request':body,'sha':ent['canonical_sha256'],'wire_sha':ent['wire_sha256']},title='CP-M1-scope-lean');usage=response.get('usage') or {};cost=Decimal(str(usage['cost']));choices=response.get('choices') or []
    if not cost.is_finite() or cost<0 or cost>RES or response.get('provider')!='Wafer' or response.get('model')!=transport.MODEL or not response.get('id') or len(choices)!=1:raise ValueError('provider/model/cost/response mismatch')
    # Settle observed valid cost before parsing, and preserve full raw response.
    es[-1].update(status='completed',cost=str(cost),committed_after=str(spent+cost),finish_reason=choices[0].get('finish_reason'),response=response,output_status='pending');transport._save(LEDGER,st)
    try:
     if choices[0].get('finish_reason')!='stop':raise ValueError('unexpected finish reason')
     content=choices[0]['message']['content'];raw=json.loads(content)
     if not isinstance(raw,dict) or not {'explanation','answer','answer_value','ref_id'}<=set(raw) or not isinstance(raw['answer_value'],str) or not isinstance(raw['explanation'],str) or not isinstance(raw['answer'],str) or not (isinstance(raw['ref_id'],list) and all(isinstance(x,str) for x in raw['ref_id']) or raw['ref_id']=='is_blank'):raise ValueError('malformed output schema')
     user=body['messages'][1]['content'];q=user.split('Question: ',1)[1].split('\n\nContext:',1)[0].strip();unit=json.loads(user.split('Additional info (JSON): ',1)[1].split('\n',1)[0])['answer_unit'];p=parse_native_answer(content,q,unit,deterministic_v2=True)
     if not raw['answer_value'].strip() or (p['answer_value']=='is_blank' and raw['answer_value'].strip().lower()!='is_blank'):raise ValueError('ambiguous blank or malformed abstention')
     es[-1].update(output_status='valid',parsed=p);transport._save(LEDGER,st);print(ent['ordinal'],ent['question_id'],ent['base_arm'],'answer',p['answer_value'],'cost',cost,'committed',spent+cost,flush=True)
    except Exception as ex:
     es[-1].update(output_status='malformed',parse_error=type(ex).__name__+': '+str(ex));transport._save(LEDGER,st);print('STOP malformed/finish',ent['ordinal'],type(ex).__name__,str(ex)[:120],flush=True);return
   except BaseException:
    if es[-1]['status']=='reserved':es[-1]['status']='uncertain';transport._save(LEDGER,st)
    raise
if __name__=='__main__':main()
