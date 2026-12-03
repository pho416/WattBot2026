import collections,copy,gzip,json,re,math
from pathlib import Path
from repro.post_oracle.level1_experimental_ordering import inventory,apply_order,salience_scores
from repro.post_oracle.evidence_prioritization_segmented import _segments
from wattbot.common import digest

def mk():return {'messages':[{'role':'system','content':'same'},{'role':'user','content':'Question: q\n\nContext:\n[ref_id=a] alpha\n[ref_id=b] bravo\n[ref_id=c] Table 2 | a | b |\n[ref_id=d] delta\n[ref_id=e] echo\n[ref_id=f] foxtrot\n\nReturn STRICT JSON\n[ref_id=v; source_type=raster_figure] picture\n[/ref_id=v]\n\nJSON Answer:'}]}
def test_scoring_independent_and_protection():
 r=mk();items=inventory(r);assert len(salience_scores('q','is_blank',items))==len(items);out,rep=apply_order(r,enabled=True,scores={x['index']:float(x['index']) for x in items});assert out!=r and rep['eligible']>=2 and rep['protected']>=3;assert '[ref_id=c] Table 2 | a | b |' in out['messages'][1]['content'];assert out['messages'][0]==r['messages'][0];assert r['messages'][1]['content'].endswith('JSON Answer:')
def test_invalid_scores_preserve_region_and_off():
 r=mk();assert apply_order(r)[0]==r;items=inventory(r);o,_=apply_order(r,enabled=True,scores={x['index']:float('nan') for x in items});assert o==r

def test_59_exposed_blocks_equivalent_and_deterministic():
 p=Path('outputs/research/cp_full60_stability_prep_20261128');qs={x['question_id'] for x in json.load(open(p/'STABILITY_59_F1_RESULTS.json'))['questions']};rows=[r for r in map(json.loads,gzip.open(p/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if r['question_id'] in qs];assert len(rows)==59
 for r in rows:
  b=r['request'];s=b['messages'][1]['content'];question=re.search(r'\nQuestion: (.*?)\n\nContext:',s,re.S).group(1);unit=json.loads(re.search(r'Additional info \(JSON\): (\{[^\n]+\})',s).group(1))['answer_unit'];before=inventory(b);scores=salience_scores(question,unit,before);a,ar=apply_order(b,enabled=True,scores=scores);z,zr=apply_order(b,enabled=True,scores=scores);after=inventory(a);assert a==z and ar==zr and digest(b)==r['canonical_sha256'];assert {k:v for k,v in a.items() if k!='messages'}=={k:v for k,v in b.items() if k!='messages'} and a['messages'][0]==b['messages'][0];a0,b0,c0=_segments(s);u=a['messages'][1]['content'];a1,b1,c1=_segments(u);assert s[:a0]==u[:a1] and s[c0:]==u[c1:];orig_instruction=s[b0:c0].split('[ref_id=',1)[0];new_instruction=u[b1:c1].split('[ref_id=',1)[0];assert orig_instruction==new_instruction;assert all(before[i]['sha256']==after[i]['sha256'] for i in range(len(before)) if before[i]['protected_reason']);assert collections.Counter((x['segment'],x['sha256']) for x in before)==collections.Counter((x['segment'],x['sha256']) for x in after)
def test_frozen_matched_manifest():
 import hashlib
 p=Path('outputs/research/level1_evidence_ranking_20261128');rows=list(map(json.loads,gzip.open(p/'MATCHED_REQUESTS_10Q.jsonl.gz','rt')));sched=json.load(open(p/'MATCHED_SCHEDULE.json'))['requests'];by={(x['question_id'],x['arm']):x for x in rows};assert len(by)==20 and len(sched)==57
 for r in rows:assert digest(r['request'])==r['canonical_sha256'] and hashlib.sha256(json.dumps(r['request'],ensure_ascii=False).encode()).hexdigest()==r['wire_sha256']
 seen=set()
 for x in sched:
  arms=('A','B') if x['arm']=='shared_A_B' else (x['arm'],)
  for arm in arms:
   row=by[x['question_id'],arm];assert row['canonical_sha256']==x['canonical_sha256'] and row['wire_sha256']==x['wire_sha256'];seen.add((x['question_id'],arm,x['replicate']))
 assert seen=={(q,arm,rep) for q,_ in by for arm in ('A','B') for rep in (1,2,3)}
 assert sum(x['arm']=='shared_A_B' for x in sched)==3
 for q in {e['question_id'] for e in sched}:
  for n in (1,2,3):
   loc=[i for i,x in enumerate(sched) if x['question_id']==q and x['replicate']==n]
   assert (len(loc)==1 and sched[loc[0]]['arm']=='shared_A_B') or (len(loc)==2 and loc[1]==loc[0]+1 and {sched[i]['arm'] for i in loc}=={'A','B'})
def test_atomic_group_scoring_preserves_exact_bytes():
 from repro.post_oracle.level1_experimental_ordering import atomic_group_scoring_text
 import pytest
 items=inventory(mk());assert atomic_group_scoring_text(items[:2])==items[0]['text']+items[1]['text']
 with pytest.raises(ValueError):atomic_group_scoring_text([items[0],items[-1]])
def test_unlabeled_numeric_grid_and_neighbors_are_protected():
 r=mk();r['messages'][1]['content']=r['messages'][1]['content'].replace('[ref_id=c] Table 2 | a | b |','[ref_id=c] 1 2 3\n4 5 6');items=inventory(r);assert items[2]['protected_reason']=='complex_or_attributed_structure';assert items[1]['protected_reason']=='neighbor_of_protected_structure' and items[3]['protected_reason']=='neighbor_of_protected_structure'
