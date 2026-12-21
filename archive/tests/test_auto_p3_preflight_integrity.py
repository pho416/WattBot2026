from decimal import Decimal
from repro.m1_scn.audit_auto_p3_preflight_integrity import audit


def test_frozen_hashes_and_16k_scope():
    result=audit()
    assert result['request_hash_mismatches']==[]
    assert result['paid_calls']==0


def test_partial_passage_authentication_is_a_blocker():
    result=audit()
    assert result['status']=='BLOCKED_NO_PAID_CALLS'
    assert {(x['qid'],x['option_id']) for x in result['replacement_options_with_unauthenticated_operand']}=={('q004','opt_D'),('q029','opt_C'),('q029','opt_D')}
    assert result['semantic_support_verified'] is False


def test_e5_merge_and_signature_collision_are_exposed():
    result=audit()
    assert [(x['qid'],x['option_id']) for x in result['e5_merged_with_different_candidate']]==[('q009','opt_F')]
    assert result['synthetic_value_expression_assumption_collision'] is True
    assert len(result['answer_unit_blank'])==8


def test_budget_peak_is_sequential_not_sum_of_reservations():
    b=audit()['budget']
    assert Decimal(b['estimated_sequential_peak'])==Decimal('.181687028')
    assert Decimal(b['sum_all_conditional_reservations'])==Decimal('.367525888')
    assert Decimal(b['estimated_sequential_peak'])<Decimal(b['cap'])


def test_unverified_dispatcher_is_disabled_before_any_network():
    import pytest
    from repro.m1_scn.run_auto_p3_pilot import main
    with pytest.raises(RuntimeError,match='dispatch disabled'):
        main()
