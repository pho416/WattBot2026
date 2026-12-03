"""S1 only: <=50 sequential paid calls, cumulative cap USD 0.450. Fail closed; no retry; no continuation."""
import fcntl,gzip,hashlib,importlib.util,json,sys
from decimal import Decimal
from pathlib import Path
R=Path(__file__).resolve().parents[3];P=R/'outputs/research';O=Path(__file__).parent
sys.path[:0]=[str(R),str(P/'qwen_continuous_signal_audit_20261129'),str(P/'qwen_three_arm_staged_20261129')]
from wattbot.common import digest
from repro.m1_scn import auto_p3_safe_dispatch as transport
from repro.m1_scn import run_capability_diagnostic as provider
from repro.stage15.stage15_runner import _load_openrouter_key
from run_experiment import parsed_value
CAP=Decimal('0.450');PRIOR=Decimal('0.345948620');RES=Decimal('0.041844736');LEDGER=O/'EXECUTION_LEDGER.json'
SEALS={'FROZEN_REQUESTS.jsonl.gz':'ed219f81b40bc16064a28626343eb63b93fd54ba1e9629dd54d4a998f12663f3','FROZEN_S1_MANIFEST.json':'0cb1512583e3ea3ef210d45ed7884d0ff7809096673c9fa83754e05f75dc81b3'}
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def verify_prior():
 """Reconcile the committed ledger chain (incl. q057's liability once) via the previous runner, then q009 diagnostic costs."""
 sp=importlib.util.spec_from_file_location('prev',P/'qwen_c_targeted_regression_20261130/run_authorized.py');m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m);m.verify()
 d=json.load(open(P/'qwen_c_targeted_regression_20261130/EXECUTION_LEDGER.json'));es=d['entries'];assert len(es)==5 and all(e['status']=='completed' for e in es)
 assert Decimal(d['prior_including_q057'])+sum((Decimal(e['cost']) for e in es),Decimal())==PRIOR
def frozen():
 for n,h in SEALS.items():
  if sha(O/n)!=h:raise RuntimeError('frozen file changed '+n)
 man=json.load(open(O/'FROZEN_S1_MANIFEST.json'));rows={(x['question_id'],x['arm']):x for x in map(json.loads,gzip.open(O/'FROZEN_REQUESTS.jsonl.gz','rt'))};assert len(rows)==50 and len(man['schedule'])==50 and 'q150' not in {k[0] for k in rows}
 for x in rows.values():
  b=x['request'];wire=json.dumps(b,ensure_ascii=False).encode();assert digest(b)==x['canonical_sha256'] and hashlib.sha256(wire).hexdigest()==x['wire_sha256'] and len(wire)<=256000
  assert b['model']==transport.MODEL and b['max_tokens']==8192 and b['temperature']==0
 return man,rows
def main():
 if sys.argv[1:]!=['--authorized-s1']:raise RuntimeError('explicit S1 authorization required')
 verify_prior();man,rows=frozen();_load_openrouter_key();transport.LIVE_DISPATCH_ENABLED=True;sched=man['schedule']
 while True:
  with (O/'EXECUTION_LEDGER.lock').open('a+') as lock:
   fcntl.flock(lock,fcntl.LOCK_EX);verify_prior();man,rows=frozen()
   st=json.loads(LEDGER.read_text()) if LEDGER.exists() else {'prior_including_q057':str(PRIOR),'cap':str(CAP),'reservation':str(RES),'entries':[]};es=st['entries']
   if Decimal(st['prior_including_q057'])!=PRIOR or Decimal(st['cap'])!=CAP or any(e['status']!='completed' for e in es):raise RuntimeError('unresolved prior call or ledger mismatch: no retry')
   if any(any(e[k]!=sched[i][k] for k in ('question_id','arm','ordinal','canonical_sha256','wire_sha256')) for i,e in enumerate(es)):raise RuntimeError('schedule sequence mismatch')
   if len(es)>=len(sched):print('S1 COMPLETE',len(es),flush=True);return
   spent=PRIOR+sum((Decimal(e['cost']) for e in es),Decimal())
   if spent+RES>CAP:print('INCOMPLETE: next reservation exceeds cap; spent',spent,flush=True);return
   ent=sched[len(es)];body=rows[ent['question_id'],ent['arm']]['request'];provider.endpoint()
   es.append(dict(ent,status='reserved',reservation=str(RES),committed_before=str(spent)));transport._save(LEDGER,st)
   try:
    r=transport.live_transport({'request':body,'sha':ent['canonical_sha256'],'wire_sha':ent['wire_sha256']},title='CP-original-C-S1');choices=r.get('choices') or [];cost=Decimal(str(r['usage']['cost']))
    if not cost.is_finite() or cost<0 or cost>RES or r.get('provider')!='Wafer' or r.get('model')!=transport.MODEL or not r.get('id') or len(choices)!=1:raise ValueError('provider/model/cost/response mismatch')
    es[-1].update(status='completed',cost=str(cost),finish_reason=choices[0].get('finish_reason'),response=r);transport._save(LEDGER,st)
    es[-1]['answer_value']=parsed_value(r,body);transport._save(LEDGER,st)
    print(len(es),ent['question_id'],ent['arm'],'cost',cost,'answer',es[-1]['answer_value'],'finish',es[-1]['finish_reason'],flush=True)
   except BaseException:
    if es[-1]['status']=='reserved':es[-1]['status']='uncertain';transport._save(LEDGER,st)
    raise
if __name__=='__main__':main()
