import asyncio
import pytest
from repro.stage17.submit_pipeline import SubmissionPipelineConfig, run_unified_pipeline


def test_cp_rejects_live_before_creating_directory(tmp_path):
    dest=tmp_path/'new'
    with pytest.raises(RuntimeError,match='offline assembly only'):
        asyncio.run(run_unified_pipeline(mode='validate',out_dir=dest,cfg=SubmissionPipelineConfig(),dry_run=False,cp_offline_inputs={}))
    assert not dest.exists()


def test_cp_rejects_preexisting_output_and_legacy_caches(tmp_path):
    (tmp_path/'existing').write_text('do not touch')
    with pytest.raises(RuntimeError,match='new empty output'):
        asyncio.run(run_unified_pipeline(mode='validate',out_dir=tmp_path,cfg=SubmissionPipelineConfig(),cp_offline_inputs={}))
    with pytest.raises(RuntimeError,match='isolated input receipts'):
        asyncio.run(run_unified_pipeline(mode='validate',out_dir=tmp_path/'new',cfg=SubmissionPipelineConfig(),cp_offline_inputs={},planner_cache_paths=[tmp_path/'old']))


def test_cp_explicit_rows_cannot_read_default_questions(tmp_path):
    inputs={'rows':[{'id':'s','question':'Synthetic?'}]}
    with pytest.raises(ValueError,match='already be filtered'):
        asyncio.run(run_unified_pipeline(mode='validate',out_dir=tmp_path/'new',cfg=SubmissionPipelineConfig(),cp_offline_inputs=inputs,qids_filter={'s'}))


def test_strict_export_rejects_missing_or_duplicate_predictions_before_writing(tmp_path):
    import json
    from repro.stage17.submit_pipeline import export_submission_csv
    rows=[{'id':'s','question':'Synthetic?','answer_unit':'is_blank'}]
    ckpt=tmp_path/'records.jsonl'; out=tmp_path/'submission.csv'
    ckpt.write_text('')
    with pytest.raises(ValueError): export_submission_csv(ckpt,rows,out,metadata_index={},strict_cp=True)
    assert not out.exists()
    rec={'question_id':'s','status':'completed','receipt':{'visible_ref_ids':['paper']},'prediction':{'answer_value':'is_blank','ref_id':'is_blank'}}
    ckpt.write_text(json.dumps(rec)+'\n'+json.dumps(rec)+'\n')
    with pytest.raises(ValueError): export_submission_csv(ckpt,rows,out,metadata_index={},strict_cp=True)
    assert not out.exists()
    ckpt.write_text(json.dumps(rec)+'\n')
    assert export_submission_csv(ckpt,rows,out,metadata_index={},strict_cp=True)==1
