"""Synthetic checks of the contrastive verifier prototype (no real questions, no gold)."""
import json
from repro.cp_runtime.contrastive_verifier import verify
from repro.stage15.stage15_runner import parse_native_answer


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
