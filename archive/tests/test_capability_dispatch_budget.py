import json,gzip,hashlib
from decimal import Decimal
import pytest
from repro.m1_scn import auto_p3_safe_dispatch as d
from wattbot.common import digest

def request():
 x=next(map(json.loads,gzip.open('outputs/research/capability_first_diagnostic_20261128/CAPABILITY_PILOT_REQUESTS.jsonl.gz','rt')));return {'request':x['request'],'sha':x['canonical_sha256'],'wire_sha':x['wire_sha256']}

def test_8k_reservation_and_no_retry(monkeypatch,tmp_path):
 monkeypatch.setattr(d,'PRIOR',Decimal('.176179676'));monkeypatch.setattr(d,'CAP',Decimal('.235'));req=request();p=tmp_path/'ledger.json';r=Decimal('.041844736')
 with pytest.raises(ValueError,match='below'):d._dispatch_one(p,req,lambda _:None,expected_max_tokens=8192,reservation=r-Decimal('.000000001'))
 with pytest.raises(TimeoutError):d._dispatch_one(p,req,lambda _:(_ for _ in ()).throw(TimeoutError()),expected_max_tokens=8192,reservation=r)
 e=json.loads(p.read_text())['entries'][0];assert e['status']=='uncertain' and Decimal(e['reservation'])==r
 with pytest.raises(RuntimeError,match='unresolved'):d._dispatch_one(p,req,lambda _:None,expected_max_tokens=8192,reservation=r)

def test_8k_cap_and_settlement(monkeypatch,tmp_path):
 monkeypatch.setattr(d,'PRIOR',Decimal('.200'));monkeypatch.setattr(d,'CAP',Decimal('.235'));req=request();p=tmp_path/'ledger.json'
 with pytest.raises(RuntimeError,match='cap'):d._dispatch_one(p,req,lambda _:pytest.fail('must not dispatch'),expected_max_tokens=8192,reservation=Decimal('.041844736'))
