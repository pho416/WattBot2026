import gzip,json,hashlib,copy
from pathlib import Path
from wattbot.common import digest
from transformers import AutoTokenizer
P=Path('outputs/research/local_context_ablation_20261128');O=Path('outputs/research/context_position_ablation_20261128');Q=['q052','q029','q183','q004']; inv=json.load(open(O/'WIRE_BLOCK_INVENTORY.json'));r={x['question_id']:x for x in map(json.loads,gzip.open('outputs/research/cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if x['question_id'] in Q};seed='wattbot-local-position-v1'; H=lambda s:hashlib.sha256(s.encode()).hexdigest();mod='data/phase2/models/hub/models--jinaai--jina-embeddings-v3/snapshots/ab036b023d30b4d1138c4c3bfa9f0c445ab455d6';tok=AutoTokenizer.from_pretrained(mod,local_files_only=True,trust_remote_code=True);rows=[]
for q in Q:
 b=r[q]['request'];u=b['messages'][1]['content'];blocks=inv[q]['blocks'];groups={k:[x for x in blocks if x['placement']==k] for k in ('main','supplemental_after_output_instructions')};mapping={}
 for region,items in groups.items():
  shuffled=sorted(items,key=lambda z:H(seed+'|'+q+'|'+region+'|'+str(z['ordinal'])+'|'+z['text_sha256']))
  for dst,src in zip(items,shuffled):mapping[dst['ordinal']]=src
 parts=[];at=0
 for dst in blocks:
  src=mapping[dst['ordinal']];parts.append(u[at:dst['start']]);parts.append(u[src['start']:src['end']]);at=dst['end']
 parts.append(u[at:]);new=copy.deepcopy(b);new['messages'][1]['content']=''.join(parts);wire=json.dumps(new,ensure_ascii=False);rows.append({'question_id':q,'arm':'position_only','seed':seed,'original_canonical_sha256':digest(b),'original_wire_sha256':H(json.dumps(b,ensure_ascii=False)),'canonical_sha256':digest(new),'wire_sha256':H(wire),'wire_bytes':len(wire.encode()),'input_proxy_tokens':sum(len(tok.encode(m['content'],add_special_tokens=False,truncation=False)) for m in new['messages']),'destination_to_original_ordinal':{str(k):v['ordinal'] for k,v in mapping.items()},'repetitions':3,'request':new})
with gzip.open(P/'POSITION_ONLY_CANDIDATES.jsonl.gz','wt') as f:
 for x in rows:f.write(json.dumps(x,ensure_ascii=False)+'\n')
print([(x['question_id'],x['input_proxy_tokens'],x['wire_bytes']) for x in rows])
