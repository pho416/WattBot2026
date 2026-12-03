import copy
from repro.model_capability.sol_flex_prepare import challenger,ROUTE

def test_flex_medium_preserves_messages_and_supported_fields():
 b={'model':'m1','provider':{'only':['wafer/us']},'messages':[{'role':'system','content':'native'}, {'role':'user','content':'[ref_id=a] evidence\nJSON Answer:'}],'reasoning':{'effort':'medium'},'max_tokens':8192,'temperature':0,'stream':False,'usage':{'include':True}}
 original=copy.deepcopy(b);x=challenger(b);assert b==original and x['messages']==b['messages'] and x['model']=='openai/gpt-6.1-sol' and x['provider']==ROUTE and x['reasoning']=={'effort':'medium'} and 'temperature' not in x
 assert {k:v for k,v in x.items() if k not in ('model','provider')}=={k:v for k,v in b.items() if k not in ('model','provider','temperature')}
