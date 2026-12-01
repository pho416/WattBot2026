import json, re
from decimal import Decimal
from pathlib import Path
import pytest
from repro.cp_runtime import p1_answer_eval as pe
from repro.cp_runtime.mock_pipeline import MODEL
from repro.cp_runtime.profiles import CPProfileRun
from experiments.model_probe_v1.test_layer2_runner import REQ, RAW, META

ROW = {'id': 'syn', 'question': 'Which model is named?', 'answer_unit': 'name'}


def resp(content, cost='0.0000012345'):
    return {'model': MODEL, 'provider': 'Wafer', 'usage': {'cost': cost}, 'choices': [{'finish_reason': 'stop', 'message': {'content': content}}]}


def req():
    r = json.loads(json.dumps(REQ)); r['model'] = MODEL; r['reasoning'] = {'enabled': True, 'effort': 'medium'}; r.setdefault('max_tokens', 8192)
    return r


def write_build(d: Path, sha):
    d.mkdir(parents=True, exist_ok=True)
    ids = sorted(set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', req()['messages'][1]['content'])))
    (d / 'checkpoint_validate_dry_run.jsonl').write_text(json.dumps({'final_request': req(), 'receipt': {'final_request_sha256': sha, 'final_wire_bytes': 1000, 'visible_ref_ids': ids}}) + '\n')


def test_answer_stage_is_identical_to_the_pipeline_answer_stage(tmp_path):
    seq = [resp(RAW)] * 6
    a = CPProfileRun(out_dir=tmp_path / 'a', cap=Decimal('.5'), transport=lambda b, it=iter(list(seq)): next(it))
    out = pe.answer_stage(a, req(), ROW, META)
    calls = []
    def send(body):
        calls.append(body)
        return resp('["model name"]') if len(calls) == 1 else resp(RAW)
    b = CPProfileRun(out_dir=tmp_path / 'b', cap=Decimal('.5'), transport=send)
    rec = b.run_profile_case(ROW, profile='candidate_v2', build_cp_request=lambda q: (req(), {'visible_ref_ids': ['first', 'second']}), metadata_index=META)
    assert out['selected_index'] == rec['selected_index'] and out['selection'] == rec['selection'] and out['output'] == rec['prediction'] and out['layer2'] == rec['layer2']


def test_run_question_uses_saved_arm_b_context_makes_no_planner_call_and_persists(tmp_path):
    write_build(tmp_path / 'bB', 'bsha'); write_build(tmp_path / 'bA', 'asha')
    bodies = []
    rec = pe.run_question(qid='syn', row=ROW, build_b=tmp_path / 'bB', build_a=tmp_path / 'bA', arm_a_request_sha256='asha', out_dir=tmp_path / 'o',
                          transport=lambda b: (bodies.append(b), resp(RAW))[1], cap='.5', floor='.0', metadata_index=META)
    assert rec['arm_A_identity_verified'] and rec['arm_B_request_sha256'] == 'bsha' and rec['m1_calls'] >= 3
    assert all(b['max_tokens'] != 256 for b in bodies)               # no planner (P0/P1) request
    assert 'Scope and citation discipline' in bodies[0]['messages'][0]['content']      # candidate_v2 Scope v2 applied
    assert (tmp_path / 'o' / 'p1_answer_eval.jsonl').read_text().count('\n') == 1
    with pytest.raises(ValueError, match='Arm A context identity'):
        pe.run_question(qid='syn', row=ROW, build_b=tmp_path / 'bB', build_a=tmp_path / 'bA', arm_a_request_sha256='other', out_dir=tmp_path / 'o2',
                        transport=lambda b: resp(RAW), cap='.5', floor='.0', metadata_index=META)


def test_cli_refuses_without_explicit_authorization():
    with pytest.raises(SystemExit, match='refusing'):
        pe.main(['--qid', 'q', '--pilot-dir', 'x', '--out', 'y', '--existing-reservation-usd', '0', '--arm-a-identity', 'z'])
