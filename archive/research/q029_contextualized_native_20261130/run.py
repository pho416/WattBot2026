"""Authorized sequential diagnostic only. No calls without explicit flag."""
import collections,fcntl,gzip,hashlib,json,sys
from decimal import Decimal
from pathlib import Path
R=Path(__file__).resolve().parents[3];P=R/'outputs/research';O=Path(__file__).parent;sys.path[:0]=[str(R),str(P/'qwen_continuous_signal_audit_20261129'),str(P/'qwen_three_arm_staged_20261129')]
from offline_policy import _parse_main
from wattbot.common import digest
from repro.m1_scn import auto_p3_safe_dispatch as transport
from repro.m1_scn import run_capability_diagnostic as provider
import run_experiment as prior
CAP=Decimal('.350');PRIOR=Decimal('.299816644');RES=Decimal('.041844736');LEDGER=O/'EXECUTION_LEDGER.json'
A=P/'evidence_aware_promotion_20261130/COUNTERFACTUAL_REQUESTS.jsonl.gz';B=P/'hierarchical_group_promotion_20261130/targeted_integration/LD_LDW_REQUESTS.jsonl.gz';L=P/'qwen_three_arm_staged_20261129/EXECUTION_LEDGER.json';M=O/'FROZEN_DIAGNOSTIC_SCHEDULE.json'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def verify():
 for p,h in [(A,'bd66b7a9a9f0afb7cb0f685c0481abe0ac7beb8a8c5e4a686e5fc202133b794a'),(B,'4295517f918eeb4b21cf41017797faa2d35750c99385a4e0bfb58357aa0e7d99'),(L,'df82374f4608910f384a6d1b46ec0bf2a3e7be27b2ed990fc5b347f10bdd852e'),(M,'da4b5ebea54c2fb889d219c37ebeab277652fba6d625079af44bae9c93190142')]:
  if sha(p)!=h:raise RuntimeError('frozen file changed: '+p.name)
 prior.prior();z=json.load(open(L));assert len(z['entries'])==45 and all(e['status']=='completed' for e in z['entries']);assert prior.PRIOR+sum((Decimal(e['cost']) for e in z['entries']),Decimal(0))==PRIOR
 rows={x['arm']:x for f in (A,B) for x in map(json.loads,gzip.open(f,'rt')) if x['question_id']=='q029' and x['arm'] in ('A','L','LW','LD','LDW')};assert set(rows)=={'A','L','LW','LD','LDW'};base=rows['A']['request'];m=base['messages'][1]['content'];a,b,c,p,blocks,gaps=_parse_main(m)
 for x in rows.values():
  body=x['request'];wire=json.dumps(body,ensure_ascii=False).encode();assert digest(body)==x['canonical_sha256'] and hashlib.sha256(wire).hexdigest()==x['wire_sha256'];new=body['messages'][1]['content'];aa,bb,cc,pp,bl,gs=_parse_main(new);assert (a,b,c,p,gaps)==(aa,bb,cc,pp,gs) and collections.Counter(bl)==collections.Counter(blocks) and m[:a]==new[:aa] and m[b:]==new[bb:] and len(wire)<256000;assert body['messages'][0]==base['messages'][0] and {k:v for k,v in body.items() if k!='messages'}=={k:v for k,v in base.items() if k!='messages'};assert body['model']==transport.MODEL and body['max_tokens']==8192 and body['temperature']==0 and body['reasoning']=={'effort':'medium'} and body['provider']=={'only':['wafer/us'],'allow_fallbacks':False,'max_price':{'prompt':.036,'completion':.5,'request':0}}
 sched=json.load(open(M))['schedule'];assert [(x['replicate'],x['arm']) for x in sched]==[(1,'L'),(1,'LW'),(1,'LD'),(1,'LDW'),(2,'LDW'),(2,'LD'),(2,'LW'),(2,'L')];return rows,sched

def state():return json.loads(LEDGER.read_text()) if LEDGER.exists() else {'prior_including_q057':str(PRIOR),'cap':str(CAP),'entries':[]}
def one(entry,body,send):
 with (O/'EXECUTION_LEDGER.lock').open('a+') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX);rows,sched=verify();st=state();es=st['entries']
  if Decimal(st['prior_including_q057'])!=PRIOR or Decimal(st['cap'])!=CAP or any(e['status']!='completed' for e in es):raise RuntimeError('ledger identity or unresolved request; no retry')
  if len(es)>=8 or entry!=sched[len(es)] or body!=rows[entry['arm']]['request']:raise RuntimeError('frozen sequence or request mismatch')
  if any(any(e.get(k)!=sched[i][k] for k in sched[i]) for i,e in enumerate(es)):raise RuntimeError('existing ledger sequence mismatch')
  committed=PRIOR+sum((Decimal(e['cost']) for e in es),Decimal(0))
  if committed+RES>CAP:raise RuntimeError('budget stop: next reservation exceeds cap')
  es.append(dict(entry,status='reserved',reservation=str(RES),committed_before=str(committed)));transport._save(LEDGER,st)
  try:
   response=send({'request':body,'sha':entry['canonical_sha256'],'wire_sha':entry['wire_sha256']});cost=Decimal(str(response['usage']['cost']))
   if not cost.is_finite() or cost<0 or cost>RES or response.get('provider')!='Wafer' or response.get('model')!=transport.MODEL:raise ValueError('invalid provider, model or cost')
   es[-1].update(status='completed',cost=str(cost),response=response);transport._save(LEDGER,st)
  except BaseException:
   es[-1]['status']='uncertain';transport._save(LEDGER,st);raise

def main():
 if sys.argv[1:]!=['--authorized-stage']:raise RuntimeError('explicit authorization required')
 rows,sched=verify();st=state()
 if any(e['status']!='completed' for e in st['entries']):raise RuntimeError('unresolved response: no retry')
 transport.LIVE_DISPATCH_ENABLED=True
 while len(state()['entries'])<len(sched):
  st=state();e=sched[len(st['entries'])];committed=PRIOR+sum((Decimal(x['cost']) for x in st['entries']),Decimal(0))
  if committed+RES>CAP:print('INCOMPLETE: next conservative reservation would breach cap',flush=True);return
  provider.endpoint();one(e,rows[e['arm']]['request'],lambda req:transport.live_transport(req,title='CP-q029-contextual-diagnostic'));print('completed',e['ordinal'],e['arm'],e['replicate'],flush=True)
 print('COMPLETE 8/8',flush=True)
if __name__=='__main__':main()
