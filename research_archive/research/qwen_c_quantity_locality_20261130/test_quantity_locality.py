import gzip,json,sys
from pathlib import Path
R=Path(__file__).resolve().parents[3];O=Path(__file__).parent;sys.path[:0]=[str(R),str(O),str(R/'outputs/research/qwen_continuous_signal_audit_20261129')]
from quantity_locality import ordering,extract
from offline_policy import _parse_main
from wattbot.common import digest

def test_explicit_two_occurrence_relation():
 b='[ref_id=x] Model reports 120 MWh per 20 households\n---'; block=[b,'[ref_id=z] different unrelated context\n---',b];order,groups,amb=ordering('What is the Model output?',block,[0,1,2]);assert order==[0,2,1] and len(groups)==1;assert {x['dimension'] for x in groups[0]['quantities']}=={'energy','household_count'}

def test_no_unit_only_or_scope_conflation_or_transitive_group():
 a='[ref_id=a] Model reports 30 percent of capacity\n---';b='[ref_id=b] Model reports 30 percent of PPAs\n---';assert not extract('What is the Model output?',a) and not extract('What is the Model output?',b)
 line='Model reports 120 MWh per 20 households';blocks=[f'[ref_id=x] {line}\n---']*3;assert ordering('What is the Model output?',blocks,[0,1,2])[1]==[]

def test_saved_noops_and_fail_closed():
 x=json.load(open(O/'OFFLINE_RESULTS.json'));rows={r['question_id']:r for r in map(json.loads,gzip.open(O/'C_QL_REQUESTS.jsonl.gz','rt'))};assert len(rows)==6 and x['q150']['status']=='fail_closed'
 for q,r in rows.items():
  assert x[q]['equals_C'] and digest(r['request'])==x[q]['C_canonical'] and not x[q]['groups'];_parse_main(r['request']['messages'][1]['content'])
