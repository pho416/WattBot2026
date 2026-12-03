"""24 explicitly authorized repeated samples; durable reservations and no retries."""
import fcntl,gzip,hashlib,json,runpy,sys
from decimal import Decimal
from pathlib import Path
from wattbot.common import digest
from repro.m1_scn import auto_p3_safe_dispatch as d
from repro.m1_scn import run_capability_diagnostic as prev
P=Path('outputs/research/unified_evidence_organization_20261128');LEDGER=P/'INTERLEAVED_POSITION_EXECUTION_LEDGER.json';CAP=Decimal('.275');PRIOR=Decimal('.189134904');RES=Decimal('.041844736');OLD=Path('outputs/research/local_context_ablation_20261128/POSITION_ONLY_EXECUTION_LEDGER.json')
SEALS={'INTERLEAVED_POSITION_REQUESTS.jsonl.gz':'a80903867d056734ce09030335c5c29981e7e9c532dc4b25e437ae613a51e11c','INTERLEAVED_POSITION_SCHEDULE.json':'c108663f862335b6a04fa3f7f989b1cbc3a53b7c975c90e9ffe2618cfe397709'}
def sha(b):return hashlib.sha256(b).hexdigest()
def prior_committed():
 prior=prev.prior_committed();s=json.loads(prev.LEDGER.read_text())['entries'];o=json.loads(OLD.read_text())['entries']
 if len(s)!=6 or len(o)!=12 or any(x['status']!='completed' for x in s+o):raise ValueError('prior unresolved or incomplete')
 v=prior+sum((Decimal(x['cost']) for x in s+o),Decimal(0))
 if v!=PRIOR:raise ValueError('prior accounting mismatch')
 return v
def frozen():
 for f,h in SEALS.items():
  if sha((P/f).read_bytes())!=h:raise ValueError('freeze mismatch '+f)
 rows=list(map(json.loads,gzip.open(P/'INTERLEAVED_POSITION_REQUESTS.jsonl.gz','rt')));schedule=json.loads((P/'INTERLEAVED_POSITION_SCHEDULE.json').read_text())['requests'];by={(r['question_id'],r['arm']):r for r in rows};qs={'q052','q029','q183','q004'}
 if len(by)!=8 or len(schedule)!=24 or {(x['question_id'],x['arm'],x['replicate']) for x in schedule}!={(q,a,k) for q in qs for a in ('A','P') for k in (1,2,3)}:raise ValueError('schedule invalid')
 for x in schedule:
  row=by[x['question_id'],x['arm']];b=row['request'];wire=json.dumps(b,ensure_ascii=False).encode()
  if digest(b)!=x['canonical_sha256'] or sha(wire)!=x['wire_sha256'] or row['canonical_sha256']!=x['canonical_sha256'] or row['wire_sha256']!=x['wire_sha256'] or len(wire)>256000 or b.get('model')!=d.MODEL or b.get('max_tokens')!=8192 or b.get('temperature')!=0 or b.get('reasoning')!={'effort':'medium'} or b.get('provider')!={'only':['wafer/us'],'allow_fallbacks':False,'max_price':{'prompt':.036,'completion':.5,'request':0}}:raise ValueError('identity or routing mismatch')
 return by,schedule
def dispatch(path,entry,body,send,prior_fn=prior_committed):
 if RES<Decimal(1048576)*Decimal('.000000036')+Decimal(8192)*Decimal('.0000005'):raise ValueError('reservation too small')
 wire=json.dumps(body,ensure_ascii=False).encode()
 if digest(body)!=entry['canonical_sha256'] or sha(wire)!=entry['wire_sha256']:raise ValueError('body changed')
 with (path.parent/(path.name+'.lock')).open('a+') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX);prior_fn();st=json.loads(path.read_text()) if path.exists() else {'prior':str(PRIOR),'cap':str(CAP),'entries':[]}
  if Decimal(st['prior'])!=PRIOR or Decimal(st['cap'])!=CAP:raise ValueError('ledger identity')
  if any(x['status']!='completed' for x in st['entries']):raise ValueError('unresolved request')
  if entry['ordinal']!=len(st['entries']) or any((x['question_id'],x['arm'],x['replicate'])==(entry['question_id'],entry['arm'],entry['replicate']) for x in st['entries']):raise ValueError('duplicate or out of sequence')
  committed=PRIOR+sum((Decimal(x['cost']) for x in st['entries']),Decimal(0))
  if committed+RES>CAP:raise RuntimeError('next reservation exceeds cap')
  st['entries'].append(dict(entry,status='reserved',reservation=str(RES)));d._save(path,st)
  try:
   response=send({'request':body,'sha':entry['canonical_sha256'],'wire_sha':entry['wire_sha256']});cost=Decimal(str(response['usage']['cost']))
   if not cost.is_finite() or cost<0 or cost>RES or response.get('provider')!='Wafer' or response.get('model')!=d.MODEL:raise ValueError('invalid provider/model/cost')
   st['entries'][-1].update(status='completed',cost=str(cost),response=response);d._save(path,st);return response
  except BaseException:
   st['entries'][-1]['status']='uncertain';d._save(path,st);raise
def main():
 if sys.argv[1:]!=['--authorized-live']:raise ValueError('explicit authorization required')
 rows,s=frozen();prior_committed();e=prev.endpoint();print('endpoint',e['tag'],e['context_length'],e['max_completion_tokens'],e['pricing'],flush=True);d.LIVE_DISPATCH_ENABLED=True
 state=json.loads(LEDGER.read_text()) if LEDGER.exists() else {'entries':[]}
 if any(x['status']!='completed' for x in state['entries']):raise ValueError('unresolved previous attempt; no retries')
 for i,x in enumerate(s):
  if i<len(state['entries']):
   if any(state['entries'][i][k]!=x[k] for k in ('question_id','arm','replicate','canonical_sha256','wire_sha256')):raise ValueError('existing ledger mismatch')
   continue
  prev.endpoint()
  try:
   response=dispatch(LEDGER,dict(x,ordinal=i),rows[x['question_id'],x['arm']]['request'],lambda z:d.live_transport(z,title='CP-position-interleaved-replication'))
   print(json.dumps({'ordinal':i,'question_id':x['question_id'],'arm':x['arm'],'replicate':x['replicate'],'cost':response['usage']['cost'],'id':response.get('id'),'finish':(response.get('choices') or [{}])[0].get('finish_reason')}),flush=True)
  except Exception as exc:print('STOP',type(exc).__name__,str(exc)[:200],flush=True);return
 print('FINISHED',flush=True)
if __name__=='__main__':main()
