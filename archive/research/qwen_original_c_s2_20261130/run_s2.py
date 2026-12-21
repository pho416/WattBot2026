"""S1 completion + targeted S2: <=32 sequential paid calls, cumulative cap USD 0.500. Fail closed; no retry; no continuation."""
import fcntl,gzip,hashlib,json,sys
from decimal import Decimal
from pathlib import Path
O=Path(__file__).parent;S1=O.parent/'qwen_original_c_s1_screen_20261130';sys.path.insert(0,str(S1))
import run_s1 as base
from wattbot.common import digest
transport,provider,parsed_value=base.transport,base.provider,base.parsed_value
CAP=Decimal('0.500');PRIOR=Decimal('0.408360176');RES=Decimal('0.041844736');LEDGER=O/'EXECUTION_LEDGER.json'
SEAL='d3d27ebf2ca62ad79e9e2cc0ff2b2ba824f7abc3a3b4266559aab33bfe5d2576'
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def verify_prior():
 base.verify_prior();l=json.load(open(S1/'EXECUTION_LEDGER.json'));es=l['entries']
 assert sha(S1/'EXECUTION_LEDGER.json')=='9d2a954ea65dfeb5e32039b8bd8beb97715e096f9cee951db5ffb0c5b001b477' and len(es)==46 and all(e['status']=='completed' for e in es)
 assert Decimal(l['prior_including_q057'])+sum((Decimal(e['cost']) for e in es),Decimal())==PRIOR
def frozen():
 if sha(O/'FROZEN_S2_MANIFEST.json')!=SEAL:raise RuntimeError('manifest changed')
 m=json.load(open(O/'FROZEN_S2_MANIFEST.json'));rows=base.frozen()[1];assert len(m['schedule'])==32 and m['cap']=='0.500'
 for s in m['schedule']:
  x=rows[s['question_id'],s['arm']];assert x['canonical_sha256']==s['canonical_sha256'] and x['wire_sha256']==s['wire_sha256'] and s['question_id']!='q150'
 return m,rows
def main():
 if sys.argv[1:]!=['--authorized-s2']:raise RuntimeError('explicit authorization required')
 verify_prior();m,rows=frozen();base._load_openrouter_key();transport.LIVE_DISPATCH_ENABLED=True;sched=m['schedule']
 while True:
  with (O/'EXECUTION_LEDGER.lock').open('a+') as lock:
   fcntl.flock(lock,fcntl.LOCK_EX);verify_prior();m,rows=frozen()
   st=json.loads(LEDGER.read_text()) if LEDGER.exists() else {'prior_including_q057':str(PRIOR),'cap':str(CAP),'reservation':str(RES),'entries':[]};es=st['entries']
   if Decimal(st['prior_including_q057'])!=PRIOR or Decimal(st['cap'])!=CAP or any(e['status']!='completed' for e in es):raise RuntimeError('unresolved prior call or ledger mismatch: no retry')
   if any(any(e[k]!=sched[i][k] for k in ('question_id','arm','ordinal','replicate','canonical_sha256','wire_sha256')) for i,e in enumerate(es)):raise RuntimeError('schedule mismatch')
   if len(es)>=len(sched):print('COMPLETE',len(es),flush=True);return
   spent=PRIOR+sum((Decimal(e['cost']) for e in es),Decimal())
   if spent+RES>CAP:print('INCOMPLETE: next reservation exceeds cap; spent',spent,flush=True);return
   ent=sched[len(es)];body=rows[ent['question_id'],ent['arm']]['request'];provider.endpoint()
   es.append(dict(ent,status='reserved',reservation=str(RES),committed_before=str(spent)));transport._save(LEDGER,st)
   try:
    r=transport.live_transport({'request':body,'sha':ent['canonical_sha256'],'wire_sha':ent['wire_sha256']},title='CP-original-C-S2');ch=r.get('choices') or [];cost=Decimal(str(r['usage']['cost']))
    if not cost.is_finite() or cost<0 or cost>RES or r.get('provider')!='Wafer' or r.get('model')!=transport.MODEL or not r.get('id') or len(ch)!=1:raise ValueError('provider/model/cost/response mismatch')
    es[-1].update(status='completed',cost=str(cost),finish_reason=ch[0].get('finish_reason'),response=r);transport._save(LEDGER,st)
    es[-1]['answer_value']=parsed_value(r,body);transport._save(LEDGER,st)
    print(len(es),ent['question_id'],ent['arm'],ent['replicate'],'cost',cost,'answer',es[-1]['answer_value'],'finish',es[-1]['finish_reason'],flush=True)
   except BaseException:
    if es[-1]['status']=='reserved':es[-1]['status']='uncertain';transport._save(LEDGER,st)
    raise
if __name__=='__main__':main()
