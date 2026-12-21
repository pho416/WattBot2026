import copy,json
from experiments.m1_scope_and_citation_v1.citation_lock import apply_citation_proposal,build_packet
from experiments.m1_scope_and_citation_v1.scope_prompt import make_scope_request,SCOPE_INSTRUCTIONS
from wattbot.generation.native_answer import parse_native_answer

Q='What is the value?';U='units'
MSG='Additional info (JSON): '+json.dumps({'answer_unit':U})+'\n\nQuestion: '+Q+'\n\nContext:\n[ref_id=first] The value is 4.\n---\n[ref_id=second] A separate necessary factor is 2.\n---\n\nReturn STRICT JSON with the following keys, in this order:\n- explanation\n\nJSON Answer:'
REQ={'model':'fixed','messages':[{'role':'system','content':'fixed'},{'role':'user','content':MSG}],'max_tokens':8192}
RAW=json.dumps({'explanation':'The value is 4 and factor is 2.','answer':'4','answer_value':'4','ref_id':['first','second'],'other':'preserve'})
META={'first':{},'second':{}}
def op(kind,source,occ,quote,claim='value is 4'):
 return {'operations':[{'operation':kind,'source_id':source,'claim':claim,'evidence':{'occurrence':occ,'quote':quote},'justification':'evidence review'}]}

def test_lock_add_remove_and_all_fields():
 one=json.loads(RAW);one['ref_id']=['first'];raw=json.dumps(one);proposal=op('ADD','second',2,'necessary factor is 2',claim='factor is 2');out,r=apply_citation_proposal(REQ,raw,Q,U,proposal,lambda *a:'SUPPORTED',META);assert r['changed'];new=json.loads(out);assert {k:v for k,v in new.items() if k!='ref_id'}=={k:v for k,v in one.items() if k!='ref_id'} and new['ref_id']==['first','second']; assert parse_native_answer(raw,Q,U,deterministic_v2=True)['answer_value']==parse_native_answer(out,Q,U,deterministic_v2=True)['answer_value']
 # Full semantic coverage must be supplied by a trusted host verifier; test
 # only demonstrates mutation boundary, not semantic verification quality.
 out,r=apply_citation_proposal(REQ,RAW,Q,U,op('REMOVE','second',2,'necessary factor is 2',claim='factor is 2'),lambda *a:'UNSUPPORTED',META);assert r['changed'] and json.loads(out)['other']=='preserve'

def test_invalid_fails_closed():
 for bad in [{'operations':[{'operation':'REWRITE','source_id':'first'}]},{'operations':[{'operation':'KEEP','source_id':'first','extra':1}]},op('ADD','missing',1,'value is 4'),op('REMOVE','second',2,'not-a-real-quote',claim='factor is 2')]:
  out,r=apply_citation_proposal(REQ,RAW,Q,U,bad,lambda *a:'SUPPORTED',META);assert out==RAW and r['status']=='rejected'

def test_unsupported_add_and_unresolved_removal_and_auxiliary():
 one=json.loads(RAW);one['ref_id']=['first'];raw=json.dumps(one)
 out,r=apply_citation_proposal(REQ,raw,Q,U,op('ADD','second',2,'necessary factor is 2',claim='factor is 2'),lambda *a:'UNRESOLVED',META);assert out==raw
 out,r=apply_citation_proposal(REQ,RAW,Q,U,op('REMOVE','second',2,'necessary factor is 2',claim='factor is 2'),lambda *a:'SUPPORTED',META);assert out==RAW
 assert len(build_packet(REQ,raw,Q,U)['occurrences'])==2

def test_na_and_scope_optin():
 raw=json.dumps({'explanation':'is_blank','answer':'is_blank','answer_value':'is_blank','ref_id':'is_blank'});out,r=apply_citation_proposal(REQ,raw,Q,U,{'operations':[]});assert out==raw
 before=copy.deepcopy(REQ);assert make_scope_request(REQ) is REQ;new=make_scope_request(REQ,enabled=True);assert REQ==before and new['messages'][1:]==REQ['messages'][1:] and new['max_tokens']==8192 and new['messages'][0]['content'].endswith(SCOPE_INSTRUCTIONS)
 for v in ['q025','q029','luccioni','talukder','jegham','hydro','gpu','server','ppa']:
  assert v not in SCOPE_INSTRUCTIONS.casefold()

def test_missing_metadata_malformed_and_verifier_exception_fail_closed():
 proposal=op('REMOVE','second',2,'necessary factor is 2',claim='factor is 2')
 for verify,metadata in [(lambda *a:'UNSUPPORTED',{}),(lambda *a:(_ for _ in ()).throw(RuntimeError('verifier failed')),META)]:
  out,r=apply_citation_proposal(REQ,RAW,Q,U,proposal,verify,metadata);assert out==RAW and r['status']=='rejected'
 raw='{"answer_value":';out,r=apply_citation_proposal(REQ,raw,Q,U,{'operations':[]});assert out==raw and r['status']=='rejected'

def test_empty_citations_and_other_field_mutation_are_impossible():
 # The proposal interface rejects arbitrary field edits and dropping every source.
 bad={'operations':[],'answer_value':'5'};assert apply_citation_proposal(REQ,RAW,Q,U,bad)[0]==RAW
 one=json.loads(RAW);one['ref_id']=['first'];raw=json.dumps(one);proposal=op('REMOVE','first',1,'value is 4');out,r=apply_citation_proposal(REQ,raw,Q,U,proposal,lambda *a:'UNSUPPORTED',META);assert out==raw and r['status']=='rejected'
