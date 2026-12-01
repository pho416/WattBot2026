"""Behaviour of the guarded planner repair on an UNSEEN synthetic question (mocked transport only, no network).

Documents what the runtime actually does: it never generates a P1 candidate live; it consumes saved P1 candidates (if supplied) or
falls back to the deterministic clause decomposition.
"""
import json
from decimal import Decimal
from repro.cp_runtime.mock_pipeline import MODEL
from repro.cp_runtime.profiles import CPProfileRun
from experiments.model_probe_v1.test_layer2_runner import REQ, RAW, META

QUESTION = ("Which consumes more energy per query, the Zeta retrieval system or the Eta ranking system, "
            "and by how many times does one exceed the other?")
ROW = {'id': 'synthetic_unseen', 'question': QUESTION, 'answer_unit': 'ratio'}


def resp(content, finish='stop'):
    return {'model': MODEL, 'provider': 'Wafer', 'usage': {'cost': '0.0000012345'},
            'choices': [{'finish_reason': finish, 'message': {'content': content}}]}


def run_case(tmp_path, planner_response, *, p1=None, preset='P0'):
    bodies, seen_queries = [], []

    def send(body):
        bodies.append(body)
        return planner_response if len(bodies) == 1 else resp(RAW)

    def builder(queries):
        import re
        seen_queries.append(list(queries))
        req = json.loads(json.dumps(REQ)); req['model'] = MODEL; req['reasoning'] = {'enabled': True, 'effort': 'medium'}
        ids = sorted(set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', req['messages'][1]['content'])))
        return req, {'visible_ref_ids': ids}

    run = CPProfileRun(out_dir=tmp_path, cap=Decimal('.2'), transport=send)
    rec = run.run_profile_case(ROW, profile='frozen_cp', build_cp_request=builder, metadata_index=META, p1_queries_by_q=p1, planner_preset=preset)
    planner_calls = [e for e in run.ledger._read()['entries'] if e['arm_id'] == 'planner']
    return {'planner_calls': len(planner_calls), 'planner_bodies': [b for b in bodies[:len(planner_calls)]], 'repair': rec['planner_repair'], 'builder_queries': seen_queries[0]}


def test_truncated_p0_without_saved_p1_uses_deterministic_fallback_and_never_generates_p1(tmp_path):
    t = run_case(tmp_path, resp(None, 'length'))
    assert t['planner_calls'] == 1                                   # no live P1 / repair planner call exists
    assert t['repair']['repair_triggered'] and t['repair']['reasons'] == ['verbatim_fallback']
    assert t['repair']['source'] == 'deterministic_clause_fallback' and t['repair']['final_queries'][0] == QUESTION
    assert 1 < len(t['repair']['final_queries']) <= 4 and t['builder_queries'] == t['repair']['final_queries']


def test_invalid_json_p0_behaves_the_same(tmp_path):
    t = run_case(tmp_path, resp('this is not json'))
    assert t['planner_calls'] == 1 and t['repair']['source'] == 'deterministic_clause_fallback'


def test_saved_p1_candidates_are_consumed_only_when_supplied(tmp_path):
    t = run_case(tmp_path, resp(None, 'length'), p1={'synthetic_unseen': ['zeta retrieval energy per query', 'eta ranking energy per query']})
    assert t['planner_calls'] == 1 and t['repair']['source'] == 'eligible_p1_receipt_guarded'
    assert t['repair']['added_queries'] == ['zeta retrieval energy per query', 'eta ranking energy per query']


def test_planner_preset_p1_only_changes_the_initial_request_not_the_repair_mechanism(tmp_path):
    t = run_case(tmp_path, resp(None, 'length'), preset='P1')
    assert t['planner_calls'] == 1 and t['planner_bodies'][0]['reasoning'] == {'enabled': False}
    assert t['repair']['source'] == 'deterministic_clause_fallback'  # a failing P1-preset response is repaired exactly like P0
