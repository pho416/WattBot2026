import collections,gzip,hashlib,json
from pathlib import Path
from wattbot.common import digest
O=Path('outputs/research/capability_first_diagnostic_20261128')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def test_frozen_contrast_partition_and_explicit_phrases():
 x=json.loads((O/'SOURCE_GROUNDED_CONTRASTS.json').read_text());counts=collections.Counter(p['capability'] for p in x['pairs']);assert len(x['pairs'])==48 and set(counts.values())=={8} and len(counts)==6
 assert sum(x['passages'][p['source_passage_id']]['source_independent_of_frozen_59_context'] for p in x['pairs'])==44
 questions=[]
 for p in x['pairs']:
  assert p['question_a']==p['question_template'].format(factor=p['factor_a']) and p['question_b']==p['question_template'].format(factor=p['factor_b'])
  assert p['explicit_requirement_phrase_a'] in p['question_a'] and p['explicit_requirement_phrase_b'] in p['question_b'];assert p['expected_answer_a']!=p['expected_answer_b']
  passage=x['passages'][p['source_passage_id']]['passage'];assert passage
  for text in p.get('quote_options',{}).values():assert text in passage
  questions.extend([p['question_a'],p['question_b']])
 assert len(set(questions))==96

def test_attribution_packet_frozen_and_spans_verbatim():
 packet=json.loads((O/'ATTRIBUTION_PACKET_NO_GOLD.json').read_text());labels=json.loads((O/'ATTRIBUTION_LABELS.json').read_text());assert labels['packet_sha256']==sha(O/'ATTRIBUTION_PACKET_NO_GOLD.json');assert len(labels['labels'])==16
 for a in labels['labels']:
  assert a['question_phrase'] in packet[a['question_id']]['question'];assert a['source_excerpt'] in packet[a['question_id']]['source_blocks'][a['source_id']]

def test_frozen_requests_do_not_include_labels():
 m=json.loads((O/'CAPABILITY_PILOT_MANIFEST.json').read_text());assert m['contrast_sha256']==sha(O/'SOURCE_GROUNDED_CONTRASTS.json');assert m['request_archive_sha256']==sha(O/'CAPABILITY_PILOT_REQUESTS.jsonl.gz')
 rows=list(map(json.loads,gzip.open(O/'CAPABILITY_PILOT_REQUESTS.jsonl.gz','rt')));assert len(rows)==6
 for r in rows:
  b=r['request'];wire=json.dumps(b,ensure_ascii=False).encode();assert digest(b)==r['canonical_sha256'] and hashlib.sha256(wire).hexdigest()==r['wire_sha256'];assert b['provider']['only']==['wafer/us'] and b['provider']['allow_fallbacks'] is False
  assert 'expected_answer_a' not in b['messages'][1]['content'] and 'expected_answer_b' not in b['messages'][1]['content']

def test_source_assets_and_passage_segments():
 import re,unicodedata,fitz
 x=json.loads((O/'SOURCE_GROUNDED_CONTRASTS.json').read_text());cache={}
 for src in x['passages'].values():
  p=Path('data/papers')/(src['source_id']+'.pdf');assert sha(p)==src['pdf_sha256']
  key=(src['source_id'],src['page'])
  if key not in cache:
   with fitz.open(p) as doc:cache[key]=re.sub(r'\s+',' ',unicodedata.normalize('NFKC',doc[src['page']-1].get_text())).strip()
  assert src['passage'] in cache[key]

def test_independent_source_claim_and_pilot_matches_frozen_questions():
 import re
 d=json.loads((O/'SOURCE_GROUNDED_CONTRASTS.json').read_text());m=json.loads((O/'CAPABILITY_PILOT_MANIFEST.json').read_text());assert m['scoring_rubric_sha256']==sha(O/'SCORING_RUBRIC.md')
 base=Path('outputs/research/cp_full60_stability_prep_20261128');qids={r['question_id'] for r in json.loads((base/'STABILITY_59_F1_RESULTS.json').read_text())['questions']};seen=set()
 for r in map(json.loads,gzip.open(base/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')):
  if r['question_id'] in qids:seen.update(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)\]',r['request']['messages'][1]['content']))
 for src in d['passages'].values():assert src['source_independent_of_frozen_59_context']==(src['source_id'] not in seen)
 expected={x['pair_id']:x for x in d['pairs']};rows=list(map(json.loads,gzip.open(O/'CAPABILITY_PILOT_REQUESTS.jsonl.gz','rt')))
 for row in rows:
  obj=json.loads(row['request']['messages'][1]['content'].split('Source passages and question pairs:\n',1)[1]);assert len(obj['pairs'])==8
  for p in obj['pairs']:
   gold=expected[p['pair_id']];assert (p['question_a'],p['question_b'])==(gold['question_a'],gold['question_b']);assert obj['passages'][p['source_passage_id']]['passage']==d['passages'][p['source_passage_id']]['passage']
