import subprocess, sys

def test_official_cli_exposes_cp_profiles_and_fails_closed():
    out = subprocess.run([sys.executable, '-m', 'wattbot', 'cp', 'run', '--profile', 'candidate_v2', '--input', 'x', '--out', 'y', '--cap-usd', '0.01'],
                         capture_output=True, text=True)
    assert out.returncode != 0 and 'refusing: paid dispatch needs both --live and --i-authorize-paid-calls' in out.stderr
    h = subprocess.run([sys.executable, '-m', 'wattbot', '--help'], capture_output=True, text=True)
    assert ' cp ' in h.stdout

def test_default_native_inference_profiles_unchanged():
    from wattbot import cli
    import argparse
    src = open(cli.__file__).read()
    assert "default='candidate'" in src and 'frozen_cp' not in src.split("sub.add_parser('inference'")[1].split("for name in ('run'")[0]


def test_assemble_input_validates_pinned_visual_revision():
    import json, pytest
    from repro.cp_runtime.run_profile import assemble_input
    from repro.cp_runtime import visual_assets as va
    rev = va.manifest()['models']['qwen_v1_a1e0']['revision']
    rows = [{'id': 'q1', 'question': 'x', 'answer_unit': 'u'}, {'id': 'q2', 'question': 'y', 'answer_unit': 'u'}]
    ok = [{'question_id': 'q1', 'figure_id': 'f', 'model_revision': rev, 'v1_evidence': {'observations': []}},
          {'question_id': 'q2', 'v1_evidence': None}]
    out = assemble_input(rows, {'q1': ['a'], 'zz': ['b']}, ok)
    assert out['visual_receipts_by_q']['q2'] == {} and out['p0_queries_by_q'] == {'q1': ['a']}
    with pytest.raises(ValueError, match='unpinned'):
        assemble_input(rows, {}, [dict(ok[0], model_revision='other'), ok[1]])
    with pytest.raises(ValueError, match='no explicit visual-stage receipt'):
        assemble_input(rows, {}, ok[:1])


def test_frozen_b5_config_applies_and_restores():
    from repro.cp_runtime.frozen_b5 import frozen_b5_config
    from repro.stage13 import lexical_e2e as le
    from repro.stage17 import submit_pipeline as s17
    from wattbot import stage10a_evidence_recovery as s10a
    before = (le.FUSION_LIST_DEPTH, s10a.UNIT_RE, s17.fusion_preserving_select_and_pack_v2)
    with frozen_b5_config():
        assert le.FUSION_LIST_DEPTH == 192 and s17.fusion_preserving_select_and_pack_v2 is not before[2]
    assert (le.FUSION_LIST_DEPTH, s10a.UNIT_RE, s17.fusion_preserving_select_and_pack_v2) == before
