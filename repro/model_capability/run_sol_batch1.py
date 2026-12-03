"""Execute authorized Sol Flex Batch 1 with durable reservations and no retries."""
import gzip,hashlib,json,os,time,urllib.request
from pathlib import Path
from datetime import datetime,timezone
from decimal import Decimal as D
from wattbot.common import digest
from repro.model_capability.sol_flex_prepare import ROUTE
from repro.stage15.stage15_runner import _load_openrouter_key
from repro.stage17.submit_pipeline import OPENROUTER_URL
O=Path('outputs/research/cp_sol_flex_capability_20261128'); L=O/'SOL_BATCH1_EXECUTION_LEDGER.json'; R=O/'SOL_BATCH1_RESPONSES.jsonl';CAP=D('3.00');RES=D('2.686440')
def now():return datetime.now(timezone.utc).isoformat()
def save(x):
 p=L.with_suffix('.tmp')
 with p.open('w') as f:json.dump(x,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
 p.replace(L)
def main():
 if L.exists() or R.exists():raise RuntimeError('Existing run; no automatic resumption or retry')
 mp=O/'SOL_FLEX_STAGED_MANIFEST.json';m=json.loads(mp.read_text());allrows=list(map(json.loads,gzip.open(O/m['request_file'],'rt')));byq={e['question_id']:e for e in allrows};rows=[byq[q] for q in m['batch_1']['questions']];assert [x['question_id'] for x in rows]==['q009','q029','q052','q176','q004','q112']
 for e in rows:
  b=e['request'];w=json.dumps(b,ensure_ascii=False).encode();assert digest(b)==e['candidate_sha256'] and hashlib.sha256(w).hexdigest()==e['candidate_wire_sha256'] and len(w)==e['wire_bytes'] and len(w)<=256000 and b['provider']==ROUTE and b['model']=='openai/gpt-6.1-sol' and b['reasoning']=={'effort':'medium'} and b['max_tokens']==8192 and 'temperature' not in b and D(e['reservation_usd'])==RES
 with urllib.request.urlopen('https://openrouter.ai/api/v1/models/openai/gpt-6.1-sol/endpoints',timeout=30) as response:d=json.load(response)['data']
 ep=next(x for x in d['endpoints'] if x['tag']=='openai/flex');assert ep['status']==0 and ep['provider_name']=='OpenAI' and ep['context_length']==1050000 and ep['max_completion_tokens']>=8192 and all(z in ep['supported_parameters'] for z in ['reasoning','max_tokens']) and 'temperature' not in ep['supported_parameters'];assert D(ep['pricing']['prompt'])<=D('.000001') and D(ep['pricing']['completion'])<=D('.000005') and D(ep['pricing']['input_cache_write'])<=D('.00000125');ov=next(x for x in ep['pricing']['overrides'] if x.get('min_prompt_tokens')==272000);assert D(ov['prompt'])<=D('.000002') and D(ov['completion'])<=D('.0000075') and D(ov['input_cache_write'])<=D('.0000025')
 key=_load_openrouter_key();assert key
 state={'status':'running','cap_usd':str(CAP),'manifest_sha256':hashlib.sha256(mp.read_bytes()).hexdigest(),'endpoint':{'tag':ep['tag'],'status':ep['status'],'pricing':ep['pricing'],'context_length':ep['context_length'],'max_completion_tokens':ep['max_completion_tokens'],'supported_parameters':ep['supported_parameters']},'unsupported_settings':'temperature omitted; effective temperature differs from native M1 or is unknown','q057_reservation_separate_untouched_usd':'0.008842312','entries':[]};save(state)
 for i,e in enumerate(rows):
  state=json.loads(L.read_text());spent=sum((D(x['actual_cost_usd']) if x['status']=='completed' else D(x['reserved_usd']) for x in state['entries']),D(0))
  if any(x['status']!='completed' for x in state['entries']):state['status']='stopped_unresolved';save(state);break
  if spent+RES>CAP:state.update(status='stopped_cap',committed_usd=str(spent),next_question=e['question_id'],next_reservation_usd=str(RES));save(state);print('STOP cap',spent,e['question_id'],flush=True);break
  state['entries'].append({'question_id':e['question_id'],'request_sha256':e['candidate_sha256'],'wire_sha256':e['candidate_wire_sha256'],'status':'reserved','reserved_usd':str(RES),'committed_before_usd':str(spent),'reserved_utc':now()});save(state)
  w=json.dumps(e['request'],ensure_ascii=False).encode();req=urllib.request.Request(OPENROUTER_URL,data=w,method='POST',headers={'Authorization':f'Bearer {key}','Content-Type':'application/json','HTTP-Referer':'https://wattbot2026.local','X-Title':'WattBot2026-Sol-Flex-Capability-Batch1'});start=time.monotonic()
  try:
   with urllib.request.urlopen(req,timeout=900) as response:data=json.load(response)
   usage=data.get('usage') or {};cost=D(str(usage['cost']));assert cost.is_finite() and cost>=0;choice=data['choices'][0];rec={'question_id':e['question_id'],'request_sha256':e['candidate_sha256'],'raw_content':(choice.get('message') or {}).get('content') or '', 'provider':data.get('provider'),'model':data.get('model'),'service_tier':data.get('service_tier'),'finish_reason':choice.get('finish_reason'),'usage':usage,'actual_cost_usd':str(cost),'elapsed_seconds':round(time.monotonic()-start,2),'response_id':data.get('id'),'unsupported_settings':'temperature omitted; effective value unknown'}
   with R.open('a') as f:f.write(json.dumps(rec,ensure_ascii=False)+'\n');f.flush();os.fsync(f.fileno())
   state=json.loads(L.read_text());state['entries'][-1].update(status='completed',actual_cost_usd=str(cost),settled_utc=now(),provider=rec['provider'],model=rec['model'],service_tier=rec['service_tier']);n=len(state['entries']);state['updated_projected_total_usd']=str(spent+cost+(spent+cost)/n*(len(rows)-n));save(state);print(f"{i+1}/6 {e['question_id']} cost={cost} settled={spent+cost} provider={rec['provider']} model={rec['model']}",flush=True)
   if rec['provider']!='OpenAI' or not rec['model'] or not rec['model'].startswith('openai/gpt-6.1-sol') or cost>RES or spent+cost>CAP:state['status']='stopped_provider_model_or_reservation';save(state);print('STOP provider, model or reservation discrepancy',flush=True);break
  except Exception as ex:
   state=json.loads(L.read_text());state['entries'][-1].update(status='uncertain',error_type=type(ex).__name__,stopped_utc=now());state['status']='stopped_uncertain_no_retry';save(state);print('STOP uncertain',type(ex).__name__,flush=True);break
 else:state=json.loads(L.read_text());state.update(status='completed',finished_utc=now());save(state)
 print('status',json.loads(L.read_text())['status'],flush=True)
if __name__=='__main__':main()
