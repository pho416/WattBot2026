import hashlib,json
from pathlib import Path
O=Path(__file__).parent

def test_frozen_cohort_and_label_separation():
 s=json.load(open(O/'FROZEN_MODEL_INPUTS.json'));assert s['cohort']==['q009','q029','q025','q004','q052','q183','q176'];assert len(s['tasks'])==51
 for x in s['tasks']:assert set(x)=={'id','formulation','question','documents'} and all('relation' not in y for y in x['documents'])

def test_measurements_and_bound():
 rows=[json.loads(x) for x in open(O/'LOCAL_SCORES.jsonl')];assert len(rows)==51 and len({r['id'] for r in rows})==51;assert all(r['status']=='ok' and not r['truncated'] for r in rows);assert sum(r['inference_seconds'] for r in rows)<1800

def test_pointwise_and_gate():
 d=json.load(open(O/'PHASE1_RESULTS.json'));assert (d['generic_wins'],d['requirement_conditioned_wins'],d['joint_complete_gt_comparison_both_orders'])==(5,6,6);assert d['phase2'].startswith('NOT RUN') and d['localization']['B_main_occurrences_scored']==12
