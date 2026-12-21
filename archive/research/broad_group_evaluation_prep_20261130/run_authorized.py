"""Frozen 30-call broad group diagnostic; no inference without explicit flag."""
import collections,fcntl,gzip,hashlib,importlib.util,json,sys
from decimal import Decimal
from pathlib import Path
R=Path(__file__).resolve().parents[3];P=R/'outputs/research';O=Path(__file__).parent;sys.path[:0]=[str(R),str(P/'qwen_continuous_signal_audit_20261129')]
from offline_policy import _parse_main
from wattbot.common import digest
from repro.m1_scn import auto_p3_safe_dispatch as transport
from repro.m1_scn import run_capability_diagnostic as provider
CAP=Decimal('.400000000');PRIOR=Decimal('.308194752');RES=Decimal('.041844736');LEDGER=O/'BROAD_EXECUTION_LEDGER.json'
PLAN=O/'BROAD_EVALUATION_PLAN.json';ARCH=P/'hierarchical_group_promotion_20261130/ABC_REQUESTS.jsonl.gz';STABLE=P/'cp_full60_stability_prep_20261128/STABILITY_59_F1_RESULTS.json';OLD=P/'q029_contextualized_native_20261130/EXECUTION_LEDGER.json'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def verify():
 seals={PLAN:'8f50b10508070af42b7cd94c7aaee77389670fd2f0af9c3248a5f257d7a32e10',ARCH:'c08763004f480528498d31b5269b744690a8e07ae66ff17ba4e24e7efd3ccf14',STABLE:'3972cc18e5eca266a1e611a1c2fd2931fe3ec350653a53d2e3fc92befd4c6a4a',OLD:'bbf44c2825b857047666ac116ba830c394b21b0b8c8cd6ce7abc0d86d8cf72cf'}
 for p,h in seals.items():
  if sha(p)!=h:raise RuntimeError('frozen input changed: '+p.name)
 spec=importlib.util.spec_from_file_location('old_diag',P/'q029_contextualized_native_20261130/run.py');od=importlib.util.module_from_spec(spec);spec.loader.exec_module(od);od.verify();hist=json.load(open(OLD));es=hist['entries'];assert len(es)==6 and all(x['status']=='completed' for x in es);assert Decimal(hist['prior_including_q057'])+sum((Decimal(x['cost']) for x in es),Decimal(0))==PRIOR
 plan=json.load(open(PLAN));rows={x['canonical_sha256']:x for x in map(json.loads,gzip.open(ARCH,'rt'))};assert len(rows)==15 and len(plan['fresh_intervention_rounds'])==30 and len(plan['logical_arm_instances'])==21
 byq={x['question_id']:rows[x['canonical_sha256']]['request'] for x in plan['reuse']};assert set(byq)=={'q004','q009','q025','q029','q052'}
 for h,x in rows.items():
  q=x['question_id'];body=x['request'];base=byq[q];wire=json.dumps(body,ensure_ascii=False).encode();assert digest(body)==h and len(wire)<256000;msg=base['messages'][1]['content'];m=body['messages'][1]['content'];a,b,c,p,bs,gs=_parse_main(msg);aa,bb,cc,pp,b2,g2=_parse_main(m);assert (a,b,c,p,gs)==(aa,bb,cc,pp,g2) and collections.Counter(bs)==collections.Counter(b2) and msg[:a]==m[:aa] and msg[b:]==m[bb:];assert body['messages'][0]==base['messages'][0] and {k:v for k,v in body.items() if k!='messages'}=={k:v for k,v in base.items() if k!='messages'}
  assert body['model']==transport.MODEL and body['max_tokens']==8192 and body['temperature']==0 and body['reasoning']=={'effort':'medium'} and body['provider']=={'only':['wafer/us'],'allow_fallbacks':False,'max_price':{'prompt':.036,'completion':.5,'request':0}}
 for x in plan['logical_arm_instances']+plan['fresh_intervention_rounds']:
  assert x['canonical_sha256'] in rows and x['wire_sha256']==hashlib.sha256(json.dumps(rows[x['canonical_sha256']]['request'],ensure_ascii=False).encode()).hexdigest()
 for i,x in enumerate(plan['fresh_intervention_rounds']):assert x['ordinal']==i and x['replicate']==i//10+1
 return plan,rows

def state():return json.loads(LEDGER.read_text()) if LEDGER.exists() else {'prior_including_q057':str(PRIOR),'cap':str(CAP),'entries':[]}
def one(entry,body,send):
 with (O/'BROAD_EXECUTION_LEDGER.lock').open('a+') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX);plan,rows=verify();st=state();es=st['entries'];sched=plan['fresh_intervention_rounds']
  if Decimal(st['prior_including_q057'])!=PRIOR or Decimal(st['cap'])!=CAP or any(e['status']!='completed' for e in es):raise RuntimeError('ledger identity or unresolved request; no retry')
  if len(es)>=30 or entry!=sched[len(es)] or body!=rows[entry['canonical_sha256']]['request']:raise RuntimeError('frozen sequence or request mismatch')
  if any(any(e.get(k)!=sched[i][k] for k in sched[i]) for i,e in enumerate(es)):raise RuntimeError('existing ledger sequence mismatch')
  spent=PRIOR+sum((Decimal(e['cost']) for e in es),Decimal(0))
  if spent+RES>CAP:raise RuntimeError('budget stop: next reservation exceeds cap')
  es.append(dict(entry,status='reserved',reservation=str(RES),committed_before=str(spent)));transport._save(LEDGER,st)
  try:
   response=send({'request':body,'sha':entry['canonical_sha256'],'wire_sha':entry['wire_sha256']});cost=Decimal(str(response['usage']['cost']))
   if not cost.is_finite() or cost<0 or cost>RES or response.get('provider')!='Wafer' or response.get('model')!=transport.MODEL:raise ValueError('invalid provider, model or cost')
   es[-1].update(status='completed',cost=str(cost),response=response);transport._save(LEDGER,st)
  except BaseException:
   es[-1]['status']='uncertain';transport._save(LEDGER,st);raise

def main():
 if sys.argv[1:]!=['--authorized-30']:raise RuntimeError('explicit authorization required')
 plan,rows=verify();st=state()
 if any(e['status']!='completed' for e in st['entries']):raise RuntimeError('unresolved response: no retry')
 transport.LIVE_DISPATCH_ENABLED=True;sched=plan['fresh_intervention_rounds']
 while len(state()['entries'])<len(sched):
  st=state();e=sched[len(st['entries'])];spent=PRIOR+sum((Decimal(x['cost']) for x in st['entries']),Decimal(0))
  if spent+RES>CAP:print('INCOMPLETE: next conservative reservation exceeds cap',flush=True);return
  provider.endpoint();one(e,rows[e['canonical_sha256']]['request'],lambda req:transport.live_transport(req,title='CP-hierarchical-group-diagnostic'));print('completed',e['ordinal'],e['question_id'],e['seed_set'],e['arm'],e['replicate'],flush=True)
 print('COMPLETE 30/30',flush=True)
if __name__=='__main__':main()
