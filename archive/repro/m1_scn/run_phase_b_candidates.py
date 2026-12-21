"""Authorized Phase B candidate experiment: single sequential pass, no retries."""
import gzip,hashlib,json,os,sys,time,urllib.request
from datetime import datetime,timezone
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from wattbot.common import digest
from wattbot.generation.native_answer import _load_openrouter_key
P=ROOT/'outputs/research/cp_full60_stability_prep_20261128'; HIST=ROOT/'outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_EXECUTION_LEDGER.json'
LEDGER=P/'PHASE_B_EXECUTION_LEDGER.json';OUT=P/'PHASE_B_RESPONSES.jsonl';CAP=Decimal('.07');LIABILITY=Decimal('.008842312');RES=Decimal('.041844736');IN=Decimal('.000000036');ORATE=Decimal('.0000005')
def save(x):
 t=LEDGER.with_suffix('.tmp')
 with t.open('w',encoding='utf8') as f:json.dump(x,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
 t.replace(LEDGER)
def main():
 if LEDGER.exists() or OUT.exists():raise RuntimeError('Phase B already started; no automatic retry')
 mbytes=(P/'PHASE_B_STRUCTURED_M1_MANIFEST.json').read_bytes();m=json.loads(mbytes);arc=P/'PHASE_B_STRUCTURED_M1_REQUESTS.jsonl.gz';assert hashlib.sha256(arc.read_bytes()).hexdigest()==m['request_archive_sha256'] and m['status']=='PREPARED_NOT_AUTHORIZED'
 rs=[json.loads(l) for l in gzip.open(arc,'rt')];assert len(rs)==10 and len({r['question_id'] for r in rs})==10 and all(r['question_id']!='q057' for r in rs)
 for r in rs:
  b=r['request'];w=json.dumps(b,ensure_ascii=False).encode();assert digest(b)==r['canonical_sha256'] and hashlib.sha256(w).hexdigest()==r['wire_sha256'] and len(w)<=256000;assert b['provider']['only']==['wafer/us'] and b['provider']['allow_fallbacks'] is False and Decimal(str(b['provider']['max_price']['prompt']))==Decimal('.036') and Decimal(str(b['provider']['max_price']['completion']))==Decimal('.5') and b['max_tokens']==8192
 hb=HIST.read_bytes();hsha=hashlib.sha256(hb).hexdigest();hist=json.loads(hb);un=[e for e in hist['entries'] if e['status'] not in ('completed','cancelled')];assert len(un)==1 and Decimal(un[0]['reserved_usd'])==LIABILITY and any(x[0]=='q057' for x in un[0]['rows'])
 with urllib.request.urlopen('https://openrouter.ai/api/v1/models/deepseek/deepseek-v4.1-flash-1017/endpoints',timeout=30) as f:ep=json.load(f)['data']['endpoints']
 ep=[x for x in ep if x.get('tag')=='wafer/us' and x.get('provider_name')=='Wafer'];assert len(ep)==1;e=ep[0];assert e['status']==0 and Decimal(e['pricing']['prompt'])<=IN and Decimal(e['pricing']['completion'])<=ORATE and int(e['context_length'])>=1048576 and int(e['max_completion_tokens'])>=8192
 key=_load_openrouter_key();state={'status':'running','cap_usd':str(CAP),'q057_liability_usd':str(LIABILITY),'historical_ledger_sha256':hsha,'manifest_sha256':hashlib.sha256(mbytes).hexdigest(),'entries':[]};save(state)
 for i,r in enumerate(rs):
  state=json.loads(LEDGER.read_text());assert hashlib.sha256(HIST.read_bytes()).hexdigest()==hsha
  committed=LIABILITY+sum((Decimal(x['actual_cost_usd']) if x['status']=='completed' else Decimal(x['reserved_usd']) for x in state['entries'] if x['status']!='cancelled'),Decimal(0))
  if any(x['status'] not in ('completed','cancelled') for x in state['entries']):state['status']='stopped_uncertain';save(state);break
  if committed+RES>CAP:state.update(status='stopped_cap',next_qid=r['question_id'],committed_usd=str(committed));save(state);print('STOP cap',committed,flush=True);break
  w=json.dumps(r['request'],ensure_ascii=False).encode();assert hashlib.sha256(w).hexdigest()==r['wire_sha256'];state['entries'].append({'question_id':r['question_id'],'request_sha256':r['canonical_sha256'],'wire_sha256':r['wire_sha256'],'reserved_usd':str(RES),'committed_before_usd':str(committed),'status':'reserved'});save(state)
  request=urllib.request.Request('https://openrouter.ai/api/v1/chat/completions',data=w,method='POST',headers={'Authorization':f'Bearer {key}','Content-Type':'application/json','HTTP-Referer':'https://wattbot2026.local','X-Title':'CP-Phase-B-candidates'});start=time.monotonic()
  try:
   with urllib.request.urlopen(request,timeout=180) as f:response=json.load(f)
   usage=response.get('usage') or {};choice=(response.get('choices') or [{}])[0];cost=Decimal(str(usage['cost'])) if usage.get('cost') is not None else Decimal(int(usage['prompt_tokens']))*IN+Decimal(int(usage['completion_tokens']))*ORATE
   if not cost.is_finite() or cost<0:raise ValueError('invalid cost')
   item={'question_id':r['question_id'],'request_sha256':r['canonical_sha256'],'wire_sha256':r['wire_sha256'],'raw_content':(choice.get('message') or {}).get('content') or '', 'finish_reason':choice.get('finish_reason'),'provider':response.get('provider'),'model':response.get('model'),'usage':usage,'actual_cost_usd':str(cost),'elapsed_seconds':round(time.monotonic()-start,3),'response_id':response.get('id')}
   with OUT.open('a',encoding='utf8') as f:f.write(json.dumps(item,ensure_ascii=False)+'\n');f.flush();os.fsync(f.fileno())
   state=json.loads(LEDGER.read_text());state['entries'][-1].update(status='completed',actual_cost_usd=str(cost),provider=item['provider'],response_id=item['response_id'],finish_reason=item['finish_reason']);save(state);print(f"{i+1}/10 {r['question_id']} cost={cost} committed={committed+cost}",flush=True)
   if item['provider']!='Wafer' or item['model']!='deepseek/deepseek-v4.1-flash-1017' or cost>RES:state['status']='stopped_provider_model_or_cost';save(state);break
  except Exception as exc:
   state=json.loads(LEDGER.read_text());state['entries'][-1].update(status='uncertain',error_type=type(exc).__name__);state['status']='stopped_uncertain';save(state);print('STOP uncertain',type(exc).__name__,flush=True);break
 else:state=json.loads(LEDGER.read_text());state['status']='completed';save(state)
 print('FINAL',state['status'],flush=True)
if __name__=='__main__':main()
