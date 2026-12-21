import io,json,hashlib
from decimal import Decimal
import pytest
import repro.m1_scn.auto_p3_safe_dispatch as d
import wattbot.generation.native_answer as key_module

@pytest.fixture(autouse=True)
def deny_network(monkeypatch):
 def deny(*args,**kwargs):pytest.fail('unexpected network access')
 monkeypatch.setattr(d.urllib.request,'urlopen',deny)

@pytest.fixture
def endpoint():
 return {'data':{'endpoints':[{'tag':'wafer/us','provider_name':'Wafer','status':0,'pricing':{'prompt':'0.000000036','completion':'0.0000005','request':'0'},'context_length':1048576,'max_completion_tokens':943718}]}}

def test_disabled_and_historical_integrity():
 assert d.LIVE_DISPATCH_ENABLED is False
 with pytest.raises(RuntimeError,match='DISABLED'):d.live_dispatch_one(d.frozen_requests()[0])
 assert d.historical_committed()==Decimal('.110991636')
 assert Decimal(1048576)*Decimal('.000000036')+Decimal(16384)*Decimal('.0000005')==d.RES
 assert len(d.frozen_requests())==8

def test_endpoint_rejections(endpoint):
 assert d.validate_endpoint(endpoint)['tag']=='wafer/us'
 for key,value in [('context_length',1048575),('max_completion_tokens',16383),('status',1),('tag','elsewhere')]:
  bad=json.loads(json.dumps(endpoint));bad['data']['endpoints'][0][key]=value
  with pytest.raises(ValueError):d.validate_endpoint(bad)
 for key,value in [('prompt','0.000000037'),('completion','0.0000006'),('request','0.0001')]:
  bad=json.loads(json.dumps(endpoint));bad['data']['endpoints'][0]['pricing'][key]=value
  with pytest.raises(ValueError):d.validate_endpoint(bad)

def test_frozen_body_transport_ledger_and_sequence(monkeypatch,tmp_path,endpoint):
 monkeypatch.setattr(d,'LIVE_DISPATCH_ENABLED',True)
 monkeypatch.setattr(d,'LIVE_LEDGER',tmp_path/'ledger.json')
 monkeypatch.setattr(key_module,'_load_openrouter_key',lambda:'test-key')
 rows=d.frozen_requests();calls=[]
 def fake_open(req,timeout):
  if isinstance(req,str):calls.append(('endpoint',req,timeout));return io.BytesIO(json.dumps(endpoint).encode())
  calls.append(('post',req.full_url,timeout))
  assert req.full_url=='https://openrouter.ai/api/v1/chat/completions'
  assert req.data==json.dumps(rows[0]['request'],ensure_ascii=False).encode()
  assert hashlib.sha256(req.data).hexdigest()==rows[0]['wire_sha256']
  assert req.headers['Authorization']=='Bearer test-key'
  data={'id':'mock','provider':'Wafer','model':d.MODEL,'usage':{'cost':'0.002'},'choices':[{'finish_reason':'stop','message':{'content':'{}'}}]}
  return io.BytesIO(json.dumps(data).encode())
 monkeypatch.setattr(d.urllib.request,'urlopen',fake_open)
 assert d.live_dispatch_one(rows[0])['id']=='mock'
 state=json.loads(d.LIVE_LEDGER.read_text());assert state['entries'][0]['status']=='completed';assert state['entries'][0]['cost']=='0.002'
 with pytest.raises(RuntimeError,match='duplicate'):d.live_dispatch_one(rows[0])
 with pytest.raises(RuntimeError,match='sequence'):d.live_dispatch_one(rows[2])
 assert sum(x[0]=='post' for x in calls)==1

def test_transport_timeout_retains_reservation(monkeypatch,tmp_path,endpoint):
 monkeypatch.setattr(d,'LIVE_DISPATCH_ENABLED',True);monkeypatch.setattr(d,'LIVE_LEDGER',tmp_path/'ledger.json')
 monkeypatch.setattr(key_module,'_load_openrouter_key',lambda:'test-key')
 def fake_open(req,timeout):
  if isinstance(req,str):return io.BytesIO(json.dumps(endpoint).encode())
  raise TimeoutError('mock interrupted')
 monkeypatch.setattr(d.urllib.request,'urlopen',fake_open)
 r=d.frozen_requests()[0]
 with pytest.raises(TimeoutError):d.live_dispatch_one(r)
 state=json.loads(d.LIVE_LEDGER.read_text());e=state['entries'][0];assert e['status']=='uncertain' and Decimal(e['reservation'])==d.RES
 with pytest.raises(RuntimeError,match='unresolved'):d.live_dispatch_one(r)

def test_request_mutation_blocked_before_network(monkeypatch,endpoint):
 monkeypatch.setattr(d,'LIVE_DISPATCH_ENABLED',True)
 r=d.frozen_requests()[0];r['request']['max_tokens']=16383
 with pytest.raises(ValueError,match='frozen'):d.live_dispatch_one(r)

def test_mock_rejects_token_price_and_routing_mutations(tmp_path):
 row=d.frozen_requests()[0]
 for field,value in [('max_tokens',8192),('temperature',1.0)]:
  body=json.loads(json.dumps(row['request']));body[field]=value
  req={'request':body,'sha':d.digest(body),'wire_sha':hashlib.sha256(json.dumps(body,ensure_ascii=False).encode()).hexdigest()}
  with pytest.raises(ValueError):d.mock_dispatch_one(tmp_path/'bad.json',req,lambda _:pytest.fail('must not send'))
 body=json.loads(json.dumps(row['request']));body['provider']['allow_fallbacks']=True
 req={'request':body,'sha':d.digest(body),'wire_sha':hashlib.sha256(json.dumps(body,ensure_ascii=False).encode()).hexdigest()}
 with pytest.raises(ValueError):d.mock_dispatch_one(tmp_path/'bad.json',req,lambda _:pytest.fail('must not send'))

def test_sequential_cap_preserves_settled_cost(tmp_path):
 rows=d.frozen_requests();p=tmp_path/'ledger.json'
 r=rows[0];request={'request':r['request'],'sha':r['canonical_sha256'],'wire_sha':r['wire_sha256']}
 d.mock_dispatch_one(p,request,lambda _:{'provider':'Wafer','model':d.MODEL,'usage':{'cost':'0.029'}})
 r=rows[1];request={'request':r['request'],'sha':r['canonical_sha256'],'wire_sha':r['wire_sha256']}
 with pytest.raises(RuntimeError,match='cap'):d.mock_dispatch_one(p,request,lambda _:pytest.fail('cap must prevent sending'))
 assert len(json.loads(p.read_text())['entries'])==1

def test_price_ceiling_is_required(tmp_path):
 row=d.frozen_requests()[0];body=json.loads(json.dumps(row['request']));body['provider']['max_price']['completion']=0.51
 request={'request':body,'sha':d.digest(body),'wire_sha':hashlib.sha256(json.dumps(body,ensure_ascii=False).encode()).hexdigest()}
 with pytest.raises(ValueError):d.mock_dispatch_one(tmp_path/'ledger.json',request,lambda _:pytest.fail('invalid price must prevent sending'))
