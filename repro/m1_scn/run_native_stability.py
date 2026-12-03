"""Run frozen stability repetitions sequentially, with durable spending reservations."""
import gzip,hashlib,json,os,time,urllib.request
from decimal import Decimal as D
from datetime import datetime,timezone
from pathlib import Path
from repro.m1_scn.wafer_preflight import canonical,ROUTE
from repro.stage15.stage15_runner import _load_openrouter_key
from repro.stage17.submit_pipeline import OPENROUTER_URL
OUT=Path('outputs/research/cp_native_stability_20261128'); LEDGER=OUT/'NATIVE_STABILITY_EXECUTION_LEDGER.json';RESP=OUT/'NATIVE_STABILITY_NEW_RESPONSES.jsonl'; CAP=D('.08');RESERVE=D('.041844736')
def now():return datetime.now(timezone.utc).isoformat()
def save(s):
 p=LEDGER.with_suffix('.tmp')
 with p.open('w') as f:json.dump(s,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
 p.replace(LEDGER)
def main():
 if LEDGER.exists() or RESP.exists():raise RuntimeError('Existing execution: refuse automatic resumption or retries')
 manifestpath=OUT/'NATIVE_STABILITY_REPEAT_MANIFEST.json';m=json.loads(manifestpath.read_text());rows=m['requests'];assert len(rows)==24 and m['replicates_per_question']==2 and 'q057' not in m['question_order']
 idx={x['canonical_sha256']:x for x in map(json.loads,gzip.open(m['request_origin'],'rt'))}
 for e in rows:
  r=idx[e['canonical_sha256']];b=r['request'];wire=json.dumps(b,ensure_ascii=False).encode();assert r['question_id']==e['question_id'] and r['arm']=='A' and canonical(b)==e['canonical_sha256'] and hashlib.sha256(wire).hexdigest()==e['wire_sha256'] and len(wire)==e['wire_bytes'] and b['provider']==ROUTE and b['max_tokens']==8192 and D(e['reservation_usd'])==RESERVE
 with urllib.request.urlopen('https://openrouter.ai/api/v1/models/deepseek/deepseek-v4.1-flash-1017/endpoints',timeout=30) as response:epdata=json.load(response)['data']
 ep=next(x for x in epdata['endpoints'] if x['tag']=='wafer/us');assert ep['status']==0 and ep['provider_name']=='Wafer' and int(ep['context_length'])==1048576 and int(ep['max_completion_tokens'])>=8192 and D(ep['pricing']['prompt'])<=D('.000000036') and D(ep['pricing']['completion'])<=D('.0000005')
 key=_load_openrouter_key()
 if not key:raise RuntimeError('No provider key available')
 state={'status':'running','cap_usd':str(CAP),'created_utc':now(),'manifest_sha256':hashlib.sha256(manifestpath.read_bytes()).hexdigest(),'provider_endpoint':{'tag':ep['tag'],'pricing':ep['pricing'],'context_length':ep['context_length'],'max_completion_tokens':ep['max_completion_tokens']},'q057_reservation_separate_untouched_usd':'0.008842312','entries':[]};save(state)
 for i,e in enumerate(rows):
  state=json.loads(LEDGER.read_text());spent=sum((D(x['actual_cost_usd']) if x['status']=='completed' else D(x['reserved_usd']) for x in state['entries']),D(0))
  if any(x['status']!='completed' for x in state['entries']):state['status']='stopped_unresolved';save(state);break
  if spent+RESERVE>CAP:state.update(status='stopped_cap',next_question=e['question_id'],next_replicate=e['replicate'],committed_usd=str(spent),next_reservation_usd=str(RESERVE));save(state);print('STOP cap',spent,e['question_id'],e['replicate'],flush=True);break
  state['entries'].append({'question_id':e['question_id'],'replicate':e['replicate'],'request_sha256':e['canonical_sha256'],'wire_sha256':e['wire_sha256'],'reserved_usd':str(RESERVE),'committed_before_usd':str(spent),'status':'reserved','reserved_utc':now()});save(state)
  wire=json.dumps(idx[e['canonical_sha256']]['request'],ensure_ascii=False).encode();req=urllib.request.Request(OPENROUTER_URL,data=wire,method='POST',headers={'Authorization':f'Bearer {key}','Content-Type':'application/json','HTTP-Referer':'https://wattbot2026.local','X-Title':'WattBot2026-Native-Stability'})
  start=time.monotonic()
  try:
   with urllib.request.urlopen(req,timeout=180) as response:data=json.load(response)
   usage=data.get('usage') or {};cost=D(str(usage['cost']));assert cost.is_finite() and cost>=0
   choice=data['choices'][0];record={'question_id':e['question_id'],'replicate':e['replicate'],'request_sha256':e['canonical_sha256'],'raw_content':(choice.get('message') or {}).get('content') or '', 'provider':data.get('provider'),'finish_reason':choice.get('finish_reason'),'usage':usage,'actual_cost_usd':str(cost),'elapsed_seconds':round(time.monotonic()-start,2),'response_id':data.get('id')}
   with RESP.open('a') as f:f.write(json.dumps(record,ensure_ascii=False)+'\n');f.flush();os.fsync(f.fileno())
   state=json.loads(LEDGER.read_text());state['entries'][-1].update(status='completed',actual_cost_usd=str(cost),settled_utc=now(),provider=record['provider']);done=len(state['entries']);mean=(spent+cost)/done;state['projected_total_usd']=str(spent+cost+mean*(24-done));save(state)
   print(f"{i+1}/24 {e['question_id']} repeat={e['replicate']} cost={cost} settled={spent+cost}",flush=True)
   if record['provider']!='Wafer' or cost>RESERVE or spent+cost>CAP:state['status']='stopped_provider_or_reservation';save(state);break
  except Exception as ex:
   state=json.loads(LEDGER.read_text());state['entries'][-1].update(status='uncertain',error_type=type(ex).__name__,stopped_utc=now());state['status']='stopped_uncertain_no_retry';save(state);print('STOP uncertain',type(ex).__name__,flush=True);break
 else:state=json.loads(LEDGER.read_text());state.update(status='completed',finished_utc=now());save(state)
 print('status',state['status'],flush=True)
if __name__=='__main__':main()
