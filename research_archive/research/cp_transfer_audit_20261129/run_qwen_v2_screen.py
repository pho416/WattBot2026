"""12 explicitly authorized calls; durable worst-case reservations, no retries."""
import fcntl,gzip,hashlib,json,sys
from decimal import Decimal
from pathlib import Path
from wattbot.common import digest
from repro.m1_scn import auto_p3_safe_dispatch as d
from repro.m1_scn import run_capability_diagnostic as prev
P=Path('outputs/research/cp_transfer_audit_20261129');LEDGER=P/'QWEN_V2_SCREEN_EXECUTION_LEDGER.json'
PRIOR=Decimal('0.254011996');CAP=Decimal('0.374011996');RES=Decimal('0.0104')  # >= hard ceiling per call (q029 0.01032)
SRC=Path('outputs/research/level1_evidence_ranking_20261128/MATCHED_EXECUTION_LEDGER.json')
def sha(b):return hashlib.sha256(b).hexdigest()
def prior_committed():
 s=json.loads(SRC.read_text());e=s['entries']
 if any(x['status']!='completed' for x in e):raise ValueError('prior unresolved')
 v=Decimal(s['prior'])+sum((Decimal(x['cost']) for x in e),Decimal(0))
 if v!=PRIOR:raise ValueError('prior accounting mismatch')
 return v
def frozen():
 rows={(r['question_id'],r['arm']):r for r in map(json.loads,gzip.open(P/'QWEN_V2_SCREEN_REQUESTS.jsonl.gz','rt'))};sched=json.loads((P/'QWEN_V2_SCREEN_SCHEDULE.json').read_text())['requests']
 if len(sched)!=12 or len(rows)!=4:raise ValueError('schedule invalid')
 for x in sched:
  b=rows[x['question_id'],x['arm']]['request'];wire=json.dumps(b,ensure_ascii=False).encode()
  if digest(b)!=x['canonical_sha256'] or sha(wire)!=x['wire_sha256'] or len(wire)>256000 or b.get('model')!=d.MODEL or b.get('max_tokens')!=8192 or b.get('temperature')!=0 or b.get('reasoning')!={'effort':'medium'} or b.get('provider')!={'only':['wafer/us'],'allow_fallbacks':False,'max_price':{'prompt':.036,'completion':.5,'request':0}}:raise ValueError('identity or routing mismatch')
 return rows,sched
def dispatch(entry,body,send):
 wire=json.dumps(body,ensure_ascii=False).encode()
 if digest(body)!=entry['canonical_sha256'] or sha(wire)!=entry['wire_sha256']:raise ValueError('body changed')
 with (LEDGER.parent/(LEDGER.name+'.lock')).open('a+') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX);prior_committed();st=json.loads(LEDGER.read_text()) if LEDGER.exists() else {'prior':str(PRIOR),'cap':str(CAP),'entries':[]}
  if Decimal(st['prior'])!=PRIOR or Decimal(st['cap'])!=CAP:raise ValueError('ledger identity')
  if any(x['status']!='completed' for x in st['entries']):raise ValueError('unresolved request')
  if entry['ordinal']!=len(st['entries']):raise ValueError('out of sequence')
  committed=PRIOR+sum((Decimal(x['cost']) for x in st['entries']),Decimal(0))
  if committed+RES>CAP:raise RuntimeError('next reservation exceeds cap')
  st['entries'].append(dict(entry,status='reserved',reservation=str(RES),committed_before=str(committed)));d._save(LEDGER,st)
  try:
   response=send({'request':body,'sha':entry['canonical_sha256'],'wire_sha':entry['wire_sha256']});cost=Decimal(str(response['usage']['cost']))
   if not cost.is_finite() or cost<0 or cost>RES or response.get('provider')!='Wafer' or response.get('model')!=d.MODEL:raise ValueError('invalid provider/model/cost')
   st['entries'][-1].update(status='completed',cost=str(cost),response=response);d._save(LEDGER,st);return response
  except BaseException:
   st['entries'][-1]['status']='uncertain';d._save(LEDGER,st);raise
def main():
 if sys.argv[1:]!=['--authorized-live']:raise ValueError('explicit authorization required')
 rows,s=frozen();prior_committed();e=prev.endpoint();print('endpoint',e['tag'],e['pricing'],flush=True);d.LIVE_DISPATCH_ENABLED=True
 state=json.loads(LEDGER.read_text()) if LEDGER.exists() else {'entries':[]}
 if any(x['status']!='completed' for x in state['entries']):raise ValueError('unresolved previous attempt; no retries')
 for i,x in enumerate(s):
  if i<len(state['entries']):continue
  prev.endpoint()
  try:
   r=dispatch(dict(x,ordinal=i),rows[x['question_id'],x['arm']]['request'],lambda z:d.live_transport(z,title='CP-qwen-v2-native-screen'))
   print(json.dumps({'ordinal':i,'q':x['question_id'],'arm':x['arm'],'rep':x['replicate'],'cost':r['usage']['cost'],'finish':(r.get('choices') or [{}])[0].get('finish_reason')}),flush=True)
  except Exception as exc:print('STOP',type(exc).__name__,str(exc)[:200],flush=True);return
 print('FINISHED',flush=True)
if __name__=='__main__':main()
