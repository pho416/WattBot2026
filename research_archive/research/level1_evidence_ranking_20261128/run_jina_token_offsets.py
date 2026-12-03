import json,gzip,bisect,time
from pathlib import Path
from transformers import AutoTokenizer
from repro.post_oracle.level1_experimental_ordering import inventory
P=Path('outputs/research/level1_evidence_ranking_20261128');S=Path('outputs/research/cp_full60_stability_prep_20261128');data=json.load(open(P/'SALIENCE_OFFLINE_59.json'));qs={q['question_id'] for q in data['questions']};A={x['question_id']:x['request'] for x in map(json.loads,gzip.open(S/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if x['question_id'] in qs};B={x['question_id']:x['request'] for x in map(json.loads,gzip.open(P/'SALIENCE_59_REQUESTS.jsonl.gz','rt'))};tok=AutoTokenizer.from_pretrained('data/phase2/models/hub/models--jinaai--jina-embeddings-v3/snapshots/ab036b023d30b4d1138c4c3bfa9f0c445ab455d6',local_files_only=True,trust_remote_code=True);assert tok.is_fast
start=time.monotonic();out=[]
for q in data['questions']:
 id=q['question_id'];a=A[id];b=B[id];before=inventory(a);after=inventory(b);s=a['messages'][1]['content'];t=b['messages'][1]['content'];ao=[v[0] for v in tok(s,add_special_tokens=False,return_offsets_mapping=True,truncation=False)['offset_mapping']];bo=[v[0] for v in tok(t,add_special_tokens=False,return_offsets_mapping=True,truncation=False)['offset_mapping']]
 for m in q['report']['movements']:
  x=bisect.bisect_left(ao,before[m['from']]['start']);y=bisect.bisect_left(bo,after[m['to']]['start']);out.append({'question_id':id,'from':m['from'],'to':m['to'],'block_sha256':m['sha256'],'before_jina_token_index':x,'after_jina_token_index':y,'delta':y-x})
(P/'SALIENCE_JINA_TOKEN_MOVEMENTS.json').write_text(json.dumps({'definition':'fast Jina tokenizer offsets on complete user message without special tokens; proxy not native M1 tokenizer; no truncation','moved':len(out),'runtime_seconds':time.monotonic()-start,'movements':out},indent=2)+'\n');print('done',len(out),'elapsed',round(time.monotonic()-start,2))
