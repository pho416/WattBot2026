import copy
import pytest
from repro.cp_runtime import assembly
from wattbot.common import digest


def request():
    return {'model':'example', 'messages':[{'role':'system','content':'native'}, {'role':'user','content':'Question?\n[ref_id=paper]\nEvidence.\n[/ref_id=paper]\nJSON Answer:'}]}


def test_cp_assembly_calls_frozen_flags_and_keeps_contract(monkeypatch):
    seen = {}
    def recover(base, **kwargs):
        seen.update(kwargs)
        obj = copy.deepcopy(base)
        obj['messages'][1]['content'] += '\n\n[ref_id=paper]\nextra\n[/ref_id=paper]'
        return obj, {'selected_node_ids': []}
    monkeypatch.setattr(assembly, '_apply_rv2_over_base', recover)
    src=request(); out, rec=assembly.assemble_cp(src,qid='synthetic',question='Question?',answer_unit='is_blank',visible_node_ids=[],visual_record={})
    assert seen['enable_tbl'] and seen['enable_chd']
    assert out['messages'][1]['content'].endswith('JSON Answer:')
    assert 'Evidence.' in out['messages'][1]['content'] and 'extra' in out['messages'][1]['content']
    assert src == request() and rec['request_sha256']==digest(out)


def test_rejects_missing_receipt_and_silent_recovery_loss(monkeypatch):
    with pytest.raises(ValueError):
        assembly.assemble_cp(request(),qid='s',question='x',answer_unit='is_blank',visible_node_ids=[],visual_record=None)
    monkeypatch.setattr(assembly, '_apply_rv2_over_base', lambda base,**kw:(base,{'selected_node_ids':['missing']}))
    with pytest.raises(ValueError, match='not packed'):
        assembly.assemble_cp(request(),qid='s',question='x',answer_unit='is_blank',visible_node_ids=[],visual_record={})


def test_resume_and_export_fail_closed():
    req=request(); assembly.validate_resume({'status':'completed','request_sha256':digest(req)},req)
    with pytest.raises(ValueError): assembly.validate_resume({'status':'completed','request_sha256':'bad'},req)
    rec={'question_id':'s','status':'completed','visible_ref_ids':['paper'],'prediction':{'ref_id':'paper','answer_value':'value'}}
    assembly.validate_export_rows(['s'],[rec])
    with pytest.raises(ValueError): assembly.validate_export_rows(['s'],[rec,rec])
    with pytest.raises(ValueError): assembly.validate_export_rows(['s'],[dict(rec,visible_ref_ids=[])])
    with pytest.raises(ValueError): assembly.validate_export_rows(['s'],[dict(rec,prediction={'ref_id':'unknown','answer_value':'value'})])


def test_visual_receipt_cannot_be_silently_discarded(monkeypatch):
    monkeypatch.setattr(assembly, '_apply_rv2_over_base', lambda base,**kw:(base,{'selected_node_ids':[]}))
    with pytest.raises(ValueError, match='Visual evidence was not packed'):
        assembly.assemble_cp(request(),qid='s',question='x',answer_unit='is_blank',visible_node_ids=[],visual_record={'figure_id':'paper::f1','v1_evidence':{'observations':['x']}})


def test_oversized_base_is_rejected_without_mutation():
    req=request(); req['messages'][1]['content'] += 'x' * 256_001
    original=copy.deepcopy(req)
    with pytest.raises(ValueError, match='wire limit'):
        assembly.assemble_cp(req,qid='s',question='x',answer_unit='is_blank',visible_node_ids=[],visual_record={})
    assert req == original
