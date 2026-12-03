import json,gzip,re,hashlib
from pathlib import Path
from repro.post_oracle.level1_experimental_ordering import inventory
P=Path('outputs/research/level1_evidence_ranking_20261128');S=Path('outputs/research/cp_full60_stability_prep_20261128');data=json.load(open(P/'SALIENCE_OFFLINE_59.json'));rr={r['question_id']:r for r in data['questions']};source=Path('repro/post_oracle/evidence_prioritization.py');sourcehash=hashlib.sha256(source.read_bytes()).hexdigest();out=[]
for r in map(json.loads,gzip.open(S/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')):
 if r['question_id'] not in rr:continue
 s=r['request']['messages'][1]['content'];question=re.search(r'\nQuestion: (.*?)\n\nContext:',s,re.S).group(1);unit=json.loads(re.search(r'Additional info \(JSON\): (\{[^\n]+\})',s).group(1))['answer_unit'];items=inventory(r['request']);scores=rr[r['question_id']]['scores'];qh=hashlib.sha256(question.encode()).hexdigest()
 for i,x in enumerate(items):
  key={'scorer_source_sha256':sourcehash,'question_sha256':qh,'answer_unit':unit,'final_block_sha256':x['sha256']};k=hashlib.sha256(json.dumps(key,sort_keys=True,ensure_ascii=False).encode()).hexdigest();out.append({'question_id':r['question_id'],'occurrence':i,'key_sha256':k,'block_sha256':x['sha256'],'score':scores[i],'characters':len(x['text']),'protected':bool(x['protected_reason'])})
(P/'SALIENCE_SCORE_IDENTITIES.json').write_text(json.dumps({'scorer_source_sha256':sourcehash,'cache_policy':'no prior cache used; identity captures exact question/unit/final block and scorer code','records':out},indent=2)+'\n');print('records',len(out))
