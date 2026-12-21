import hashlib,gzip,json,sys
from pathlib import Path
R=Path(__file__).resolve().parents[3];P=R/'outputs/research';O=Path(__file__).parent;sys.path[:0]=[str(R),str(P/'qwen_continuous_signal_audit_20261129')]
from offline_policy import _parse_main
from wattbot.common import digest
pilot=json.load(open(P/'semantic_promotion_pilot_20261130/FROZEN_MODEL_INPUTS.json'));instruction=pilot['instructions']['B'];assert instruction=='Determine whether this evidence directly supplies a fact, operand, definition, or qualifier needed to answer the question. Distinguish the requested measurement and scope from related but different quantities. Answer yes only when the evidence directly supports a needed requirement.'
prev={x['id']:x for x in map(json.loads,open(P/'semantic_promotion_pilot_20261130/LOCAL_SCORES.jsonl'))};exact={}
for task in pilot['tasks']:
 if task['formulation']!='B' or len(task['documents'])!=1:continue
 z=prev.get(task['id']);doc=task['documents'][0];key=(hashlib.sha256(task['question'].encode()).hexdigest(),hashlib.sha256(doc.encode()).hexdigest())
 if z and z['status']=='ok' and z['document_sha256']==[key[1]] and z['question_sha256']==key[0]:exact[key]={'score':z['score'],'cache_source':'semantic_promotion_pilot_20261130/LOCAL_SCORES.jsonl','cache_id':task['id'],'input_tokens':z['input_tokens']}
old={x['question_id']:x for x in map(json.loads,gzip.open(P/'cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if x['question_id'] in ('q029','q004')};generic=[json.loads(l) for l in open(P/'cp_transfer_audit_20261129/WP2_FULL_CONTEXT_SCORES.jsonl')];cacheA={(x['qid'],x['ordinal']):x for x in generic};data={}
for q in ('q029','q004'):
 body=old[q]['request'];assert digest(body)==old[q]['canonical_sha256'];s=body['messages'][1]['content'];a,b,c,pre,bl,gaps=_parse_main(s);question=s.split('Question: ')[1].split('\n\nContext:')[0];z=[]
 for i,(block,gap) in enumerate(zip(bl,gaps)):
  doc=block+gap;h=hashlib.sha256(doc.encode()).hexdigest();g=cacheA[q,i];assert g['evidence_sha256']==h and g['status']=='ok' and not g['truncated'];key=(hashlib.sha256(question.encode()).hexdigest(),h);z.append({'occurrence_1based':i+1,'ref_id':block.split(']')[0][8:],'document':doc,'evidence_sha256':h,'pointwise_A':g['score'],'cached_B':exact.get(key)})
 data[q]={'question':question,'request_sha256':old[q]['canonical_sha256'],'candidates':z}
assert len(data['q029']['candidates'])==100 and len(data['q004']['candidates'])==65
spec={'checkpoint':'4bd860ac4f15ad1897a214615cccc700f8f71818','instruction_B':instruction,'context':'each main occurrence, including negatives; original question only; exact block plus following separator','ordering':'round-robin original occurrence index to avoid starving either question','cases':data,'maximum_inference_seconds':1800,'score_contract':'same yes/no logit margin; no threshold used'}
(O/'FROZEN_RANKING_INPUTS.json').write_text(json.dumps(spec,indent=2,ensure_ascii=False)+'\n');labels={'q029':{'support':[3,4,60,61,99],'competing':[30,53,92],'interpretation':'AWS short/long, Li short/long and EWIF table; duplicated support occurrences are separate and equally counted'},'q004':{'support':[1,39],'competing':[31,34],'interpretation':'reported direct claim and Strubell operand; topical 31 and distinct-ratio 34'}};(O/'EVALUATION_LABELS.json').write_text(json.dumps(labels,indent=2)+'\n')
print('counts',[(q,len(v['candidates']),sum(x['cached_B'] is not None for x in v['candidates'])) for q,v in data.items()]);print('sha',hashlib.sha256((O/'FROZEN_RANKING_INPUTS.json').read_bytes()).hexdigest())
