import collections,gzip,hashlib,json
from pathlib import Path
P=Path(__file__).resolve().parents[1];O=Path(__file__).parent
items=json.load(open(O/'COUNTERFACTUAL_METRICS.json')); ix={(x['question_id'],x['arm']):x for x in items}
L=json.load(open(P/'qwen_three_arm_staged_20261129/EXECUTION_LEDGER.json'));results=json.load(open(P/'qwen_three_arm_staged_20261129/OFFLINE_EVALUATION_RESULTS.json')); qs={}
for arm,target in [('A','A'),('C','C'),('C-minus-Wu','A')]:
 z=results['questions']['q025'][target];events=[e for e in L['entries'] if e['question_id']=='q025' and e['arm']==target];assert len(events)==3 and all(e['canonical_sha256']==ix['q025',arm]['canonical_sha256'] and e['wire_sha256']==ix['q025',arm]['wire_sha256'] and e['status']=='completed' for e in events)
 qs[arm]={'source':'qwen_three_arm_staged_20261129','response_ids':[e['response']['id'] for e in events],'answers':[x['answer'] for x in z['observations']],'native':z['native'],'e5':z['e5'],'e5_decision':z['e5_decision']}
assert qs['A']==qs['C-minus-Wu']
ledger=json.load(open(P/'cp_transfer_audit_20261129/QWEN_V2_SCREEN_EXECUTION_LEDGER.json'));es=[e for e in ledger['entries'] if e['question_id']=='q029' and e['arm']=='A'];assert len(es)==3 and all(e['canonical_sha256']==ix['q029','A']['canonical_sha256'] and e['wire_sha256']==ix['q029','A']['wire_sha256'] and e['status']=='completed' for e in es)
screen=json.load(open(P/'cp_transfer_audit_20261129/QWEN_V2_SCREEN_RESULTS.json')); sr=[e for e in screen['rows'] if e['question_id']=='q029' and e['arm']=='A'];assert len(sr)==3
s=sorted(sr,key=lambda x:x['replicate']); assert all(e['answer_value']=='10' for e in s)
out={'scope':'identity requires exact complete effective canonical and wire request hashes; saved outputs are historical, not newly paired with hypothetical requests','q025_exact_factorial_reuse':qs,'q029_A_screen':{'source':'cp_transfer_audit_20261129/QWEN_V2_SCREEN_RESULTS.json','native_rows':s,'e5_prefix_diagnostic':'three exact 10s: selected earliest response at k=3; not a prospectively acquired E5 run'},'q029_L_W_LW':{'result':'unmeasured','search':'exact hashes searched uncompressed research JSON/JSONL and 63 gzip JSONL archives; no earlier matching request found','no_responses':True},'q025_C_minus_Wu_identity':'same exact body/configuration as q025 A; reuse is the same observations, not independent evidence', 'zero_paid_calls':True}
(O/'EXACT_CACHE_REUSE.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n');print('q025 A/C/C-minus-Wu',[(k,len(v['answers'])) for k,v in qs.items()],'q029 baseline',len(s))
