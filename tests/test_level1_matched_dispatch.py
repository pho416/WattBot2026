import json,runpy,pytest
from pathlib import Path
m=runpy.run_path('outputs/research/level1_evidence_ranking_20261128/run_matched_live.py')
def test_reservation_and_no_retry(tmp_path):
 b,s=m['frozen']();x=dict(s[0],ordinal=0);key=(x['question_id'],'A' if x['arm']=='shared_A_B' else x['arm']);p=tmp_path/'l.json';body=b[key]['request'];ok=lambda z:{'provider':'Wafer','model':m['d'].MODEL,'usage':{'cost':.001}};prior=lambda:m['PRIOR'];m['dispatch'](p,x,body,ok,prior)
 with pytest.raises(ValueError):m['dispatch'](p,x,body,ok,prior)
 y=dict(s[1],ordinal=1);key=(y['question_id'],'A' if y['arm']=='shared_A_B' else y['arm'])
 def fail(z):raise TimeoutError()
 with pytest.raises(TimeoutError):m['dispatch'](p,y,b[key]['request'],fail,prior)
 assert json.loads(p.read_text())['entries'][-1]['status']=='uncertain'
 with pytest.raises(ValueError):m['dispatch'](p,y,b[key]['request'],ok,prior)
def test_budget_fails_before_dispatch(tmp_path):
 b,s=m['frozen']();p=tmp_path/'l.json';p.write_text(json.dumps({'prior':str(m['PRIOR']),'cap':str(m['CAP']),'entries':[{'status':'completed','cost':'0.102','question_id':'dummy','arm':'A','replicate':1}]}));x=dict(s[0],ordinal=1);key=(x['question_id'],'A' if x['arm']=='shared_A_B' else x['arm']);calls=[]
 with pytest.raises(RuntimeError):m['dispatch'](p,x,b[key]['request'],lambda z:calls.append(z),lambda:m['PRIOR'])
 assert not calls
