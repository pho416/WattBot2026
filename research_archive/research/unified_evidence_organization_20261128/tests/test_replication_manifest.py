import gzip,json,hashlib
from pathlib import Path
from wattbot.common import digest
P=Path('outputs/research/unified_evidence_organization_20261128');S=Path('outputs/research/cp_full60_stability_prep_20261128');D=Path('outputs/research/local_context_ablation_20261128')
def test_exact_bodies_and_counterbalanced_schedule():
 rows=list(map(json.loads,gzip.open(P/'INTERLEAVED_POSITION_REQUESTS.jsonl.gz','rt'))); schedule=json.loads((P/'INTERLEAVED_POSITION_SCHEDULE.json').read_text())['requests'];qs={'q052','q029','q183','q004'};base={r['question_id']:r['request'] for r in map(json.loads,gzip.open(S/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if r['question_id'] in qs};pos={r['question_id']:r['request'] for r in map(json.loads,gzip.open(D/'POSITION_ONLY_CANDIDATES.jsonl.gz','rt'))};by={(r['question_id'],r['arm']):r for r in rows};assert len(by)==8 and len(schedule)==24
 for (q,a),r in by.items():
  assert r['request']==(base if a=='A' else pos)[q];assert digest(r['request'])==r['canonical_sha256'];assert hashlib.sha256(json.dumps(r['request'],ensure_ascii=False).encode()).hexdigest()==r['wire_sha256'];assert r['wire_bytes']<256000
 for e in schedule:
  r=by[e['question_id'],e['arm']];assert e['canonical_sha256']==r['canonical_sha256'] and e['wire_sha256']==r['wire_sha256']
 assert {(e['question_id'],e['arm'],e['replicate']) for e in schedule}=={(q,arm,n) for q in qs for arm in ('A','P') for n in (1,2,3)}
 for i in range(0,24,2):assert schedule[i]['question_id']==schedule[i+1]['question_id'] and schedule[i]['replicate']==schedule[i+1]['replicate'] and schedule[i]['arm']!=schedule[i+1]['arm']
