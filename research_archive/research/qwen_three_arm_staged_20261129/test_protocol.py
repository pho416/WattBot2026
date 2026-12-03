import collections,gzip,json
from pathlib import Path
import run_experiment as r
from repro.m1_scn.replay_adaptive_e5 import _replay_policy

def test_freeze_and_prior():
 m,rows=r.frozen();assert len(rows)==12 and len(m['stage1_schedule'])==36 and r.prior()==r.PRIOR
 assert all([(e['question_id'],e['arm'],e['replicate']) for e in m['stage1_schedule']].count((q,a,k))==1 for q in m['cohort'] for a in 'ABC' for k in (1,2,3))
def test_adaptive_matches_frozen_295():
 p=Path(__file__).resolve().parents[3]/'outputs/research/cp_full60_stability_prep_20261128/STABILITY_59_F1_RESULTS.json';d=json.load(open(p));total=0
 for q in d['questions']:
  ss=q['samples'];z=r.decision([s['parsed']['answer_value'] for s in ss]);f=_replay_policy(ss,policy_name='exact_e5_early_stop_3votes');assert z['used']==f['samples_used'] and ss[z['selected_index']]['parsed']['answer_value']==f['answer'] and ss[z['selected_index']]['parsed']['ref_id']==f['refs'];total+=z['used']
 assert total==189

def test_first_three_and_continuation():
 assert r.decision(['a','a','a'])=={'complete':True,'used':3,'selected_index':0}
 assert not r.decision(['a','b','a'])['complete']
 assert r.decision(['a','b','b','b'])=={'complete':True,'used':4,'selected_index':1}
 assert r.decision(['a','b','c','d','e'])=={'complete':True,'used':5,'selected_index':0}

def test_cap_budget_stop():
 assert r.PRIOR+r.RES<r.CAP and r.PRIOR+36*r.RES>r.CAP
