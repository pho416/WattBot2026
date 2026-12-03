"""Dispatch the preflight-pinned 60q matched evaluation, sequentially, no retries."""
from __future__ import annotations
import gzip,hashlib,json,os,sys,time,urllib.request
from datetime import datetime,timezone
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from wattbot.common import digest
from repro.stage15.stage15_runner import _load_openrouter_key
from repro.stage17.submit_pipeline import OPENROUTER_URL
OUT=ROOT/'outputs/research/post_oracle_cp_60q_prep_20261127';CAP=Decimal('0.18');PRICE_IN=Decimal('0.000000036');PRICE_OUT=Decimal('0.0000005')
def now():return datetime.now(timezone.utc).isoformat()
def save(p,x):
 tmp=p.with_suffix('.tmp')
 with tmp.open('w',encoding='utf8') as f:
  json.dump(x,f,indent=2,ensure_ascii=False);f.write('\n');f.flush();os.fsync(f.fileno())
 tmp.replace(p)
def main():
 manifest_path=OUT/'CP_60Q_WAFER_PREFLIGHT.json';rawmanifest=manifest_path.read_bytes();m=json.loads(rawmanifest)
 assert len(m['fresh_requests'])==99 and m['compatible_stored_request_count']==0
 assert m['provider']=={'allow_fallbacks':False,'only':['wafer/us'],'max_price':{'prompt':0.036,'completion':0.5,'request':0}}
 reqs={r['effective_sha256']:r['request'] for r in map(json.loads,gzip.open(OUT/'CP_60Q_WAFER_REQUESTS.jsonl.gz','rt',encoding='utf8'))};assert len(reqs)==99
 for row in m['fresh_requests']:
  obj=reqs[row['effective_sha256']];wire=json.dumps(obj,ensure_ascii=False).encode('utf8')
  assert digest(obj)==row['effective_sha256'] and hashlib.sha256(wire).hexdigest()==row['wire_sha256'] and len(wire)==row['wire_bytes'] and obj['provider']==m['provider']
  reserve=(Decimal(len(wire)+2048)*PRICE_IN+Decimal(8192)*PRICE_OUT).quantize(Decimal('.000000001'));assert reserve==Decimal(row['byte_envelope_reservation_usd'])
 ledger=OUT/'CP_60Q_WAFER_EXECUTION_LEDGER.json';output=OUT/'CP_60Q_WAFER_NEW_RESPONSES.jsonl'
 if ledger.exists() or output.exists():raise RuntimeError('Execution already started; refusing to repeat requests')
 # Public, read-only live endpoint verification; no paid request or fallback.
 endpoint='https://openrouter.ai/api/v1/models/deepseek/deepseek-v4.1-flash-1017/endpoints'
 with urllib.request.urlopen(endpoint,timeout=30) as resp:eps=json.load(resp)['data']['endpoints']
 matches=[e for e in eps if e.get('tag')=='wafer/us' and e.get('provider_name')=='Wafer'];assert len(matches)==1
 ep=matches[0];assert ep.get('status')==0 and Decimal(ep['pricing']['prompt'])<=PRICE_IN and Decimal(ep['pricing']['completion'])<=PRICE_OUT
 assert int(ep['context_length'])>=1048576 and int(ep['max_completion_tokens'])>=8192
 key=_load_openrouter_key();state={'schema':'cp60_wafer_budget_v1','cap_usd':str(CAP),'manifest_sha256':hashlib.sha256(rawmanifest).hexdigest(),'created_utc':now(),'endpoint':{'tag':ep['tag'],'pricing':ep['pricing'],'context_length':ep['context_length'],'status':ep['status']},'exceptions':['q092','q194','q241','q437'],'q004':'unwaived','entries':[],'status':'running'};save(ledger,state)
 for row in m['fresh_requests']:
  state=json.loads(ledger.read_text());committed=sum((Decimal(e['actual_cost_usd']) if e['status']=='completed' else Decimal(e['reserved_usd']) for e in state['entries'] if e['status']!='cancelled'),Decimal(0));reserve=Decimal(row['byte_envelope_reservation_usd'])
  if any(e['status'] not in ('completed','cancelled') for e in state['entries']):state['status']='stopped_unresolved';save(ledger,state);break
  if committed+reserve>CAP:
   state['status']='stopped_cap';state['next_rows']=row['rows'];state['next_reservation_usd']=str(reserve);save(ledger,state);print(f'STOP cap committed={committed} next={reserve}',flush=True);break
  sha=row['effective_sha256'];obj=reqs[sha];wire=json.dumps(obj,ensure_ascii=False).encode('utf8')
  state['entries'].append({'rows':row['rows'],'request_sha256':sha,'wire_sha256':row['wire_sha256'],'reserved_usd':str(reserve),'committed_before_usd':str(committed),'status':'reserved','reserved_utc':now()});save(ledger,state)
  http=urllib.request.Request(OPENROUTER_URL,data=wire,method='POST',headers={'Authorization':f'Bearer {key}','Content-Type':'application/json','HTTP-Referer':'https://wattbot2026.local','X-Title':'WattBot2026-CP60-Wafer'})
  start=time.monotonic()
  try:
   with urllib.request.urlopen(http,timeout=180) as response:raw=response.read()
   data=json.loads(raw.decode('utf8'));usage=data.get('usage') or {};choice=(data.get('choices') or [{}])[0]
   if usage.get('cost') is not None:cost=Decimal(str(usage['cost']))
   elif usage.get('prompt_tokens') is not None and usage.get('completion_tokens') is not None:cost=Decimal(int(usage['prompt_tokens']))*PRICE_IN+Decimal(int(usage['completion_tokens']))*PRICE_OUT
   else:raise ValueError('Missing provider cost and token usage')
   if not cost.is_finite() or cost<0:raise ValueError('Invalid provider cost')
   record={'request_sha256':sha,'rows':row['rows'],'raw_content':(choice.get('message') or {}).get('content') or '','provider':data.get('provider'),'finish_reason':choice.get('finish_reason'),'usage':usage,'actual_cost_usd':str(cost),'elapsed_seconds':round(time.monotonic()-start,2)}
   with output.open('a',encoding='utf8') as f:f.write(json.dumps(record,ensure_ascii=False)+'\n');f.flush();os.fsync(f.fileno())
   state=json.loads(ledger.read_text());state['entries'][-1].update({'status':'completed','actual_cost_usd':str(cost),'settled_utc':now(),'provider':record['provider'],'finish_reason':record['finish_reason']});save(ledger,state)
   print(f"{len(state['entries'])}/99 {row['rows']} cost={cost} committed={committed+cost}",flush=True)
   if record['provider']!='Wafer' or cost>reserve:
    state['status']='stopped_provider_or_reservation';save(ledger,state);print('STOP provider or reservation discrepancy',flush=True);break
  except Exception as e:
   state=json.loads(ledger.read_text());state['entries'][-1].update({'status':'uncertain','error_type':type(e).__name__,'settled_utc':now()});state['status']='stopped_uncertain';save(ledger,state);print(f'STOP uncertain {type(e).__name__}; no retries',flush=True);break
 else:
  state=json.loads(ledger.read_text());state['status']='completed';state['finished_utc']=now();save(ledger,state)
 print('status',state['status'],flush=True)
if __name__=='__main__':main()
