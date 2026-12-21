import gzip,hashlib,json,sys
from pathlib import Path
R=Path(__file__).resolve().parents[3];O=Path(__file__).parent;sys.path[:0]=[str(R),str(O),str(R/'outputs/research/qwen_continuous_signal_audit_20261129')]
from run_policy import build_runs,sort_runs
from offline_policy import _parse_main
from wattbot.common import digest
import pytest

def test_contiguity_and_c_priority():
 b=['[ref_id=a] x','[ref_id=a] y','[ref_id=b] z','[ref_id=a] t'];r=build_runs(b);assert [z['indices'] for z in r]==[[0,1],[2],[3]];assert sort_runs(r,[3,1,2,0])[0]==[3,0,1,2]

def test_structural_conflicts_fail_closed():
 b=['[ref_id=a] x','[ref_id=b] y'];
 with pytest.raises(ValueError):build_runs(b,atomic_groups=[[0,1]])
 with pytest.raises(ValueError):build_runs(b,protected=[0])

def test_saved_requests_and_q150():
 x=json.load(open(O/'RUN_RESULTS.json'));rows={r['question_id']:r for r in map(json.loads,gzip.open(O/'C_RUN_REQUESTS.jsonl.gz','rt'))};assert len(rows)==6 and x['q150']['status']=='fail_closed'
 for q,r in rows.items():
  b=r['request'];assert digest(b)==r['canonical_sha256']==x[q]['RUN_canonical'];assert hashlib.sha256(json.dumps(b,ensure_ascii=False).encode()).hexdigest()==r['wire_sha256'];_parse_main(b['messages'][1]['content'])
  occ={v['occurrence']:v for v in x[q]['occurrences']}
  for run in x[q]['runs']:
   positions=[occ[i]['RUN'] for i in range(run['start'],run['end']+1)];assert positions==list(range(positions[0],positions[0]+len(positions)))
