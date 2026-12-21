import json,gzip,re,hashlib,sqlite3,collections,time,math
from pathlib import Path
import numpy as np
from wattbot.common import digest
from repro.post_oracle.level1_experimental_ordering import inventory,apply_order,salience_scores
P=Path('outputs/research/level1_evidence_ranking_20261128');S=Path('outputs/research/cp_full60_stability_prep_20261128');qs={x['question_id'] for x in json.load(open(S/'STABILITY_59_F1_RESULTS.json'))['questions']};options=json.load(open(P/'JINA_RUN_OPTIONS.json'));assert len(options['namespace'])==1;assert hashlib.sha256((P/'run_jina_encode.py').read_bytes()).hexdigest()==options['run_script_sha256'];con=sqlite3.connect('file:'+str(P/'JINA_EXACT_CONTENT_CACHE.sqlite')+'?mode=ro',uri=True);data={h:(n,st,v) for h,n,st,v in con.execute('select content_sha256,token_count,status,vector from vectors where namespace=?',(options['namespace'][0],))};out=[];requests=[];tot=collections.Counter();h=lambda t:hashlib.sha256(t.encode()).hexdigest();start=time.monotonic()
for r in map(json.loads,gzip.open(S/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')):
 q=r['question_id']
 if q not in qs:continue
 b=r['request'];s=b['messages'][1]['content'];question=re.search(r'\nQuestion: (.*?)\n\nContext:',s,re.S).group(1);unit=json.loads(re.search(r'Additional info \(JSON\): (\{[^\n]+\})',s).group(1))['answer_unit'];items=inventory(b);bscore=salience_scores(question,unit,items);v=data.get(h(question));qvec=np.frombuffer(v[2],dtype='<f4') if v and v[1]=='ok' else None;cs={};statuses=collections.Counter()
 for x in items:
  entry=data.get(x['sha256']);status=entry[1] if entry else 'not_yet_encoded';statuses[status]+=1
  if entry and entry[1]=='ok' and qvec is not None:
   z=np.frombuffer(entry[2],dtype='<f4');value=float(np.dot(qvec,z));
   if math.isfinite(value):cs[x['index']]=value
 new,rep=apply_order(b,scores=cs,enabled=True);new2,rep2=apply_order(b,scores=cs,enabled=True);assert new==new2 and rep==rep2;wire=json.dumps(new,ensure_ascii=False);requests.append({'question_id':q,'request':new,'canonical_sha256':digest(new),'wire_sha256':hashlib.sha256(wire.encode()).hexdigest()});comp=discord=tie=0;common=[x['index'] for x in items if x['index'] in cs]
 for i,k in enumerate(common):
  for j in common[i+1:]:
   db=bscore[k]-bscore[j];dc=cs[k]-cs[j]
   if abs(db)<1e-9 or abs(dc)<1e-9:tie+=1
   else:comp+=1;discord+=int(db*dc<0)
 tot.update({'questions':1,'all_occurrences':len(items),'question_vector_present':int(qvec is not None),'scored_occurrences':len(cs),'movable_occurrences':rep['eligible'],'changed_questions':int(rep['changed']),'reordered_occurrences':rep['reordered_occurrences'],'unscored_regions':rep['regions_unscored'],'rank_comparable_pairs':comp,'rank_disagreements':discord,'rank_ties':tie});
 for k,n in statuses.items():tot['status_'+k]+=n
 out.append({'question_id':q,'question_vector_present':qvec is not None,'score_count':len(cs),'status_counts':dict(statuses),'changed':rep['changed'],'movable':rep['eligible'],'reordered':rep['reordered_occurrences'],'unscored_regions':rep['regions_unscored'],'movements':[m for m in rep['movements'] if m['from']!=m['to']],'ranking_comparable_pairs':comp,'ranking_disagreements':discord,'ranking_ties':tie,'candidate_sha256':digest(new),'scores':[cs.get(i) for i in range(len(items))]})
result={'source':'exact-final-block content-addressed Jina vectors, not historical retrieval cache','scope':('complete cache: all known inputs attempted; invalid or over-limit scores preserve entire eligible run' if tot.get('status_not_yet_encoded',0)==0 else 'partial cache snapshot; missing score preserves entire eligible run'),'runtime_seconds':time.monotonic()-start,'summary':dict(tot),'questions':out};(P/'JINA_PARTIAL_OFFLINE_59.json').write_text(json.dumps(result,indent=2)+'\n');
with gzip.open(P/'JINA_PARTIAL_59_REQUESTS.jsonl.gz','wt') as f:
 for row in requests:f.write(json.dumps(row,ensure_ascii=False)+'\n')
print(json.dumps(result['summary'],indent=2))
