import json
import pytest
from wattbot.cp_inference import run_cp_answer_stage
from repro.stage15.stage15_runner import parse_native_answer
from repro.stage17.submit_pipeline import validate_and_ground_citations
from experiments.model_probe_v1.test_layer2_runner import REQ,RAW,Q,U,META


def test_mocked_answer_stage_runs_three_samples_and_one_verifier():
    seen=[]
    def dispatch(body):
        seen.append(body)
        if len(seen)<=3:content=RAW
        else:
            op={'operation':'REMOVE','source_id':'second','verdict':'UNSUPPORTED','claim':'factor is 2','evidence':{'occurrence':2,'quote':'necessary factor is 2'},'justification':'review'}
            content=json.dumps({'operations':[op]})
        return {'choices':[{'finish_reason':'stop','message':{'content':content}}]}
    out=run_cp_answer_stage(REQ,Q,U,candidate_v2=True,metadata_index=META,dispatch=dispatch,parse_native_answer=parse_native_answer,validate_and_ground_citations=validate_and_ground_citations,serialize=lambda x:x)
    assert len(seen)==4 and out['selected_index']==0 and out['layer2']['changed']
    assert 'second' not in out['output']['ref_id']


def test_baseline_skips_verifier_and_transport_failure_propagates():
    seen=[]
    def dispatch(body):
        seen.append(body);return {'choices':[{'finish_reason':'stop','message':{'content':RAW}}]}
    out=run_cp_answer_stage(REQ,Q,U,candidate_v2=False,metadata_index=META,dispatch=dispatch,parse_native_answer=parse_native_answer,validate_and_ground_citations=validate_and_ground_citations,serialize=lambda x:x)
    assert len(seen)==3 and out['layer2'] is None and seen[0] is REQ
    def fail(_):raise RuntimeError('budget')
    with pytest.raises(RuntimeError,match='budget'):
        run_cp_answer_stage(REQ,Q,U,candidate_v2=False,metadata_index=META,dispatch=fail,parse_native_answer=parse_native_answer,validate_and_ground_citations=validate_and_ground_citations,serialize=lambda x:x)


@pytest.mark.parametrize('value,refs',[('is_blank','is_blank'),('4',['first'])])
def test_candidate_v2_skips_verifier_for_blank_and_single_citation(value,refs):
    obj=json.loads(RAW);obj['answer_value']=value;obj['answer']=value;obj['ref_id']=refs
    seen=[]
    def dispatch(body):
        seen.append(body);return {'choices':[{'finish_reason':'stop','message':{'content':json.dumps(obj)}}]}
    out=run_cp_answer_stage(REQ,Q,U,candidate_v2=True,metadata_index=META,dispatch=dispatch,parse_native_answer=parse_native_answer,validate_and_ground_citations=validate_and_ground_citations,serialize=lambda x:x)
    assert len(seen)==3 and out['layer2'] is None


def test_baseline_fallback_keeps_first_intact_response():
    values=iter(['1','2','3','4','5'])
    def dispatch(body):
        obj=json.loads(RAW);obj['answer_value']=next(values);obj['ref_id']=['first']
        return {'choices':[{'finish_reason':'stop','message':{'content':json.dumps(obj)}}]}
    out=run_cp_answer_stage(REQ,Q,U,candidate_v2=False,metadata_index=META,dispatch=dispatch,parse_native_answer=parse_native_answer,validate_and_ground_citations=validate_and_ground_citations,serialize=lambda x:x)
    assert out['selected_index']==0 and out['output']['answer_value']=='1' and len(out['samples'])==5
