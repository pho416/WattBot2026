"""Only the explicitly authorized q009 request. Fail closed; no automatic retry."""
import collections,fcntl,gzip,hashlib,importlib.util,json,sys
from decimal import Decimal
from pathlib import Path
R=Path(__file__).resolve().parents[3];P=R/'outputs/research';O=Path(__file__).parent
sys.path[:0]=[str(R),str(P/'qwen_continuous_signal_audit_20261129'),str(P/'qwen_three_arm_staged_20261129')]
from wattbot.common import digest
from offline_policy import _parse_main
from repro.m1_scn import auto_p3_safe_dispatch as transport
from repro.m1_scn import run_capability_diagnostic as provider
from repro.stage15.stage15_runner import _load_openrouter_key
from run_experiment import decision,parsed_value
CAP=Decimal('.400');PRIOR=Decimal('.341334648');RES=Decimal('.041844736'); LEDGER=O/'EXECUTION_LEDGER.json'
CANON='8406033dcdbe302552a41310f7c70ae81bb2361476f6a1de9b45976ed0ad810c';WIRE='409351ec67c98def1011f7eca4ee970bc7b8f6130750f27998094b24dbab353d'
def verify():
 old=P/'six_question_factorial_20261130/run.py';sp=importlib.util.spec_from_file_location('old_runner',old);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m);m.verify();s=json.loads((old.parent/'EXECUTION_LEDGER.json').read_text()); es=s['entries'];assert len(es)==6 and all(e['status']=='completed' for e in es);assert Decimal(s['prior_including_q057'])+sum((Decimal(e['cost']) for e in es),Decimal())==PRIOR
 with gzip.open(O/'Q009_C_PLUS_DENOMINATOR_REQUEST.jsonl.gz','rt') as f: rec=json.loads(f.readline()); assert not f.readline()
 body=rec['request']; wire=json.dumps(body,ensure_ascii=False).encode();assert rec['question_id']=='q009' and rec['canonical_sha256']==CANON==digest(body) and rec['wire_sha256']==WIRE==hashlib.sha256(wire).hexdigest() and len(wire)<256000
 assert body['model']==transport.MODEL and body['max_tokens']==8192 and body['temperature']==0 and body['reasoning']=={'effort':'medium'} and body['provider']=={'only':['wafer/us'],'allow_fallbacks':False,'max_price':{'prompt':.036,'completion':.5,'request':0}}
 _,_,_,_,blocks,_=_parse_main(body['messages'][1]['content']); assert blocks[2].startswith('[ref_id=jegham2025]') and '1,287' in blocks[2] and blocks[3].startswith('[ref_id=jegham2025]') and '377,685' in blocks[3] and '35,000' in blocks[3]
 return body

def main():
 if sys.argv[1:]!=['--authorized-q009']:raise RuntimeError('explicit authorization required')
 body=verify(); _load_openrouter_key(); transport.LIVE_DISPATCH_ENABLED=True
 while True:
  with (O/'EXECUTION_LEDGER.lock').open('a+') as lock:
   fcntl.flock(lock,fcntl.LOCK_EX);verify()
   st=json.loads(LEDGER.read_text()) if LEDGER.exists() else {'prior_including_q057':str(PRIOR),'cap':str(CAP),'entries':[]};es=st['entries']
   if Decimal(st['prior_including_q057'])!=PRIOR or Decimal(st['cap'])!=CAP or any(e['status']!='completed' or e.get('parse_error') for e in es):raise RuntimeError('unresolved prior call or ledger mismatch: no retry')
   if any(e['replicate']!=i+1 or e['canonical_sha256']!=CANON or e['wire_sha256']!=WIRE for i,e in enumerate(es)):raise RuntimeError('request sequence mismatch')
   if len(es)>=3 and decision([e['answer_value'] for e in es])['complete']:
    print('COMPLETE',len(es),'E5',decision([e['answer_value'] for e in es]),flush=True);return
   if len(es)>=5:raise RuntimeError('unexpected E5 state')
   spent=PRIOR+sum((Decimal(e['cost']) for e in es),Decimal())
   if spent+RES>CAP:print('INCOMPLETE: next reservation exceeds cap',flush=True);return
   provider.endpoint()
   es.append({'replicate':len(es)+1,'canonical_sha256':CANON,'wire_sha256':WIRE,'status':'reserved','reservation':str(RES),'committed_before':str(spent)});transport._save(LEDGER,st)
   try:
    r=transport.live_transport({'request':body,'sha':CANON,'wire_sha':WIRE},title='CP-q009-locality-diagnostic');cost=Decimal(str(r['usage']['cost']));choices=r.get('choices') or []
    if not cost.is_finite() or cost<0 or cost>RES or r.get('provider')!='Wafer' or r.get('model')!=transport.MODEL or not r.get('id') or len(choices)!=1 or choices[0].get('finish_reason')!='stop':raise ValueError('provider/model/cost/response mismatch')
    es[-1].update(status='completed',cost=str(cost),response=r);transport._save(LEDGER,st)
    val=parsed_value(r,body)
    if val=='is_blank':es[-1]['parse_error']='blank or failed parse';transport._save(LEDGER,st);raise ValueError('answer parsing failed; stop without retry')
    es[-1]['answer_value']=val;transport._save(LEDGER,st)
    print('completed sample',len(es),'cost',cost,'answer',val,flush=True)
   except BaseException:
    if es[-1]['status']=='reserved':es[-1]['status']='uncertain';transport._save(LEDGER,st)
    raise
if __name__=='__main__':main()
