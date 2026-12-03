"""Gold-assisted evaluation, only after frozen predicate and unscored inventory."""
import json,sys,collections,hashlib
from pathlib import Path
R=Path(__file__).resolve().parents[4];O=Path(__file__).parent;sys.path.insert(0,str(R));import Score as sc
x=json.load(open(O/'EQUIVALENCE_INVENTORY.json'));assert x['predicate_sha256']=='866672a1b951895fba37c1eba511543da821801f6e4dc777d4effa81de7d05bf'; assert x['policy_source_sha256']==hashlib.sha256((O/'policy.py').read_bytes()).hexdigest();gold=json.load(open(R/'outputs/research/cp_offline_review_20261128/gold_exposed_60.json'))
rows=[]
for p in x['pools']:
 g=gold[p['question_id']]; samples=p['candidate_derivation_fields'];ms=[]
 for s in samples:
  pred={'answer_value':s['answer_value'],'answer_unit':s['answer_unit'],'ref_id':s['citation']};bits=sc.row_bits(g,pred);pr,rc,f=sc.ref_prf(g['ref_id'],pred['ref_id']);ms.append({'official':.75*bits['val']+.2*f+.05*bits['na'],'answer':bool(bits['val']),'answerability':float(bits['na']),'precision':pr,'recall':rc,'f1':f,'false_abstention':sc.is_blank(s['answer_value']) and not sc.is_blank(g['answer_value'])})
 row={'pool':p['pool'],'question_id':p['question_id'],'source':p['source'],'exact':p['exact_replay'],'da':p['da_replay'],'candidate_metrics':ms}
 for which in ['exact','da']:
  d=row[which]
  if d['complete']:
   selected=ms[d['selected_index']]; oracle=max(m['official'] for m in ms[:d['used']]);row[which+'_result']={'selected':selected,'answer_value':samples[d['selected_index']]['answer_value'],'citations':samples[d['selected_index']]['citation'],'consumed_prefix_oracle':oracle,'selection_loss':oracle-selected['official']}
 rows.append(row)
base=[r for r in rows if r['pool'].startswith('cp59/')];assert len(base)==59 and all(r['exact']['complete'] and r['da']['complete'] for r in base)
def avg(k,policy):return sum(r[policy+'_result']['selected'][k] for r in base)/len(base)
agg={k:{metric:avg(metric,k) for metric in ['official','answer','precision','recall','f1','answerability']}|{'false_abstentions':sum(r[k+'_result']['selected']['false_abstention'] for r in base),'consumed':sum(r[k]['used'] for r in base)} for k in ['exact','da']};assert abs(agg['exact']['official']-.9428974979822438)<1e-10 and agg['exact']['consumed']==189
complete=[r for r in rows if r['exact']['complete'] and r['da']['complete']];incomplete=[r['pool'] for r in rows if not r['exact']['complete'] or not r['da']['complete']];changes=[r for r in complete if r['exact_result']['selected']['official']!=r['da_result']['selected']['official']]
out={'complete_case_count':len(complete),'incomplete_pools':incomplete,'baseline59':agg,'wins':sum(r['da_result']['selected']['official']>r['exact_result']['selected']['official'] for r in changes),'losses':sum(r['da_result']['selected']['official']<r['exact_result']['selected']['official'] for r in changes),'ties':len(complete)-len(changes),'pools':rows,'note':'each pool is a separate exact request stream; official scores are gold-assisted evaluations, not runtime decisions'};(O/'DA_E5_REPLAY_RESULTS.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps({k:v for k,v in out.items() if k!='pools'},indent=2))
