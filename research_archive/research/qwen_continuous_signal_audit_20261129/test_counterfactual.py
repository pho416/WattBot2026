import hashlib
from offline_policy import promote
h=lambda x:hashlib.sha256(x.encode()).hexdigest()
e={'question_sha256':'q','instruction_sha256':'i','checkpoint':'c'}
def make(last='---'):
 blocks=[f'[ref_id=s{i}] text {i}\n---' for i in range(4)];blocks[-1]=f'[ref_id=s3] final\n{last}'
 msg='Rules\n\nQuestion: X?\n\nContext:\n'+'\n'.join(blocks)+'\n\nReturn STRICT JSON with keys.\n\nJSON Answer:'
 return {'messages':[{'role':'system','content':'S'},{'role':'user','content':msg}]},blocks
def scores(b,values):return {i:{'score':v,'evidence_sha256':h(b[i]),**e} for i,v in enumerate(values)}
def run(r,b,v,**kw):return promote(r,scores=scores(b,v),expected=e,enabled=True,allow_unverified_closure=True,**kw)
def test_sort_ties_and_groups_protection():
 r,b=make(); o,z=run(r,b,[.2,.5,.5,-1],score_order=True);assert z['order']==[1,2,0,3]
 o,z=run(r,b,[.2,.5,.5,-1],score_order=True,atomic_groups=[(0,1)],protected=[2]);assert z['order']==[0,1,2,3]
def test_reparse_failure_and_default_off():
 r,b=make(last='unterminated');assert promote(r)[0] is r
 for sort in (False,True):
  o,z=run(r,b,[-1,-1,-1,1],score_order=sort);assert o is r and z['fail_closed'].startswith('output_reparse_failed')
def test_mismatched_binding_fails_closed():
 r,b=make();s=scores(b,[0,1,0,0]);s[1]['evidence_sha256']='wrong';o,z=promote(r,scores=s,expected=e,enabled=True,allow_unverified_closure=True,score_order=True);assert o is r and z['fail_closed']=='score_evidence_hash_mismatch'
