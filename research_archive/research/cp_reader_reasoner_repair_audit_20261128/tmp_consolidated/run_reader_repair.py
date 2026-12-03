import gzip,hashlib,json,os,time,urllib.request
from datetime import datetime,timezone
from decimal import Decimal as D
from pathlib import Path
from wattbot.common import digest
from repro.m1_scn.wafer_preflight import ROUTE
from repro.stage15.stage15_runner import _load_openrouter_key
from repro.stage17.submit_pipeline import OPENROUTER_URL
O=Path('outputs/research/cp_reader_reasoner_repair_audit_20261128'); L=O/'REPAIR_EXECUTION_LEDGER.json';R=O/'REPAIR_NEW_RESPONSES.jsonl';CAP=D('.05');RES=D('.041844736')
def now():return datetime.now(timezone.utc).isoformat()
def save(x):
 p=L.with_suffix('.tmp')
 with p.open('w') as f:json.dump(x,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
 p.replace(L)
def main():
 if L.exists() or R.exists():raise RuntimeError('Existing execution; no automatic retry')
 mp=O/'REPAIR_ABLATION_MANIFEST.json';m=json.loads(mp.read_text());entries=list(map(json.loads,gzip.open(O/m['requests_file'],'rt')));assert len(entries)==6 and [e['question_id'] for e in entries]==m['question_order']
 for e,plan in zip(entries,m['requests']):
  b=e['request'];wire=json.dumps(b,ensure_ascii=False).encode();assert digest(b)==e['reasoner_sha256']==plan['reasoner_sha256'] and hashlib.sha256(wire).hexdigest()==plan['wire_sha256'] and len(wire)==plan['wire_bytes'] and len(wire)<=256000 and b['provider']==ROUTE and b['max_tokens']==8192
 with urllib.request.urlopen('https://openrouter.ai/api/v1/models/deepseek/deepseek-v4.1-flash-1017/endpoints',timeout=30) as r:data=json.load(r)['data']
 ep=next(x for x in data['endpoints'] if x['tag']=='wafer/us');assert ep['status']==0 and ep['provider_name']=='Wafer' and ep['context_length']==1048576 and ep['max_completion_tokens']>=8192 and D(ep['pricing']['prompt'])<=D('.000000036') and D(ep['pricing']['completion'])<=D('.0000005')
 key=_load_openrouter_key();assert key
 state={'status':'running','cap_usd':str(CAP),'manifest_sha256':hashlib.sha256(mp.read_bytes()).hexdigest(),'endpoint':{'tag':ep['tag'],'pricing':ep['pricing'],'context_length':ep['context_length']},'q057_reservation_untouched_separate_usd':'0.008842312','entries':[]};save(state)
 for i,e in enumerate(entries):
  state=json.loads(L.read_text());spent=sum((D(x['actual_cost_usd']) if x['status']=='completed' else D(x['reserved_usd']) for x in state['entries']),D(0));
  if any(x['status']!='completed' for x in state['entries']):state['status']='stopped_unresolved';save(state);break
  if spent+RES>CAP:state.update(status='stopped_cap',committed_usd=str(spent),next_question=e['question_id'],next_reservation_usd=str(RES));save(state);print('STOP cap',spent,e['question_id'],flush=True);break
  state['entries'].append({'question_id':e['question_id'],'request_sha256':e['reasoner_sha256'],'wire_sha256':e['wire_sha256'],'status':'reserved','reserved_usd':str(RES),'committed_before_usd':str(spent),'utc':now()});save(state)
  wire=json.dumps(e['request'],ensure_ascii=False).encode();http=urllib.request.Request(OPENROUTER_URL,data=wire,method='POST',headers={'Authorization':f'Bearer {key}','Content-Type':'application/json','HTTP-Referer':'https://wattbot2026.local','X-Title':'WattBot2026-Reader-Repair-Ablation'});start=time.monotonic()
  try:
   with urllib.request.urlopen(http,timeout=180) as r:data=json.load(r)
   usage=data.get('usage') or {};cost=D(str(usage['cost']));assert cost.is_finite() and cost>=0;choice=data['choices'][0];rec={'question_id':e['question_id'],'request_sha256':e['reasoner_sha256'],'raw_content':(choice.get('message') or {}).get('content') or '', 'provider':data.get('provider'),'finish_reason':choice.get('finish_reason'),'usage':usage,'actual_cost_usd':str(cost),'elapsed_seconds':round(time.monotonic()-start,2),'response_id':data.get('id')}
   with R.open('a') as f:f.write(json.dumps(rec,ensure_ascii=False)+'\n');f.flush();os.fsync(f.fileno())
   state=json.loads(L.read_text());state['entries'][-1].update(status='completed',actual_cost_usd=str(cost),settled_utc=now(),provider=rec['provider']);state['updated_projected_total_usd']=str(spent+cost+(spent+cost)/len(state['entries'])*(len(entries)-len(state['entries'])));save(state);print(f"{i+1}/6 {e['question_id']} cost={cost} settled={spent+cost}",flush=True)
   if rec['provider']!='Wafer' or cost>RES or spent+cost>CAP:state['status']='stopped_provider_or_reservation';save(state);break
  except Exception as ex:
   state=json.loads(L.read_text());state['entries'][-1].update(status='uncertain',error_type=type(ex).__name__,stopped_utc=now());state['status']='stopped_uncertain_no_retry';save(state);print('STOP uncertain',type(ex).__name__,flush=True);break
 else:state=json.loads(L.read_text());state.update(status='completed',finished_utc=now());save(state)
 print('status',state['status'],flush=True)
if __name__=='__main__':main()
