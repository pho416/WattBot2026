"""Authorized 57-call salience screen; no retries and durable per-call reservations."""
import fcntl,gzip,hashlib,json,runpy,sys,time
from decimal import Decimal
from pathlib import Path
from wattbot.common import digest
from repro.m1_scn import auto_p3_safe_dispatch as d
from repro.m1_scn import run_capability_diagnostic as provider
P=Path('outputs/research/level1_evidence_ranking_20261128');LEDGER=P/'MATCHED_EXECUTION_LEDGER.json';CAP=Decimal('.350');PRIOR=Decimal('.207324700');RES=Decimal('.041844736');OLD=Path('outputs/research/unified_evidence_organization_20261128/INTERLEAVED_POSITION_EXECUTION_LEDGER.json')
SEALS={'PREREGISTRATION.json':'f585c878503ea1d561525967f1533240e4089c580b9ae272f3188c13103aae46','MATCHED_REQUESTS_10Q.jsonl.gz':'3f0631d1a4bc63a3683a0238b20b4a23af54d9b2ae6071fb31bdd926bc1e255c','MATCHED_SCHEDULE.json':'818e25fe0b6b3d16d293bae1b3288b385d058e7df8b5e27695b2524a60e35fab','MATCHED_GATES.json':'1df1e13b28aa3b09d0b361012ea6838658ddbffd7d6a596d0c4a9409b848ac6e'}
CODE_SHA='c6fc5beb7fe0fc228b415ab4d523eabf8d4d45e51174f77a2b0d62c2fa219be2'
def sha(b):return hashlib.sha256(b).hexdigest()
def prior_committed():
 m=runpy.run_path('outputs/research/unified_evidence_organization_20261128/run_replication.py');prior=m['prior_committed']();e=json.loads(OLD.read_text())['entries']
 if len(e)!=24 or any(x['status']!='completed' for x in e):raise ValueError('previous ledger unresolved')
 val=prior+sum((Decimal(x['cost']) for x in e),Decimal(0))
 if val!=PRIOR:raise ValueError('prior accounting mismatch')
 return val
def frozen():
 for f,h in SEALS.items():
  if sha((P/f).read_bytes())!=h:raise ValueError('frozen artifact mismatch '+f)
 if sha(Path('repro/post_oracle/level1_experimental_ordering.py').read_bytes())!=CODE_SHA:raise ValueError('policy code hash mismatch')
 rows=list(map(json.loads,gzip.open(P/'MATCHED_REQUESTS_10Q.jsonl.gz','rt')));s=json.loads((P/'MATCHED_SCHEDULE.json').read_text())['requests'];by={(r['question_id'],r['arm']):r for r in rows};qs={'q004','q009','q025','q029','q052','q061','q104','q112','q150','q183'}
 if len(by)!=20 or len(s)!=57:raise ValueError('wrong number of requests')
 seen=set()
 for x in s:
  arms=('A','B') if x['arm']=='shared_A_B' else (x['arm'],)
  for arm in arms:
   key=(x['question_id'],arm,x['replicate'])
   if key in seen:raise ValueError('duplicate logical sample')
   seen.add(key);row=by[x['question_id'],arm];b=row['request'];wire=json.dumps(b,ensure_ascii=False).encode()
   if (digest(b)!=x['canonical_sha256'] or sha(wire)!=x['wire_sha256'] or row['canonical_sha256']!=x['canonical_sha256'] or row['wire_sha256']!=x['wire_sha256'] or len(wire)>256000 or b.get('model')!=d.MODEL or b.get('max_tokens')!=8192 or b.get('temperature')!=0 or b.get('reasoning')!={'effort':'medium'} or b.get('provider')!={'only':['wafer/us'],'allow_fallbacks':False,'max_price':{'prompt':.036,'completion':.5,'request':0}}):raise ValueError('body or provider mismatch')
 if seen!={(q,a,k) for q in qs for a in ('A','B') for k in (1,2,3)}:raise ValueError('missing logical sample')
 if sum(x['arm']=='shared_A_B' for x in s)!=3 or any(x['question_id']!='q112' for x in s if x['arm']=='shared_A_B'):raise ValueError('shared identity mismatch')
 return by,s
def dispatch(path,entry,body,send,prior_fn=prior_committed):
 if RES<Decimal(1048576)*Decimal('.000000036')+Decimal(8192)*Decimal('.0000005'):raise ValueError('insufficient reservation')
 wire=json.dumps(body,ensure_ascii=False).encode()
 if digest(body)!=entry['canonical_sha256'] or sha(wire)!=entry['wire_sha256']:raise ValueError('body changed')
 with (path.parent/(path.name+'.lock')).open('a+') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX);prior_fn();st=json.loads(path.read_text()) if path.exists() else {'prior':str(PRIOR),'cap':str(CAP),'entries':[]}
  if Decimal(st['prior'])!=PRIOR or Decimal(st['cap'])!=CAP:raise ValueError('ledger identity')
  if any(x['status']!='completed' for x in st['entries']):raise ValueError('uncertain prior call, no retry')
  if entry['ordinal']!=len(st['entries']) or any((x['question_id'],x['arm'],x['replicate'])==(entry['question_id'],entry['arm'],entry['replicate']) for x in st['entries']):raise ValueError('duplicate or out of sequence')
  committed=PRIOR+sum((Decimal(x['cost']) for x in st['entries']),Decimal(0))
  if committed+RES>CAP:raise RuntimeError('next reservation exceeds cap')
  st['entries'].append(dict(entry,status='reserved',reservation=str(RES),committed_before=str(committed)));d._save(path,st);t=time.monotonic()
  try:
   response=send({'request':body,'sha':entry['canonical_sha256'],'wire_sha':entry['wire_sha256']});cost=Decimal(str(response['usage']['cost']))
   if not cost.is_finite() or cost<0 or cost>RES or response.get('provider')!='Wafer' or response.get('model')!=d.MODEL:raise ValueError('invalid provider/model/cost')
   st['entries'][-1].update(status='completed',cost=str(cost),latency_seconds=round(time.monotonic()-t,3),response=response);d._save(path,st);return response
  except BaseException:
   st['entries'][-1]['status']='uncertain';d._save(path,st);raise
def main():
 if sys.argv[1:]!=['--authorized-live']:raise ValueError('explicit authorization required')
 by,s=frozen();prior_committed();endpoint=provider.endpoint();print('endpoint',endpoint['tag'],endpoint['context_length'],endpoint['max_completion_tokens'],endpoint['pricing'],flush=True);d.LIVE_DISPATCH_ENABLED=True
 state=json.loads(LEDGER.read_text()) if LEDGER.exists() else {'entries':[]}
 if any(x['status']!='completed' for x in state['entries']):raise ValueError('unresolved call, no retry')
 for i,x in enumerate(s):
  if i<len(state['entries']):
   if any(state['entries'][i][k]!=x[k] for k in ('question_id','arm','replicate','canonical_sha256','wire_sha256')):raise ValueError('ledger schedule mismatch')
   continue
  provider.endpoint();arm='A' if x['arm']=='shared_A_B' else x['arm']
  try:
   out=dispatch(LEDGER,dict(x,ordinal=i),by[x['question_id'],arm]['request'],lambda z:d.live_transport(z,title='CP-level1-salience-matched'))
   print(json.dumps({'ordinal':i,'qid':x['question_id'],'arm':x['arm'],'replicate':x['replicate'],'cost':out['usage']['cost'],'id':out.get('id'),'finish':(out.get('choices') or [{}])[0].get('finish_reason')}),flush=True)
  except Exception as exc:print('STOP',type(exc).__name__,str(exc)[:200],flush=True);return
 print('FINISHED',flush=True)
if __name__=='__main__':main()
