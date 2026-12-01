import json
from decimal import Decimal
import pytest
from repro.cp_runtime.mock_pipeline import MODEL, PROVIDER
from repro.cp_runtime.profiles import CPProfileRun, PROFILES
from experiments.model_probe_v1.test_layer2_runner import REQ, RAW, META

ROW = {'id': 'synthetic', 'question': 'Which model is named?', 'answer_unit': 'name'}


def resp(content):
    return {'model': MODEL, 'provider': 'Wafer', 'usage': {'cost': '0.0000012345'},
            'choices': [{'finish_reason': 'stop', 'message': {'content': content}}]}


def builder(queries):
    import re
    req = json.loads(json.dumps(REQ)); req['model'] = MODEL
    req.setdefault('max_tokens', 8192); req['reasoning'] = {'enabled': True, 'effort': 'medium'}
    ids = sorted(set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', req['messages'][1]['content'])))
    return req, {'visible_ref_ids': ids}


def transport_factory(log):
    def send(body):
        log.append(body)
        if len(log) == 1:
            return resp('["model name"]')                       # P0 planner
        if body['messages'][0]['content'].startswith('You verify') or 'operations' in str(body['messages'][0]['content'])[:400]:
            return resp(json.dumps({'operations': []}))
        return resp(RAW)
    return send


@pytest.mark.parametrize('profile', ['frozen_cp', 'candidate_v2'])
def test_profile_runs_through_budgeted_dispatch(tmp_path, profile):
    log = []
    run = CPProfileRun(out_dir=tmp_path, cap=Decimal('.2'), transport=transport_factory(log))
    rec = run.run_profile_case(ROW, profile=profile, build_cp_request=builder, metadata_index=META)
    assert rec['profile'] == profile and all(b['provider'] == PROVIDER for b in log)
    entries = run.ledger._read()['entries']
    assert all(e['status'] == 'completed' for e in entries) and len(entries) == len(log)
    assert rec['sample_count'] >= 1
    if profile == 'frozen_cp':
        assert rec['layer2'] is None
    again = run.run_profile_case(ROW, profile=profile, build_cp_request=builder, metadata_index=META)
    assert again == rec and len(log) == len(entries)            # resume: no new dispatch
    other = 'candidate_v2' if profile == 'frozen_cp' else 'frozen_cp'
    with pytest.raises(ValueError, match='different profile'):
        run.run_profile_case(ROW, profile=other, build_cp_request=builder, metadata_index=META)


def test_cap_blocks_all_dispatch(tmp_path):
    calls = []
    run = CPProfileRun(out_dir=tmp_path, cap=Decimal('.04'), transport=lambda b: calls.append(b), existing_reservation=Decimal('.008842312'))
    with pytest.raises(RuntimeError):
        run.run_profile_case(ROW, profile='candidate_v2', build_cp_request=builder, metadata_index=META)
    assert not calls


def test_unknown_profile(tmp_path):
    run = CPProfileRun(out_dir=tmp_path, cap=Decimal('.2'), transport=lambda b: None)
    with pytest.raises(ValueError):
        run.run_profile_case(ROW, profile='native', build_cp_request=builder, metadata_index=META)
