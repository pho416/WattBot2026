import gzip,json,time,hashlib,re
from pathlib import Path
from wattbot.common import digest
from repro.post_oracle.constrained_evidence_ordering import order_constrained
P=Path('outputs/research/constrained_evidence_ranking_20261128');S=Path('outputs/research/cp_full60_stability_prep_20261128');qs={x['question_id'] for x in json.load(open(S/'STABILITY_59_F1_RESULTS.json'))['questions']};rows=[r for r in map(json.loads,gzip.open(S/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if r['question_id'] in qs];out=[];totals={a:{'changed':0,'movable':0,'protected':0,'scored':0,'seconds':0} for a in ('B','C')}
for r in rows:
 q=r['question_id'];b=r['request'];s=b['messages'][1]['content'];question=re.search(r'\nQuestion: (.*?)\n\nContext:',s,re.S).group(1);unit=json.loads(re.search(r'Additional info \(JSON\): (\{[^\n]+\})',s).group(1))['answer_unit'];m={'question_id':q,'baseline_sha256':digest(b),'baseline_wire_sha256':hashlib.sha256(json.dumps(b,ensure_ascii=False).encode()).hexdigest(),'arms':{}}
 for arm,mode in [('B','salience'),('C','jina')]:
  start=time.monotonic();new,rep=order_constrained(b,question=question,answer_unit=unit,mode=mode);elapsed=time.monotonic()-start;new2,rep2=order_constrained(b,question=question,answer_unit=unit,mode=mode);assert new==new2 and rep==rep2 and digest(b)==r['canonical_sha256'];assert new==b
  vals=totals[arm];vals['changed']+=rep['changed'];vals['movable']+=rep['movable'];vals['protected']+=rep['protected'];vals['scored']+=rep['scored'];vals['seconds']+=elapsed
  for x in rep['occurrences']:
   x['before_utf8_offset']=len(s[:x['start']].encode());x['after_utf8_offset']=x['before_utf8_offset'];x.pop('start');x.pop('end')
  m['arms'][arm]={'canonical_sha256':digest(new),'wire_sha256':hashlib.sha256(json.dumps(new,ensure_ascii=False).encode()).hexdigest(),'wire_bytes':len(json.dumps(new,ensure_ascii=False).encode()),'runtime_seconds':elapsed,'deterministic_replay':True,'report':rep}
 out.append(m)
assert len(out)==59
(P/'CONSTRAINED_59_OFFLINE_RESULTS.json').write_text(json.dumps({'n':len(out),'totals':totals,'questions':out},indent=2)+'\n');print(json.dumps({'n':len(out),'totals':totals},indent=2))
