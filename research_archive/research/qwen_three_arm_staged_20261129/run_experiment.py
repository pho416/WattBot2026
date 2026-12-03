"""Frozen three-arm execution; no calls without explicit stage-specific authorization."""
import collections,fcntl,gzip,hashlib,json,sys
from decimal import Decimal
from pathlib import Path
R=Path(__file__).resolve().parents[3];sys.path.insert(0,str(R))
from wattbot.common import digest
from repro.m1_scn import auto_p3_safe_dispatch as dispatch
from repro.m1_scn import run_capability_diagnostic as provider
from repro.stage15.stage15_runner import parse_native_answer,ModelResponseError
P=Path(__file__).parent;LEDGER=P/'EXECUTION_LEDGER.json';PRIOR=Decimal('0.266164148');CAP=Decimal('0.350');RES=Decimal('0.041844736')
SEALS={'FROZEN_REQUESTS.jsonl.gz':'f66ddab302e3f96a4ec0c1361f35d417c7ca6d749676bc40ff774a33c53752bf','FROZEN_SCHEDULE.json':'ce12aed53c6182f69d148d67c47c91a3aab583b434173850f6f47024c342f82f','INTEGRITY_CHECKS.json':'ea08c9de32a9fee19075046fe559888881841df2dc46e076d46a751d4d006833'}
PREV=R/'outputs/research/cp_transfer_audit_20261129/QWEN_V2_SCREEN_EXECUTION_LEDGER.json';OLD=R/'outputs/research/level1_evidence_ranking_20261128/MATCHED_EXECUTION_LEDGER.json'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def prior():
 if sha(PREV)!='bc6d8ac6f0ee30bd9907083d1fd46a1f44f89efc5078d6c5b7c55a09a6add938' or sha(OLD)!='6ece7c7882595684e2136b25abeec2e8d2d6e467af5751bc59edaaeab33b8cf1':raise RuntimeError('historical ledger changed; reconcile before execution')
 d=json.loads(PREV.read_text());o=json.loads(OLD.read_text());assert all(x['status']=='completed' for x in d['entries']+o['entries']);assert Decimal(o['prior'])+sum((Decimal(x['cost']) for x in o['entries']),Decimal(0))==Decimal(d['prior']);assert Decimal(d['prior'])+sum((Decimal(x['cost']) for x in d['entries']),Decimal(0))==PRIOR;return PRIOR
def frozen():
 for n,h in SEALS.items():
  if sha(P/n)!=h:raise RuntimeError('frozen file changed: '+n)
 m=json.loads((P/'FROZEN_SCHEDULE.json').read_text());rows={(x['question_id'],x['arm']):x for x in map(json.loads,gzip.open(P/'FROZEN_REQUESTS.jsonl.gz','rt'))};assert len(rows)==12 and len(m['stage1_schedule'])==36
 for x in rows.values():
  b=x['request'];wire=json.dumps(b,ensure_ascii=False).encode();assert digest(b)==x['canonical_sha256'] and hashlib.sha256(wire).hexdigest()==x['wire_sha256'] and len(wire)<=256000;assert b['model']==dispatch.MODEL and b['max_tokens']==8192 and b['temperature']==0 and b['reasoning']=={'effort':'medium'} and b['provider']=={'only':['wafer/us'],'allow_fallbacks':False,'max_price':{'prompt':.036,'completion':.5,'request':0}}
 return m,rows
def parsed_value(response,body):
 s=body['messages'][1]['content'];unit=json.loads(s.split('Additional info (JSON): ',1)[1].split('\n',1)[0])['answer_unit'];question=s.split('Question: ',1)[1].split('\n\nContext:',1)[0];content=(((response.get('choices') or [{}])[0].get('message') or {}).get('content') or '')
 try:return parse_native_answer(content,question,unit,deterministic_v2=True)['answer_value']
 except (ModelResponseError,ValueError,KeyError):return 'is_blank'
def decision(values):
 """Same parsed-string majority and earliest selected response as frozen replay."""
 c=collections.Counter()
 for i,v in enumerate(values[:5]):
  c[v]+=1
  if c[v]>=3:return {'complete':True,'used':i+1,'selected_index':values.index(v)}
 if len(values)>=5:return {'complete':True,'used':5,'selected_index':0}
 return {'complete':False,'used':len(values),'selected_index':None}
def state():return json.loads(LEDGER.read_text()) if LEDGER.exists() else {'prior':str(PRIOR),'cap':str(CAP),'entries':[]}
def next_entry(stage,m,rows,st):
 entries=st['entries'];initial=m['stage1_schedule'];n=sum(e['stage']==1 for e in entries)
 if any(any(e.get(k)!=initial[i].get(k) for k in ('question_id','arm','replicate','ordinal','canonical_sha256','wire_sha256')) for i,e in enumerate(entries[:n])):raise RuntimeError('historical stage 1 sequence mismatch')
 if any(e['stage']!=1 for e in entries[:n]) or any(e['stage']!=2 for e in entries[n:]):raise RuntimeError('stage ordering invalid')
 if stage==1:
  if any(e['stage']!=1 for e in entries):raise RuntimeError('stage 2 already started')
  return dict(initial[n],stage=1) if n<len(initial) else None
 if n!=len(initial):raise RuntimeError('stage 1 incomplete; continuation prohibited')
 # Repeat frozen question-level blocks, interleave arms, no new samples for completed streams.
 for q in m['cohort']:
  for rep in (4,5):
   qi=m['cohort'].index(q);arms='ABC';shift=(qi+rep-1)%3
   for arm in arms[shift:]+arms[:shift]:
    es=[e for e in entries if e['question_id']==q and e['arm']==arm];vals=[e['answer_value'] for e in es]
    if not decision(vals)['complete'] and len(es)==rep-1:
     x=rows[q,arm];return {k:x[k] for k in ('question_id','arm','canonical_sha256','wire_sha256')}|{'replicate':rep,'stage':2,'ordinal':len(entries)}
 return None
def one(entry,body,send):
 with (P/'EXECUTION_LEDGER.lock').open('a+') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX);prior();m,rows=frozen();st=state()
  if st['prior']!=str(PRIOR) or st['cap']!=str(CAP) or any(e['status']!='completed' for e in st['entries']):raise RuntimeError('unresolved or wrong ledger; no retry')
  expected=next_entry(entry['stage'],m,rows,st)
  if expected!=entry or body!=rows[entry['question_id'],entry['arm']]['request']:raise RuntimeError('schedule or request mismatch')
  spent=PRIOR+sum((Decimal(e['cost']) for e in st['entries']),Decimal(0))
  if spent+RES>CAP:raise RuntimeError('budget stop: incomplete, no further request reserved')
  st['entries'].append(dict(entry,status='reserved',reservation=str(RES),committed_before=str(spent)));dispatch._save(LEDGER,st)
  try:
   response=send({'request':body,'sha':entry['canonical_sha256'],'wire_sha':entry['wire_sha256']});cost=Decimal(str(response['usage']['cost']))
   if not cost.is_finite() or cost<0 or cost>RES or response.get('provider')!='Wafer' or response.get('model')!=dispatch.MODEL:raise ValueError('provider/model/cost mismatch')
   st['entries'][-1].update(status='completed',cost=str(cost),response=response,answer_value=parsed_value(response,body));dispatch._save(LEDGER,st)
  except BaseException:
   st['entries'][-1]['status']='uncertain';dispatch._save(LEDGER,st);raise

def main():
 if sys.argv[1:] not in (['--authorized-stage-1'],['--separately-authorized-stage-2']):raise RuntimeError('stage-specific explicit user authorization required')
 stage=1 if sys.argv[1]=='--authorized-stage-1' else 2;m,rows=frozen();prior();st=state()
 if any(x['status']!='completed' for x in st['entries']):raise RuntimeError('unresolved previous request')
 dispatch.LIVE_DISPATCH_ENABLED=True
 while True:
  st=state();e=next_entry(stage,m,rows,st)
  if e is None:print('STAGE COMPLETE');break
  spent=PRIOR+sum((Decimal(x['cost']) for x in st['entries']),Decimal(0))
  if spent+RES>CAP:print('INCOMPLETE: next reservation exceeds cap');break
  provider.endpoint();one(e,rows[e['question_id'],e['arm']]['request'],lambda req:dispatch.live_transport(req,title='CP-three-arm-staged'));print(e['question_id'],e['arm'],e['replicate'],flush=True)
if __name__=='__main__':main()
