"""Execute frozen dependent pilot sequentially with durable reservations and no retries."""
import gzip,hashlib,json,os,time,urllib.request
from datetime import datetime,timezone
from decimal import Decimal as D
from pathlib import Path
from repro.reader_reasoner.pilot import assemble_reasoner
from repro.m1_scn.wafer_preflight import ROUTE
from wattbot.generation.native_answer import _load_openrouter_key
from wattbot.pipeline.builder import OPENROUTER_URL
from wattbot.common import digest
OUT=Path('outputs/research/cp_reader_reasoner_pilot_20261128');LEDGER=OUT/'PILOT_EXECUTION_LEDGER.json';RESULT=OUT/'PILOT_RESPONSES.jsonl';BODIES=OUT/'REASONER_REQUESTS.jsonl';CAP=D('.08');RESERVE=D('.041844736')
def now():return datetime.now(timezone.utc).isoformat()
def save(s):
 p=LEDGER.with_suffix('.tmp')
 with p.open('w') as f:json.dump(s,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
 p.replace(LEDGER)
def append(path,obj):
 with path.open('a') as f:f.write(json.dumps(obj,ensure_ascii=False)+'\n');f.flush();os.fsync(f.fileno())
def main():
 if any(p.exists() for p in (LEDGER,RESULT,BODIES)):raise RuntimeError('existing run: refuse automatic restart or retry')
 mp=OUT/'PILOT_MANIFEST.json';m=json.loads(mp.read_text()); assert hashlib.sha256(Path('archive/repro/reader_reasoner/pilot.py').read_bytes()).hexdigest()==m['assembly_module_sha256'];rows=list(map(json.loads,gzip.open(OUT/'READER_REQUESTS.jsonl.gz','rt')));assert [r['question_id'] for r in rows]==m['frozen_question_order'] and len(rows)==12
 bases={r['canonical_sha256']:r['request'] for r in map(json.loads,gzip.open(m['requests']['baseline_bodies_file'],'rt'))}
 for e in rows:
  body=e['reader_request'];wire=json.dumps(body,ensure_ascii=False).encode();assert digest(body)==e['reader_sha256'] and hashlib.sha256(wire).hexdigest()==e['reader_wire_sha256'] and len(wire)==e['reader_wire_bytes'] and len(wire)<=256000 and body['provider']==ROUTE and body['max_tokens']==8192
  b=bases[e['reasoner_base_sha256']];assert digest(b)==e['reasoner_base_sha256'] and hashlib.sha256(json.dumps(b,ensure_ascii=False).encode()).hexdigest()==e['reasoner_base_wire_sha256'] and b['provider']==ROUTE and e['reasoner_worst_serialized_note_envelope_bytes']<=256000
 with urllib.request.urlopen('https://openrouter.ai/api/v1/models/deepseek/deepseek-v4.1-flash-1017/endpoints',timeout=30) as res:data=json.load(res)['data']
 ep=next(x for x in data['endpoints'] if x['tag']=='wafer/us');assert ep['status']==0 and ep['provider_name']=='Wafer' and ep['context_length']==1048576 and ep['max_completion_tokens']>=8192 and D(ep['pricing']['prompt'])<=D('.000000036') and D(ep['pricing']['completion'])<=D('.0000005')
 key=_load_openrouter_key();assert key
 state={'status':'running','cap_usd':str(CAP),'manifest_sha256':hashlib.sha256(mp.read_bytes()).hexdigest(),'endpoint':{'tag':ep['tag'],'pricing':ep['pricing'],'context_length':ep['context_length'],'max_completion_tokens':ep['max_completion_tokens']},'q057_separate_reservation_untouched_usd':'0.008842312','entries':[],'blocked':[]};save(state)
 def dispatch(q,phase,body,sha):
  state=json.loads(LEDGER.read_text());committed=sum((D(x['actual_cost_usd']) if x['status']=='completed' else D(x['reserved_usd']) for x in state['entries']),D(0))
  if any(x['status']!='completed' for x in state['entries']):state['status']='stopped_unresolved';save(state);return None
  if committed+RESERVE>CAP:state.update(status='stopped_cap',next_question=q,next_phase=phase,committed_usd=str(committed),next_reservation_usd=str(RESERVE));save(state);print('STOP cap',q,phase,committed,flush=True);return None
  wire=json.dumps(body,ensure_ascii=False).encode();assert len(wire)<=256000 and digest(body)==sha;state['entries'].append({'question_id':q,'phase':phase,'request_sha256':sha,'wire_sha256':hashlib.sha256(wire).hexdigest(),'reserved_usd':str(RESERVE),'committed_before_usd':str(committed),'status':'reserved','utc':now()});save(state)
  req=urllib.request.Request(OPENROUTER_URL,data=wire,method='POST',headers={'Authorization':f'Bearer {key}','Content-Type':'application/json','HTTP-Referer':'https://wattbot2026.local','X-Title':'WattBot2026-Reader-Reasoner-Pilot'});start=time.monotonic()
  try:
   with urllib.request.urlopen(req,timeout=180) as res:r=json.load(res)
   usage=r.get('usage') or {};cost=D(str(usage['cost']));assert cost.is_finite() and cost>=0;choice=r['choices'][0];record={'question_id':q,'phase':phase,'request_sha256':sha,'raw_content':(choice.get('message') or {}).get('content') or '', 'provider':r.get('provider'),'finish_reason':choice.get('finish_reason'),'usage':usage,'actual_cost_usd':str(cost),'elapsed_seconds':round(time.monotonic()-start,2),'response_id':r.get('id')};append(RESULT,record)
   state=json.loads(LEDGER.read_text());state['entries'][-1].update(status='completed',actual_cost_usd=str(cost),settled_utc=now(),provider=record['provider']);n=len(state['entries']);avg=(committed+cost)/n;state['updated_projected_total_usd']=str(committed+cost+avg*(24-n));save(state);print(q,phase,'cost',cost,'committed',committed+cost,flush=True)
   if record['provider']!='Wafer' or cost>RESERVE or committed+cost>CAP:state['status']='stopped_provider_or_reservation';save(state);return None
   return record
  except Exception as e:
   state=json.loads(LEDGER.read_text());state['entries'][-1].update(status='uncertain',error_type=type(e).__name__,utc_stopped=now());state['status']='stopped_uncertain_no_retry';save(state);print('STOP uncertain',type(e).__name__,flush=True);return None
 for e in rows:
  q=e['question_id'];r=dispatch(q,'reader',e['reader_request'],e['reader_sha256'])
  if r is None:break
  try:
   if r['finish_reason']!='stop':raise ValueError('reader did not finish normally')
   b,receipt=assemble_reasoner(bases[e['reasoner_base_sha256']],r['raw_content']);wire=json.dumps(b,ensure_ascii=False).encode();sha=digest(b);append(BODIES,{'question_id':q,'reader_response_id':r['response_id'],'reasoner_sha256':sha,'wire_sha256':hashlib.sha256(wire).hexdigest(),'receipt':receipt,'request':b})
  except ValueError as ex:
   state=json.loads(LEDGER.read_text());state['blocked'].append({'question_id':q,'reason':str(ex),'reader_response_id':r['response_id'],'counts_as_failure':True});save(state);print(q,'reader invalid; reasoner blocked:',str(ex),flush=True);continue
  if dispatch(q,'reasoner',b,sha) is None:break
 else:
  state=json.loads(LEDGER.read_text());state.update(status='completed',finished_utc=now());save(state)
 print('status',json.loads(LEDGER.read_text())['status'],flush=True)
if __name__=='__main__':main()
