"""Execute the frozen factorial manifest, one request at a time, no retries."""
import gzip,hashlib,json,sys,time,urllib.request,urllib.error
from datetime import datetime,timezone
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from wattbot.common import digest
from wattbot.generation.native_answer import _load_model_pricing, _load_openrouter_key, conservative_reservation_usd
from wattbot.pipeline.builder import OPENROUTER_URL
OUT=ROOT/'outputs/research/post_oracle_placement_20261127';CAP=Decimal('0.05')
def now():return datetime.now(timezone.utc).isoformat()
def save(p,x):
 t=p.with_suffix('.tmp');t.write_text(json.dumps(x,indent=2)+'\n');t.replace(p)
def main():
 manifest_path=OUT/'factorial_screening_manifest.json'; manifest_bytes=manifest_path.read_bytes(); m=json.loads(manifest_bytes)
 records={r['canonical_sha256']:r['request'] for r in map(json.loads,gzip.open(OUT/'factorial_requests.jsonl.gz','rt',encoding='utf8'))}
 assert len(m['fresh_sequence'])==22 and len({r['canonical_sha256'] for r in m['fresh_sequence']})==22
 pricing=_load_model_pricing('deepseek/deepseek-v4.1-flash-1017')
 for row in m['requests']:
  req=records[row['canonical_sha256']]; wire=json.dumps(req,ensure_ascii=False).encode(); assert digest(req)==row['canonical_sha256'] and hashlib.sha256(wire).hexdigest()==row['wire_sha256'] and len(wire)==row['wire_bytes']
 for row in m['fresh_sequence']:
  assert conservative_reservation_usd(row['wire_bytes'],8192,pricing)==Decimal(row['reservation_usd'])
 ledger=OUT/'factorial_execution_ledger.json';out=OUT/'factorial_fresh_responses.jsonl'
 if ledger.exists() or out.exists(): raise RuntimeError('Execution already started: refusing to repeat any request')
 key=_load_openrouter_key()
 state={'cap_usd':str(CAP),'manifest_sha256':hashlib.sha256(manifest_bytes).hexdigest(),'created_utc':now(),'entries':[],'status':'running'};save(ledger,state)
 for row in m['fresh_sequence']:
  # Read durable ledger afresh with full decimal precision before every request.
  state=json.loads(ledger.read_text()); committed=sum((Decimal(e['actual_cost_usd']) if e['status']=='completed' else Decimal(e['reserved_usd']) for e in state['entries'] if e['status']!='cancelled'),Decimal(0)); reserve=Decimal(row['reservation_usd'])
  if any(e['status'] not in ('completed','cancelled') for e in state['entries']):
   state['status']='stopped_unresolved';save(ledger,state);break
  if committed+reserve>CAP:
   state['status']='stopped_cap';state['next_question_id']=row['question_id'];state['next_reservation_usd']=str(reserve);save(ledger,state);print(f'STOP cap committed={committed} next_reservation={reserve}',flush=True);break
  sha=row['canonical_sha256'];req=records[sha];wire=json.dumps(req,ensure_ascii=False).encode();entry={'question_id':row['question_id'],'arm':row['arm'],'request_sha256':sha,'wire_sha256':row['wire_sha256'],'reserved_usd':str(reserve),'committed_before_usd':str(committed),'status':'reserved','reserved_utc':now()};state['entries'].append(entry);save(ledger,state)
  http=urllib.request.Request(OPENROUTER_URL,data=wire,method='POST',headers={'Authorization':f'Bearer {key}','Content-Type':'application/json','HTTP-Referer':'https://wattbot2026.local','X-Title':'WattBot2026-Factorial-Screen'})
  start=time.monotonic()
  try:
   with urllib.request.urlopen(http,timeout=180) as response: raw=response.read()
   data=json.loads(raw.decode('utf8'));usage=data.get('usage') or {};choice=(data.get('choices') or [{}])[0]
   if usage.get('cost') is not None:cost=Decimal(str(usage['cost']))
   elif usage.get('prompt_tokens') is not None and usage.get('completion_tokens') is not None:cost=Decimal(int(usage['prompt_tokens']))*pricing['prompt_per_token']+Decimal(int(usage['completion_tokens']))*pricing['completion_per_token']
   else:raise ValueError('Missing provider cost and token usage')
   if not cost.is_finite() or cost<0:raise ValueError('Invalid provider cost')
   item={'request_sha256':sha,'question_id':row['question_id'],'raw_content':(choice.get('message') or {}).get('content') or '', 'provider':data.get('provider'),'finish_reason':choice.get('finish_reason'),'usage':usage,'actual_cost_usd':str(cost),'elapsed_seconds':round(time.monotonic()-start,2)}
   with out.open('a',encoding='utf8') as f:f.write(json.dumps(item,ensure_ascii=False)+'\n');f.flush()
   state=json.loads(ledger.read_text());state['entries'][-1].update({'status':'completed','actual_cost_usd':str(cost),'settled_utc':now(),'provider':item['provider'],'finish_reason':item['finish_reason']});save(ledger,state)
   print(f"{len(state['entries'])}/22 {row['question_id']} {row['arm']} cost={cost} total={committed+cost}",flush=True)
   if cost>reserve:
    state['status']='stopped_cost_above_reservation';save(ledger,state);print('STOP: actual cost exceeded reservation',flush=True);break
  except Exception as e:
   state=json.loads(ledger.read_text());state['entries'][-1].update({'status':'uncertain','error_type':type(e).__name__,'settled_utc':now()});state['status']='stopped_uncertain';save(ledger,state);print(f'STOP uncertain: {type(e).__name__}; no retry',flush=True);break
 else:
  state=json.loads(ledger.read_text());state['status']='completed';state['finished_utc']=now();save(ledger,state)
 print('status',state['status'],flush=True)
if __name__=='__main__':main()
