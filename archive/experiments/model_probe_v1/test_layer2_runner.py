import json
from experiments.model_probe_v1.layer2_runner import run_layer2_citation_lock
Q='What is the value?';U='units'
MSG='Additional info (JSON): '+json.dumps({'answer_unit':U})+'\n\nQuestion: '+Q+'\n\nContext:\n[ref_id=first] The value is 4.\n---\n[ref_id=second] A separate necessary factor is 2.\n---\n\nReturn STRICT JSON with the following keys, in this order:\n- explanation\n\nJSON Answer:'
REQ={'model':'fixed','messages':[{'role':'system','content':'fixed'},{'role':'user','content':MSG}],'max_tokens':8192}
RAW=json.dumps({'explanation':'The value is 4 and factor is 2.','answer':'4','answer_value':'4','ref_id':['first','second'],'other':'preserve'})
META={'first':{},'second':{}}
def test_mock_remove_and_malformed_fail_closed():
    op={'operation':'REMOVE','source_id':'second','verdict':'UNSUPPORTED','claim':'factor is 2','evidence':{'occurrence':2,'quote':'necessary factor is 2'},'justification':'review'}
    def trans(body):
        assert body['max_tokens']==4096 and body['provider']['only']==['wafer/us']
        return {'choices':[{'finish_reason':'stop','message':{'content':json.dumps({'operations':[op]})}}]}
    out,r=run_layer2_citation_lock(REQ,RAW,Q,U,metadata_index=META,transport=trans)
    assert r['changed'] and json.loads(out)['ref_id']==['first'] and json.loads(out)['other']=='preserve'
    out,r=run_layer2_citation_lock(REQ,RAW,Q,U,metadata_index=META,transport=lambda b:{'choices':[{'finish_reason':'stop','message':{'content':'not json'}}]})
    assert out==RAW and r['status']=='error'
