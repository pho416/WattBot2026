import json, re
from decimal import Decimal
from repro.cp_runtime.conditional_scope import routing
from repro.cp_runtime.mock_pipeline import MODEL
from repro.cp_runtime.profiles import CPProfileRun
from experiments.model_probe_v1.test_layer2_runner import REQ, RAW, META

ROW = {'id': 'syn', 'question': 'Which model is named?', 'answer_unit': 'name'}


def test_two_gates_use_only_unit_and_stage1_trajectory():
    assert routing('kWh', {'decision': 'FALLBACK_SAMPLE_1', 'stopped_at': 5})['eligible']
    assert routing('kWh', {'decision': 'STOP_QUORUM', 'stopped_at': 4})['eligible']
    assert not routing('kWh', {'decision': 'STOP_QUORUM', 'stopped_at': 3})['eligible']          # quorum in first 3: gate B fails
    assert not routing('is_blank', {'decision': 'FALLBACK_SAMPLE_1', 'stopped_at': 5})['eligible']  # categorical: gate A fails


def _resp(value):
    r = json.loads(RAW); r['answer_value'] = value; r['answer'] = value
    return {'model': MODEL, 'provider': 'Wafer', 'usage': {'cost': '0.000001'}, 'choices': [{'finish_reason': 'stop', 'message': {'content': json.dumps(r)}}]}


def _run(tmp_path, values, policy):
    seen = []
    it = iter(values)

    def send(body):
        seen.append(body)
        if len(seen) == 1:
            return {'model': MODEL, 'provider': 'Wafer', 'usage': {'cost': '0.000001'}, 'choices': [{'finish_reason': 'stop', 'message': {'content': '["model name"]'}}]}
        return _resp(next(it))

    def builder(q):
        req = json.loads(json.dumps(REQ)); req['model'] = MODEL; req['reasoning'] = {'enabled': True, 'effort': 'medium'}
        return req, {'visible_ref_ids': sorted(set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', req['messages'][1]['content'])))}
    run = CPProfileRun(out_dir=tmp_path, cap=Decimal('.5'), transport=send)
    return run.run_profile_case(ROW, profile='candidate_v2', build_cp_request=builder, metadata_index=META, scope_policy=policy), seen


def test_profile_runs_one_scope_v21_stage_only_when_both_gates_hold(tmp_path):
    rec, seen = _run(tmp_path / 'a', ['x', 'y', 'z', 'x', 'y'] + ['x'] * 3, 'conditional_v21')       # stage 1: no quorum -> eligible
    r = rec['scope_routing']
    assert r['eligible'] and r['final_stage'] == 'scope_v2.1' and r['stage1']['selection']['decision'].startswith('FALLBACK')
    assert sum('Evidence binding:' in b['messages'][0]['content'] for b in seen if b['messages'][0]['content'].count('Scope and citation discipline')) >= 3
    assert rec['prediction']['answer_value'] == 'x' and rec['scope_policy'] == 'conditional_v21'
    rec2, seen2 = _run(tmp_path / 'b', ['x'] * 3, 'conditional_v21')                                  # quorum in 3 -> not eligible, no second stage
    assert not rec2['scope_routing']['eligible'] and rec2['scope_routing']['final_stage'] == 'scope_v2'
    assert not any('Evidence binding:' in b['messages'][0]['content'] for b in seen2)
    rec3, seen3 = _run(tmp_path / 'c', ['x', 'y', 'z', 'x', 'y'], 'v2')                                # default policy: untouched
    assert rec3['scope_routing'] is None and not any('Evidence binding:' in b['messages'][0]['content'] for b in seen3)
