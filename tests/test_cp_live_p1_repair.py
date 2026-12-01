"""Conditional live P1 repair (opt-in challenger). Mocked transport only: verifies wiring and contracts, not retrieval effectiveness."""
import json
import re
from decimal import Decimal
from pathlib import Path
import pytest
from repro.cp_runtime.mock_pipeline import MODEL
from repro.cp_runtime.profiles import CPProfileRun
from repro.cp_runtime import live_p1_repair as lp
from repro.post_oracle.prv_unified import resolve_prv_planner_queries
from repro.stage18b import planner_controls as pcn
from experiments.model_probe_v1.test_layer2_runner import REQ, RAW, META

Q = ("Which consumes more energy per query, the Zeta retrieval system or the Eta ranking system, "
     "and by how many times does one exceed the other?")
ROW = {'id': 'synthetic_unseen', 'question': Q, 'answer_unit': 'ratio'}
P0_VALID = ["zeta retrieval energy per query", "eta ranking energy per query", "zeta eta energy ratio comparison"]
P1_VALID = ["zeta retrieval system energy", "eta ranking system energy"]


def resp(content, finish='stop', cost='0.0000012345'):
    return {'model': MODEL, 'provider': 'Wafer', 'usage': {'cost': cost},
            'choices': [{'finish_reason': finish, 'message': {'content': content}}]}


def listj(x): return resp(json.dumps(x))


def run_case(tmp_path, p0, p1=None, *, mode='live_p1', row=ROW, receipts=None, cap='.2', queries_out=None, p1_raises=False):
    bodies, built = [], []

    def send(body):
        bodies.append(body)
        if body.get('reasoning') == {'enabled': False}:
            if p1_raises:
                raise TimeoutError('mock transport failure')
            return p1
        if 'reasoning' not in body and body.get('max_tokens') == 256:
            return p0
        return resp(RAW)

    def builder(queries):
        built.append(list(queries))
        req = json.loads(json.dumps(REQ)); req['model'] = MODEL; req['reasoning'] = {'enabled': True, 'effort': 'medium'}
        ids = sorted(set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', req['messages'][1]['content'])))
        return req, {'visible_ref_ids': ids}

    run = CPProfileRun(out_dir=tmp_path, cap=Decimal(cap), transport=send)
    try:
        rec = run.run_profile_case(row, profile='frozen_cp', build_cp_request=builder, metadata_index=META, planner_repair=mode, p1_receipts=receipts)
    except Exception as exc:
        return {'error': exc, 'bodies': bodies, 'entries': run.ledger._read()['entries']}
    entries = run.ledger._read()['entries']
    return {'rec': rec, 'repair': rec['planner_repair'], 'bodies': bodies, 'entries': entries, 'built': built[0],
            'planner_calls': [e for e in entries if e['arm_id'] in ('planner', 'planner_p1')]}


def test_1_valid_p0_one_call_unchanged_queries(tmp_path):
    t = run_case(tmp_path, listj(P0_VALID))
    assert len(t['planner_calls']) == 1 and t['repair']['final_queries'] == P0_VALID and t['built'] == P0_VALID
    assert t['repair']['execution_source'] == 'original_p0' and t['repair']['p1']['calls'] == 0 and not t['repair']['repair_triggered']


def test_2_truncated_empty_p0_two_calls_and_guarded_p1(tmp_path):
    t = run_case(tmp_path, resp(None, 'length'), listj(P1_VALID))
    assert [e['arm_id'] for e in t['planner_calls']] == ['planner', 'planner_p1']
    p1b = t['bodies'][1]
    assert p1b['reasoning'] == {'enabled': False} and p1b['max_tokens'] == 256 and p1b['temperature'] == 0.0 and p1b['model'] == MODEL
    assert t['repair']['execution_source'] == 'live_p1_candidate' and t['repair']['source'] == 'eligible_p1_receipt_guarded'
    assert t['repair']['final_queries'] == [Q] + P1_VALID and t['built'] == t['repair']['final_queries']


def test_3_invalid_json_p0_triggers_p1(tmp_path):
    t = run_case(tmp_path, resp('this is not json'), listj(P1_VALID))
    assert len(t['planner_calls']) == 2 and t['repair']['execution_source'] == 'live_p1_candidate'


def test_4_verbatim_fallback_p0_triggers_p1_when_guard_finds_it_eligible(tmp_path):
    t = run_case(tmp_path, listj([Q]), listj(P1_VALID))
    assert len(t['planner_calls']) == 2 and t['repair']['reasons'] == ['verbatim_fallback'] and t['repair']['execution_source'] == 'live_p1_candidate'


def test_5_valid_p0_despite_finish_length_is_not_repaired(tmp_path):
    t = run_case(tmp_path, resp(json.dumps(P0_VALID), 'length'), listj(P1_VALID))
    assert len(t['planner_calls']) == 1 and t['repair']['final_queries'] == P0_VALID and t['repair']['execution_source'] == 'original_p0'


def test_6_valid_p1_candidate_uses_existing_guarded_acceptance(tmp_path):
    t = run_case(tmp_path, resp(None, 'length'), listj(P1_VALID))
    assert t['repair']['rejected_candidates'] == [] and t['repair']['added_queries'] == P1_VALID


def test_7_p1_direct_answer_leakage_rejected_by_existing_guard(tmp_path):
    leaked = ["True: the Zeta system uses more energy", "Zeta uses 99.5 times more energy than Eta"]
    t = run_case(tmp_path, resp(None, 'length'), listj(leaked))
    reasons = {c['reason'].split(':')[0] for c in t['repair']['rejected_candidates']}
    assert reasons == {'boolean_direct_answer_leakage', 'speculative_numeric_leakage'}
    assert not any(q in t['repair']['final_queries'] for q in leaked)
    assert t['repair']['source'] == 'p1_rejected_deterministic_fallback' and t['repair']['execution_source'] == 'deterministic_clause_fallback'


@pytest.mark.parametrize('bad', [resp('not json'), resp(None, 'length'), resp(json.dumps({'x': 1}))])
def test_8_invalid_p1_falls_back_to_deterministic(tmp_path, bad):
    t = run_case(tmp_path, resp(None, 'length'), bad)
    assert len(t['planner_calls']) == 2 and t['repair']['source'] == 'deterministic_clause_fallback'
    assert t['repair']['execution_source'] == 'deterministic_clause_fallback' and t['repair']['p1']['candidates'] is None
    assert t['repair']['final_queries'][0] == Q and len(t['repair']['final_queries']) > 1


def _receipt(question, **over):
    cfg = lp.p1_config()
    r = {'question_id': ROW['id'], 'planner_config_sha256': cfg.config_sha256(), 'planner_status': 'success', 'fallback_used': False,
         'queries': ['saved zeta energy', 'saved eta energy'],
         'request': {'model': MODEL, 'request_sha256': pcn._sha(pcn.build_planner_request(MODEL, question, cfg))}}
    r.update(over)
    return r


def test_9_historical_replay_with_authenticated_saved_p1_receipt_makes_no_p1_call(tmp_path):
    t = run_case(tmp_path, resp(None, 'length'), listj(P1_VALID), receipts={ROW['id']: _receipt(Q)})
    assert len(t['planner_calls']) == 1 and t['repair']['execution_source'] == 'historical_p1_receipt'
    assert t['repair']['final_queries'] == [Q, 'saved zeta energy', 'saved eta energy']


@pytest.mark.parametrize('tamper', [{'question_id': 'other'}, {'planner_config_sha256': 'x'}, {'request': {'model': MODEL, 'request_sha256': 'bad'}}, {'planner_status': 'fallback'}])
def test_9b_unauthenticated_receipt_is_not_reused_live_call_made_instead(tmp_path, tamper):
    t = run_case(tmp_path, resp(None, 'length'), listj(P1_VALID), receipts={ROW['id']: _receipt(Q, **tamper)})
    assert len(t['planner_calls']) == 2 and t['repair']['execution_source'] == 'live_p1_candidate'
    assert t['repair']['p1']['historical_receipt_authentication']['ok'] is False


def test_10_unseen_question_with_unrelated_receipts_depends_on_nothing_historical(tmp_path):
    t = run_case(tmp_path, resp(None, 'length'), listj(P1_VALID), receipts={'q451': _receipt('x', question_id='q451')})
    assert len(t['planner_calls']) == 2 and t['repair']['execution_source'] == 'live_p1_candidate'


def test_11a_insufficient_budget_fails_closed_without_leaked_reservations(tmp_path):
    t = run_case(tmp_path, resp(None, 'length', cost='0.005'), listj(P1_VALID), cap='.04')
    assert isinstance(t['error'], RuntimeError) and 'failing closed' in str(t['error'])
    assert [e['arm_id'] for e in t['entries']] == ['planner'] and all(e['status'] == 'completed' for e in t['entries'])


def test_11b_p1_transport_failure_fails_closed_never_retried(tmp_path):
    t = run_case(tmp_path, resp(None, 'length'), None, p1_raises=True)
    assert isinstance(t['error'], RuntimeError)
    assert [(e['arm_id'], e['status']) for e in t['entries']] == [('planner', 'completed'), ('planner_p1', 'uncertain')]
    assert sum(1 for b in t['bodies'] if b.get('reasoning') == {'enabled': False}) == 1


def test_12_challenger_disabled_is_byte_identical_to_existing_behaviour(tmp_path):
    t = run_case(tmp_path, resp(None, 'length'), listj(P1_VALID), mode='historical')
    direct_q, direct_r = resolve_prv_planner_queries(qid=ROW['id'], question=Q, answer_unit='ratio', p0_queries=[Q])
    direct_r = {k: direct_r[k] for k in ('question_id', 'repair_triggered', 'reasons', 'source', 'rejected_candidates', 'added_queries', 'final_queries')}
    got = {k: t['repair'][k] for k in direct_r}
    assert json.dumps(got, sort_keys=True) == json.dumps(direct_r, sort_keys=True)
    assert len(t['planner_calls']) == 1 and t['rec']['planner_repair_mode'] == 'historical' and 'p1' not in t['repair']


def test_resume_does_not_repeat_completed_paid_planner_calls(tmp_path):
    first = run_case(tmp_path, resp(None, 'length'), listj(P1_VALID))
    n_calls = len(first['bodies'])
    seen = []
    run = CPProfileRun(out_dir=tmp_path, cap=Decimal('.2'), transport=lambda b: seen.append(b))
    rec = run.run_profile_case(ROW, profile='frozen_cp', build_cp_request=lambda q: (None, None), metadata_index=META, planner_repair='live_p1')
    assert rec['planner_repair_mode'] == 'live_p1' and not seen and n_calls >= 3


def test_live_p1_requires_authenticated_receipts_not_raw_queries_and_p0_planner(tmp_path):
    run = CPProfileRun(out_dir=tmp_path, cap=Decimal('.2'), transport=lambda b: None)
    with pytest.raises(ValueError, match='live_p1'):
        run.run_profile_case(ROW, profile='frozen_cp', build_cp_request=lambda q: (None, None), metadata_index=META, planner_repair='live_p1', p1_queries_by_q={'x': ['y']})
    with pytest.raises(ValueError, match='live_p1'):
        run.run_profile_case(ROW, profile='frozen_cp', build_cp_request=lambda q: (None, None), metadata_index=META, planner_repair='live_p1', planner_preset='P1')
    with pytest.raises(ValueError, match='undocumented planner repair mode'):
        run.run_profile_case(ROW, profile='frozen_cp', build_cp_request=lambda q: (None, None), metadata_index=META, planner_repair='nope')


FIXTURE = Path('tests/fixtures/cp/q221_fresh_p0_truncated.json')


def test_q221_recorded_fresh_p0_failure_regression_fixture(tmp_path):
    fx = json.loads(FIXTURE.read_text())
    resp0 = fx['recorded_response']
    assert resp0['choices'][0]['finish_reason'] == 'length' and not resp0['choices'][0]['message']['content']
    row = {'id': fx['question_id'], 'question': fx['question'], 'answer_unit': fx['answer_unit']}
    # wiring with a mocked (NOT real) P1 candidate: eligibility, one extra call, guarded acceptance
    t = run_case(tmp_path / 'a', resp0, listj(["BLOOM pre-training energy megawatt-hours estimate", "BLOOM energy consumption two documents"]), row=row)
    p0 = [e for e in t['entries'] if e['arm_id'] == 'planner'][0]
    assert p0['request_sha256'] == fx['recorded_request_sha256']          # the recorded failure was produced by the current P0 request
    assert [e['arm_id'] for e in t['planner_calls']] == ['planner', 'planner_p1'] and t['repair']['execution_source'] == 'live_p1_candidate'
    # a failed P1 reproduces the exact recorded deterministic-fallback queries
    d = run_case(tmp_path / 'b', resp0, resp(None, 'length'), row=row)
    assert d['repair']['source'] == 'deterministic_clause_fallback'
    assert d['repair']['final_queries'][1] == 'Two documents report pre-training energy of BLOOM model disagree By'
    h = run_case(tmp_path / 'c', resp0, None, mode='historical', row=row)
    assert h['repair']['final_queries'] == d['repair']['final_queries'] and len(h['planner_calls']) == 1


def test_partial_resume_after_paid_planner_calls_does_not_repay(tmp_path):
    calls = []

    def send1(body):
        calls.append(body)
        if body.get('reasoning') == {'enabled': False}:
            return listj(P1_VALID)
        return resp(None, 'length')

    def crash(queries):
        raise RuntimeError('crash after both paid planner calls settled')
    run = CPProfileRun(out_dir=tmp_path, cap=Decimal('.2'), transport=send1)
    with pytest.raises(RuntimeError, match='crash'):
        run.run_profile_case(ROW, profile='frozen_cp', build_cp_request=crash, metadata_index=META, planner_repair='live_p1')
    assert [e['arm_id'] for e in run.ledger._read()['entries']] == ['planner', 'planner_p1'] and len(calls) == 2
    more = []
    run2 = CPProfileRun(out_dir=tmp_path, cap=Decimal('.2'), transport=lambda b: (more.append(b), resp(RAW))[1])
    built = []

    def ok(queries):
        built.append(list(queries))
        req = json.loads(json.dumps(REQ)); req['model'] = MODEL; req['reasoning'] = {'enabled': True, 'effort': 'medium'}
        return req, {'visible_ref_ids': sorted(set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', req['messages'][1]['content'])))}
    rec = run2.run_profile_case(ROW, profile='frozen_cp', build_cp_request=ok, metadata_index=META, planner_repair='live_p1')
    assert not any('reasoning' not in b or b.get('reasoning') == {'enabled': False} for b in more if b.get('max_tokens') == 256)   # no planner request repeated
    assert built[0] == [Q] + P1_VALID and rec['planner_repair']['execution_source'] == 'live_p1_candidate'


def test_pilot_generate_replays_recorded_p0_and_makes_one_live_p1_call(tmp_path):
    from repro.cp_runtime import p1_pilot
    fx = json.loads(FIXTURE.read_text())
    row = {'id': fx['question_id'], 'question': fx['question'], 'answer_unit': fx['answer_unit']}
    bodies = []

    def send(body):
        bodies.append(body)
        return listj(["BLOOM pre-training energy megawatt-hours estimate", "BLOOM energy consumption two documents"])
    res = p1_pilot.generate([row], {'q221': fx}, out_dir=tmp_path, transport=send, cap='.2', floor='.0')
    assert len(bodies) == 1 and bodies[0]['reasoning'] == {'enabled': False}          # P0 was replayed from the recording, never re-sent
    r = res['q221']
    assert r['p1_calls'] == 1 and r['arm_A_repair']['source'] == 'deterministic_clause_fallback' and r['arm_B_repair']['execution_source'] == 'live_p1_candidate'
    assert r['arm_A_queries'] != r['arm_B_queries'] and (tmp_path / 'pilot_q221.json').exists()
    tampered = dict(fx, recorded_request_sha256='bad')
    with pytest.raises(ValueError, match='not authenticated'):
        p1_pilot.generate([row], {'q221': tampered}, out_dir=tmp_path / 't', transport=send, cap='.2', floor='.0')
