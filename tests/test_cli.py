import subprocess, sys

def test_cli_lists_only_final_commands_and_paid_run_fails_closed():
    out = subprocess.run([sys.executable, '-m', 'wattbot', 'pipeline', 'run', '--input', 'x', '--out', 'y', '--cap-usd', '0.01'],
                         capture_output=True, text=True)
    assert out.returncode != 0 and 'refusing: paid dispatch needs both --live and --i-authorize-paid-calls' in out.stderr
    h = subprocess.run([sys.executable, '-m', 'wattbot', '--help'], capture_output=True, text=True)
    for command in ('ask', 'pipeline', 'submit', 'recover', 'visual', 'finalize', 'verify', 'download', 'parse', 'index'):
        assert command in h.stdout
    assert 'candidate_v2' not in h.stdout and 'frozen_cp' not in h.stdout


def test_verify_command_checks_the_frozen_submission():
    out = subprocess.run([sys.executable, '-m', 'wattbot', 'verify'], capture_output=True, text=True)
    assert out.returncode == 0 and 'OK' in out.stdout


def test_assemble_input_validates_pinned_visual_revision():
    import json, pytest
    from wattbot.pipeline.run import assemble_input
    from wattbot.visual import assets as va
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
    from wattbot.retrieval.b5_settings import frozen_b5_config
    from wattbot.retrieval import lexical_e2e as le
    from wattbot.pipeline import builder as s17
    from wattbot.evidence import same_document_recovery as s10a
    before = (le.FUSION_LIST_DEPTH, s10a.UNIT_RE, s17.fusion_preserving_select_and_pack_v2)
    with frozen_b5_config():
        assert le.FUSION_LIST_DEPTH == 192 and s17.fusion_preserving_select_and_pack_v2 is not before[2]
    assert (le.FUSION_LIST_DEPTH, s10a.UNIT_RE, s17.fusion_preserving_select_and_pack_v2) == before


def test_p1_receipts_loader_and_assemble_input_carries_p1(tmp_path):
    import json
    from wattbot.pipeline.run import assemble_input, load_p1_queries
    from wattbot.visual import assets as va
    f = tmp_path / 'p1.jsonl'
    f.write_text('\n'.join(json.dumps(x) for x in [
        {'question_id': 'q1', 'planner_config': {'name': 'P1'}, 'queries': ['a', 'b']},
        {'question_id': 'q1', 'planner_config': {'name': 'P0'}, 'queries': ['zz']},
        {'question_id': 'q9', 'planner_config': {'name': 'P1'}, 'queries': ['c']}]) + '\n')
    p1 = load_p1_queries(f)
    assert p1 == {'q1': ['a', 'b'], 'q9': ['c']}
    out = assemble_input([{'id': 'q1', 'question': 'x', 'answer_unit': 'u'}], {}, [{'question_id': 'q1', 'v1_evidence': None},
                         {'question_id': 'q9', 'v1_evidence': None}], p1)
    assert out['p1_queries_by_q'] == {'q1': ['a', 'b']} and set(out['visual_receipts_by_q']) == {'q1'}


def test_rafr_cache_seed_is_validated_and_default_off(tmp_path):
    import asyncio, pytest
    from decimal import Decimal
    from wattbot.pipeline.builder import SubmissionPipelineConfig, run_unified_pipeline
    bad = tmp_path / 'not_a_cache'; bad.mkdir()
    with pytest.raises(RuntimeError, match='invalid RAFR cache seed'):
        asyncio.run(run_unified_pipeline(mode='validate', out_dir=tmp_path / 'o', cfg=SubmissionPipelineConfig(), dry_run=True,
                                         qids_filter={'q_does_not_exist'}, rafr_cache_seed_dir=bad))
    import inspect
    assert inspect.signature(run_unified_pipeline).parameters['rafr_cache_seed_dir'].default is None
