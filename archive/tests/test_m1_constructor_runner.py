import json,gzip
from decimal import Decimal
import pytest
from repro.m1_scn import run_m1_constructor_diagnostic as r

def make_response(row,valid=True):
 msg=row['request']['messages'][1]['content']; paths=json.loads(msg.split('Candidate paths (neutral IDs):\n',1)[1].split('\n\nReturn the requested constructor JSON:',1)[0]);opts=[{'option_id':f'opt_{i}','description':'scope','candidate_ids':[p['path_id']],'supporting_refs':[]} for i,p in enumerate(paths)]
 if not valid:opts[0]['candidate_ids']=[]
 result={'disagreements':[],'options':opts};return {'choices':[{'finish_reason':'stop','message':{'content':json.dumps(result)}}]}

def test_frozen_and_prior():
 _,rows=r.frozen();assert len(rows)==4;assert r.prior_committed()==Decimal('.139112496')

def test_freeze_eight_dependent_requests(monkeypatch,tmp_path):
 _,rows=r.frozen();ledger=tmp_path/'ledger.json';plan=tmp_path/'plan.json';seal=tmp_path/'plan.sha';monkeypatch.setattr(r,'LEDGER',ledger);monkeypatch.setattr(r,'PLAN',plan);monkeypatch.setattr(r,'SEAL',seal)
 ledger.write_text(json.dumps({'entries':[{'sha':x['canonical_sha256'],'status':'completed','cost':'0.001','response':make_response(x)} for x in rows]}))
 p=r.freeze_resolvers(rows);assert len(p['requests'])==8 and all(v['status']=='valid' for v in p['audit'].values());assert r.sha(plan)==seal.read_text().strip()
 with pytest.raises(RuntimeError):r.freeze_resolvers(rows)

def test_invalid_constructor_preserves_and_no_resolver(monkeypatch,tmp_path):
 _,rows=r.frozen();monkeypatch.setattr(r,'LEDGER',tmp_path/'ledger.json');monkeypatch.setattr(r,'PLAN',tmp_path/'plan.json');monkeypatch.setattr(r,'SEAL',tmp_path/'plan.sha')
 r.LEDGER.write_text(json.dumps({'entries':[{'sha':x['canonical_sha256'],'status':'completed','cost':'0.001','response':make_response(x,i!=1)} for i,x in enumerate(rows)]}))
 p=r.freeze_resolvers(rows);assert len(p['requests'])==6 and p['audit']['q029']['status']=='invalid_preserve_e5'
