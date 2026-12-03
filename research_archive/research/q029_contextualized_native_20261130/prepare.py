import gzip,json,hashlib,sys,collections
from pathlib import Path
R=Path(__file__).resolve().parents[3];P=R/'outputs/research';O=Path(__file__).parent;sys.path[:0]=[str(R),str(P/'qwen_continuous_signal_audit_20261129'),str(P/'qwen_three_arm_staged_20261129')]
from offline_policy import _parse_main
from wattbot.common import digest
import run_experiment as prior
A=P/'evidence_aware_promotion_20261130/COUNTERFACTUAL_REQUESTS.jsonl.gz';B=P/'hierarchical_group_promotion_20261130/targeted_integration/LD_LDW_REQUESTS.jsonl.gz';L=P/'qwen_three_arm_staged_20261129/EXECUTION_LEDGER.json';s=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert s(A)=='bd66b7a9a9f0afb7cb0f685c0481abe0ac7beb8a8c5e4a686e5fc202133b794a';assert s(B)=='4295517f918eeb4b21cf41017797faa2d35750c99385a4e0bfb58357aa0e7d99';assert s(L)=='df82374f4608910f384a6d1b46ec0bf2a3e7be27b2ed990fc5b347f10bdd852e';prior.prior();state=json.load(open(L));from decimal import Decimal
assert len(state['entries'])==45 and all(e['status']=='completed' for e in state['entries']);assert prior.PRIOR+sum((Decimal(e['cost']) for e in state['entries']),Decimal(0))==Decimal('0.299816644')
rs=[x for f in (A,B) for x in map(json.loads,gzip.open(f,'rt')) if x['question_id']=='q029'];rows={x['arm']:x for x in rs if x['arm'] in ('A','L','LW','LD','LDW')};assert set(rows)=={'A','L','LW','LD','LDW'}
base=rows['A']['request'];m=base['messages'][1]['content'];a,b,c,p,blocks,gaps=_parse_main(m);assert len(blocks)==100
for arm,x in rows.items():
 body=x['request'];wire=json.dumps(body,ensure_ascii=False).encode();assert digest(body)==x['canonical_sha256'] and hashlib.sha256(wire).hexdigest()==x['wire_sha256'];msg=body['messages'][1]['content'];aa,bb,cc,pp,bl,gs=_parse_main(msg);assert (a,b,c,p,gaps)==(aa,bb,cc,pp,gs) and collections.Counter(bl)==collections.Counter(blocks) and m[:a]==msg[:aa] and m[b:]==msg[bb:];assert body['messages'][0]==base['messages'][0] and {k:v for k,v in body.items() if k!='messages'}=={k:v for k,v in base.items() if k!='messages'};assert len(wire)<256000
 assert body['model']=='deepseek/deepseek-v4.1-flash-1017' and body['max_tokens']==8192 and body['temperature']==0 and body['reasoning']=={'effort':'medium'} and body['provider']=={'only':['wafer/us'],'allow_fallbacks':False,'max_price':{'prompt':.036,'completion':.5,'request':0}}
seq=[]
for rep,arms in [(1,['L','LW','LD','LDW']),(2,['LDW','LD','LW','L'])]:
 for arm in arms:
  z=rows[arm];seq.append({'ordinal':len(seq),'question_id':'q029','arm':arm,'replicate':rep,'canonical_sha256':z['canonical_sha256'],'wire_sha256':z['wire_sha256']})
manifest={'question_id':'q029','design':'2x2, Li table always promoted; AWS and Li definition factors','prior_including_q057':'0.299816644','q057_liability_included_once':'0.008842312','cap':'0.350','reservation':'0.041844736','schedule':seq,'source_sha256':{'counterfactual':s(A),'contextual':s(B),'prior_ledger':s(L)},'integrity':'exact bodies, strict reparse, full block multisets, fixed separators and instructions, unchanged configuration','semantic_dependency_closure':'unverified; accepted for this development diagnostic only'}
(O/'FROZEN_DIAGNOSTIC_SCHEDULE.json').write_text(json.dumps(manifest,indent=2)+'\n');print('schedule_sha256',s(O/'FROZEN_DIAGNOSTIC_SCHEDULE.json'));print('sequence',[(x['replicate'],x['arm']) for x in seq])
