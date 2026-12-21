import json,sys
from pathlib import Path
O=Path(__file__).parent;R=O.parents[3];sys.path[:0]=[str(R),str(R/'outputs/research/qwen_three_arm_staged_20261129')]
from run_experiment import decision

def test_early_stop_and_representative():
 assert decision(['30','30','30'])=={'complete':True,'used':3,'selected_index':0}
 assert decision(['[117,129]','119.5','[117,129]'])['complete'] is False
 assert decision(['[117,129]','119.5','[117,129]','[117,129]'])=={'complete':True,'used':4,'selected_index':0}
 assert decision(['a','b','c','d','e'])=={'complete':True,'used':5,'selected_index':0}

def test_actual_q025_reuses_A_and_does_not_count_later():
 x=json.load(open(O/'MIXED_E5_RESULTS.json'));r=x['questions']['q025'];assert [(z['arm'],z['replicate']) for z in r['mixed_consumed']]==[('A',1),('C',1),('A',2)];assert r['selected']['arm']=='A' and r['selected']['f1']==1 and r['historical_C']['selected']['f1']==2/3;assert x['aggregate']['AC']['responses_consumed']==14
