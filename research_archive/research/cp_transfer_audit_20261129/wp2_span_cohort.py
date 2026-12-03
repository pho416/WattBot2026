import json,hashlib
c=json.load(open('/tmp/claude-1013/wp2_cohort.json'))
pairs=[]
for g in c:
    for s in g['spans']:
        pairs.append({'pair_id':s['id'],'question':g['question'],'evidence_text':s['text']})
json.dump({'pairs':pairs},open('outputs/research/cp_transfer_audit_20261129/WP2_SPAN_COHORT.json','w'),indent=1)
print(len(pairs))
