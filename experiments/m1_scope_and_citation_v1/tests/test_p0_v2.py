import copy,json
import pytest
from experiments.m1_scope_and_citation_v1.citation_lock import apply_citation_proposal, _is_text_grounded, _coerce_occurrence
from experiments.m1_scope_and_citation_v1.api_verifier import build_compact_verifier_packet,parse_citation_proposal,make_parsed_verifier
from experiments.m1_scope_and_citation_v1.scope_prompt_v2 import make_scope_v2_request,SCOPE_V2_INSTRUCTIONS
from test_experiments import Q,U,REQ,RAW,META,op

def test_grounding_and_occurrences():
 assert _is_text_grounded('generation off-site', 'gener-\nation off-\nsite')[0]
 assert _is_text_grounded('value is 1,000.00', 'value\nis 1,000.00')[0]
 assert not _is_text_grounded('value 1001', 'value 1000')[0]
 assert _coerce_occurrence(' 3 ') == 3 and _coerce_occurrence(True) is None

def test_fail_closed_tamper_and_isolation():
 good=op('REMOVE','second','2','necessary factor is 2',claim='factor is 2')['operations'][0]
 raw,receipt=apply_citation_proposal(REQ,RAW,Q,U,{'operations':[good]},metadata_index=META)
 assert raw==RAW and not receipt['changed'] and receipt['rejected_operations'][0]['reason']=='unverified semantic attribution'
 bad=copy.deepcopy(good);bad['answer_value']='5'
 out,r=apply_citation_proposal(REQ,RAW,Q,U,{'operations':[bad,good]},lambda *a:'UNSUPPORTED',META)
 assert r['changed'] and r['rejected_operations'][0]['reason']=='unexpected fields'
 a,b=json.loads(RAW),json.loads(out);assert {k:v for k,v in a.items() if k!='ref_id'}=={k:v for k,v in b.items() if k!='ref_id'} and b['ref_id']==['first']
 for field in ('claim','quote'):
  bad=copy.deepcopy(good)
  if field=='claim':bad['claim']='factor is 999'
  else:bad['evidence']['quote']='necessary factor is 999'
  out,r=apply_citation_proposal(REQ,RAW,Q,U,{'operations':[bad]},lambda *a:'UNSUPPORTED',META)
  assert out==RAW and 'numeric value not grounded' in r['reason']

def test_abstention_locked():
 raw=json.dumps({'explanation':'is_blank','answer':'is_blank','answer_value':'is_blank','ref_id':'is_blank'})
 out,r=apply_citation_proposal(REQ,raw,Q,U,op('REMOVE','second',2,'factor is 2'))
 assert raw==out and r['reason']=='abstention locked'

def test_adapter_packet_parser_and_callback():
 packet={'question':'q','answer':'20','answer_value':'20','unit':'','explanation':'As cited in Smith (2020), 20 applies.','original_ref_id':['smith2020'],'abstention':False,'occurrences':[{'source_id':'smith2020','occurrence':1,'text':'first 20'},{'source_id':'other2020','occurrence':2,'text':'value 20'},{'source_id':'smith2020','occurrence':3,'text':'second'},{'source_id':'nothing','occurrence':4,'text':'not mentioned'}]}
 compact=build_compact_verifier_packet(packet,1);assert [x['occurrence'] for x in compact['occurrences']]==[1,2,3]
 text=json.dumps({'operations':[{'operation':'REMOVE','source_id':'smith2020','verdict':'UNSUPPORTED','claim':'20','evidence':{'occurrence':1,'quote':'first 20'},'justification':'reason'}]})
 clean,verdicts=parse_citation_proposal('```json\n'+text+'\n```');assert 'verdict' not in clean['operations'][0] and make_parsed_verifier(verdicts)('REMOVE','smith2020',None,None,None)=='UNSUPPORTED' and make_parsed_verifier(verdicts)('ADD','unknown',None,None,None)=='UNRESOLVED'
 with pytest.raises(ValueError):parse_citation_proposal('{"operations":[{"operation":"KEEP","source_id":"x","verdict":"SUPPORTED","answer_value":5}]}')

def test_scope_opt_in():
 old=copy.deepcopy(REQ);assert make_scope_v2_request(REQ) is REQ
 new=make_scope_v2_request(REQ,enabled=True);assert REQ==old and new['messages'][1:]==old['messages'][1:] and new['messages'][0]['content']==old['messages'][0]['content']+'\n\n'+SCOPE_V2_INSTRUCTIONS
 assert {k:v for k,v in new.items() if k!='messages'}=={k:v for k,v in old.items() if k!='messages'}
