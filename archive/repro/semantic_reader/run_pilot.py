"""Execute frozen semantic-reader pilot sequentially without retries."""
import gzip,hashlib,json,os,time,urllib.request
from decimal import Decimal as D
from datetime import datetime,timezone
from pathlib import Path
from repro.semantic_reader.pilot import assemble_reasoner
from repro.m1_scn.wafer_preflight import ROUTE
from wattbot.generation.native_answer import _load_openrouter_key
from wattbot.pipeline.builder import OPENROUTER_URL
from wattbot.common import digest
O=Path('outputs/research/cp_semantic_reader_pilot_20261128');L=O/'SEMANTIC_EXECUTION_LEDGER.json';R=O/'SEMANTIC_RESPONSES.jsonl';B=O/'SEMANTIC_REASONER_REQUESTS.jsonl';CAP=D('.09');RES=D('.041844736')
def now():return datetime.now(timezone.utc).isoformat()
def save(x):
 p=L.with_suffix('.tmp')
 with p.open('w') as f:json.dump(x,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
 p.replace(L)
def append(p,x):
 with p.open('a') as f:f.write(json.dumps(x,ensure_ascii=False)+'\n');f.flush();os.fsync(f.fileno())
def main():
 if any(p.exists() for p in [L,R,B]):raise RuntimeError('existing execution; no automatic retry')
 mp=O/'SEMANTIC_READER_MANIFEST.json';m=json.loads(mp.read_text());assert hashlib.sha256(Path('archive/repro/semantic_reader/pilot.py').read_bytes()).hexdigest()==m['reader_module_sha256'];rs=list(map(json.loads,gzip.open(O/m['reader_request_file'],'rt')));bases={x['canonical_sha256']:x['request'] for x in map(json.loads,gzip.open(m['base_body_file'],'rt'))};assert len(rs)==12 and [x['question_id'] for x in rs]==m['cohort']
 for r in rs:
  body=r['reader_request'];wire=json.dumps(body,ensure_ascii=False).encode();assert digest(body)==r['reader_sha256'] and hashlib.sha256(wire).hexdigest()==r['reader_wire_sha256'] and len(wire)==r['reader_wire_bytes'] and len(wire)<=256000 and body['provider']==ROUTE and body['max_tokens']==8192
  b=bases[r['reasoner_base_sha256']];assert digest(b)==r['reasoner_base_sha256'] and hashlib.sha256(json.dumps(b,ensure_ascii=False).encode()).hexdigest()==r['reasoner_base_wire_sha256'] and b['provider']==ROUTE and r['reasoner_wire_envelope_bytes']<=256000
 with urllib.request.urlopen('https://openrouter.ai/api/v1/models/deepseek/deepseek-v4.1-flash-1017/endpoints',timeout=30) as response:data=json.load(response)['data']
 ep=next(x for x in data['endpoints'] if x['tag']=='wafer/us');assert ep['status']==0 and ep['provider_name']=='Wafer' and ep['context_length']==1048576 and ep['max_completion_tokens']>=8192 and D(ep['pricing']['prompt'])<=D('.000000036') and D(ep['pricing']['completion'])<=D('.0000005')
 key=_load_openrouter_key();assert key
 state={'status':'running','cap_usd':str(CAP),'manifest_sha256':hashlib.sha256(mp.read_bytes()).hexdigest(),'endpoint':{'tag':ep['tag'],'pricing':ep['pricing'],'context_length':ep['context_length'],'max_completion_tokens':ep['max_completion_tokens']},'q057_separate_reservation_untouched_usd':'0.008842312','entries':[],'blocked':[]};save(state)
 def call(q,phase,body,sha):
  s=json.loads(L.read_text());spent=sum((D(e['actual_cost_usd']) if e['status']=='completed' else D(e['reserved_usd']) for e in s['entries']),D(0))
  if any(e['status']!='completed' for e in s['entries']):s['status']='stopped_unresolved';save(s);return None
  if spent+RES>CAP:s.update(status='stopped_cap',next_question=q,next_phase=phase,committed_usd=str(spent),next_reservation_usd=str(RES));save(s);print('STOP cap',q,phase,spent,flush=True);return None
  w=json.dumps(body,ensure_ascii=False).encode();assert len(w)<=256000 and digest(body)==sha;s['entries'].append({'question_id':q,'phase':phase,'request_sha256':sha,'wire_sha256':hashlib.sha256(w).hexdigest(),'reserved_usd':str(RES),'committed_before_usd':str(spent),'status':'reserved','reserved_utc':now()});save(s)
  req=urllib.request.Request(OPENROUTER_URL,data=w,method='POST',headers={'Authorization':f'Bearer {key}','Content-Type':'application/json','HTTP-Referer':'https://wattbot2026.local','X-Title':'WattBot2026-Semantic-Reader-Pilot'});start=time.monotonic()
  try:
   with urllib.request.urlopen(req,timeout=180) as response:d=json.load(response)
   usage=d.get('usage') or {};cost=D(str(usage['cost']));assert cost.is_finite() and cost>=0;choice=d['choices'][0];r={'question_id':q,'phase':phase,'request_sha256':sha,'raw_content':(choice.get('message') or {}).get('content') or '', 'provider':d.get('provider'),'finish_reason':choice.get('finish_reason'),'usage':usage,'actual_cost_usd':str(cost),'elapsed_seconds':round(time.monotonic()-start,2),'response_id':d.get('id')};append(R,r)
   s=json.loads(L.read_text());s['entries'][-1].update(status='completed',actual_cost_usd=str(cost),settled_utc=now(),provider=r['provider']);n=len(s['entries']);s['updated_projected_total_usd']=str(spent+cost+(spent+cost)/n*(24-n));save(s);print(q,phase,'cost',cost,'settled',spent+cost,flush=True)
   if r['provider']!='Wafer' or cost>RES or spent+cost>CAP:s['status']='stopped_provider_or_reservation';save(s);return None
   return r
  except Exception as e:
   s=json.loads(L.read_text());s['entries'][-1].update(status='uncertain',error_type=type(e).__name__,stopped_utc=now());s['status']='stopped_uncertain_no_retry';save(s);print('STOP uncertain',type(e).__name__,flush=True);return None
 for r in rs:
  q=r['question_id'];reader=call(q,'reader',r['reader_request'],r['reader_sha256'])
  if reader is None:break
  try:
   body,receipt=assemble_reasoner(bases[r['reasoner_base_sha256']],reader['raw_content']);w=json.dumps(body,ensure_ascii=False).encode();sha=digest(body);append(B,{'question_id':q,'reader_response_id':reader['response_id'],'reasoner_sha256':sha,'wire_sha256':hashlib.sha256(w).hexdigest(),'receipt':receipt,'request':body})
  except ValueError as e:
   s=json.loads(L.read_text());s['blocked'].append({'question_id':q,'reason':str(e),'counts_as_failure':True});save(s);print(q,'blocked',str(e),flush=True);continue
  if call(q,'reasoner',body,sha) is None:break
 else:s=json.loads(L.read_text());s.update(status='completed',finished_utc=now());save(s)
 print('status',json.loads(L.read_text())['status'],flush=True)
if __name__=='__main__':main()
