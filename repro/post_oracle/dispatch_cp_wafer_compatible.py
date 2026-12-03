"""Resume 27 authorized requests with existing q057 reservation, no retries."""
import gzip,hashlib,json,os,sys,time,urllib.request
from datetime import datetime,timezone
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from wattbot.common import digest
from repro.stage15.stage15_runner import _load_openrouter_key
from repro.stage17.submit_pipeline import OPENROUTER_URL
OUT=ROOT/'outputs/research/post_oracle_cp_60q_prep_20261127';CAP=Decimal('.09');IN=Decimal('.000000036');OUTRATE=Decimal('.0000005')
def now():return datetime.now(timezone.utc).isoformat()
def save(p,x):
 tmp=p.with_suffix('.tmp')
 with tmp.open('w',encoding='utf8') as f:json.dump(x,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
 tmp.replace(p)
def main():
 planpath=OUT/'CP_60Q_WAFER_COMPAT_RUN_MANIFEST.json';planraw=planpath.read_bytes();plan=json.loads(planraw);pre=json.loads((OUT/'CP_60Q_WAFER_PREFLIGHT.json').read_text());ledger=OUT/'CP_60Q_WAFER_EXECUTION_LEDGER.json';output=OUT/'CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl'
 if output.exists():raise RuntimeError('Continuation already started; refusing to repeat requests')
 state=json.loads(ledger.read_text());assert state['status']=='stopped_user_request' and len(state['entries'])==16
 uncertain=[e for e in state['entries'] if e['status']=='uncertain'];assert len(uncertain)==1 and uncertain[0]['rows']==[['q057','baseline'],['q057','cp']]
 pending=plan['fresh_request_sha256'];assert len(pending)==27 and len(set(pending))==27 and not set(pending)&{e['request_sha256'] for e in state['entries']}
 req={r['effective_sha256']:r['request'] for r in map(json.loads,gzip.open(OUT/'CP_60Q_WAFER_REQUESTS.jsonl.gz','rt'))};spec={r['effective_sha256']:r for r in pre['fresh_requests']}
 for sha in pending:
  r=spec[sha];obj=req[sha];wire=json.dumps(obj,ensure_ascii=False).encode();assert digest(obj)==sha and hashlib.sha256(wire).hexdigest()==r['wire_sha256'] and len(wire)==r['wire_bytes'] and obj['provider']==pre['provider']
  assert (Decimal(len(wire)+2048)*IN+Decimal(8192)*OUTRATE).quantize(Decimal('.000000001'))==Decimal(r['byte_envelope_reservation_usd'])
 with urllib.request.urlopen('https://openrouter.ai/api/v1/models/deepseek/deepseek-v4.1-flash-1017/endpoints',timeout=30) as res:eps=json.load(res)['data']['endpoints']
 matches=[e for e in eps if e.get('tag')=='wafer/us' and e.get('provider_name')=='Wafer'];assert len(matches)==1
 ep=matches[0];assert ep.get('status')==0 and Decimal(ep['pricing']['prompt'])<=IN and Decimal(ep['pricing']['completion'])<=OUTRATE and int(ep['context_length'])>=1048576 and int(ep['max_completion_tokens'])>=8192
 key=_load_openrouter_key();state['cap_usd']=str(CAP);state['status']='running_compatible_continuation';state['continuation_authorization']={'utc':now(),'cap_usd':str(CAP),'manifest_sha256':hashlib.sha256(planraw).hexdigest(),'retained_q057_reservation_usd':uncertain[0]['reserved_usd'],'endpoint':{'tag':ep['tag'],'pricing':ep['pricing'],'status':ep['status']}};save(ledger,state)
 for sha in pending:
  state=json.loads(ledger.read_text());committed=sum((Decimal(e['actual_cost_usd']) if e['status']=='completed' else Decimal(e['reserved_usd']) for e in state['entries'] if e['status']!='cancelled'),Decimal(0));r=spec[sha];reserve=Decimal(r['byte_envelope_reservation_usd'])
  if any(e['status'] not in ('completed','cancelled') and e['request_sha256']!=uncertain[0]['request_sha256'] for e in state['entries']):state['status']='stopped_new_unresolved';save(ledger,state);break
  if committed+reserve>CAP:
   state['status']='stopped_cap';state['next_rows']=r['rows'];state['next_reservation_usd']=str(reserve);save(ledger,state);print(f'STOP cap committed={committed} next={reserve}',flush=True);break
  wire=json.dumps(req[sha],ensure_ascii=False).encode();state['entries'].append({'rows':r['rows'],'request_sha256':sha,'wire_sha256':r['wire_sha256'],'reserved_usd':str(reserve),'committed_before_usd':str(committed),'status':'reserved','reserved_utc':now()});save(ledger,state)
  http=urllib.request.Request(OPENROUTER_URL,data=wire,method='POST',headers={'Authorization':f'Bearer {key}','Content-Type':'application/json','HTTP-Referer':'https://wattbot2026.local','X-Title':'WattBot2026-CP60-Wafer-Compatible'})
  start=time.monotonic()
  try:
   with urllib.request.urlopen(http,timeout=180) as res:raw=res.read()
   data=json.loads(raw.decode());usage=data.get('usage') or {};choice=(data.get('choices') or [{}])[0]
   if usage.get('cost') is not None:cost=Decimal(str(usage['cost']))
   elif usage.get('prompt_tokens') is not None and usage.get('completion_tokens') is not None:cost=Decimal(int(usage['prompt_tokens']))*IN+Decimal(int(usage['completion_tokens']))*OUTRATE
   else:raise ValueError('Missing provider cost and token usage')
   if not cost.is_finite() or cost<0:raise ValueError('Invalid provider cost')
   record={'request_sha256':sha,'rows':r['rows'],'raw_content':(choice.get('message') or {}).get('content') or '','provider':data.get('provider'),'finish_reason':choice.get('finish_reason'),'usage':usage,'actual_cost_usd':str(cost),'elapsed_seconds':round(time.monotonic()-start,2)}
   with output.open('a',encoding='utf8') as f:f.write(json.dumps(record,ensure_ascii=False)+'\n');f.flush();os.fsync(f.fileno())
   state=json.loads(ledger.read_text());state['entries'][-1].update({'status':'completed','actual_cost_usd':str(cost),'settled_utc':now(),'provider':record['provider'],'finish_reason':record['finish_reason']});save(ledger,state)
   print(f"{len(state['entries'])-16}/27 {r['rows']} cost={cost} committed={committed+cost}",flush=True)
   if record['provider']!='Wafer' or cost>reserve:state['status']='stopped_provider_or_reservation';save(ledger,state);print('STOP provider or reservation discrepancy',flush=True);break
  except Exception as e:
   state=json.loads(ledger.read_text());state['entries'][-1].update({'status':'uncertain','error_type':type(e).__name__,'settled_utc':now()});state['status']='stopped_new_uncertain';save(ledger,state);print(f'STOP uncertain {type(e).__name__}; no retries',flush=True);break
 else:
  state=json.loads(ledger.read_text());state['status']='completed_compatible_continuation';state['finished_utc']=now();save(ledger,state)
 print('status',state['status'],flush=True)
if __name__=='__main__':main()
