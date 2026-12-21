import copy
from repro.model_capability.prepare import challenger,ROUTE

def test_candidate_preserves_full_native_request_except_model_and_routing():
 x={'model':'m1','provider':{'only':['wafer/us']},'messages':[{'role':'system','content':'native'}, {'role':'user','content':'[ref_id=a] evidence\nJSON Answer:'}],'reasoning':{'effort':'medium'},'max_tokens':8192,'temperature':0,'stream':False,'usage':{'include':True}}
 original=copy.deepcopy(x);y=challenger(x);assert x==original and y['messages']==x['messages'] and y['model']=='google/gemini-3.1-pro-preview' and y['provider']==ROUTE
 assert {k:v for k,v in y.items() if k not in ('model','provider')}=={k:v for k,v in x.items() if k not in ('model','provider')}
