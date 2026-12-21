import json
import pytest
from wattbot.grounding.answer_locked_citation import run_layer2_citation_lock
from wattbot.generation.native_answer import parse_native_answer
from wattbot.pipeline.builder import validate_and_ground_citations
from experiments.model_probe_v1.test_layer2_runner import REQ,RAW,Q,U,META
from experiments.model_probe_v1.layer2_runner import run_layer2_citation_lock as old


def call(transport):
    return run_layer2_citation_lock(REQ,RAW,Q,U,metadata_index=META,transport=transport,parse_native_answer=parse_native_answer,validate_and_ground_citations=validate_and_ground_citations)


def test_remove_matches_existing_lock_and_preserves_answer():
    op={'operation':'REMOVE','source_id':'second','verdict':'UNSUPPORTED','claim':'factor is 2','evidence':{'occurrence':2,'quote':'necessary factor is 2'},'justification':'review'}
    def transport(body):
        assert body['max_tokens']==4096 and body['provider']['only']==['wafer/us']
        return {'choices':[{'finish_reason':'stop','message':{'content':json.dumps({'operations':[op]})}}]}
    result,receipt=call(transport); expected,old_receipt=old(REQ,RAW,Q,U,metadata_index=META,transport=transport)
    assert (result,receipt)==(expected,old_receipt)
    before,after=json.loads(RAW),json.loads(result)
    assert after['ref_id']==['first'] and all(before[k]==after[k] for k in ('answer','answer_value','explanation','other'))


def test_malformed_is_closed_and_transport_error_propagates():
    out,receipt=call(lambda _: {'choices':[{'finish_reason':'stop','message':{'content':'bad'}}]})
    assert out==RAW and receipt['status']=='error'
    def fail(_):raise RuntimeError('budget exhausted')
    with pytest.raises(RuntimeError,match='budget exhausted'):call(fail)


def test_add_and_numeric_grounding_match_original():
    from wattbot.grounding.citation_lock import apply_citation_proposal
    from experiments.m1_scope_and_citation_v1.citation_lock import apply_citation_proposal as previous
    raw_obj=json.loads(RAW);raw_obj['ref_id']=['first'];raw=json.dumps(raw_obj)
    operation={'operation':'ADD','source_id':'second','claim':'factor is 2','evidence':{'occurrence':2,'quote':'necessary factor is 2'},'justification':'review'}
    kw={'parse_native_answer':parse_native_answer,'validate_and_ground_citations':validate_and_ground_citations}
    proposal={'operations':[operation]};verifier=lambda *args:'SUPPORTED'
    out,receipt=apply_citation_proposal(REQ,raw,Q,U,proposal,verifier,META,**kw)
    assert (out,receipt)==previous(REQ,raw,Q,U,proposal,verifier,META)
    assert json.loads(out)['ref_id']==['first','second']
    out,receipt=apply_citation_proposal(REQ,raw,Q,U,proposal,None,META,**kw)
    assert out==raw and not receipt['changed']
    operation['evidence']['quote']='necessary factor is 222'
    out,receipt=apply_citation_proposal(REQ,raw,Q,U,proposal,verifier,META,**kw)
    assert out==raw and 'numeric' in receipt['reason']


def test_invalid_sibling_isolated_and_abstention_locked():
    from wattbot.grounding.citation_lock import apply_citation_proposal
    kw={'parse_native_answer':parse_native_answer,'validate_and_ground_citations':validate_and_ground_citations}
    proposal={'operations':[{'operation':'REMOVE','source_id':'second','claim':'factor is 2','evidence':{'occurrence':2,'quote':'necessary factor is 2'},'justification':'review'}, {'operation':'REWRITE','source_id':'first'}]}
    out,receipt=apply_citation_proposal(REQ,RAW,Q,U,proposal,lambda *a:'UNSUPPORTED',META,**kw)
    assert json.loads(out)['ref_id']==['first'] and len(receipt['rejected_operations'])==1
    blank=json.dumps({'explanation':'is_blank','answer':'is_blank','answer_value':'is_blank','ref_id':'is_blank'})
    out,receipt=apply_citation_proposal(REQ,blank,Q,U,proposal,lambda *a:'UNSUPPORTED',META,**kw)
    assert out==blank and not receipt['changed']
