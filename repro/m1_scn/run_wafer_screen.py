"""Sequential, reservation-backed M1 screening; uncertain requests are never retried."""
import gzip, hashlib, json, os, time, urllib.request
from datetime import datetime,timezone
from decimal import Decimal as D
from pathlib import Path
from repro.m1_scn.wafer_preflight import canonical, OUT, ROUTE
from repro.stage15.stage15_runner import _load_openrouter_key
from repro.stage17.submit_pipeline import OPENROUTER_URL
CAP=D('.15'); RESERVE=D('.041844736'); RATE_IN=D('.000000036'); RATE_OUT=D('.0000005')
LEDGER=OUT/'M1_SCN_SCREENING_EXECUTION_LEDGER.json'; RESP=OUT/'M1_SCN_SCREENING_RESPONSES.jsonl'
def now(): return datetime.now(timezone.utc).isoformat()
def save(obj):
 p=LEDGER.with_suffix('.tmp')
 with p.open('w') as f: json.dump(obj,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
 p.replace(LEDGER)
def main():
 if LEDGER.exists() or RESP.exists(): raise RuntimeError('Existing run: refuse automatic resumption or retries')
 m=json.loads((OUT/'M1_SCN_WAFER_MANIFEST.json').read_text()); entries=[json.loads(x) for x in gzip.open(OUT/'M1_SCN_WAFER_REQUESTS.jsonl.gz','rt')]
 assert len(entries)==72 and [(e['question_id'],e['arm']) for e in entries]==[(q,a) for q in m['cohort'] for a in ('A','M1_S','M1_C','M1_N')]
 for e in entries:
  b=e['request']; w=json.dumps(b,ensure_ascii=False).encode();assert canonical(b)==e['canonical_sha256'] and hashlib.sha256(w).hexdigest()==e['wire_sha256'] and b['provider']==ROUTE and b['max_tokens']==8192
 past=[json.loads(x) for x in open('outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl')]
 avg=D(sum(int(x['usage']['completion_tokens']) for x in past))/len(past)
 inputcost=sum((D(e['public_template_input_tokens'])*RATE_IN for e in entries),D(0)); expected=inputcost+D(72)*avg*RATE_OUT
 state={'status':'prepared','created_utc':now(),'cap_usd':str(CAP),'q057_separate_untouched_usd':'0.008842312','question_order':m['cohort'],'arm_order':['A','M1_S','M1_C','M1_N'],'manifest_sha256':hashlib.sha256((OUT/'M1_SCN_WAFER_MANIFEST.json').read_bytes()).hexdigest(),'request_file_sha256':hashlib.sha256((OUT/'M1_SCN_WAFER_REQUESTS.jsonl.gz').read_bytes()).hexdigest(),'estimated_input_usd':str(inputcost),'historical_sample_count':len(past),'historical_mean_billed_output_tokens_including_reasoning':str(avg),'expected_total_usd':str(expected),'proposed_budget_with_10_percent_buffer_usd':str(expected*D('1.1')),'single_request_reservation_usd':str(RESERVE),'reservation_basis':'advertised 1048576 input tokens plus 8192 output tokens at pinned price ceilings','entries':[]}
 save(state)
 key=_load_openrouter_key()
 if not key: state['status']='stopped_missing_key';save(state);return
 state['status']='running';save(state)
 for i,e in enumerate(entries):
  state=json.loads(LEDGER.read_text());spent=sum((D(x['actual_cost_usd']) if x['status']=='completed' else D(x['reserved_usd']) for x in state['entries']),D(0))
  if any(x['status']!='completed' for x in state['entries']):state['status']='stopped_unresolved';save(state);break
  if spent+RESERVE>CAP:
   state.update(status='stopped_cap',next_question=e['question_id'],next_arm=e['arm'],committed_usd=str(spent),next_reservation_usd=str(RESERVE));save(state);print('STOP cap',str(spent),e['question_id'],e['arm'],flush=True);break
  entry={'question_id':e['question_id'],'arm':e['arm'],'request_sha256':e['canonical_sha256'],'wire_sha256':e['wire_sha256'],'reserved_usd':str(RESERVE),'committed_before_usd':str(spent),'status':'reserved','time':now()}
  state['entries'].append(entry);save(state)
  wire=json.dumps(e['request'],ensure_ascii=False).encode(); req=urllib.request.Request(OPENROUTER_URL,data=wire,method='POST',headers={'Authorization':f'Bearer {key}','Content-Type':'application/json','HTTP-Referer':'https://wattbot2026.local','X-Title':'WattBot2026-M1-SCN'})
  start=time.monotonic()
  try:
   with urllib.request.urlopen(req,timeout=180) as response: data=json.load(response)
   usage=data.get('usage') or {}; cost=D(str(usage['cost'])); assert cost.is_finite() and cost>=0
   choice=data['choices'][0]; record={'question_id':e['question_id'],'arm':e['arm'],'request_sha256':e['canonical_sha256'],'raw_content':(choice.get('message') or {}).get('content') or '', 'provider':data.get('provider'),'finish_reason':choice.get('finish_reason'),'usage':usage,'actual_cost_usd':str(cost),'elapsed_seconds':round(time.monotonic()-start,2),'response_id':data.get('id')}
   with RESP.open('a') as f:f.write(json.dumps(record,ensure_ascii=False)+'\n');f.flush();os.fsync(f.fileno())
   state=json.loads(LEDGER.read_text());state['entries'][-1].update(status='completed',actual_cost_usd=str(cost),settled_utc=now(),provider=record['provider'])
   done=state['entries']; mean_actual=sum(D(x['actual_cost_usd']) for x in done)/len(done);state['updated_projected_total_usd']=str(sum(D(x['actual_cost_usd']) for x in done)+mean_actual*(72-len(done)))
   save(state);print(f"{i+1}/72 {e['question_id']} {e['arm']} cost={cost} spent={spent+cost}",flush=True)
   if record['provider']!='Wafer' or cost>RESERVE or spent+cost>CAP:state['status']='stopped_provider_or_reservation';save(state);break
  except Exception as ex:
   state=json.loads(LEDGER.read_text());state['entries'][-1].update(status='uncertain',error_type=type(ex).__name__,stopped_utc=now());state['status']='stopped_uncertain_no_retry';save(state);print('STOP uncertain',type(ex).__name__,flush=True);break
 else:
  state=json.loads(LEDGER.read_text());state['status']='completed';state['finished_utc']=now();save(state)
 print('status',state['status'],flush=True)
if __name__=='__main__':main()
