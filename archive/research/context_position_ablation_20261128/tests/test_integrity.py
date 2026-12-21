import json,gzip,hashlib,math
from pathlib import Path
from wattbot.common import digest
P=Path('outputs/research/context_position_ablation_20261128'); B=Path('outputs/research/cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz')
def test_preservation():
 inv=json.loads((P/'WIRE_BLOCK_INVENTORY.json').read_text());base={x['question_id']:x['request'] for x in map(json.loads,gzip.open(B,'rt')) if x['question_id'] in inv};rows=list(map(json.loads,gzip.open(P/'FROZEN_CANDIDATE_REQUESTS.jsonl.gz','rt')));assert len(rows)==52
 for r in rows:
  q=r['question_id'];src=base[q]; s=src['messages'][1]['content'];blocks=inv[q]['blocks'];k=math.ceil(len(blocks)*(75 if r['arm'].endswith('75') else 50)/100);assert len(r['retained_ordinals'])==k
  cut=set(r['removed_ordinals']); p=[];at=0
  for block in blocks:
   piece=s[block['start']:block['end']];assert hashlib.sha256(piece.encode()).hexdigest()==block['text_sha256'];p.append(s[at:block['start']]);p.append('' if block['ordinal'] in cut else piece);at=block['end']
  p.append(s[at:]); req=r['request'];assert req['messages'][1]['content']==''.join(p); assert req['messages'][0]==src['messages'][0];assert {k:v for k,v in req.items() if k!='messages'}=={k:v for k,v in src.items() if k!='messages'};assert digest(req)==r['canonical_sha256'];assert hashlib.sha256(json.dumps(req,ensure_ascii=False).encode()).hexdigest()==r['wire_sha256'];assert r['wire_bytes']<256000
  if r['arm'].startswith('position'):assert r['retained_ordinals']==list(range(k))
