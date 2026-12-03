import gzip,json,hashlib
from pathlib import Path
from wattbot.common import digest
P=Path('outputs/research/local_context_ablation_20261128');I=json.loads(Path('outputs/research/context_position_ablation_20261128/WIRE_BLOCK_INVENTORY.json').read_text());B=Path('outputs/research/cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz')
def test_position_preserves_every_block_and_other_fields():
 rows=list(map(json.loads,gzip.open(P/'POSITION_ONLY_CANDIDATES.jsonl.gz','rt')));qs={r['question_id'] for r in rows};base={x['question_id']:x['request'] for x in map(json.loads,gzip.open(B,'rt')) if x['question_id'] in qs};assert len(rows)==4
 for r in rows:
  q=r['question_id'];old=base[q];src=old['messages'][1]['content'];blocks=I[q]['blocks'];m={int(k):v for k,v in r['destination_to_original_ordinal'].items()};assert sorted(m)==sorted(m.values())==list(range(len(blocks)));at=0;parts=[]
  for b in blocks:
   s=blocks[m[b['ordinal']]];assert s['placement']==b['placement'];piece=src[s['start']:s['end']];assert hashlib.sha256(piece.encode()).hexdigest()==s['text_sha256'];parts.extend((src[at:b['start']],piece));at=b['end']
  parts.append(src[at:]);new=r['request'];assert new['messages'][1]['content']==''.join(parts);assert new['messages'][0]==old['messages'][0];assert {k:v for k,v in new.items() if k!='messages'}=={k:v for k,v in old.items() if k!='messages'};assert digest(new)==r['canonical_sha256'];assert hashlib.sha256(json.dumps(new,ensure_ascii=False).encode()).hexdigest()==r['wire_sha256'];assert new['messages'][1]['content'].endswith('JSON Answer:')
