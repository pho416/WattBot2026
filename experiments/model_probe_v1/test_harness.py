import copy,json
from decimal import Decimal
from pathlib import Path
import pytest
from experiments.model_probe_v1 import harness as h

def test_frozen_transform_and_mock_parse_ground_score(tmp_path):
    requests=h.load_frozen(['q025']);original=requests['q025'];before=copy.deepcopy(original)
    body=h.make_request(original,'test/model','m1_scope_v2','test/route',Decimal('1'),Decimal('2'))
    assert original==before and body['messages'][1:]==before['messages'][1:]
    assert body['messages'][0]['content'].startswith(before['messages'][0]['content']+'\n\n')
    assert {k:v for k,v in body.items() if k not in ('messages','model','provider')}=={k:v for k,v in before.items() if k not in ('messages','model','provider')}
    d=json.loads(h.EXPOSED_RESULTS.read_text());sample=next(z for z in d['questions'] if z['question_id']=='q025')['samples'][0]
    response={'model':'test/model','provider':'Test','usage':{'cost':'0.001','prompt_tokens':12,'completion_tokens':8},'choices':[{'finish_reason':'stop','message':{'content':sample['raw']}}]}
    ledger=tmp_path/'mock.json';called=[]
    state=h.run(['q025'],requests,'test/model','baseline','test/route',(Decimal('1'),Decimal('2')),Decimal('1'),Decimal('0.2'),100000,ledger,lambda b:(called.append(b) or response),lambda *a:{'provider_name':'Test'})
    assert state['status']=='completed' and len(called)==1
    e=state['entries'][0];assert e['status']=='settled' and e['usage']==response['usage'] and e['raw_output']==sample['raw'] and e['finish_reason']=='stop' and abs(e['evaluation']['official_score']-sample['official_score'])<1e-9
    assert e['evaluation']['grounded']['answer_value']==sample['parsed']['answer_value']
    with pytest.raises(ValueError):h.run(['q025'],requests,'test/model','baseline','test/route',(Decimal('1'),Decimal('2')),Decimal('1'),Decimal('.2'),100000,ledger,lambda b:response,lambda *a:{'provider_name':'Test'})

def test_guard_never_calls_transport(tmp_path):
    req=h.load_frozen(['q025']);called=[]
    result=h.run(['q025'],req,'model','baseline','route',(Decimal('1'),Decimal('2')),Decimal('.6'),Decimal('.2'),100000,tmp_path/'guard.json',lambda b:called.append(b),lambda *a:{'provider_name':'X'})
    assert result['status']=='budget_interruption' and called==[] and result['entries']==[]
