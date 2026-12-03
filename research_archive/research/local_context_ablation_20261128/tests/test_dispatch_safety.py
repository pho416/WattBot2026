import runpy,pytest,json
from pathlib import Path
m=runpy.run_path('outputs/research/local_context_ablation_20261128/run_position_pilot.py')
def test_samples_and_uncertainty(tmp_path):
 b,s=m['frozen'](); row=s[0]; ent=dict(row,ordinal=0); p=tmp_path/'ledger.json';fn=m['dispatch_step']; ok=lambda x:{'usage':{'cost':0.001},'provider':'Wafer','model':m['d'].MODEL}
 fn(p,ent,b[row['question_id']]['request'],ok,lambda:m['PRIOR'])
 with pytest.raises(ValueError):fn(p,ent,b[row['question_id']]['request'],ok,lambda:m['PRIOR'])
 row2=s[1]; ent2=dict(row2,ordinal=1)
 def fail(_):raise TimeoutError('unknown')
 with pytest.raises(TimeoutError):fn(p,ent2,b[row2['question_id']]['request'],fail,lambda:m['PRIOR'])
 assert json.loads(p.read_text())['entries'][-1]['status']=='uncertain'
 with pytest.raises(ValueError):fn(p,ent2,b[row2['question_id']]['request'],ok,lambda:m['PRIOR'])
def test_cap_stops_before_transport(tmp_path):
 b,s=m['frozen']();p=tmp_path/'ledger.json';p.write_text(json.dumps({'prior':str(m['PRIOR']),'cap':str(m['CAP']),'entries':[{'status':'completed','cost':'0.025','ordinal':-1,'question_id':'fake','replicate':1}]})); called=[]
 with pytest.raises(RuntimeError):m['dispatch_step'](p,dict(s[0],ordinal=1),b[s[0]['question_id']]['request'],lambda x:called.append(x),lambda:m['PRIOR'])
 assert not called
