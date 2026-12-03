"""Pin Wafer routing and recalculate full exact-identity matched budget. No paid calls."""
import collections,copy,gzip,hashlib,json,sys
from decimal import Decimal as D
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from wattbot.common import digest
P=ROOT/'outputs/research/post_oracle_cp_60q_prep_20261127';R=ROOT/'outputs/research';CAP=D('.06')
ROUTE={'allow_fallbacks':False,'only':['wafer/us'],'max_price':{'prompt':0.036,'completion':0.5,'request':0}}
def main():
 m=json.loads((P/'CP_60Q_MANIFEST.json').read_text());old={r['canonical_sha256']:r['request'] for r in map(json.loads,gzip.open(P/'CP_60Q_REQUESTS.jsonl.gz','rt'))};assert len(m['matched_rows'])==60
 responses=collections.defaultdict(list)
 for p in R.rglob('*.jsonl'):
  try:
   with p.open(encoding='utf8') as f:
    for line in f:
     if '"request_sha256"' in line and '"raw_content"' in line:
      v=json.loads(line);responses[(v['request_sha256'],v.get('question_id'))].append({'path':str(p.relative_to(ROOT)),'provider':v.get('provider')})
  except (ValueError,UnicodeError,OSError):pass
 rows=[];unique={}; changed=0
 for row in m['matched_rows']:
  for arm in ['baseline','cp']:
   original=old[row[arm+'_sha256']];req=copy.deepcopy(original);assert req['provider']=={'allow_fallbacks':False};req['provider']=copy.deepcopy(ROUTE)
   assert req['messages']==original['messages'] and {k:v for k,v in req.items() if k!='provider'}=={k:v for k,v in original.items() if k!='provider'}
   sha=digest(req);wire=json.dumps(req,ensure_ascii=False).encode();matches=[s for s in responses.get((sha,row['question_id']),[]) if s['provider']=='Wafer'];rec={'question_id':row['question_id'],'arm':arm,'original_sha256':digest(original),'effective_sha256':sha,'wire_sha256':hashlib.sha256(wire).hexdigest(),'wire_bytes':len(wire),'compatible_responses':matches};rows.append(rec)
   unique.setdefault(sha,{'request':req,'rows':[],'wire_bytes':len(wire),'wire_sha256':rec['wire_sha256'],'compatible_responses':matches});unique[sha]['rows'].append([row['question_id'],arm])
  changed+=rows[-1]['effective_sha256']!=rows[-2]['effective_sha256']
 inp=D('0.000000036');out=D('0.0000005');fresh=[]
 for sha,rec in unique.items():
  if rec['compatible_responses']:continue
  wb=rec['wire_bytes'];est=(D(int(wb/3.8))*inp+D(450)*out).quantize(D('.000000001'));base=(D(int(wb/2.8)+2048)*inp+D(8192)*out).quantize(D('.000000001'));envelope=(D(wb+2048)*inp+D(8192)*out).quantize(D('.000000001'))
  fresh.append({'effective_sha256':sha,'wire_sha256':rec['wire_sha256'],'rows':rec['rows'],'wire_bytes':wb,'estimated_actual_usd':str(est),'legacy_reservation_usd':str(base),'byte_envelope_reservation_usd':str(envelope)})
 def budget(key):
  prev=D(0);peak=D(0);total=D(0)
  for row in fresh:
   reserve=D(row[key]);total+=reserve;peak=max(peak,prev+reserve);prev+=D(row['estimated_actual_usd'])
  return {'estimated_actual_usd':str(prev),'estimated_sequential_peak_usd':str(peak),'reservation_sum_usd':str(total)}
 b={'legacy':budget('legacy_reservation_usd'),'byte_envelope':budget('byte_envelope_reservation_usd')}
 data={'status':'BLOCKED_OVER_AUTHORIZED_CAP','paid_calls':0,'model':'deepseek/deepseek-v4.1-flash-1017','provider':ROUTE,'provider_route_source':'https://openrouter.ai/docs/guides/routing/provider-selection','endpoint_pricing_source':'https://openrouter.ai/api/v1/models/deepseek/deepseek-v4.1-flash-1017/endpoints','current_wafer_us_pricing_per_million':{'prompt':'0.036','completion':'0.50'},'comparison':'both arms pinned to same provider and routing ceiling; original evidence and generation parameters preserved','prior_baseline_score_08934':'historical reference only; prior baseline request bodies did not pin provider and cannot be reused under exact effective identity','historical_reported_provider':'Wafer, actual endpoint not recorded','questions':60,'changed_question_pairs':changed,'unique_effective_request_count':len(unique),'compatible_stored_request_count':len(unique)-len(fresh),'fresh_unique_request_count':len(fresh),'authorized_cap_usd':'0.06','budget':b,'assumptions':'Estimates use input bytes/3.8, output 450; legacy reservations bytes/2.8 + 2048 framing and 8192 output; byte envelope input bytes + 2048 framing and 8192 output; no caching, retries or fees. No tokenizer bound proven. Sequential peaks use previous estimated spend plus next reservation; actual costs vary.','rows':rows,'fresh_requests':fresh,'sensitivity':'Existing unpinned factorial/screening responses are incompatible and not used; all fresh matched answers are independent of those stored responses, but cohort remains exposed development data. q004 mandatory and unwaived.','reason':'The full matched evaluation exceeds the $0.06 cap under both stated estimated sequential peak calculations. Do not start a partial run.'}
 (P/'CP_60Q_WAFER_PREFLIGHT.json').write_text(json.dumps(data,indent=2)+'\n')
 with gzip.open(P/'CP_60Q_WAFER_REQUESTS.jsonl.gz','wt',encoding='utf8') as f:
  for sha,rec in unique.items():f.write(json.dumps({'effective_sha256':sha,**rec},ensure_ascii=False)+'\n')
 print(json.dumps({k:v for k,v in data.items() if k not in ('rows','fresh_requests')},indent=2))
if __name__=='__main__':main()
