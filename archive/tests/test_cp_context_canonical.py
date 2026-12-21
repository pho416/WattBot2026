"""Offline contract tests for the partial canonical CP packing boundary."""
import copy
import pytest
from wattbot_research.cp_context import construct_cp_from_runtime_inputs, pack_cp_context, relocate_post_cue_evidence


def base():
    return {'model':'test/model','messages':[{'role':'system','content':'system'}, {'role':'user','content':'Additional info (JSON): {"answer_unit": "units"}\n\nQuestion: synthetic\n\nContext:\n[ref_id=doc]original\nJSON Answer:'}]}


def test_recovery_and_visual_placement_from_fresh_inputs():
    source=base();before=copy.deepcopy(source);seen=[]
    def render(q,u,r):seen.append(('render',q,u,r['visible_node_ids']));return source
    def recover(q,u,r,b):seen.append(('recover',q,u,b==source));return [{'document_id':'doc','trigger':'T_table_header','node_id':'doc:p1','page':1,'text':'Table 1: value'}]
    result=construct_cp_from_runtime_inputs(question='synthetic',answer_unit='units',retrieval={'visible_node_ids':['doc:p0']},render_base=render,recover=recover,visual_record={'figure_id':'doc::fig1','v1_evidence':{'observations':['shape']}})
    message=result['messages'][1]['content'];assert source==before and message.endswith('JSON Answer:')
    assert message.index('original')<message.index('Selective recovery')<message.index('V1 Comparative Visual Extraction')<message.index('JSON Answer:')
    assert seen==[('render','synthetic','units',['doc:p0']),('recover','synthetic','units',True)]


def test_explicit_visual_and_node_receipts_required():
    with pytest.raises(ValueError,match='visual'):
        pack_cp_context(base(),recovered_spans=[],visual_record=None)
    with pytest.raises(ValueError,match='visible-node'):
        construct_cp_from_runtime_inputs(question='x',answer_unit='y',retrieval={},render_base=lambda *a:base(),recover=lambda *a:[],visual_record={})


def test_non_evicting_and_wire_limits():
    r=base();r['messages'][1]['content']+='x'*256001;original=copy.deepcopy(r)
    with pytest.raises(ValueError,match='wire limit'):pack_cp_context(r,recovered_spans=[],visual_record={})
    assert r==original
    with pytest.raises(ValueError,match='not packed'):
        pack_cp_context(base(),recovered_spans=[{'document_id':'doc','trigger':'x','node_id':'id','page':1,'text':'x'*256001}],visual_record={})


def test_invalid_post_cue_content_rejected():
    r=base();r['messages'][1]['content']+=' trailing unbound text'
    with pytest.raises(ValueError,match='Unrecognized'):relocate_post_cue_evidence(r)


def test_runtime_module_has_no_research_dependencies():
    import inspect; import wattbot_research.cp_context as module
    text=inspect.getsource(module)
    assert 'from repro' not in text and 'from experiments' not in text and 'outputs/research' not in text


def test_wafer_pin_is_opt_in_and_preserves_messages():
    from wattbot_research.cp_context import pin_cp_flash_request
    req={'model':'deepseek/deepseek-v4.1-flash-1017','max_tokens':8192,'stream':False,
         'usage':{'include':True},'temperature':0.0,'reasoning':{'effort':'medium'},
         'provider':{'allow_fallbacks':False},'messages':base()['messages']}
    original=copy.deepcopy(req);pinned=pin_cp_flash_request(req)
    assert req==original and pinned['messages']==req['messages'] and pinned['provider']['only']==['wafer/us']
    assert pin_cp_flash_request(pinned)==pinned
    req['max_tokens']=4096
    with pytest.raises(ValueError,match='contract mismatch'):pin_cp_flash_request(req)


def test_rendered_question_unit_mismatch_rejected():
    with pytest.raises(ValueError,match='question or unit mismatch'):
        construct_cp_from_runtime_inputs(question='other',answer_unit='units',retrieval={'visible_node_ids':[]},render_base=lambda *a:base(),recover=lambda *a:[],visual_record={})
