import pytest
from wattbot.grounding import tolerance_vote as new
from experiments.model_probe_v1 import consensus_policy as old


def test_numeric_and_exact_tolerance_contract():
    assert new.answers_match('119.5','119.3')
    assert not new.answers_match('2.9','2.907')
    assert not new.answers_match('0','0.000001')
    assert not new.answers_match('[117,129]','119.5')
    for value in (float('nan'),float('inf'),-1,True,'0.002'):
        with pytest.raises(ValueError):new.answers_match('1','1',tol=value)


def test_complete_link_and_e5_match_experiment():
    for values in (['100','100.15','100.3'],['119.5','119.3','[117,129]','119.4'],['a','b','c','d','e']):
        samples=[{'parsed':{'answer_value':v},'raw':str(i)} for i,v in enumerate(values)]
        assert new.cluster_votes(samples)==old.cluster_votes(samples)
        assert new.select_e5_vote(samples)==old.select_e5_vote(samples)


def test_layer2_trigger_matches_grounding_contract():
    response={'answer_value':'5','ref_id':"['a', 'b']"}
    assert new.should_run_layer2_citation_lock(response)
    assert not new.should_run_layer2_citation_lock({**response,'grounding':{'status':'na_blanked','kept':[]}})
    assert not new.should_run_layer2_citation_lock(response,{'status':'ok','kept':'a,b'})
    assert not new.should_run_layer2_citation_lock({'answer_value':'is_blank','ref_id':['a','b']})


def test_59_exposed_historical_scores_match_exact_e5():
    import json
    from pathlib import Path
    from decimal import Decimal
    root=Path('outputs/research')
    data=json.loads((root/'cp_full60_stability_prep_20261128/STABILITY_59_F1_RESULTS.json').read_text())
    reference=json.loads((root/'e5_aggregation_audit_20261129/E5_BASELINE_REPRODUCTION.json').read_text())
    protected=set(json.loads((root/'stage18_preflight/stage18_0_20261127/STAGE18_HOLDOUT_ACCOUNTING.json').read_text())['strictest_all_time_repository_audit_of_41_remaining']['strict_zero_touch_remaining_ids'])
    questions=data['questions'];assert len(questions)==59 and len(protected)==15 and not {q['question_id'] for q in questions}&protected
    indices={p['question_id']:p['selected_index']-1 for p in reference['actual_prefixes']}
    outcomes=[]
    for q in questions:
        samples=q['samples']; selected=new.select_e5_vote(samples)['selected_index']
        outcomes.append(Decimal(str(samples[selected]['official_score']))-Decimal(str(samples[indices[q['question_id']]]['official_score'])))
    assert sum(d>0 for d in outcomes)==0 and sum(d==0 for d in outcomes)==59 and sum(d<0 for d in outcomes)==0
