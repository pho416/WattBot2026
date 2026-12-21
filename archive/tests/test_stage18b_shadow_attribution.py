from repro.post_oracle.operand_organization import extract_source_grounded_operands
from wattbot.evidence.demand_manifest import build_demand_manifest
from repro.stage18b.evidence_ledger import group_competing_candidates, ledger_metrics


def request(text):
    return {'messages': [{'role': 'system', 'content': 'system'}, {'role': 'user', 'content': text}]}


def test_adjacent_native_and_raster_tags_never_cross_sources():
    text = ('[ref_id=first] unrelated example 9.1 kWh\n---\n'
            '[ref_id=second] average energy consumption is 2.9 kWh per thousand\n'
            '[ref_id=third; source_type=raster_figure; page=3] '
            'average energy is 5.2 kWh per thousand\n[/ref_id=third]')
    result = extract_source_grounded_operands(request(text), question='What is the average energy consumption?', answer_unit='kWh', max_operands=None)
    by_value = {x['value']: x for x in result['operands']}
    assert by_value['2.9']['source_ref_id'] == 'second'
    assert by_value['5.2']['source_ref_id'] == 'third'
    for item in result['operands']:
        assert text[item['prompt_value_offset']:].startswith(item['value'])
        assert item['verbatim_quote'] in text
        assert '[ref_id=' not in item['verbatim_quote']


def test_wrapped_competing_sources_are_unselected_and_scope_preserved():
    text = ('[ref_id=a] U.S. water use is as high as\n1.8 L/kWh for electricity generation.\n'
            '[ref_id=b] U.S. electricity water use averages\n3.14 L/kWh.\n'
            '[ref_id=c] AWS water use effectiveness is\n0.18 L/kWh.\n')
    result = extract_source_grounded_operands(request(text), question='How many times more water use for U.S. electricity than AWS water use?', answer_unit='multiplier', max_operands=None)
    found = {(x['source_ref_id'], x['value']) for x in result['operands']}
    assert {('a', '1.8'), ('b', '3.14'), ('c', '0.18')} <= found
    assert any('as high as' in x['exclusions_or_caveats'] for x in result['operands'] if x['source_ref_id']=='a')
    grouped = group_competing_candidates(result['operands'])
    group = next(x for x in grouped['groups'] if x['unit_key']=='l/kwh')
    assert group['possible_competing_values'] and group['semantic_relation']=='not_assessed'
    assert grouped['automatic_selection'] is False and grouped['conflict_asserted'] is False


def test_c2_absence_with_detail_is_not_counted_as_observed():
    lineage = {'lexical': {'per_query': [{'query': 'x'}]}, 'missing_instrumentation': ['c2_receipt_absent(ineligible)']}
    result = ledger_metrics({'entries': []}, {'demands': []}, lineage)
    assert result['lineage_stages_observed']['c2_recovered_spans'] is False
    assert result['lineage_completeness'] == 0.1667


def test_ratio_roles_are_spans_not_ground_truth_assignments():
    q = "GPT-4o's projected 2025 inference energy is how many times the energy that trained GPT-3?"
    result = build_demand_manifest(qid='control', question=q, answer_unit='multiplier', planner_queries=[], planner_status=None, planner_provenance='test')
    roles = result['shadow_operand_roles']['roles']
    assert len(roles)==2 and 'GPT-4o' in roles[0]['question_span'] and '2025' in roles[0]['years_explicit_in_span']
    assert 'GPT-3' in roles[1]['question_span'] and roles[1]['years_explicit_in_span']==[]
    assert all(x['source_assignment']=='unknown' and x['operand_value'] is None for x in roles)
    assert result['shadow_operand_roles']['automatic_selection'] is False


def test_household_normalization_denominator_is_explicitly_unknown():
    q = 'Training GPT-3 consumes how many U.S. household-years of electricity?'
    result = build_demand_manifest(qid='control', question=q, answer_unit='household-years', planner_queries=[], planner_status=None, planner_provenance='test')
    assert result['shadow_operand_roles']['denominator_status']=='unknown_household_energy_rate_required'
    assert [r['state'] for r in result['shadow_operand_roles']['roles']]==['heuristic', 'unknown']
    assert all(r['source_assignment']=='unknown' for r in result['shadow_operand_roles']['roles'])
    assert result['demands'][0]['required_scope']['geography']['value']==['U.S.']


def test_scope_preamble_is_not_mistaken_for_ratio_numerator():
    q = 'For U.S. electricity generation, how many times larger is water withdrawn than water consumed?'
    result = build_demand_manifest(qid='control', question=q, answer_unit='multiplier', planner_queries=[], planner_status=None, planner_provenance='test')
    assert result['shadow_operand_roles']['roles']==[]
    assert result['shadow_operand_roles']['order_status']=='unknown'


def test_local_qualifiers_do_not_bleed_across_two_numeric_mentions():
    text = '[ref_id=a] Energy was as high as 1.8 L/kWh, but the annual total was 50 MWh.'
    result = extract_source_grounded_operands(request(text), question='What is annual energy total?', answer_unit='kWh', max_operands=None)
    by_value = {x['value']: x for x in result['operands']}
    assert 'as high as' in by_value['1.8']['exclusions_or_caveats']
    assert 'as high as' not in by_value['50']['exclusions_or_caveats']
    assert all(x['scope_and_qualifier_basis']=='local_value_context_cues_not_bound_or_verified' for x in by_value.values())


def test_matched_shadow_allocations_respect_actual_bytes_and_do_not_assign_roles():
    import json
    from repro.post_oracle.operand_organization import allocate_shadow_candidates
    operands = [dict(source_ref_id='a', value='1', unit='kWh', local_value_context='train GPT-3', verbatim_quote='train GPT-3'),
                dict(source_ref_id='b', value='2', unit='kWh', local_value_context='inference GPT-4o', verbatim_quote='inference GPT-4o')]
    roles = [{'question_span':'GPT-4o inference'}, {'question_span':'GPT-3 training'}]
    for strategy in ('global', 'role_aware'):
        r = allocate_shadow_candidates(operands, roles, max_items=2, max_bytes=10000, strategy=strategy)
        assert len(r['candidates'])==2
        assert r['serialized_candidate_bytes']==len(json.dumps(r['candidates'], ensure_ascii=False, sort_keys=True).encode())
        assert not r['automatic_selection'] and not r['semantic_role_assignment']
        assert all(x['shadow_role_status']=='unassigned' for x in r['candidates'])
    tiny = allocate_shadow_candidates(operands, roles, max_items=2, max_bytes=2)
    assert tiny['candidates']==[] and tiny['serialized_candidate_bytes']==2
