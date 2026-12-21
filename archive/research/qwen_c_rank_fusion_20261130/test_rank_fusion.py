import gzip,hashlib,json,sys
from pathlib import Path
R=Path(__file__).resolve().parents[3];O=Path(__file__).parent;sys.path[:0]=[str(R),str(R/'outputs/research/qwen_continuous_signal_audit_20261129')]
from offline_policy import _parse_main
from wattbot.common import digest

def test_fixed_rank_and_ties():
 # C order [2,1,3] creates a tie between original occurrences 1 and 2;
 # the former C ordering wins, not original ordering.
 c=[1,0,2];rank={v:i for i,v in enumerate(c)}
 assert sorted(range(3),key=lambda i:(i+rank[i],rank[i]))==[1,0,2]

def test_saved_rank_integrity():
 x=json.load(open(O/'PLACEMENT_RESULTS.json'));rows={r['question_id']:r for r in map(json.loads,gzip.open(O/'C_RF_REQUESTS.jsonl.gz','rt'))}
 assert set(rows)=={'q009','q025','q052','q176','q029','q004'} and x['q150']['status']=='fail_closed'
 for q,r in rows.items():
  z=x[q];b=r['request'];assert digest(b)==r['canonical_sha256']==z['RF_canonical'];assert hashlib.sha256(json.dumps(b,ensure_ascii=False).encode()).hexdigest()==r['wire_sha256']==z['RF_wire'];_,_,_,_,blocks,_=_parse_main(b['messages'][1]['content']);assert len(blocks)==z['n']
  oo=z['occurrences']; expected=sorted(oo,key=lambda a:(a['A']+a['C'],a['C']));assert [a['RF'] for a in expected]==list(range(1,z['n']+1))
