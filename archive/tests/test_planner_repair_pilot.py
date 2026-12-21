"""Pilot driver for the live P1 planner repair (archived script repro.cp_runtime). Split from tests/test_planner_repair.py."""

import json
import re
from decimal import Decimal
from pathlib import Path
import pytest
from wattbot.pipeline.dispatch import MODEL
from wattbot.pipeline.runtime import CPProfileRun
from wattbot.generation import planner_repair as lp
from wattbot.evidence.post_packer.unified import resolve_prv_planner_queries
from wattbot.generation import planner as pcn
from experiments.model_probe_v1.test_layer2_runner import REQ, RAW, META

FIXTURE = Path(__file__).resolve().parents[2] / 'tests/fixtures/cp/q221_fresh_p0_truncated.json'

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
        rec = run.run_profile_case(row, profile='final', build_cp_request=builder, metadata_index=META, planner_repair=mode, p1_receipts=receipts)
    except Exception as exc:
        return {'error': exc, 'bodies': bodies, 'entries': run.ledger._read()['entries']}
    entries = run.ledger._read()['entries']
    return {'rec': rec, 'repair': rec['planner_repair'], 'bodies': bodies, 'entries': entries, 'built': built[0],
            'planner_calls': [e for e in entries if e['arm_id'] in ('planner', 'planner_p1')]}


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
