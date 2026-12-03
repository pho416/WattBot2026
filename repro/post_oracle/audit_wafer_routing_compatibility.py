"""Read-only comparison of old and newly pinned requests and saved responses."""
import collections,gzip,json,sys
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from wattbot.common import digest
OUT=ROOT/'outputs/research/post_oracle_cp_60q_prep_20261127';R=ROOT/'outputs/research'
def gz(p):
 with gzip.open(p,'rt',encoding='utf8') as f:return [json.loads(x) for x in f]
def main():
 manifest=json.loads((OUT/'CP_60Q_WAFER_PREFLIGHT.json').read_text());orig={r['canonical_sha256']:r['request'] for r in gz(OUT/'CP_60Q_REQUESTS.jsonl.gz')};new={r['effective_sha256']:r['request'] for r in gz(OUT/'CP_60Q_WAFER_REQUESTS.jsonl.gz')};ledger=json.loads((OUT/'CP_60Q_WAFER_EXECUTION_LEDGER.json').read_text());fresh={r['request_sha256']:r for r in map(json.loads,(OUT/'CP_60Q_WAFER_NEW_RESPONSES.jsonl').open())}
 stores=collections.defaultdict(list)
 for p in R.rglob('*.jsonl'):
  try:
   with p.open(encoding='utf8') as f:
    for line in f:
     if '"request_sha256"' in line and '"raw_content"' in line:
      r=json.loads(line);stores[(r['request_sha256'],r.get('question_id'))].append((str(p.relative_to(ROOT)),r))
  except (OSError,ValueError,UnicodeError):pass
 index={};rows=[]
 for row in manifest['rows']:
  prior=orig[row['original_sha256']];pin=new[row['effective_sha256']];assert digest(prior)==row['original_sha256'] and digest(pin)==row['effective_sha256']
  assert {k:v for k,v in prior.items() if k!='provider'}=={k:v for k,v in pin.items() if k!='provider'}
  matches=[(p,r) for p,r in stores.get((row['original_sha256'],row['question_id']),[]) if r.get('provider')=='Wafer' and r.get('raw_content') and r.get('finish_reason') in (None,'stop')]
  detail=[]
  for path,rec in matches:
   usage=rec.get('usage') or {}; pt=usage.get('prompt_tokens');cached=(usage.get('prompt_tokens_details') or {}).get('cached_tokens');cost=(usage.get('cost_details') or {}).get('upstream_inference_prompt_cost');inferred='unavailable'
   if pt is not None and cached is not None and cost is not None:
    c=Decimal(str(cost));us=Decimal(pt-cached)*Decimal('0.000000036')+Decimal(cached)*Decimal('0.00000001');other=Decimal(pt-cached)*Decimal('0.000000066')+Decimal(cached)*Decimal('0.0000000065')
    if abs(c-us)<=Decimal('0.000000001') and abs(c-other)>Decimal('0.000000001'):inferred='consistent_wafer_us_price_not_endpoint_attestation'
    elif abs(c-other)<=Decimal('0.000000001') and abs(c-us)>Decimal('0.000000001'):inferred='consistent_wafer_mxfp4_price_not_endpoint_attestation'
    elif abs(c-us)<=Decimal('0.000000001') and abs(c-other)<=Decimal('0.000000001'):inferred='both_rate_schedules_possible'
    else:inferred='neither_observed_rate_schedule'
   detail.append({'path':path,'finish_reason':rec.get('finish_reason'),'pricing_inference':inferred,'model_response_field_recorded':bool(rec.get('model')),'endpoint_recorded':bool(rec.get('endpoint') or rec.get('provider_endpoint'))})
  x={'question_id':row['question_id'],'arm':row['arm'],'historical_sha256':row['original_sha256'],'pinned_sha256':row['effective_sha256'],'model_visible_body_equal':True,'historical_provider_options':prior['provider'],'new_provider_options':pin['provider'],'model_id':prior['model'],'inference_settings':{k:v for k,v in prior.items() if k not in ('messages','provider','model')},'wafer_history':detail,'pinned_response_complete':row['effective_sha256'] in fresh}
  rows.append(x);unit=index.setdefault(row['effective_sha256'],{'rows':[],'candidate_sources':[],'pinned_response_complete':x['pinned_response_complete']});unit['rows'].append([row['question_id'],row['arm']]);unit['candidate_sources'].extend(detail)
 uncertain={e['request_sha256']:e for e in ledger['entries'] if e['status']=='uncertain'}
 for sha,u in index.items():
  u['uncertain_in_flight']=sha in uncertain
  u['has_reported_wafer_legacy']=bool(u['candidate_sources'])
  u['has_us_price_consistent_legacy']=any(x['pricing_inference']=='consistent_wafer_us_price_not_endpoint_attestation' for x in u['candidate_sources'])
  u['endpoint_attested_legacy']=any(x['endpoint_recorded'] for x in u['candidate_sources'])
 bysha={r['effective_sha256']:r for r in manifest['fresh_requests']}
 def plan(mode):
  needed=[];reuse=[];blocked=[]
  for sha,u in index.items():
   if u['pinned_response_complete']:reuse.append(sha);continue
   allow=(mode=='wafer_reported' and u['has_reported_wafer_legacy']) or (mode=='us_rate_consistent' and u['has_us_price_consistent_legacy']) or (mode=='endpoint_attested' and u['endpoint_attested_legacy'])
   if allow:reuse.append(sha)
   elif u['uncertain_in_flight']:blocked.append(sha)
   else:needed.append(sha)
  # Actual committed includes settled plus the full unresolved reservation. Estimates are for remaining requests only.
  committed=sum((Decimal(e['actual_cost_usd']) if e['status']=='completed' else Decimal(e['reserved_usd']) for e in ledger['entries'] if e['status']!='cancelled'),Decimal(0));previous=committed;peak=committed;total=Decimal(0);est=Decimal(0)
  for sha in needed:
   r=bysha[sha];reserve=Decimal(r['byte_envelope_reservation_usd']);total+=reserve;peak=max(peak,previous+reserve);cost=Decimal(r['estimated_actual_usd']);previous+=cost;est+=cost
  return {'reusable_unique':len(reuse),'new_requests_excluding_unresolved':len(needed),'unresolved_do_not_retry':len(blocked),'unresolved_hashes':blocked,'estimated_additional_actual_usd':str(est),'estimated_sequential_peak_including_committed_and_unresolved_usd':str(peak),'sum_new_reservations_usd':str(total),'remaining_request_sha256':needed}
 sumsettled=sum(Decimal(e['actual_cost_usd']) for e in ledger['entries'] if e['status']=='completed');sumunresolved=sum(Decimal(e['reserved_usd']) for e in ledger['entries'] if e['status'] not in ('completed','cancelled'))
 result={'status':'STOPPED_USER_REQUEST_NO_FURTHER_DISPATCH','paid_calls_this_audit':0,'prior_run_completed':len(fresh),'settled_cost_usd':str(sumsettled),'unresolved_reserved_usd':str(sumunresolved),'unresolved_entries':[e for e in ledger['entries'] if e['status']=='uncertain'],'total_unique_effective_requests':len(index),'all_120_cells_model_visible_equal':all(r['model_visible_body_equal'] for r in rows),'legacy_endpoint_attestation':'No endpoint ID or returned model revision was saved for existing response records; Wafer provider name alone does not prove wafer/us, endpoint model revision or actual sampling settings.','estimated_budgets':'Retains unresolved reservation; uses previous byte-envelope reservation, estimated input wire bytes/3.8 and 450 output tokens. Not a guarantee; no calls allowed without further authorization, and uncertain request cannot be retried under no-retry instruction.','plans':{x:plan(x) for x in ('wafer_reported','us_rate_consistent','endpoint_attested')},'rows':rows}
 (OUT/'WAFER_ROUTING_COMPATIBILITY_AUDIT.json').write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps({k:v for k,v in result.items() if k not in ('rows','plans')},indent=2));print(json.dumps({k:{z:y for z,y in v.items() if z!='remaining_request_sha256'} for k,v in result['plans'].items()},indent=2))
if __name__=='__main__':main()
