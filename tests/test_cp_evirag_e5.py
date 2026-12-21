import json
from wattbot.grounding import strategy_vote as ev

REQ = {'model': 'm', 'messages': [{'role': 'system', 'content': 'S'}, {'role': 'user', 'content': '[ref_id=dodge2022] text\n\nReturn STRICT JSON'}]}


def _run(answers):
    seen = []
    def dispatch(body):
        seen.append(body['messages'][0]['content'])
        a = answers[len(seen) - 1]
        return {'choices': [{'finish_reason': 'stop', 'message': {'content': json.dumps({'answer_value': a, 'ref_id': ['dodge2022'], 'explanation': 'e'})}}]}
    parse = lambda raw, q, u, deterministic_v2=True: json.loads(raw)
    ground = lambda p, visible_refs, metadata_index: (p, {})
    out = ev.run_evirag_answer_stage(REQ, 'How much?', 'kWh', metadata_index={}, dispatch=dispatch, parse_native_answer=parse,
                                     validate_and_ground_citations=ground, serialize=lambda g: g)
    return out, seen


def test_strategies_differ_only_by_system_addendum_and_stop_on_agreement():
    out, seen = _run(['5', '5', '9'])
    assert len(seen) == 2 and out['output']['answer_value'] == '5'              # quorum 2 reached after two calls
    assert ev.EVIDENCE_CENTRIC in seen[1] and ev.EVIDENCE_CENTRIC not in seen[0]


def test_majority_of_alternatives_and_fallback_to_production():
    out, seen = _run(['5', '9', '9'])
    assert len(seen) == 3 and out['output']['answer_value'] == '9' and ev.SKEPTIC in seen[2]
    out, _ = _run(['5', '9', '7'])
    assert out['output']['answer_value'] == '5' and out['selection']['decision'] in ('FALLBACK_SAMPLE_1', 'FALLBACK_PRODUCTION_SAMPLE')
