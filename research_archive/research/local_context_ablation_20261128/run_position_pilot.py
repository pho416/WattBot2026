"""Authorized position-only pilot; persistent ordinal identity prevents retries."""
import fcntl,gzip,hashlib,json,sys
from pathlib import Path
from decimal import Decimal
from wattbot.common import digest
from repro.m1_scn import auto_p3_safe_dispatch as d
from repro.m1_scn import run_capability_diagnostic as previous
P=Path('outputs/research/local_context_ablation_20261128');LEDGER=P/'POSITION_ONLY_EXECUTION_LEDGER.json'; CAP=Decimal('.245');PRIOR=Decimal('.178646064');RES=Decimal('.041844736')
SEALS={'POSITION_ONLY_CANDIDATES.jsonl.gz':'661f995704fa5673ba23d989234c41923dbb952836935475a4f37f92defa132c','POSITION_ONLY_SCHEDULE.json':'85f539943417995a073f0d67faf52a399aee5f23b0046e4b968cd5f597de1d3a'}
def sha(b):return hashlib.sha256(b).hexdigest()
def previous_committed():
 entries=json.loads(previous.LEDGER.read_text())['entries']
 if len(entries)!=6 or any(e['status']!='completed' for e in entries):raise ValueError('previous ledger unresolved')
 val=previous.prior_committed()+sum((Decimal(e['cost']) for e in entries),Decimal(0))
 if val!=PRIOR:raise ValueError('previous committed mismatch')
 return val
def frozen():
 for p,h in SEALS.items():
  if sha((P/p).read_bytes())!=h:raise ValueError('frozen artifact hash mismatch '+p)
 rows=list(map(json.loads,gzip.open(P/'POSITION_ONLY_CANDIDATES.jsonl.gz','rt')));s=json.loads((P/'POSITION_ONLY_SCHEDULE.json').read_text())['requests'];by={x['question_id']:x for x in rows}
 if set(by)!={'q052','q029','q183','q004'} or len(s)!=12 or {(x['question_id'],x['replicate']) for x in s}!={(q,r) for q in by for r in (1,2,3)}:raise ValueError('schedule mismatch')
 for x in s:
  r=by[x['question_id']];b=r['request']; wire=json.dumps(b,ensure_ascii=False).encode();provider=b['provider']
  if digest(b)!=x['canonical_sha256'] or sha(wire)!=x['wire_sha256'] or x['canonical_sha256']!=r['canonical_sha256'] or x['wire_sha256']!=r['wire_sha256'] or len(wire)>256000 or b['model']!=d.MODEL or b['max_tokens']!=8192 or b['temperature']!=0 or b['reasoning']!={'effort':'medium'} or provider!={'only':['wafer/us'],'allow_fallbacks':False,'max_price':{'prompt':.036,'completion':.5,'request':0}}:raise ValueError('body identity mismatch')
 return by,s
def dispatch_step(path,entry,body,send,prior_fn=previous_committed):
 # Full-context maximum input plus provider-enforced output ceiling.
 if RES<Decimal(1048576)*Decimal('.000000036')+Decimal(8192)*Decimal('.0000005'):raise ValueError('inadequate reservation')
 with (path.parent/(path.name+'.lock')).open('a+') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX);prior_fn()
  state=json.loads(path.read_text()) if path.exists() else {'prior':str(PRIOR),'cap':str(CAP),'entries':[]}
  if Decimal(state['prior'])!=PRIOR or Decimal(state['cap'])!=CAP:raise ValueError('ledger identity mismatch')
  if any(e['status']!='completed' for e in state['entries']):raise ValueError('uncertain request; no retries')
  if any(e['ordinal']==entry['ordinal'] or (e['question_id'],e['replicate'])==(entry['question_id'],entry['replicate']) for e in state['entries']):raise ValueError('duplicate sample')
  if entry['ordinal']!=len(state['entries']):raise ValueError('out of order')
  committed=PRIOR+sum((Decimal(e['cost']) for e in state['entries']),Decimal(0))
  if committed+RES>CAP:raise RuntimeError('next reservation exceeds cap')
  state['entries'].append(dict(entry,status='reserved',reservation=str(RES)));d._save(path,state)
  try:
   response=send({'request':body,'sha':entry['canonical_sha256'],'wire_sha':entry['wire_sha256']}); cost=Decimal(str(response['usage']['cost']))
   if not cost.is_finite() or cost<0 or cost>RES or response.get('provider')!='Wafer' or response.get('model')!=d.MODEL:raise ValueError('response provider/model/cost mismatch')
   state['entries'][-1].update(status='completed',cost=str(cost),response=response);d._save(path,state);return response
  except BaseException:
   state['entries'][-1]['status']='uncertain';d._save(path,state);raise
def main():
 if sys.argv[1:]!=['--authorized-live']:raise ValueError('explicit invocation required')
 by,s=frozen();previous_committed();e=previous.endpoint();print('endpoint',e['tag'],e['context_length'],e['max_completion_tokens'],e['pricing'],flush=True)
 d.LIVE_DISPATCH_ENABLED=True
 state=json.loads(LEDGER.read_text()) if LEDGER.exists() else {'entries':[]}
 if any(x['status']!='completed' for x in state['entries']):raise ValueError('existing uncertain request; stop')
 for n,x in enumerate(s):
  if n<len(state['entries']):
   z=state['entries'][n]
   if any(z[k]!=x[k] for k in ('question_id','replicate','canonical_sha256','wire_sha256')):raise ValueError('ledger schedule mismatch')
   continue
  previous.endpoint();entry=dict(x,ordinal=n)
  try:
   out=dispatch_step(LEDGER,entry,by[x['question_id']]['request'],lambda req:d.live_transport(req,title='CP-position-only-diagnostic'))
   print(json.dumps({'ordinal':n,'qid':x['question_id'],'replicate':x['replicate'],'cost':out['usage']['cost'],'usage':out['usage'],'id':out.get('id'),'finish':(out.get('choices') or [{}])[0].get('finish_reason')}),flush=True)
  except Exception as e:
   print('STOP',type(e).__name__,str(e)[:250],flush=True);return
 print('FINISHED',flush=True)
if __name__=='__main__':main()
