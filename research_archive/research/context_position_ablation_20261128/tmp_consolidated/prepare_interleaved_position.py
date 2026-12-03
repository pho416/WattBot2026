import hashlib,json,gzip
from pathlib import Path
from wattbot.common import digest
P=Path('outputs/research/unified_evidence_organization_20261128');D=Path('outputs/research/local_context_ablation_20261128');S=Path('outputs/research/cp_full60_stability_prep_20261128');Q=['q052','q029','q183','q004']; H=lambda s:hashlib.sha256(s.encode()).hexdigest();base={x['question_id']:x['request'] for x in map(json.loads,gzip.open(S/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if x['question_id'] in Q};pos={x['question_id']:x['request'] for x in map(json.loads,gzip.open(D/'POSITION_ONLY_CANDIDATES.jsonl.gz','rt'))};rows=[]
for q in Q:
 for arm in ('A','P'):
  b=(base if arm=='A' else pos)[q];w=json.dumps(b,ensure_ascii=False);rows.append({'question_id':q,'arm':arm,'request':b,'canonical_sha256':digest(b),'wire_sha256':H(w),'wire_bytes':len(w.encode())})
with gzip.open(P/'INTERLEAVED_POSITION_REQUESTS.jsonl.gz','wt') as f:
 for x in rows:f.write(json.dumps(x,ensure_ascii=False)+'\n')
schedule=[];seed='wattbot-position-replication-interleave-v1'
for rep in (1,2,3):
 for q in sorted(Q,key=lambda q:H(seed+'|q|'+str(rep)+'|'+q)):
  for arm in sorted(('A','P'),key=lambda a:H(seed+'|arm|'+str(rep)+'|'+q+'|'+a)):
   x=next(x for x in rows if x['question_id']==q and x['arm']==arm);schedule.append({k:x[k] for k in ('question_id','arm','canonical_sha256','wire_sha256')}|{'replicate':rep})
(P/'INTERLEAVED_POSITION_SCHEDULE.json').write_text(json.dumps({'seed':seed,'requests':schedule},indent=2)+'\n')
st={x['question_id']:x for x in json.load(open(S/'STABILITY_59_F1_RESULTS.json'))['questions']};posres=json.load(open(D/'POSITION_ONLY_RESULTS.json'))['questions'];per=[];cost=0
for q in Q:
 old=st[q]['samples']; new=posres[q]['position'];i=sum(z['usage']['prompt_tokens'] for z in old)/5;o=sum(z['usage']['completion_tokens'] for z in old)/5;ip=sum(z['usage']['prompt_tokens'] for z in new)/3;op=sum(z['usage']['completion_tokens'] for z in new)/3;v=3*(i*.036+o*.5+ip*.036+op*.5)/1e6;cost+=v;per.append({'question_id':q,'calls':6,'baseline_billed_input_mean':i,'baseline_billed_output_mean_including_reasoning':o,'position_billed_input_mean':ip,'position_billed_output_mean_including_reasoning':op,'estimated_cost_usd':v})
b={'calls':24,'per_question':per,'expected_cost_usd':cost,'with_10_percent_buffer_usd':cost*1.1,'committed_including_q057_usd':.189134904,'per_request_reservation_usd':.041844736,'sequential_peak_forecast_usd':.189134904+cost*1.1+.041844736,'prior_cap_usd':.245,'method':'historical billed prompt and billed completion means including reasoning; assumes uncached input. Four-question position sample count n=3, baseline n=5; tokenizer not used for estimate. Last-verified Wafer price 0.036/M input, 0.50/M output, reverify before dispatch. Peak uses buffered forecast, not guarantee.','budget_policy':'New authorization required. No automatic retries. Reserve and settle sequentially; stop if next reservation exceeds cap, retaining any uncertain liability. q057 included once.'};(P/'INTERLEAVED_POSITION_BUDGET.json').write_text(json.dumps(b,indent=2)+'\n');print('requests',len(rows),'calls',len(schedule),'budget',cost,cost*1.1,'peak',b['sequential_peak_forecast_usd'])
