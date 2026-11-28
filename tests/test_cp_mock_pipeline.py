import json
from decimal import Decimal
import pytest
from repro.cp_runtime.mock_pipeline import MockCPRun, MODEL, PROVIDER

ROW={'id':'synthetic','question':'Which model is named?','answer_unit':'name'}
META={'paper':{'id':'paper','title':'Paper','url':'https://example.org','citation':'','year':''}}

def response(content):
 return {'model':MODEL,'provider':'Wafer','usage':{'cost':'0.0000012345'},'choices':[{'finish_reason':'stop','message':{'content':content}}]}

def builder(queries):
 assert queries
 return ({'model':MODEL,'max_tokens':8192,'temperature':0,'reasoning':{'enabled':True,'effort':'medium'},'messages':[{'role':'system','content':'answer'},{'role':'user','content':'[ref_id=paper] evidence JSON Answer:'}]},{'visible_ref_ids':['paper']})

def test_mock_full_pipeline_resume_and_strict_export(tmp_path):
 sent=[]
 def send(body):
  sent.append(body)
  if len(sent)==1: return response('["model name"]')
  return response(json.dumps({'explanation':'The source names it.','answer':'Example','answer_value':'Example','ref_id':['paper']}))
 run=MockCPRun(out_dir=tmp_path,cap=Decimal('.2'),transport=send,existing_reservation=Decimal('.008842312'))
 first=run.run_case(ROW,build_cp_request=builder)
 assert len(sent)==2 and all(b['provider']==PROVIDER for b in sent)
 assert first['prediction']['answer_value']=='Example'
 assert run.run_case(ROW,build_cp_request=builder)==first and len(sent)==2
 assert run.export([ROW],tmp_path/'out.csv',META)==1
 entries=run.ledger._read()['entries']; assert [e['status'] for e in entries]==['completed','completed']
 assert run.ledger.summary()['total_committed_usd']=='0.0000024690'

def test_uncertain_request_retains_reservation_and_is_never_retried(tmp_path):
 calls=[]
 def bad(body): calls.append(body); raise TimeoutError()
 run=MockCPRun(out_dir=tmp_path,cap=Decimal('.2'),transport=bad)
 with pytest.raises(RuntimeError): run.run_case(ROW,build_cp_request=builder)
 with pytest.raises(RuntimeError): run.run_case(ROW,build_cp_request=builder)
 assert len(calls)==1 and run.ledger._read()['entries'][0]['status']=='uncertain'

def test_hard_cap_and_existing_reservation_block_dispatch(tmp_path):
 calls=[]
 run=MockCPRun(out_dir=tmp_path,cap=Decimal('.04'),transport=lambda x:calls.append(x),existing_reservation=Decimal('.008842312'))
 with pytest.raises(RuntimeError): run.run_case(ROW,build_cp_request=builder)
 assert not calls

def test_rebuilt_request_mismatch_never_reused(tmp_path):
 def send(body):
  if body['max_tokens']==256: return response('["model name"]')
  return response(json.dumps({'explanation':'source','answer':'Example','answer_value':'Example','ref_id':['paper']}))
 run=MockCPRun(out_dir=tmp_path,cap=Decimal('.2'),transport=send)
 run.run_case(ROW,build_cp_request=builder)
 def changed(q):
  req,rcpt=builder(q);req['temperature']=0.3;return req,rcpt
 with pytest.raises(ValueError,match='identity'): run.run_case(ROW,build_cp_request=changed)


def test_source_receipt_mismatch_stops_before_m1(tmp_path):
 calls=[]
 def send(body): calls.append(body); return response('["model name"]')
 run=MockCPRun(out_dir=tmp_path,cap=Decimal('.2'),transport=send)
 def bad(q):
  req,rcpt=builder(q);rcpt['visible_ref_ids']=['other'];return req,rcpt
 with pytest.raises(ValueError,match='receipt does not match'):
  run.run_case(ROW,build_cp_request=bad)
 assert len(calls)==1


def test_pin_and_cost_errors_stay_unresolved(tmp_path):
 calls=[]
 def bad(body):
  calls.append(body);r=response('["model name"]');r['provider']='other';return r
 run=MockCPRun(out_dir=tmp_path,cap=Decimal('.2'),transport=bad)
 with pytest.raises(RuntimeError):run.run_case(ROW,build_cp_request=builder)
 assert run.ledger._read()['entries'][0]['status']=='uncertain'
 with pytest.raises(RuntimeError):run.run_case(ROW,build_cp_request=builder)
 assert len(calls)==1


def test_orchestrator_connects_to_stage17_builder_contract(tmp_path,monkeypatch):
 from repro.cp_runtime.mock_pipeline import stage17_builder
 import repro.stage17.submit_pipeline as stage17
 async def fake_stage17(**kwargs):
  row=kwargs['cp_offline_inputs']['rows'][0]
  queries=kwargs['cp_offline_inputs']['p0_queries_by_q'][row['id']]
  assert kwargs['cp_offline_inputs']['visual_receipts_by_q'][row['id']]=={}
  req,receipt=builder(queries)
  receipt['prv_planner']={'final_queries':queries}
  path=kwargs['out_dir']/'checkpoint.jsonl'
  path.write_text(json.dumps({'question_id':row['id'],'final_request':req,'receipt':receipt})+'\n')
  return {'checkpoint':str(path)}
 monkeypatch.setattr(stage17,'run_unified_pipeline',fake_stage17)
 def send(body):
  if body['max_tokens']==256:return response('["model name"]')
  return response(json.dumps({'explanation':'source','answer':'Example','answer_value':'Example','ref_id':['paper']}))
 run=MockCPRun(out_dir=tmp_path/'run',cap=Decimal('.2'),transport=send)
 make=stage17_builder(ROW,visual_record={},build_dir=tmp_path/'build')
 assert run.run_case(ROW,build_cp_request=make)['prediction']['answer_value']=='Example'
 assert run.run_case(ROW,build_cp_request=make)['prediction']['answer_value']=='Example'
