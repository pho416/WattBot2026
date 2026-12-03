import runpy,json,pytest
m=runpy.run_path('outputs/research/unified_evidence_organization_20261128/run_replication.py')
def test_reservation_retry_and_uncertain(tmp_path):
 by,s=m['frozen']();p=tmp_path/'ledger.json';fn=m['dispatch'];x=dict(s[0],ordinal=0);b=by[x['question_id'],x['arm']]['request'];send=lambda _:{'provider':'Wafer','model':m['d'].MODEL,'usage':{'cost':0.001}};prior=lambda:m['PRIOR'];fn(p,x,b,send,prior)
 with pytest.raises(ValueError):fn(p,x,b,send,prior)
 y=dict(s[1],ordinal=1)
 def fail(_):raise TimeoutError()
 with pytest.raises(TimeoutError):fn(p,y,by[y['question_id'],y['arm']]['request'],fail,prior)
 assert json.loads(p.read_text())['entries'][-1]['status']=='uncertain'
 with pytest.raises(ValueError):fn(p,y,by[y['question_id'],y['arm']]['request'],send,prior)
def test_gate_stops_before_send(tmp_path):
 by,s=m['frozen']();p=tmp_path/'ledger.json';p.write_text(json.dumps({'prior':str(m['PRIOR']),'cap':str(m['CAP']),'entries':[{'status':'completed','cost':'0.045','question_id':'fake','arm':'A','replicate':1}]}));x=dict(s[0],ordinal=1);called=[]
 with pytest.raises(RuntimeError):m['dispatch'](p,x,by[x['question_id'],x['arm']]['request'],lambda r:called.append(r),lambda:m['PRIOR'])
 assert not called
