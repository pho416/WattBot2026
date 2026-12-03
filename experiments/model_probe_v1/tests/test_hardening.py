import ast,copy,hashlib,json,re,socket,threading,time
from decimal import Decimal
from pathlib import Path
import pytest
from experiments.model_probe_v1 import consensus_policy as c,harness as h,layer2_runner as layer
from experiments.m1_scope_and_citation_v1.scope_prompt_v2 import make_scope_v2_request
from repro.stage17.submit_pipeline import load_metadata_index

@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    monkeypatch.setattr(socket,'socket',lambda *a,**k: (_ for _ in ()).throw(AssertionError('network disabled')))

def test_grounding_precedence_and_wrappers():
    r={'answer_value':'4','ref_id':['doc1','doc2']}
    for g in ({'status':'na_blanked','kept':[]},{'status':'ok','kept':['doc1']},{'status':'ok','kept':'doc1,doc2'},{'status':'ok','kept':['doc1','doc1']}):
        assert not c.should_run_layer2_citation_lock({**r,'grounding':g})
    assert c.should_run_layer2_citation_lock({**r,'grounding':{'status':'ok','kept':['doc1','doc2']}})
    assert not c.should_run_layer2_citation_lock({**r,'answer_value':'is_blank'}, {'kept':['a','b']})
    assert c.should_run_layer2_citation_lock({**r,'grounding':{'kept':[]}}, {'kept':['a','b']})
    assert not c.should_run_layer2_citation_lock({**r,'grounding':{'kept':['a','b']}}, {'kept':['a']})
    assert c.should_run_layer2_citation_lock({'parsed':{'answer_value':'4','ref_id':"['doc1','doc2']"}})
    assert not c.should_run_layer2_citation_lock({'grounded':{'answer_value':'4','ref_id':['a','b'],'grounding':{'kept':['a']}}})
    assert c.should_run_layer2_citation_lock({'answer_value':'1','ref_id':"['agl2025','glc2025']"})

@pytest.mark.parametrize('v',[float('nan'),float('inf'),float('-inf'),-.001,True,'0.002'])
def test_bad_tolerances(v):
    for f in (lambda:c.answers_match('1','1',v),lambda:c.cluster_votes([],v),lambda:c.select_e5_vote([],v),lambda:c.evaluate_pro_flash_gate('1','1',v)):
        with pytest.raises(ValueError):f()

def test_numeric_and_historical_replay():
    assert c.answers_match('119.5','119.3') and not c.answers_match('119.5','119.3',0.0) and not c.answers_match('2.9','2.907')
    assert c.answers_match('0','0.0') and not c.answers_match('0','1e-15')
    P=Path('outputs/research');data=json.loads((P/'cp_full60_stability_prep_20261128/STABILITY_59_F1_RESULTS.json').read_text());base=json.loads((P/'e5_aggregation_audit_20261129/E5_BASELINE_REPRODUCTION.json').read_text());idx={x['question_id']:x['selected_index']-1 for x in base['actual_prefixes']};tally=[0,0,0]
    for q in data['questions']:
        old=q['samples'][idx[q['question_id']]];new=q['samples'][c.select_e5_vote(q['samples'])['selected_index']];delta=Decimal(str(new['official_score']))-Decimal(str(old['official_score']));tally[0 if delta>0 else 1 if delta==0 else 2]+=1
    assert tally==[0,59,0]

def test_prompt_hash_and_idempotence():
    req=h.load_frozen(['q171'])['q171'];original=copy.deepcopy(req);one=make_scope_v2_request(req,enabled=True);two=make_scope_v2_request(one,enabled=True)
    assert req==original and one==two and one is not two
    assert hashlib.sha256(one['messages'][0]['content'].encode()).hexdigest()=='78dc922cbc51563eb921211202ba3b54fcbe5ec7ebcd27c853d45957ac5b25f9'

def _q171():
    P=Path('outputs/research');req=h.load_frozen(['q171'])['q171'];screen=json.loads((P/'screen_a_m1_scope_v2_20261201/SCREEN_A_10Q_RESULTS.json').read_text());raw=next(r['raw_response'] for r in screen['rows'] if r['question_id']=='q171');ledger=json.loads((P/'candidate_v2_preprod_verify_20261201/EXECUTION_LEDGER.json').read_text());entry=next(e for e in ledger['entries'] if e['question_id']=='q171');user=req['messages'][1]['content'];q=user.split('Question: ',1)[1].split('\n\nContext:',1)[0].strip();u=json.loads(user.split('Additional info (JSON): ',1)[1].split('\n',1)[0])['answer_unit'];return req,raw,entry,q,u

@pytest.mark.parametrize('exc',[TimeoutError('x'),ConnectionError('x'),RuntimeError('budget exceeded')])
def test_transport_errors_propagate(exc):
    req,raw,e,q,u=_q171()
    def trans(body):raise exc
    with pytest.raises(type(exc)):layer.run_layer2_citation_lock(req,raw,q,u,metadata_index=load_metadata_index(),transport=trans)

def test_q171_replay_and_malformed():
    req,raw,e,q,u=_q171();meta=load_metadata_index()
    def trans(body):
        assert body==e['request'];return e['response']
    out,r=layer.run_layer2_citation_lock(req,raw,q,u,metadata_index=meta,transport=trans)
    assert r['status']=='applied' and json.loads(out)['ref_id']==['agl2025']
    for field in ('answer_value','answer','explanation'):
        def token(s):
            m=re.search('"'+field+'"\\s*:\\s*',s);_,end=json.JSONDecoder().raw_decode(s,m.end());return s[m.end():end]
        assert token(raw)==token(out)
    for value in ('not JSON','{"operations":1}'):
        out,r=layer.run_layer2_citation_lock(req,raw,q,u,metadata_index=meta,transport=lambda _: {'choices':[{'finish_reason':'stop','message':{'content':value}}]})
        assert out==raw and r['status']=='error' and r['changed'] is False

def test_invariance_guard(monkeypatch):
    req,raw,e,q,u=_q171();bad=json.loads(raw);bad['answer_value']='evil'
    monkeypatch.setattr(layer,'apply_citation_proposal',lambda *a,**k:(json.dumps(bad),{'changed':True,'status':'applied'}))
    out,r=layer.run_layer2_citation_lock(req,raw,q,u,metadata_index=load_metadata_index(),transport=lambda _:e['response'])
    assert out==raw and r['status']=='error' and 'invariance' in r['reason']

def test_shared_lock_and_budget(tmp_path,monkeypatch):
    assert h.PRIOR==Decimal('0.647068157')
    req=h.load_frozen(['q025']);sample=next(z for z in json.loads(h.EXPOSED_RESULTS.read_text())['questions'] if z['question_id']=='q025')['samples'][0]
    response={'model':'test/model','provider':'Test','usage':{'cost':'0.08','prompt_tokens':12,'completion_tokens':8},'choices':[{'finish_reason':'stop','message':{'content':sample['raw']}}]}
    shared=tmp_path/'shared.json';started=threading.Event();release=threading.Event();called=[];results={}
    def transport(body):called.append(body);started.set();assert release.wait(10);return response
    def worker(name):results[name]=h.run(['q025'],req,'test/model','baseline','test/route',(Decimal('0'),Decimal('0')),Decimal('.15'),Decimal('.1'),100000,tmp_path/(name+'.json'),transport,lambda *a:{'provider_name':'Test'},budget_ledger=shared,prior_override=Decimal('0'))
    a=threading.Thread(target=worker,args=('a',));b=threading.Thread(target=worker,args=('b',));a.start();assert started.wait(10);b.start();time.sleep(.15);assert 'b' not in results;release.set();a.join(20);b.join(20)
    assert results['a']['status']=='completed' and results['b']['status']=='budget_interruption' and len(called)==1
    assert json.loads(shared.read_text())=={'committed':'0.08','pending':None}
    # A new ledger cannot lower the recorded shared committed value.
    state=h.run(['q025'],req,'test/model','baseline','test/route',(Decimal('0'),Decimal('0')),Decimal('.15'),Decimal('.1'),100000,tmp_path/'c.json',lambda _:pytest.fail('transport invoked'),lambda *a:{'provider_name':'Test'},budget_ledger=shared,prior_override=Decimal('0'))
    assert state['status']=='budget_interruption'

def test_cross_process_lock(tmp_path):
    import multiprocessing
    ctx=multiprocessing.get_context('fork');entered=ctx.Event();release=ctx.Event();output=ctx.Queue();shared=tmp_path/'authority.json';req=h.load_frozen(['q025'])
    sample=next(z for z in json.loads(h.EXPOSED_RESULTS.read_text())['questions'] if z['question_id']=='q025')['samples'][0]
    response={'model':'test/model','provider':'Test','usage':{'cost':'0.08','prompt_tokens':12},'choices':[{'finish_reason':'stop','message':{'content':sample['raw']}}]}
    def worker(name):
        def transport(body):entered.set();assert release.wait(10);return response
        try:
            state=h.run(['q025'],req,'test/model','baseline','test/route',(Decimal(0),Decimal(0)),Decimal('.15'),Decimal('.1'),100000,tmp_path/(name+'.json'),transport,lambda *a:{'provider_name':'Test'},budget_ledger=shared,prior_override=Decimal(0));output.put((name,state['status']))
        except Exception as exc:output.put((name,type(exc).__name__+': '+str(exc)))
    first=ctx.Process(target=worker,args=('first',));second=ctx.Process(target=worker,args=('second',));first.start();assert entered.wait(10);second.start();time.sleep(.2);assert output.empty();release.set();first.join(20);second.join(20);assert first.exitcode==0 and second.exitcode==0
    assert dict([output.get(timeout=3),output.get(timeout=3)])=={'first':'completed','second':'budget_interruption'}

def test_pending_budget_stops_future_run(tmp_path):
    shared=tmp_path/'authority.json';shared.write_text(json.dumps({'committed':'0.1','pending':{'reservation':'0.1'}}))
    with pytest.raises(RuntimeError,match='unresolved'):
        h.run([],{},'m','baseline','r',(Decimal(0),Decimal(0)),Decimal(1),Decimal('.1'),100000,tmp_path/'run.json',lambda b:None,lambda *a:None,budget_ledger=shared,prior_override=Decimal(0))
