import json,re,sys,collections
from pathlib import Path
from decimal import Decimal
R=Path(__file__).resolve().parents[3]; O=Path(__file__).parent;sys.path[:0]=[str(R),str(R/'outputs/research/qwen_three_arm_staged_20261129'),str(O)]
import Score as sc
from repro.stage15.stage15_runner import parse_native_answer
from repro.stage17.submit_pipeline import load_metadata_index,validate_and_ground_citations
from run_experiment import decision
from run_authorized import verify
body=verify(); gold=json.load(open(R/'outputs/research/cp_offline_review_20261128/gold_exposed_60.json'))['q009'];meta=load_metadata_index(); ledger=json.load(open(O/'EXECUTION_LEDGER.json')); es=ledger['entries']; assert len(es)==5 and all(e['status']=='completed' for e in es); visible=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)',body['messages'][1]['content']));rows=[]
for e in es:
 content=e['response']['choices'][0]['message']['content'];p=parse_native_answer(content,gold['question'],gold['answer_unit'],deterministic_v2=True);p,_=validate_and_ground_citations(p,visible_refs=visible,metadata_index=meta);assert p['answer_value']==e['answer_value'];bits=sc.row_bits(gold,p);pr,rc,f=sc.ref_prf(gold['ref_id'],p['ref_id']);rows.append({'replicate':e['replicate'],'answer':p['answer_value'],'citations':p['ref_id'],'explanation':p.get('explanation'),'correct':bool(bits['val']),'answerability':float(bits['na']),'precision':pr,'recall':rc,'f1':f,'official':.75*bits['val']+.2*f+.05*bits['na'],'cost':e['cost']})
def mean(k):return sum(r[k] for r in rows[:3])/3
native={k:mean(k) for k in ['correct','precision','recall','f1','official','answerability']};native.update(exact_consistency=max(collections.Counter(r['answer'] for r in rows[:3]).values())/3,oracle=max(r['official'] for r in rows[:3]));d=decision([r['answer'] for r in rows]);c=sum((Decimal(e['cost']) for e in es),Decimal());out={'responses':rows,'native_first_three':native,'e5_decision':d,'e5_selected':rows[d['selected_index']],'e5_prefix_oracle':max(r['official'] for r in rows[:d['used']]),'additional_cost':str(c),'cumulative_including_q057':str(Decimal(ledger['prior_including_q057'])+c),'historical_factorial':json.load(open(R/'outputs/research/qwen_three_arm_staged_20261129/OFFLINE_EVALUATION_RESULTS.json'))['questions']['q009']}
(O/'DIAGNOSTIC_RESULTS.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps({k:v for k,v in out.items() if k!='historical_factorial'},indent=2))
