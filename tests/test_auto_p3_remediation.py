import csv,gzip,hashlib,json
from decimal import Decimal
import pytest
from repro.m1_scn.auto_p3_remediation import P,COHORT,PROVIDER,signature,value_in_excerpt
from repro.m1_scn.auto_p3_safe_evaluator import decide,freeze_decisions,evaluate_frozen_decisions
from repro.m1_scn.auto_p3_safe_dispatch import mock_dispatch_one,main,RES,PRIOR,CAP
from wattbot.common import digest

def mapping():return json.loads((P/'AUTO_P3_REMEDIATED_OPTION_MAPPING.json').read_text())['cases']
def requests():return [json.loads(x) for x in gzip.open(P/'AUTO_P3_REMEDIATED_8_REQUESTS.jsonl.gz','rt')]

def test_identity_and_separation():
 cases=mapping();rows=requests();assert len(rows)==8
 cp={r['question_id']:r['request'] for r in map(json.loads,gzip.open(P/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if r['question_id'] in COHORT}
 for r in rows:
  b=r['request'];assert b['provider']==PROVIDER and b['max_tokens']==16384
  assert cp[r['question_id']]['messages'][1]['content'] in b['messages'][1]['content']
  assert 'Answer_unit: \n' not in b['messages'][1]['content'][:500]
  assert digest(b)==r['canonical_sha256'] and hashlib.sha256(json.dumps(b,ensure_ascii=False).encode()).hexdigest()==r['wire_sha256']
  assert len(json.dumps(b,ensure_ascii=False).encode())<=256000
 for c in cases.values():
  assert c['options'][0]['mapping']['candidate_id']=='E5'
  assert len({o['mapping']['candidate_id'] for o in c['options']})==len(c['options'])
  for o in c['options'][1:]:
   if o['mapping']['replacement_eligible']:assert all(op['passage_authenticated'] for op in o['operands'])
 assert signature({'input_operands':[{'value':1}]})!=signature({'input_operands':[{'value':2}]})
 assert value_in_excerpt(70000000000,'about 70 billion kWh')

def test_unknown_can_resolve_but_bad_sources_and_contradictions_cannot():
 opts=mapping()['q029']['options'];o=next(o for o in opts if o['mapping']['candidate_id']=='C2_li2025b_3.1');assert o['semantic_support']=='unknown' and o['mapping']['replacement_eligible']
 support={'condition':'required','evidence_refs':o['mapping']['refs'],'rationale':'The source supports this measurement scope.'}
 p={'finish_reason':'stop','parsed':{'preservation_recommendation':'resolve_to_option','confidence':.9,'resolved_option_id':o['option_id'],'option_classifications':{o['option_id']:support}}}
 assert decide(opts,p,p)['action']=='apply_b2_candidate'
 bad=json.loads(json.dumps(p));bad['parsed']['option_classifications'][o['option_id']]['evidence_refs']=['invented']
 assert decide(opts,bad,bad)['action']=='preserve_e5'
 bad=json.loads(json.dumps(opts));next(x for x in bad if x['option_id']==o['option_id'])['arithmetic_state']='contradicted'
 assert decide(bad,p,p)['action']=='preserve_e5'
 bad=json.loads(json.dumps(opts));next(x for x in bad if x['option_id']==o['option_id'])['operands'][0]['passage_authenticated']=False
 assert decide(bad,p,p)['action']=='preserve_e5'

def test_score_only_after_freezing(tmp_path):
 gold={}
 with open('data/raw/train_QA.csv',newline='',encoding='utf-8-sig') as f:
  for row in csv.DictReader(f):
   if row['id'] in ('q004','q029'):gold[row['id']]=row
 assert len(gold)==2
 decisions=[]
 for q,a,refs in [('q029','10',mapping()['q029']['options'][0]['mapping']['refs']),('q029','17.22',gold['q029']['ref_id']),('q004','40.1',gold['q004']['ref_id']),('q004','40',gold['q004']['ref_id'])]:
  decisions.append({'question_id':q,'answer_value':a,'refs':refs})
 gp=tmp_path/'gold.json';gp.write_text(json.dumps(gold));path=tmp_path/'decisions.json';sha=freeze_decisions(path,decisions)
 with pytest.raises(ValueError):evaluate_frozen_decisions(path,'invalid',tmp_path/'missing')
 scores=evaluate_frozen_decisions(path,sha,gp)
 assert [round(x['score'],2) for x in scores]==[.15,1,.25,1]

def test_mock_ledger_no_retry_and_live_disabled(tmp_path):
 with pytest.raises(RuntimeError):main()
 r=requests()[0];r={'request':r['request'],'sha':r['canonical_sha256'],'wire_sha':r['wire_sha256']};p=tmp_path/'ledger.json'
 def failure(_):raise TimeoutError()
 with pytest.raises(TimeoutError):mock_dispatch_one(p,r,failure)
 state=json.loads(p.read_text());assert state['entries'][0]['status']=='uncertain' and Decimal(state['entries'][0]['reservation'])==RES
 assert Decimal(state['prior_including_q057'])==PRIOR and PRIOR+RES<CAP
 with pytest.raises(RuntimeError):mock_dispatch_one(p,r,lambda _:None)

def test_mock_settles_and_blocks_cap_and_duplicates(tmp_path):
 r=requests()[0];r={'request':r['request'],'sha':r['canonical_sha256'],'wire_sha':r['wire_sha256']};p=tmp_path/'settled.json'
 response={'provider':'Wafer','model':r['request']['model'],'usage':{'cost':'0.002'}}
 assert mock_dispatch_one(p,r,lambda _:response)==response
 assert json.loads(p.read_text())['entries'][0]['cost']=='0.002'
 with pytest.raises(RuntimeError):mock_dispatch_one(p,r,lambda _:response)
 p2=tmp_path/'cap.json';p2.write_text(json.dumps({'prior_including_q057':str(PRIOR),'cap':str(CAP),'entries':[{'status':'completed','cost':'0.04','sha':'old'}]}))
 with pytest.raises(RuntimeError,match='cap'):mock_dispatch_one(p2,r,lambda _:pytest.fail('must not send'))

def test_mock_wrong_provider_retains_liability(tmp_path):
 r=requests()[0];r={'request':r['request'],'sha':r['canonical_sha256'],'wire_sha':r['wire_sha256']};p=tmp_path/'wrong.json'
 with pytest.raises(ValueError):mock_dispatch_one(p,r,lambda _:{'provider':'wrong','model':r['request']['model'],'usage':{'cost':'0.002'}})
 assert json.loads(p.read_text())['entries'][0]['status']=='uncertain'

def test_unit_dimensions_and_unknown():
 from repro.m1_scn.auto_p3_remediation import unit_state
 assert unit_state('multiplier','times')=='verified'
 assert unit_state('kWh','liters')=='contradicted'
 assert unit_state('kWh','ambiguous')=='unknown'
