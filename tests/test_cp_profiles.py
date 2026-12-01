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


def test_settlement_releases_reservation_before_next_call(tmp_path):
    # Each call reserves ~USD 0.038-0.042 (full context). Cap 0.06 (minus the 0.0088 floor) admits one reservation at a time, so a candidate_v2 case
    # (P0 + M1 samples + optional Layer 2) only completes if each settled reservation is replaced by its tiny actual cost.
    log = []
    run = CPProfileRun(out_dir=tmp_path, cap=Decimal('.06'), transport=transport_factory(log), existing_reservation=Decimal('.008842312'))
    rec = run.run_profile_case(ROW, profile='candidate_v2', build_cp_request=builder, metadata_index=META)
    entries = run.ledger._read()['entries']
    assert len(entries) == len(log) >= 3 and all(e['status'] == 'completed' for e in entries)
    assert all(Decimal(e['reserved_usd']) > Decimal('.037') for e in entries)
    s = run.ledger.summary()
    assert Decimal(s['total_committed_usd']) == Decimal('0.0000012345') * len(entries) and Decimal(s['unresolved_reservations_usd']) == 0


def test_unsettled_call_blocks_next_and_cap_still_enforced(tmp_path):
    n = []
    def send(body):
        n.append(body)
        if len(n) == 1:
            return resp('["model name"]')
        raise TimeoutError()
    run = CPProfileRun(out_dir=tmp_path, cap=Decimal('.05'), transport=send)
    with pytest.raises(TimeoutError):
        run.run_profile_case(ROW, profile='frozen_cp', build_cp_request=builder, metadata_index=META)
    assert run.ledger._read()['entries'][-1]['status'] == 'uncertain'
    with pytest.raises(RuntimeError, match='planner dispatch failed'):
        run.run_profile_case(ROW, profile='frozen_cp', build_cp_request=builder, metadata_index=META)
    assert len(n) == 2


def test_p1_queries_reach_guarded_repair_and_default_is_none(tmp_path, monkeypatch):
    import repro.cp_runtime.profiles as prof
    seen = []
    real = prof.resolve_prv_planner_queries
    def spy(**kw):
        seen.append(kw.get('p1_cache_by_q'))
        return real(**kw)
    monkeypatch.setattr(prof, 'resolve_prv_planner_queries', spy)
    p1 = {'synthetic': ['saved p1 query']}
    run = CPProfileRun(out_dir=tmp_path / 'a', cap=Decimal('.2'), transport=transport_factory([]))
    run.run_profile_case(ROW, profile='frozen_cp', build_cp_request=builder, metadata_index=META, p1_queries_by_q=p1)
    run2 = CPProfileRun(out_dir=tmp_path / 'b', cap=Decimal('.2'), transport=transport_factory([]))
    run2.run_profile_case(ROW, profile='frozen_cp', build_cp_request=builder, metadata_index=META)
    assert seen == [p1, None]


def test_planner_preset_default_is_historical_p0_and_p1_is_explicit(tmp_path):
    base_log, chal_log = [], []
    a = CPProfileRun(out_dir=tmp_path / 'a', cap=Decimal('.2'), transport=transport_factory(base_log))
    ra = a.run_profile_case(ROW, profile='frozen_cp', build_cp_request=builder, metadata_index=META)
    b = CPProfileRun(out_dir=tmp_path / 'b', cap=Decimal('.2'), transport=transport_factory(chal_log))
    rb = b.run_profile_case(ROW, profile='frozen_cp', build_cp_request=builder, metadata_index=META, planner_preset='P1', config_fingerprint='fp')
    assert 'reasoning' not in base_log[0] and base_log[0]['max_tokens'] == 256 and base_log[0]['temperature'] == 0.0 and ra['planner_preset'] == 'P0'
    assert chal_log[0]['reasoning'] == {'enabled': False} and chal_log[0]['max_tokens'] == 256 and rb['planner_preset'] == 'P1' and rb['config_fingerprint'] == 'fp'
    with pytest.raises(ValueError, match='different planner preset'):
        b.run_profile_case(ROW, profile='frozen_cp', build_cp_request=builder, metadata_index=META, planner_preset='P0')
    with pytest.raises(ValueError, match='undocumented planner preset'):
        a.run_profile_case(ROW, profile='frozen_cp', build_cp_request=builder, metadata_index=META, planner_preset='P2')
