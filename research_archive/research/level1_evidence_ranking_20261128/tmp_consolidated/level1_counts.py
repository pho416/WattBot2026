import json,gzip,re,hashlib,collections
from pathlib import Path
from repro.post_oracle.evidence_prioritization_segmented import _segments,_TAG
S=Path('outputs/research/cp_full60_stability_prep_20261128');qs={q['question_id'] for q in json.load(open(S/'STABILITY_59_F1_RESULTS.json'))['questions']};uniq={};total=0; chars=0; sizes=[]
for r in map(json.loads,gzip.open(S/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')):
 if r['question_id'] not in qs:continue
 s=r['request']['messages'][1]['content'];a,b,c=_segments(s)
 for left,right in ((a,b),(b,c)):
  z=s[left:right];m=list(_TAG.finditer(z))
  for i,x in enumerate(m):
   t=z[x.start():m[i+1].start() if i+1<len(m) else len(z)];h=hashlib.sha256(t.encode()).hexdigest();uniq[h]=t;total+=1;chars+=len(t);sizes.append(len(t))
print('occurrences',total,'unique',len(uniq),'total_chars',chars,'unique_chars',sum(map(len,uniq.values())),'max_chars',max(sizes),'above_12000',sum(n>12000 for n in sizes))
