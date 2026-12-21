import json
from decimal import Decimal
from pathlib import Path
O=Path(__file__).parent

def test_dedup_and_balanced_rounds():
 d=json.load(open(O/'BROAD_EVALUATION_PLAN.json'));assert len(d['logical_arm_instances'])==21 and d['unique_request_counts']=={'all':15,'existing_baseline':5,'new_distinct':10};s=d['fresh_intervention_rounds'];assert len(s)==30
 for n in (1,2,3):
  rows=[x for x in s if x['replicate']==n];assert len(rows)==10 and len({x['canonical_sha256'] for x in rows})==10 and {x['question_id'] for x in rows}==set(d['cohort'])
def test_cap_and_reuse():
 d=json.load(open(O/'BROAD_EVALUATION_PLAN.json'));b=d['budget'];assert Decimal(b['prior_committed_including_q057'])+Decimal(b['reservation_per_call'])>Decimal(b['hard_cap']);assert len(d['reuse'])==5 and all(len(r['samples'])==5 for r in d['reuse'])
