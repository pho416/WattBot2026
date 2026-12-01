import pytest
from wattbot import cp_tolerance as new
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
