import collections,gzip,json,re
from pathlib import Path
import pytest
from repro.post_oracle.evidence_prioritization_segmented import reorder_segmented,_segments,_TAG
from wattbot.common import digest
BASE=Path('outputs/research/cp_full60_stability_prep_20261128')
def blocks(s):
 a,b,c=_segments(s);out=[]
 for seg in (s[a:b],s[b:c]):
  ms=list(_TAG.finditer(seg));out.append((seg[:ms[0].start()] if ms else seg,[seg[m.start():ms[i+1].start() if i+1<len(ms) else len(seg)] for i,m in enumerate(ms)]))
 return out

def test_59_exposed_frozen_bodies():
 qs={q['question_id'] for q in json.loads((BASE/'STABILITY_59_F1_RESULTS.json').read_text())['questions']};assert len(qs)==59 and 'q057' not in qs
 rows=[r for r in map(json.loads,gzip.open(BASE/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if r['question_id'] in qs];assert len(rows)==59
 for r in rows:
  orig=r['request'];s=orig['messages'][1]['content'];a,b,c=_segments(s);question=re.search(r'\nQuestion: (.*?)\n\nContext:',s,re.S).group(1);unit=json.loads(re.search(r'Additional info \(JSON\): (\{[^\n]+\})',s).group(1))['answer_unit'];new,receipt=reorder_segmented(orig,question=question,answer_unit=unit);n=new['messages'][1]['content'];aa,bb,cc=_segments(n)
  assert digest(orig)==r['canonical_sha256'];assert s[:a]==n[:aa] and s[c:]==n[cc:] and orig['messages'][0]==new['messages'][0];assert {k:v for k,v in orig.items() if k!='messages'}=={k:v for k,v in new.items() if k!='messages'}
  for (pre,x),(pre2,y) in zip(blocks(s),blocks(n)):assert pre==pre2 and collections.Counter(x)==collections.Counter(y)
  assert len(json.dumps(new,ensure_ascii=False).encode())<=256000

def test_closed_tags_duplicates_and_fail_closed():
 s='Q\n\nContext:\n[ref_id=a] alpha\n[ref_id=a] alpha\n\nReturn STRICT JSON instructions\n[ref_id=b; source_type=raster_figure; page=2] beta\n[/ref_id=b]\n\nJSON Answer:';req={'messages':[{'role':'system','content':'test'},{'role':'user','content':s}]};new,rec=reorder_segmented(req,question='alpha',answer_unit='is_blank');assert [collections.Counter(x[1]) for x in blocks(s)]==[collections.Counter(x[1]) for x in blocks(new['messages'][1]['content'])];assert rec['block_count']==3
 req['messages'][1]['content']=s+'extra';
 with pytest.raises(ValueError):reorder_segmented(req,question='alpha',answer_unit='is_blank')
def test_prepared_manifest_and_counterbalanced_samples():
 import hashlib
 p=Path('outputs/research/segmented_ordering_20261128');rows=list(map(json.loads,gzip.open(p/'MATCHED_10Q_REQUESTS.jsonl.gz','rt')));schedule=json.loads((p/'FROZEN_60_CALL_SCHEDULE.json').read_text())['requests'];assert len(rows)==20 and len(schedule)==60
 by={(r['question_id'],r['arm']):r for r in rows};assert len(by)==20
 for r in rows:
  assert digest(r['request'])==r['canonical_sha256'];assert hashlib.sha256(json.dumps(r['request'],ensure_ascii=False).encode()).hexdigest()==r['wire_sha256'];assert r['wire_bytes']<=256000
 for e in schedule:
  r=by[e['question_id'],e['arm']];assert e['canonical_sha256']==r['canonical_sha256'] and e['wire_sha256']==r['wire_sha256']
 assert {(e['question_id'],e['arm'],e['replicate']) for e in schedule}=={(q,arm,rep) for q,_ in by for arm in ('A','S') for rep in (1,2,3)}
 for i in range(0,60,2):assert schedule[i]['question_id']==schedule[i+1]['question_id'] and schedule[i]['replicate']==schedule[i+1]['replicate'] and schedule[i]['arm']!=schedule[i+1]['arm']
