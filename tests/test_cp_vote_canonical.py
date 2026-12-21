import pytest
from wattbot.grounding.exact_vote import select_exact_adaptive_e5


def sample(value,ref):return {'parsed':{'answer_value':value,'ref_id':[ref]},'raw':ref}


def test_exact_stopping_preserves_first_intact_response():
    seq=[sample('2.9','first'),sample('2.907','second'),sample('2.9','third'),sample('2.9','fourth'),sample('2.907','unused')]
    result=select_exact_adaptive_e5(seq)
    assert result['reason']=='three_exact_votes' and result['used']==4 and result['selected_index']==0
    assert result['selected'] is seq[0] and result['selected']['parsed']['ref_id']==['first']


def test_incomplete_and_fallback():
    seq=[sample(str(i),'doc') for i in range(5)]
    assert select_exact_adaptive_e5(seq[:3])['status']=='needs_more'
    result=select_exact_adaptive_e5(seq)
    assert result['reason']=='fallback_first' and result['selected'] is seq[0]


def test_invalid_sample_fails_closed():
    with pytest.raises(ValueError):select_exact_adaptive_e5([{'parsed':{'answer_value':None}}])


def test_saved_exposed_baseline_selection_parity():
    import json
    from pathlib import Path
    p=Path('outputs/research')
    data=json.loads((p/'cp_full60_stability_prep_20261128/STABILITY_59_F1_RESULTS.json').read_text())
    reference=json.loads((p/'e5_aggregation_audit_20261129/E5_BASELINE_REPRODUCTION.json').read_text())
    protected=set(json.loads((p/'stage18_preflight/stage18_0_20261127/STAGE18_HOLDOUT_ACCOUNTING.json').read_text())['strictest_all_time_repository_audit_of_41_remaining']['strict_zero_touch_remaining_ids'])
    questions=data['questions'];assert len(questions)==59 and len(protected)==15 and not {q['question_id'] for q in questions}&protected
    expected={z['question_id']:z for z in reference['actual_prefixes']}
    for question in questions:
        r=select_exact_adaptive_e5(question['samples']);pfx=expected[question['question_id']]
        assert r['selected_index']+1==pfx['selected_index'] and r['used']==len(pfx['consumed_indices'])
