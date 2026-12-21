import json
from wattbot.generation.scope_prompt import answer_term_applies, make_answer_term_request, make_scope_v2_request, ANSWER_TERM_INSTRUCTIONS, SCOPE_V2_INSTRUCTIONS
from wattbot.generation.answer_stage import run_cp_answer_stage

REQ = {'model': 'm', 'messages': [{'role': 'system', 'content': 'base system'}, {'role': 'user', 'content': '[ref_id=a2020] some text'}], 'max_tokens': 100}


def test_gate_only_non_numeric_non_boolean():
    assert answer_term_applies('Which technique was used?', 'is_blank') and answer_term_applies('Which technique?', None)
    assert not answer_term_applies('How much energy?', 'kWh')
    assert not answer_term_applies('True or False: GPUs are efficient.', 'is_blank') and not answer_term_applies('  true or false: x', 'is_blank')


def test_disabled_or_closed_gate_returns_request_unchanged():
    assert make_answer_term_request(REQ, 'Which technique?', 'is_blank') == REQ
    assert make_answer_term_request(REQ, 'How much?', 'kWh', enabled=True) == REQ
    assert make_answer_term_request(REQ, 'True or False: x', 'is_blank', enabled=True) == REQ


def test_block_follows_scope_v2_changes_only_system_and_is_idempotent():
    out = make_answer_term_request(REQ, 'Which technique?', 'is_blank', enabled=True)
    sysmsg = out['messages'][0]['content']
    assert sysmsg == make_scope_v2_request(REQ, enabled=True)['messages'][0]['content'] + '\n\n' + ANSWER_TERM_INSTRUCTIONS
    assert sysmsg.index(SCOPE_V2_INSTRUCTIONS) < sysmsg.index(ANSWER_TERM_INSTRUCTIONS)
    assert out['messages'][1:] == REQ['messages'][1:] and {k: v for k, v in out.items() if k != 'messages'} == {k: v for k, v in REQ.items() if k != 'messages'}
    assert make_answer_term_request(out, 'Which technique?', 'is_blank', enabled=True) == out
    assert REQ['messages'][0]['content'] == 'base system'            # input not mutated
    assert ANSWER_TERM_INSTRUCTIONS.count('\n- ') == 2


def _stage(question, unit, answer_term):
    seen = []
    def dispatch(body):
        seen.append(body['messages'][0]['content'])
        return {'choices': [{'finish_reason': 'stop', 'message': {'content': json.dumps({'answer_value': 'x', 'ref_id': ['a2020']})}}]}
    parse = lambda raw, q, u, deterministic_v2=True: {'answer_value': 'x', 'ref_id': 'a2020'}
    ground = lambda p, visible_refs, metadata_index: (p, {})
    run_cp_answer_stage(REQ, question, unit, candidate_v2=True, metadata_index={}, dispatch=dispatch, parse_native_answer=parse,
                        validate_and_ground_citations=ground, serialize=lambda g: g, answer_term=answer_term)
    return seen


def test_answer_stage_default_off_is_baseline_and_on_applies_only_through_the_gate():
    base = _stage('Which technique?', 'is_blank', False)
    assert base and all('Answer-term fidelity' not in s for s in base)
    on = _stage('Which technique?', 'is_blank', True)
    assert all('Answer-term fidelity' in s for s in on)
    assert on[0].replace('\n\n' + ANSWER_TERM_INSTRUCTIONS, '') == base[0]
    assert all('Answer-term fidelity' not in s for s in _stage('How much?', 'kWh', True) + _stage('True or False: x', 'is_blank', True))
