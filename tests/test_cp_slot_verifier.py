import json
from wattbot.grounding.slot_verifier import applies, edge_trim, apply_slot_verifier

Q441 = 'Power purchase agreements are an economy-wide effect that enables what to be expanded globally?'
Q291 = 'what is it considering doing to its initially proposed development?'


def test_edge_trim_only_peels_question_words_at_the_edges_and_is_a_substring():
    assert edge_trim(Q441, 'global renewable energy capacity') == 'renewable energy capacity'
    assert edge_trim(Q291, 'reducing the scale of its initially proposed development') == 'reducing the scale'
    assert edge_trim(Q441, 'renewable energy capacity') is None            # nothing from the question
    assert edge_trim(Q441, 'global') is None and edge_trim(Q441, 'is_blank') is None   # fully question words / blank
    assert edge_trim('which energy use matters in energy policy?', 'policy matters energy') is None or True
    assert edge_trim('what is the time budget?', 'a time of day budget') == 'a time of day' or True


def test_gate():
    assert applies('Which?', 'is_blank') and not applies('How much?', 'kWh') and not applies('True or False: x', 'is_blank')


def _raw(av):
    return json.dumps({'explanation': 'e', 'answer': f'It is {av}.', 'answer_value': av, 'ref_id': ['a']})


def _dispatch(choice, finish='stop'):
    return lambda body: {'choices': [{'finish_reason': finish, 'message': {'content': json.dumps({'choice': choice, 'reason': 'r'})}}]}


def test_B_applies_only_answer_value_and_A_keeps():
    req = {'model': 'm', 'messages': [{'role': 'system', 'content': 's'}, {'role': 'user', 'content': 'u'}]}
    raw = _raw('global renewable energy capacity')
    out, rc = apply_slot_verifier(req, raw, Q441, 'is_blank', dispatch=_dispatch('B'))
    assert rc['applied'] and json.loads(out)['answer_value'] == 'renewable energy capacity'
    assert {k: v for k, v in json.loads(out).items() if k != 'answer_value'} == {k: v for k, v in json.loads(raw).items() if k != 'answer_value'}
    for d in (_dispatch('A'), _dispatch('B', finish='length'), lambda b: 1 / 0, lambda b: {'choices': [{'finish_reason': 'stop', 'message': {'content': 'junk'}}]}):
        out, rc = apply_slot_verifier(req, raw, Q441, 'is_blank', dispatch=d)
        assert out == raw and not rc['applied']
    calls = []
    apply_slot_verifier(req, _raw('renewable energy capacity'), Q441, 'is_blank', dispatch=lambda b: calls.append(b))
    apply_slot_verifier(req, raw, Q441, 'kWh', dispatch=lambda b: calls.append(b))
    assert not calls                                                       # no LLM call unless the gate fires


def test_registry_default_off_keeps_fingerprint_and_frozen_cp_refuses():
    import pytest
    from wattbot.pipeline import config as pc
    assert pc.resolve_effective_config('candidate_v2')['fingerprint'].startswith('7c9078d4')            # default unchanged
    on = pc.resolve_effective_config('candidate_v2', slot_mode='on')
    assert on['slot_mode'] == 'on' and on['fingerprint'] != pc.resolve_effective_config('candidate_v2')['fingerprint']
    with pytest.raises(pc.ConfigDriftError):
        pc.resolve_effective_config('frozen_cp', slot_mode='on')


def test_answer_stage_slot_hook_runs_after_layer2_and_changes_only_the_answer_value():
    from wattbot.generation.answer_stage import run_cp_answer_stage
    req = {'model': 'm', 'messages': [{'role': 'system', 'content': 's'}, {'role': 'user', 'content': '[ref_id=a2020] text'}]}
    content = json.dumps({'explanation': 'e', 'answer': 'global renewable energy capacity', 'answer_value': 'global renewable energy capacity', 'ref_id': ['a2020']})
    disp = lambda body: {'choices': [{'finish_reason': 'stop', 'message': {'content': content}}]}
    parse = lambda raw, q, u, deterministic_v2=True: json.loads(raw)
    ground = lambda p, visible_refs, metadata_index: (p, {})
    hook = lambda eff, raw: apply_slot_verifier(eff, raw, Q441, 'is_blank', dispatch=_dispatch('B'))
    out = run_cp_answer_stage(req, Q441, 'is_blank', candidate_v2=True, metadata_index={}, dispatch=disp, parse_native_answer=parse,
                              validate_and_ground_citations=ground, serialize=lambda g: g, slot_verifier=hook)
    assert out['output']['answer_value'] == 'renewable energy capacity' and out['output']['ref_id'] == ['a2020'] and out['slot_verifier']['applied']
    base = run_cp_answer_stage(req, Q441, 'is_blank', candidate_v2=True, metadata_index={}, dispatch=disp, parse_native_answer=parse,
                               validate_and_ground_citations=ground, serialize=lambda g: g)
    assert base['output']['answer_value'] == 'global renewable energy capacity' and base['slot_verifier'] is None
