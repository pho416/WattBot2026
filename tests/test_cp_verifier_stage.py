"""Integration of the deterministic verifier into the candidate_v2 answer stage (synthetic; no gold, no network)."""
import json
from functools import partial

import pytest

import wattbot.grounding.verifier_stage as vs
from wattbot.pipeline.config import ConfigDriftError, resolve_effective_config
from wattbot.grounding.verifier_stage import apply_verifier
from wattbot.generation.native_answer import parse_native_answer
from wattbot.pipeline.builder import validate_and_ground_citations
from tests.test_cp_contrastive_verifier import CTX, CTX2, raw, request
from wattbot.generation.answer_stage import run_cp_answer_stage

META = {k: {} for k in ('srcA', 'srcB', 'srcC', 'srcD')}
Q_TOP = 'What is the energy, in kWh per 1,000 queries, at the very top of the range reported across tasks?'
Q_MEAN = 'What is the mean energy, in kWh, for 1,000 image synthesis queries?'
Q_RATIO = 'Using the national average water use of power plants and the facility water use effectiveness, how many times larger is the former?'
EXPL_TOP = 'Table 3 reports 4.137 kWh per 1,000 queries for image synthesis.'
EXPL_RATIO = 'National average water use is as high as 2.0 L/kWh and WUE is 0.25 L/kWh. Dividing 2.0 by 0.25 gives 8.'


def run(question, unit, ctx, content, *, enabled, l2=None):
    seen = []

    def dispatch(body):
        seen.append(body)
        text = content if len(seen) <= 3 else (l2 or json.dumps({'operations': []}))
        return {'choices': [{'finish_reason': 'stop', 'message': {'content': text}}]}

    def verifier(effective, selected):
        visible = {'srcA', 'srcB', 'srcC', 'srcD'}
        return apply_verifier(effective, selected, question, unit, parse_native_answer=parse_native_answer,
                              validate_and_ground_citations=validate_and_ground_citations, visible=visible, metadata_index=META)
    out = run_cp_answer_stage(request(question, unit, ctx), question, unit, candidate_v2=True, metadata_index=META, dispatch=dispatch,
                              parse_native_answer=parse_native_answer, validate_and_ground_citations=validate_and_ground_citations,
                              serialize=lambda g: g, verifier=verifier if enabled else None)
    return out, seen


def test_keep_preserves_original_and_adds_no_calls():
    content = raw('4.137', EXPL_TOP, ['srcA'])
    on, seen_on = run(Q_MEAN, 'kWh', CTX, content, enabled=True)
    off, seen_off = run(Q_MEAN, 'kWh', CTX, content, enabled=False)
    assert on['verifier']['status'] == 'keep' and not on['verifier']['applied'] and on['verifier']['original_raw'] == content
    assert on['output'] == off['output'] and len(seen_on) == len(seen_off) == 3          # parity and budget invariance


def test_correct_is_applied_consistently_and_persisted():
    content = raw('4.137', EXPL_TOP, ['srcA'])
    out, seen = run(Q_TOP, 'kWh', CTX, content, enabled=True)
    v = out['verifier']
    assert v['status'] == 'corrected' and v['applied'] and v['original_raw'] == content and all(c is True for c in v['checks'].values())
    corrected = json.loads(v['corrected_raw'])
    assert corrected['answer_value'] == '4.1' and '4.137' not in corrected['explanation'] and '4.1' in corrected['answer']
    assert out['output']['answer_value'] == '4.1' and len(seen) == 3                    # grounding/serialization ran; no extra call
    assert v['replacement_evidence']['source_id'] == 'srcA' and len(v['replacement_evidence']['sha256']) == 64 and v['diagnosis']['mismatch'] == ['endpoint']


def test_corrected_answer_feeds_layer2_in_production_order():
    content = raw('8', EXPL_RATIO, ['srcB', 'srcD'])
    out, seen = run(Q_RATIO, 'multiplier', CTX2, content, enabled=True)
    v = out['verifier']
    assert v['status'] == 'corrected' and json.loads(v['corrected_raw'])['ref_id'] == ['srcD', 'srcC']
    assert len(seen) == 4                                                              # Layer 2 ran once, on the corrected response
    l2_user = json.loads(seen[3]['messages'][1]['content'])
    assert 'srcC' in json.dumps(l2_user) and out['output']['answer_value'] == '14.0'
    off, seen_off = run(Q_RATIO, 'multiplier', CTX2, content, enabled=False)
    assert off['output']['answer_value'] == '8' and len(seen_off) == 4


def test_unresolved_preserves_original():
    ctx = CTX2.split('\n')[0] + '\n' + CTX2.split('\n')[2] + '\n'
    content = raw('8', EXPL_RATIO, ['srcB', 'srcD'])
    out, _ = run(Q_RATIO, 'multiplier', ctx, content, enabled=True)
    assert out['verifier']['status'] == 'unresolved' and out['output']['answer_value'] == '8' and 'corrected_raw' not in out['verifier']


def test_failed_correction_validation_preserves_original(monkeypatch):
    content = raw('4.137', EXPL_TOP, ['srcA'])
    bad = json.loads(content) | {'answer_value': '4.1'}          # answer_value changed, answer text / explanation not rewritten
    monkeypatch.setattr(vs, 'build_correction', lambda *a, **k: (json.dumps(bad), ['x']))
    out, _ = run(Q_TOP, 'kWh', CTX, content, enabled=True)
    v = out['verifier']
    assert v['status'] == 'correction_failed' and not v['applied'] and v['checks']['mismatched_operand_removed'] is False
    assert out['output']['answer_value'] == '4.137' and 'rejected_corrected_raw' in v


def test_citation_grounding_failure_preserves_original(monkeypatch):
    content = raw('4.137', EXPL_TOP, ['srcA'])
    corrected = json.loads(content) | {'answer_value': '4.1', 'answer': '4.1', 'explanation': 'Table 3 reports 4.1 kWh.', 'ref_id': ['srcA', 'ghost']}
    monkeypatch.setattr(vs, 'build_correction', lambda *a, **k: (json.dumps(corrected), ['x']))
    out, _ = run(Q_TOP, 'kWh', CTX, content, enabled=True)
    assert out['verifier']['status'] == 'correction_failed' and out['verifier']['checks']['grounding_and_serialization'] is False
    assert out['output']['answer_value'] == '4.137'


def test_verifier_exception_never_blocks_the_pipeline(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError('x')
    monkeypatch.setattr(vs, 'verify', boom)
    content = raw('4.137', EXPL_TOP, ['srcA'])
    out, seen = run(Q_TOP, 'kWh', CTX, content, enabled=True)
    assert out['verifier']['status'] == 'error' and out['output']['answer_value'] == '4.137' and len(seen) == 3


def test_blank_answer_is_not_verified():
    content = json.dumps({'explanation': 'no data', 'answer': 'is_blank', 'answer_value': 'is_blank', 'ref_id': 'is_blank'})
    out, _ = run(Q_TOP, 'kWh', CTX, content, enabled=True)
    assert out['verifier']['status'] == 'keep' and out['output']['answer_value'] == 'is_blank'


def test_verifier_disabled_default_and_config_isolation():
    off = resolve_effective_config('candidate_v2', verifier_mode='off', packer_mode='off', source_local_mode='off')
    assert 'verifier_mode' not in off and 'deterministic_verifier' not in off['components']
    assert off['fingerprint'].startswith('33cff655') and resolve_effective_config('frozen_cp')['fingerprint'].startswith('96e80359')
    on = resolve_effective_config('candidate_v2', verifier_mode='on', packer_mode='off', source_local_mode='off')
    assert on['fingerprint'] != off['fingerprint'] and on['components']['deterministic_verifier']['config']['llm_calls'] == 0
    with pytest.raises(ConfigDriftError):
        resolve_effective_config('frozen_cp', verifier_mode='on')


def test_frozen_cp_run_refuses_the_verifier(tmp_path):
    from decimal import Decimal
    from wattbot.pipeline.runtime import CPProfileRun
    r = CPProfileRun(out_dir=tmp_path, cap=Decimal('1'), transport=lambda *_: (_ for _ in ()).throw(AssertionError('no dispatch')), existing_reservation=Decimal('0'))
    with pytest.raises(ValueError, match='candidate_v2 component'):
        r.run_profile_case({'id': 'q', 'question': 'x', 'answer_unit': 'kWh'}, profile='frozen_cp', build_cp_request=None, metadata_index={}, verifier=True)
