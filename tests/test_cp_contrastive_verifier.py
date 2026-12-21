"""Synthetic checks of the contrastive verifier prototype (no real questions, no gold)."""
import json
from wattbot.grounding.contrastive_verifier import verify
from wattbot.generation.native_answer import parse_native_answer


def request(question, unit, context):
    user = (f'Additional info (JSON): {{"answer_unit": "{unit}"}}\n\nQuestion: {question}\n\nContext:\n{context}'
            '\n\nReturn STRICT JSON with keys explanation, answer, answer_value, ref_id.\n\nJSON Answer:')
    return {'messages': [{'role': 'system', 'content': 'S'}, {'role': 'user', 'content': user}]}


def raw(value, expl, refs):
    return json.dumps({'explanation': expl, 'answer': value, 'answer_value': value, 'ref_id': refs})


CTX = ('[ref_id=srcA] Task energy spans a wide spectrum, with image synthesis at the highest end of the range (0.05-4.1 kWh for 1,000 queries).\n'
       '[ref_id=srcA] Table 3. image synthesis 4.137 2.20 mean energy per 1,000 queries.\n')


def test_endpoint_requested_and_printed_endpoint_available_is_corrected():
    q = 'What is the energy, in kWh per 1,000 queries, at the very top of the range reported across tasks?'
    r = verify(request(q, 'kWh', CTX), raw('4.137', 'Table 3 reports 4.137 kWh per 1,000 queries for image synthesis.', ['srcA']), q, 'kWh', parse_native_answer=parse_native_answer)
    assert r['decision'] == 'CORRECT' and r['new_answer_value'] == '4.1' and r['diagnosis']['mismatch'] == ['endpoint']
    assert r['replacement_evidence']['source_id'] == 'srcA' and len(r['replacement_evidence']['sha256']) == 64


def test_mean_requested_keeps_the_table_mean():
    q = 'What is the mean energy, in kWh, for 1,000 image synthesis queries?'
    r = verify(request(q, 'kWh', CTX), raw('4.137', 'Table 3 reports 4.137 kWh per 1,000 queries for image synthesis.', ['srcA']), q, 'kWh', parse_native_answer=parse_native_answer)
    assert r['decision'] == 'KEEP'


CTX2 = ('[ref_id=srcB] Excluding hydropower, the national average water use of power plants is as high as 2.0 L/kWh.\n'
        '[ref_id=srcC] The national average water use of power plants is estimated at about 3.5 L/kWh, which is lower than 5.0 L/kWh reported by [3].\n'
        '[ref_id=srcD] Each facility reports a water use effectiveness of 0.25 L/kWh.\n')


def test_excluded_bounded_operand_replaced_by_unique_compatible_value_and_recomputed():
    q = 'Using the national average water use of power plants and the facility water use effectiveness, how many times larger is the former?'
    r = verify(request(q, 'multiplier', CTX2), raw('8', 'National average water use is as high as 2.0 L/kWh and WUE is 0.25 L/kWh. Dividing 2.0 by 0.25 gives 8.', ['srcB', 'srcD']), q, 'multiplier', parse_native_answer=parse_native_answer)
    assert r['decision'] == 'CORRECT' and set(r['diagnosis']['mismatch']) == {'bound', 'exclusion'}
    assert r['replacement_evidence']['source_id'] == 'srcC' and r['new_answer_value'] == '14.0'   # 5.0 is a comparative quote, not a candidate


def test_mismatch_without_replacement_is_unresolved_and_never_changes_the_answer():
    ctx = CTX2.split('\n')[0] + '\n' + CTX2.split('\n')[2] + '\n'
    q = 'Using the national average water use of power plants and the facility water use effectiveness, how many times larger is the former?'
    r = verify(request(q, 'multiplier', ctx), raw('8', 'National average water use is as high as 2.0 L/kWh and WUE is 0.25 L/kWh. Dividing 2.0 by 0.25 gives 8.', ['srcB', 'srcD']), q, 'multiplier', parse_native_answer=parse_native_answer)
    assert r['decision'] == 'UNRESOLVED' and 'new_answer_value' not in r


from wattbot.grounding.contrastive_verifier import _parallel_roles, _group

Q3 = 'Using the national average water consumption of power plants and the facility water use effectiveness, how many times larger is the former?'
BAD = raw('8', 'National average water consumption is as high as 2.0 L/kWh and WUE is 0.25 L/kWh. Dividing 2.0 by 0.25 gives 8.', ['srcB', 'srcD'])
HEAD = ('[ref_id=srcB] Excluding hydropower, the national average water consumption of power plants is as high as 2.0 L/kWh.\n'
        '[ref_id=srcD] Each facility reports a water use effectiveness of 0.25 L/kWh.\n')


def test_respectively_alignment_both_patterns():
    s1 = 'The national average water withdrawal and consumption are estimated at about 40.1 L/kWh [2] and 3.4 L/kWh [3], respectively.'
    s2 = 'We use the national average water withdrawal intensity factor 40.12 L/kWh [2], and water consumption intensity factor 3.42 L/kWh [3], respectively.'
    assert sorted(_parallel_roles(s1, 'l/kwh').values()) == ['consumption', 'withdrawal']
    assert sorted(_parallel_roles(s2, 'l/kwh').values()) == ['consumption', 'withdrawal']
    assert _parallel_roles('The value is 3.4 L/kWh and 40.1 L/kWh.', 'l/kwh') is None


def test_ambiguous_alignment_is_not_bound():
    s = 'Withdrawal factor was 40.1 L/kWh [2], and the factor was 3.4 L/kWh [3], respectively.'
    assert _parallel_roles(s, 'l/kwh') == {}          # shared suffix leaves no distinct heads: never bound


def test_withdrawal_not_confused_with_consumption_and_precision_compatible_values_merge():
    ctx = HEAD + ('[ref_id=srcC] The national average water withdrawal and consumption of power plants are estimated at about 40.1 L/kWh [2] and 3.4 L/kWh [3], respectively.\n'
                  '[ref_id=srcC] We use the national average power plant water withdrawal intensity factor 40.12 L/kWh [2], and power plant water consumption intensity factor 3.42 L/kWh [3], respectively.\n')
    r = verify(request(Q3, 'multiplier', ctx), BAD, Q3, 'multiplier', parse_native_answer=parse_native_answer)
    assert r['decision'] == 'CORRECT' and r['replacement_evidence']['printed'] == '3.42' and r['new_answer_value'] == '13.7'
    assert len(r['measurement_groups']) == 1 and {g[0] for g in r['measurement_groups'][0]} == {'3.4', '3.42'}


def test_genuinely_different_compatible_measurements_stay_unresolved():
    ctx = HEAD + ('[ref_id=srcC] The national average water consumption of power plants is estimated at about 3.4 L/kWh.\n'
                  '[ref_id=srcE] Another survey puts the national average water consumption of power plants at 4.6 L/kWh.\n')
    r = verify(request(Q3, 'multiplier', ctx), BAD, Q3, 'multiplier', parse_native_answer=parse_native_answer)
    assert r['decision'] == 'UNRESOLVED' and len(r['measurement_groups']) == 2


def test_numeric_closeness_alone_never_merges_different_statistical_roles():
    a = {'value': 2.9, 'printed': '2.9', 'key': (('range_endpoint',), 'role')}
    b = {'value': 2.907, 'printed': '2.907', 'key': ((False, False, False, True), 'role')}
    c = {'value': 2.9, 'printed': '2.9', 'key': ((False, False, False, True), 'role')}
    assert len(_group([a, b])) == 2            # endpoint vs table mean: distinct even though 2.907 rounds to 2.9
    assert len(_group([b, c])) == 1            # same role and signature, rounding-consistent: one measurement
    d = {'value': 2.95, 'printed': '2.95', 'key': ((False, False, False, True), 'role')}
    assert len(_group([b, d])) == 2            # close but not rounding-consistent
