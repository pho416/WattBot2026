import gzip,hashlib,json,re
from pathlib import Path
from wattbot.common import digest
P=Path('outputs/research/context_interference_ablation_20261128'); H=Path('outputs/research/cp_full60_stability_prep_20261128')
def sha(x):return hashlib.sha256(x.encode()).hexdigest()
def test_frozen_requests_and_arm_identity():
 rows=[json.loads(x) for x in gzip.open(P/'PLANNED_REQUEST_BODIES.jsonl.gz','rt')]; qs=json.loads((P/'PREREGISTERED_CLARIFIED_QUESTIONS.json').read_text()); cp={x['question_id']:x for x in map(json.loads,gzip.open(H/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if x['question_id'] in qs}
 assert len(rows)==55 and {a:sum(r['arm']==a for r in rows) for a in ('C','D','E','unpaired')}=={'C':13,'D':13,'E':13,'unpaired':16}
 for r in rows:
  b=r['request']; assert digest(b)==r['canonical_sha256']; assert hashlib.sha256(json.dumps(b,ensure_ascii=False).encode()).hexdigest()==r['wire_sha256']; assert len(json.dumps(b,ensure_ascii=False).encode())==r['wire_bytes']<256000
  assert b['provider']['allow_fallbacks'] is False
  if r['arm']=='D':
   q=r['question_id']; old=cp[q]['request']; new=json.loads(json.dumps(old)); needle='\nQuestion: '+qs[q]['original_question']+'\n\nContext:'; replacement='\nQuestion: '+qs[q]['clarified_question']+'\n\nContext:'; assert new['messages'][1]['content'].count(needle)==1; new['messages'][1]['content']=new['messages'][1]['content'].replace(needle,replacement,1);assert new==b
  if r['arm'] in ('C','E'):assert r['status']=='candidate_blocked_context_non_eviction_unverified'
def test_context_windows_and_gold_audit():
 selection=json.loads((P/'CONTEXT_SELECTION_GOLD_FREE.json').read_text()); windows=[json.loads(s) for s in (P/'PASSAGE_WINDOWS.jsonl').read_text().splitlines()]
 for w in windows:
  assert sha(w['text'])==w['sha256'] and len(w['text'])<=512
 for q,d in selection.items():
  s=(P/(q+'_candidate_context.txt')).read_text();assert sha(s)==d['candidate_context_sha256'];assert set(d['selected_sources_e5']+d['selected_sources_b2'])<=set(d['candidate_source_order']);assert not d['cited_sources_absent']
 audit=json.loads((P/'GOLD_SOURCE_AVAILABILITY_AUDIT.json').read_text());assert audit['questions']['q009']['full_missing']==['patterson2021'];assert audit['summary']['candidate_missing']['missing']==1
def test_unpaired_controls_are_frozen_and_balanced():
 controls=json.loads((P/'UNPAIRED_CONTROL_PREREGISTRATION.json').read_text())['items'];rows=[json.loads(x) for x in gzip.open(P/'PLANNED_REQUEST_BODIES.jsonl.gz','rt') if '"arm": "unpaired"' in x];by={x['control_id']:x for x in controls};assert len(by)==len(rows)==16
 assert sorted(x['expected_answer'] for x in controls if x['quote_options'])==['A','A','B','B']
 for r in rows:
  c=by[r['control_id']];text=r['request']['messages'][1]['content']; assert c['question'] in text and c['passage'] in text and sha(c['passage'])==c['passage_sha256'];assert 'expected_answer' not in text and 'pair_id' not in text
  if c['quote_options']:
   assert 'A: '+c['quote_options']['A'] in text and 'B: '+c['quote_options']['B'] in text
