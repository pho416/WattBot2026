"""Authorized 59q exact CP stability continuation; sequential, no retries."""
import gzip,hashlib,json,os,sys,time,urllib.request
from datetime import datetime,timezone
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from wattbot.common import digest
from wattbot.generation.native_answer import _load_openrouter_key
P=ROOT/'outputs/research/cp_full60_stability_prep_20261128'; HIST=ROOT/'outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_EXECUTION_LEDGER.json'
OUT=P/'STABILITY_59_FRESH_RESPONSES.jsonl'; LEDGER=P/'STABILITY_59_EXECUTION_LEDGER.json'; CAP=Decimal('0.35'); LIABILITY=Decimal('0.008842312'); IN=Decimal('0.000000036'); OUTRATE=Decimal('0.0000005'); RES=Decimal('0.041844736')
def now():return datetime.now(timezone.utc).isoformat()
def save(data):
 t=LEDGER.with_suffix('.tmp')
 with t.open('w',encoding='utf8') as f:json.dump(data,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
 t.replace(LEDGER)
def main():
 freeze=json.loads((P/'FREEZE_SHA256.json').read_text());
 for name,sha in freeze.items():
  if hashlib.sha256((P/name).read_bytes()).hexdigest()!=sha:raise RuntimeError('frozen artifact mismatch '+name)
 manifest=json.loads((P/'STABILITY_60X5_MANIFEST.json').read_text());seq=[x for x in manifest['sequence'] if not x['blocked_uncertain_q057']]; assert len(seq)==215 and all(x['question_id']!='q057' for x in seq)
 histbytes=HIST.read_bytes();hist_sha=hashlib.sha256(histbytes).hexdigest();old=json.loads(histbytes);un=[x for x in old['entries'] if x['status'] not in ('completed','cancelled')];assert len(un)==1 and Decimal(un[0]['reserved_usd'])==LIABILITY and any(x[0]=='q057' for x in un[0]['rows'])
 bodies={}
 with gzip.open(P/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt',encoding='utf8') as f:
  for l in f:
   r=json.loads(l);bodies[r['question_id']]=r['request'];assert digest(r['request'])==r['canonical_sha256']
 for e in seq:
  r=bodies[e['question_id']];w=json.dumps(r,ensure_ascii=False).encode();assert digest(r)==e['canonical_sha256'] and hashlib.sha256(w).hexdigest()==e['wire_sha256']; assert r['provider']['only']==['wafer/us'] and r['provider']['allow_fallbacks'] is False;assert Decimal(str(r['provider']['max_price']['prompt']))==Decimal('.036') and Decimal(str(r['provider']['max_price']['completion']))==Decimal('.5');assert Decimal(e['reservation_usd'])==RES and r['max_tokens']==8192
 if LEDGER.exists() or OUT.exists():raise RuntimeError('existing execution artifacts: refusing automatic restart')
 with urllib.request.urlopen('https://openrouter.ai/api/v1/models/deepseek/deepseek-v4.1-flash-1017/endpoints',timeout=30) as f:d=json.load(f)
 eps=[x for x in d['data']['endpoints'] if x.get('tag')=='wafer/us' and x.get('provider_name')=='Wafer'];assert len(eps)==1;e=eps[0];assert e['status']==0 and Decimal(e['pricing']['prompt'])<=IN and Decimal(e['pricing']['completion'])<=OUTRATE and int(e['context_length'])>=1048576 and int(e['max_completion_tokens'])>=8192
 key=_load_openrouter_key();state={'status':'running','cap_usd':str(CAP),'external_q057_reservation_usd':str(LIABILITY),'historical_ledger_sha256':hist_sha,'manifest_sha256':freeze['STABILITY_60X5_MANIFEST.json'],'entries':[],'started_utc':now()};save(state)
 for i,entry in enumerate(seq):
  state=json.loads(LEDGER.read_text());assert hashlib.sha256(HIST.read_bytes()).hexdigest()==hist_sha
  committed=LIABILITY+sum((Decimal(x['actual_cost_usd']) if x['status']=='completed' else Decimal(x['reserved_usd']) for x in state['entries'] if x['status']!='cancelled'),Decimal(0))
  if any(x['status'] not in ('completed','cancelled') for x in state['entries']):state['status']='stopped_uncertain';save(state);break
  if committed+RES>CAP:state.update(status='stopped_cap',next_qid=entry['question_id'],committed_usd=str(committed));save(state);print('STOP CAP',committed,flush=True);break
  q=entry['question_id'];w=json.dumps(bodies[q],ensure_ascii=False).encode(); assert hashlib.sha256(w).hexdigest()==entry['wire_sha256']
  state['entries'].append({'question_id':q,'sample_number':entry['sample_number'],'request_sha256':entry['canonical_sha256'],'wire_sha256':entry['wire_sha256'],'reserved_usd':str(RES),'committed_before_usd':str(committed),'status':'reserved','reserved_utc':now()});save(state)
  request=urllib.request.Request('https://openrouter.ai/api/v1/chat/completions',data=w,method='POST',headers={'Authorization':f'Bearer {key}','Content-Type':'application/json','HTTP-Referer':'https://wattbot2026.local','X-Title':'CP-native-stability-59'})
  start=time.monotonic()
  try:
   with urllib.request.urlopen(request,timeout=180) as f: response=json.load(f)
   usage=response.get('usage') or {};choice=(response.get('choices') or [{}])[0];cost=Decimal(str(usage['cost'])) if usage.get('cost') is not None else Decimal(int(usage['prompt_tokens']))*IN+Decimal(int(usage['completion_tokens']))*OUTRATE
   if not cost.is_finite() or cost<0:raise ValueError('invalid cost')
   item={'question_id':q,'sample_number':entry['sample_number'],'request_sha256':entry['canonical_sha256'],'wire_sha256':entry['wire_sha256'],'raw_content':(choice.get('message') or {}).get('content') or '', 'finish_reason':choice.get('finish_reason'),'provider':response.get('provider'),'model':response.get('model'),'usage':usage,'actual_cost_usd':str(cost),'elapsed_seconds':round(time.monotonic()-start,3),'response_id':response.get('id')}
   with OUT.open('a',encoding='utf8') as f:f.write(json.dumps(item,ensure_ascii=False)+'\n');f.flush();os.fsync(f.fileno())
   state=json.loads(LEDGER.read_text());state['entries'][-1].update(status='completed',actual_cost_usd=str(cost),settled_utc=now(),provider=item['provider'],response_id=item['response_id']);save(state)
   print(f"{i+1}/215 {q} cost={cost} committed={committed+cost}",flush=True)
   if item['provider']!='Wafer' or cost>RES or item['finish_reason']!='stop':state['status']='stopped_provider_cost_or_finish';save(state);break
  except Exception as exc:
   state=json.loads(LEDGER.read_text());state['entries'][-1].update(status='uncertain',error_type=type(exc).__name__,utc=now());state['status']='stopped_uncertain';save(state);print('STOP uncertain',type(exc).__name__,flush=True);break
 else:state=json.loads(LEDGER.read_text());state['status']='completed';state['finished_utc']=now();save(state)
 print('FINAL',state['status'],flush=True)
if __name__=='__main__':main()
