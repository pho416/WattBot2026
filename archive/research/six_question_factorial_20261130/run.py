import collections,fcntl,gzip,hashlib,importlib.util,json,sys
from decimal import Decimal
from pathlib import Path
R=Path(__file__).resolve().parents[3];P=R/'outputs/research';O=Path(__file__).parent;sys.path[:0]=[str(R),str(P/'qwen_continuous_signal_audit_20261129')]
from offline_policy import _parse_main
from wattbot.common import digest
from repro.m1_scn import auto_p3_safe_dispatch as transport
from repro.m1_scn import run_capability_diagnostic as provider
CAP=Decimal('.400');PRIOR=Decimal('.334843600');RES=Decimal('.041844736');LEDGER=O/'EXECUTION_LEDGER.json'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def verify():
 seals={'FROZEN_REQUESTS.jsonl.gz':'ab399de03fa575a8ec5600245ed3d1c6adc0ee37d1aac6bf199056816ff54743','EXACT_REUSE.jsonl.gz':'f8f910fa3295cd0a36f7c8fa14531ac09cb64b76f9de63d6619077f47ce5a9a0','FROZEN_PLAN.json':'10c78806dcc8fe0bd578a1cb5a4ef5bb17ef59e3fc107eb08f721d29d83b2631'}
 for n,h in seals.items():
  if sha(O/n)!=h:raise RuntimeError('frozen artifact changed '+n)
 old=P/'broad_group_evaluation_prep_20261130/BROAD_EXECUTION_LEDGER.json';assert sha(old)=='9e31c736f2d94f18a3c5b94dbb82f431bc6f2ee79252165761b83ee61a461d92'
 s=importlib.util.spec_from_file_location('previous',P/'broad_group_evaluation_prep_20261130/run_authorized.py');x=importlib.util.module_from_spec(s);s.loader.exec_module(x);x.verify();d=json.load(open(old));assert len(d['entries'])==30 and all(e['status']=='completed' for e in d['entries']);assert Decimal(d['prior_including_q057'])+sum((Decimal(e['cost']) for e in d['entries']),Decimal(0))==PRIOR
 plan=json.load(open(O/'FROZEN_PLAN.json'));rows={x['canonical_sha256']:x for x in map(json.loads,gzip.open(O/'FROZEN_REQUESTS.jsonl.gz','rt'))};assert len(rows)==11 and len(plan['schedule'])==6
 orig={x['question_id']:x['request'] for x in map(json.loads,gzip.open(P/'cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if x['question_id'] in ('q029','q004','q025','q052','q009')}
 for h,x in rows.items():
  body=x['request'];wire=json.dumps(body,ensure_ascii=False).encode();assert digest(body)==h and hashlib.sha256(wire).hexdigest()==x['wire_sha256'] and len(wire)<256000;msg=orig[x['question_id']]['messages'][1]['content'];new=body['messages'][1]['content'];a,b,c,p,bs,gs=_parse_main(msg);aa,bb,cc,pp,b2,g2=_parse_main(new);assert (a,b,c,p,gs)==(aa,bb,cc,pp,g2) and collections.Counter(bs)==collections.Counter(b2) and msg[:a]==new[:aa] and msg[b:]==new[bb:];assert body['messages'][0]==orig[x['question_id']]['messages'][0] and {k:v for k,v in body.items() if k!='messages'}=={k:v for k,v in orig[x['question_id']].items() if k!='messages'};assert body['model']==transport.MODEL and body['max_tokens']==8192 and body['temperature']==0 and body['reasoning']=={'effort':'medium'} and body['provider']=={'only':['wafer/us'],'allow_fallbacks':False,'max_price':{'prompt':.036,'completion':.5,'request':0}}
 for i,e in enumerate(plan['schedule']):assert e['ordinal']==i and e['canonical_sha256'] in rows and rows[e['canonical_sha256']]['wire_sha256']==e['wire_sha256']
 return plan,rows

def state():return json.loads(LEDGER.read_text()) if LEDGER.exists() else {'prior_including_q057':str(PRIOR),'cap':str(CAP),'entries':[]}
def one(e,body,send):
 with (O/'EXECUTION_LEDGER.lock').open('a+') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX);plan,rows=verify();st=state();es=st['entries'];sched=plan['schedule']
  if Decimal(st['prior_including_q057'])!=PRIOR or Decimal(st['cap'])!=CAP or any(x['status']!='completed' for x in es):raise RuntimeError('unresolved request or ledger mismatch; no retry')
  if len(es)>=len(sched) or e!=sched[len(es)] or body!=rows[e['canonical_sha256']]['request']:raise RuntimeError('schedule/request mismatch')
  if any(any(x.get(k)!=sched[i][k] for k in sched[i]) for i,x in enumerate(es)):raise RuntimeError('existing sequence mismatch')
  spent=PRIOR+sum((Decimal(x['cost']) for x in es),Decimal(0))
  if spent+RES>CAP:raise RuntimeError('next reservation exceeds cap')
  es.append(dict(e,status='reserved',reservation=str(RES),committed_before=str(spent)));transport._save(LEDGER,st)
  try:
   r=send({'request':body,'sha':e['canonical_sha256'],'wire_sha':e['wire_sha256']});cost=Decimal(str(r['usage']['cost']))
   if not cost.is_finite() or cost<0 or cost>RES or r.get('provider')!='Wafer' or r.get('model')!=transport.MODEL:raise ValueError('provider/model/cost mismatch')
   es[-1].update(status='completed',cost=str(cost),response=r);transport._save(LEDGER,st)
  except BaseException:es[-1]['status']='uncertain';transport._save(LEDGER,st);raise

def main():
 if sys.argv[1:]!=['--authorized']:raise RuntimeError('explicit authorization required')
 plan,rows=verify();st=state()
 if any(e['status']!='completed' for e in st['entries']):raise RuntimeError('unresolved request: no retry')
 transport.LIVE_DISPATCH_ENABLED=True
 while len(state()['entries'])<len(plan['schedule']):
  st=state();e=plan['schedule'][len(st['entries'])];spent=PRIOR+sum((Decimal(x['cost']) for x in st['entries']),Decimal(0))
  if spent+RES>CAP:print('INCOMPLETE: next reservation exceeds cap',flush=True);return
  provider.endpoint();one(e,rows[e['canonical_sha256']]['request'],lambda req:transport.live_transport(req,title='CP-six-question-LW-diagnostic'));print('completed',e['ordinal'],e['question_id'],e['replicate'],flush=True)
 print('COMPLETE planned calls',flush=True)
if __name__=='__main__':main()
