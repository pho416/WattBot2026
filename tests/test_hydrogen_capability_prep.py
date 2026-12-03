import copy
from repro.model_capability.hydrogen_prepare import challenger,ROUTE

def test_hydrogen_changes_only_model_route_and_requested_effort():
 b={'model':'m1','provider':{'only':['wafer/us']},'messages':[{'role':'system','content':'native'}, {'role':'user','content':'[ref_id=a] evidence\nJSON Answer:'}],'reasoning':{'effort':'medium'},'max_tokens':8192,'temperature':0,'stream':False,'usage':{'include':True}}
 old=copy.deepcopy(b);x=challenger(b);assert b==old and x['messages']==b['messages'] and x['model']=='google/gemini-4-hydrogen' and x['provider']==ROUTE and x['reasoning']=={'effort':'high'}
 assert {k:v for k,v in x.items() if k not in ('model','provider','reasoning')}=={k:v for k,v in b.items() if k not in ('model','provider','reasoning')}
