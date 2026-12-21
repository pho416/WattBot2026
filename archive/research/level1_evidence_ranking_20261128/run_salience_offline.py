import gzip,json,re,time,hashlib,collections
from pathlib import Path
from wattbot.common import digest
from repro.post_oracle.level1_experimental_ordering import inventory,salience_scores,apply_order
P=Path('outputs/research/level1_evidence_ranking_20261128');S=Path('outputs/research/cp_full60_stability_prep_20261128');qs={x['question_id'] for x in json.load(open(S/'STABILITY_59_F1_RESULTS.json'))['questions']};rows=[r for r in map(json.loads,gzip.open(S/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if r['question_id'] in qs];allr=[];out=[];summary=collections.Counter();t=time.monotonic()
for r in rows:
 q=r['question_id'];b=r['request'];s=b['messages'][1]['content'];question=re.search(r'\nQuestion: (.*?)\n\nContext:',s,re.S).group(1);unit=json.loads(re.search(r'Additional info \(JSON\): (\{[^\n]+\})',s).group(1))['answer_unit'];items=inventory(b);scores=salience_scores(question,unit,items);v,rep=apply_order(b,scores=scores,enabled=True);again,rep2=apply_order(b,scores=scores,enabled=True);assert v==again and rep==rep2;after=inventory(v);assert collections.Counter((x['segment'],x['sha256']) for x in items)==collections.Counter((x['segment'],x['sha256']) for x in after);assert all(items[i]['sha256']==after[i]['sha256'] for i in range(len(items)) if items[i]['protected_reason']);assert len(json.dumps(v,ensure_ascii=False).encode())<=256000
 u=v['messages'][1]['content'];moves=[]
 for x in rep['movements']:
  if x['from']==x['to']:continue
  old=items[x['from']]['start'];new=after[x['to']]['start'];moves.append({**x,'before_whitespace_token_offset':len(re.findall(r'\S+',s[:old])),'after_whitespace_token_offset':len(re.findall(r'\S+',u[:new]))})
 rep['movements']=moves;wire=json.dumps(v,ensure_ascii=False);summary.update({'questions':1,'changed':int(rep['changed']),'occurrences':len(items),'scorable':rep['scorable'],'movable':rep['eligible'],'protected':rep['protected'],'reordered':rep['reordered_occurrences'],'unscored_regions':rep['regions_unscored']});allr.append({'question_id':q,'canonical_sha256':digest(v),'wire_sha256':hashlib.sha256(wire.encode()).hexdigest(),'wire_bytes':len(wire.encode()),'report':rep,'scores':[scores.get(i) for i in range(len(items))]});out.append({'question_id':q,'request':v,'canonical_sha256':digest(v),'wire_sha256':hashlib.sha256(wire.encode()).hexdigest()})
assert len(allr)==59
(P/'SALIENCE_OFFLINE_59.json').write_text(json.dumps({'summary':dict(summary),'elapsed_seconds':time.monotonic()-t,'token_offset_definition':'whitespace token starts; not model tokenizer','questions':allr},indent=2)+'\n')
with gzip.open(P/'SALIENCE_59_REQUESTS.jsonl.gz','wt') as f:
 for row in out:f.write(json.dumps(row,ensure_ascii=False)+'\n')
print(dict(summary),'elapsed',round(time.monotonic()-t,2))
