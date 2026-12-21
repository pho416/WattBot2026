import json,gzip,hashlib
from pathlib import Path
p=Path('outputs/research/context_interference_ablation_20261128')
a=json.loads((p/'A_BASELINE_REUSE_INVENTORY.json').read_text()); rows=[json.loads(x) for x in gzip.open(p/'PLANNED_REQUEST_BODIES.jsonl.gz','rt')]
base=.178646064; reservation=.041844736
for r in rows:
 if r['arm']=='unpaired': ti=r['input_proxy_tokens']*7733/8550; to=4376/6
 else:
  h=a[r['question_id']]; ti=r['input_proxy_tokens']*h['mean_billed_input_tokens']/h['input_proxy_tokens']; to=h['mean_billed_output_tokens_including_reasoning']
 r['estimated_input_tokens']=round(ti,2);r['estimated_output_tokens']=round(to,2);r['estimated_cost_usd']=(ti*.036+to*.50)/1e6
out={}
for arm in ('C','D','E','unpaired'):
 g=[x for x in rows if x['arm']==arm]; cost=sum(x['estimated_cost_usd'] for x in g)
 out[arm]={'requests':len(g),'proxy_input_tokens':sum(x['input_proxy_tokens'] for x in g),'estimated_billed_input_tokens':round(sum(x['estimated_input_tokens'] for x in g)),'estimated_billed_output_tokens':round(sum(x['estimated_output_tokens'] for x in g)),'estimated_usd':cost,'with_10_percent_buffer_usd':cost*1.1}
total=sum(v['estimated_usd'] for v in out.values());peak=base+total*1.1+reservation
z={'accounting_scope':'historical committed per capability-pilot report; includes q057 once','current_committed_usd':base,'previous_authorized_cap_usd':.235,'q057_liability_included_usd':.008842312,'max_per_request_reservation_usd':reservation,'reservation_note':'Existing conservative 8,192-output guard; provider input context bound assumption must be reconfirmed before dispatch. Not an empirical estimate.','arm_estimates':out,'total_estimated_usd':total,'total_estimate_plus_10pct_usd':total*1.1,'estimated_sequential_peak_usd':peak,'peak_note':'Conservative planning forecast current committed + buffered estimated all requests + one reservation; actual hard-cap accounting must use settled prior spend before each dispatch. No claim of guaranteed completion.','c_e_candidates_blocked':True,'estimate_method':'CP historical mean input tokens scaled by local proxy token ratio for each matched q; output historical mean billed completion tokens includes reasoning; unpaired input scaled by prior pilot aggregate 7733/8550 proxy, output uses 4376/6 billed tokens per prior batched request. Price $0.036/M input and $0.50/M output as last verified; reverify before any authorization. Proxies are not provider token counts.'}
(p/'BUDGET_ESTIMATE.json').write_text(json.dumps(z,indent=2)+'\n')
(p/'REQUEST_COST_ESTIMATES.json').write_text(json.dumps([{k:r[k] for k in ('arm','question_id','control_id','input_proxy_tokens','estimated_input_tokens','estimated_output_tokens','estimated_cost_usd') if k in r} for r in rows],indent=2)+'\n')
print(json.dumps(z,indent=2))
