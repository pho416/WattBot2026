import gzip,hashlib,json
from decimal import Decimal
from pathlib import Path
from transformers import AutoTokenizer
from wattbot.common import digest
O=Path('outputs/research/capability_first_diagnostic_20261128');P=Path('outputs/research/llm_option_constructor_diagnostic_20261128');c=json.loads((O/'SOURCE_GROUNDED_CONTRASTS.json').read_text());system=(O/'PILOT_SYSTEM_PROMPT.txt').read_text();cats=['statistical_roles','reported_vs_derived','measurement_boundaries','reference_populations','quantifiers','citation_relevance'];assert len(c['pairs'])==48
MODEL='deepseek/deepseek-v4.1-flash-1017';provider={'only':['wafer/us'],'allow_fallbacks':False,'max_price':{'prompt':.036,'completion':.5,'request':0}}
t=AutoTokenizer.from_pretrained('data/phase2/models/hub/models--jinaai--jina-embeddings-v3/snapshots/ab036b023d30b4d1138c4c3bfa9f0c445ab455d6',local_files_only=True,trust_remote_code=True);prior=Decimal('.176179676');cap=Decimal('.235');res=Decimal('.041844736');ledger=json.loads((P/'M1_CONSTRUCTOR_EXECUTION_LEDGER.json').read_text())['entries'];m=json.loads((P/'M1_CONSTRUCTOR_12Q_MANIFEST.json').read_text());constructor_ids={x['canonical_sha256'] for x in m['requests'] if x['stage']=='constructor'};outmean=sum(Decimal(x['response']['usage']['completion_tokens']) for x in ledger if x['sha'] in constructor_ids)/Decimal(4);rows=[]
for cat in cats:
 ps=[p for p in c['pairs'] if p['capability']==cat];assert len(ps)==8
 ids=list(dict.fromkeys(p['source_passage_id'] for p in ps));passages={i:{'source_id':c['passages'][i]['source_id'],'passage':c['passages'][i]['passage']} for i in ids};questions=[]
 for p in ps:
  q={k:p[k] for k in ('pair_id','source_passage_id','question_a','question_b')}
  if 'quote_options' in p:q['quote_options']=p['quote_options']
  questions.append(q)
 msg='Source passages and question pairs:\n'+json.dumps({'passages':passages,'pairs':questions},ensure_ascii=False,indent=2)
 body={'model':MODEL,'messages':[{'role':'system','content':system},{'role':'user','content':msg}],'temperature':0.0,'max_tokens':8192,'reasoning':{'effort':'medium'},'provider':provider};wire=json.dumps(body,ensure_ascii=False).encode();assert len(wire)<256000
 measured=sum(len(t.encode(z['content'],add_special_tokens=False)) for z in body['messages']);cost=Decimal(measured)*Decimal('.000000036')+outmean*Decimal('.0000005');rows.append({'capability':cat,'pairs':len(ps),'wire_bytes':len(wire),'canonical_sha256':digest(body),'wire_sha256':hashlib.sha256(wire).hexdigest(),'measured_input_proxy_tokens':measured,'expected_billed_output_tokens_proxy':str(outmean),'empirical_expected_usd':str(cost),'expected_plus_10pct_usd':str(cost*Decimal('1.1')),'reservation_usd':str(res),'request':body})
archive=O/'CAPABILITY_PILOT_REQUESTS.jsonl.gz'
with gzip.open(archive,'wt',encoding='utf8') as f:
 for x in rows:f.write(json.dumps(x,ensure_ascii=False)+'\n')
run=Decimal(0);peak=prior
for r in rows:peak=max(peak,prior+run+res);run+=Decimal(r['expected_plus_10pct_usd'])
manifest={'status':'FROZEN_PREPARED_ZERO_PAID_NOT_AUTHORIZED','protocol_sha256':hashlib.sha256((O/'DIAGNOSTIC_PROTOCOL.md').read_bytes()).hexdigest(),'contrast_sha256':hashlib.sha256((O/'SOURCE_GROUNDED_CONTRASTS.json').read_bytes()).hexdigest(),'prompt_sha256':hashlib.sha256(system.encode()).hexdigest(),'request_archive_sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'model':MODEL,'provider':provider,'temperature':0,'reasoning_effort':'medium','max_tokens':8192,'requests_count':6,'pairs_per_capability':8,'scoring':'pair correct only if both answers match source-grounded labels; exclude ambiguous questions and invalid pairs before denominator; report k/n and each-side correctness','input_token_method':'Measured locally with Jina v3 XLM-R tokenizer, not the M1 tokenizer; message framing overhead omitted. This is an empirical proxy, not an upper bound.','output_token_method':'Mean 4,690 billed completion tokens including reasoning from 4 recent M1 constructor requests, a proxy for a different task.','budget':{'prior_including_q057_usd':str(prior),'current_cap_usd':str(cap),'remaining_current_cap_usd':str(cap-prior),'expected_usd':str(sum(Decimal(x['empirical_expected_usd']) for x in rows)),'expected_plus_10pct_usd':str(run),'single_request_conservative_reservation_usd':str(res),'forecast_sequential_peak_including_prior_usd':str(peak),'sum_conditional_reservations_usd':str(6*res),'old_cap_can_accommodate_forecast':peak<=cap,'caveat':'Actual token counts and cost may differ; forecast does not guarantee completion. Current cap is a spending headroom comparison only, not authorization for a new experiment. Reverify endpoint, account, pricing and output enforcement before any dispatch.'},'requests':[{k:v for k,v in r.items() if k!='request'} for r in rows]}
(O/'CAPABILITY_PILOT_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n');print(json.dumps(manifest['budget'],indent=2));print('measured tokens',[r['measured_input_proxy_tokens'] for r in rows])
