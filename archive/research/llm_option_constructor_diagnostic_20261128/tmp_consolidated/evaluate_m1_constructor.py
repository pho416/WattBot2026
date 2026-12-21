import json,hashlib,contextlib,io
from decimal import Decimal
from pathlib import Path
from repro.m1_scn.auto_p3_safe_evaluator import decide,freeze_decisions,evaluate_frozen_decisions
O=Path('outputs/research/llm_option_constructor_diagnostic_20261128');P=Path('outputs/research/cp_full60_stability_prep_20261128');qs=('q009','q029','q004','q086')
ledger=json.loads((O/'M1_CONSTRUCTOR_EXECUTION_LEDGER.json').read_text());entries={x['sha']:x for x in ledger['entries']};plan=json.loads((O/'M1_CONSTRUCTOR_RESOLVER_PLAN.json').read_text()) if (O/'M1_CONSTRUCTOR_RESOLVER_PLAN.json').exists() else {'audit':{},'requests':[]};base=json.loads((P/'AUTO_P3_REMEDIATED_OPTION_MAPPING.json').read_text())['cases'];decisions=[];details={}
def parsed(q,order):
 rows=[x for x in plan['requests'] if x['question_id']==q and x['ordering']==order]
 if not rows:return {'finish_reason':'not_dispatched','parsed':None,'execution_status':'no_valid_constructor'}
 e=entries.get(rows[0]['canonical_sha256'])
 if not e or e['status']!='completed':return {'finish_reason':'not_dispatched','parsed':None,'execution_status':e['status'] if e else 'not_dispatched'}
 r=e['response'];c=(r.get('choices') or [{}])[0]
 try:p=json.loads((c.get('message') or {}).get('content'))
 except (ValueError,TypeError):p=None
 return {'finish_reason':c.get('finish_reason'),'parsed':p,'execution_status':'completed','cost':e['cost'],'response_id':r.get('id')}
for q in qs:
 a=plan['audit'].get(q,{'status':'not_dispatched'});f=parsed(q,'forward');b=parsed(q,'reverse');opts=a.get('options',base[q]['options']);out=decide(opts,f,b);out['question_id']=q;decisions.append(out)
 pp=[f.get('parsed'),b.get('parsed')];agreement=(pp[0].get('resolved_option_id')==pp[1].get('resolved_option_id')) if all(isinstance(x,dict) for x in pp) and f['finish_reason']==b['finish_reason']=='stop' else None
 details[q]={'constructor_status':a['status'],'constructor_error':a.get('reason'),'constructor_option_count':a.get('option_count'),'constructor_eligible_options':a.get('replacement_eligible_count'),'forward':f,'reverse':b,'agreement':agreement}
path=O/'M1_CONSTRUCTOR_FROZEN_DECISIONS.json';sha=freeze_decisions(path,decisions)
# No gold is read until the gold-independent decisions above are frozen.
goldpath=Path('outputs/research/cp_offline_review_20261128/review_package/gold_exposed_60.json');scores=evaluate_frozen_decisions(path,sha,goldpath);gold=json.loads(goldpath.read_text());st={x['question_id']:x['ensemble'] for x in json.loads((P/'STABILITY_59_F1_RESULTS.json').read_text())['questions'] if x['question_id'] in qs}
import Score
records=[]
for q,dec,sc in zip(qs,decisions,scores):
 g=gold[q];old=st[q];refs=repr(dec['refs']) if isinstance(dec['refs'],list) else dec['refs'];bits=Score.row_bits(g,{'answer_value':str(dec['answer_value']),'answer_unit':g['answer_unit'],'ref_id':refs});f1=Score.ref_prf(g['ref_id'],refs)[2];b1=Score.ref_prf(g['ref_id'],old['refs'])[2];records.append({'question_id':q,'before_answer':old['answer'],'before_refs':old['refs'],'before_score':old['score'],'before_correct':old['correct'],'answer':dec['answer_value'],'refs':dec['refs'],'score':sc['score'],'correct':bool(bits['val']),'action':dec['action'],'candidate_id':dec['candidate_id'],'citation_f1_before':b1,'citation_f1_after':f1,'agreement':details[q]['agreement']})
prior=Decimal(ledger['prior_including_q057']);settled=sum((Decimal(e['cost']) for e in ledger['entries'] if e['status']=='completed'),Decimal(0));unresolved=sum((Decimal(e['reservation']) for e in ledger['entries'] if e['status'] not in ('completed','cancelled')),Decimal(0));committed=prior+settled+unresolved
out={'classification':'exposed development diagnostic','decision_sha256':sha,'records':records,'details':details,'targets_recovered':sum(x['correct'] for x in records if x['question_id'] in ('q009','q029')),'controls_preserved':sum(x['correct'] and x['score']>=x['before_score']-1e-12 for x in records if x['question_id'] in ('q004','q086')),'ordering_agreement':sum(x['agreement'] is True for x in records),'ordering_unavailable':sum(x['agreement'] is None for x in records),'applied_replacements':sum(x['action']=='apply_b2_candidate' for x in records),'harmful_replacements':sum(x['action']=='apply_b2_candidate' and (x['score']<x['before_score']-1e-12 or (x['before_correct'] and not x['correct'])) for x in records if x['question_id'] in ('q004','q086')),'projected_59_score':0.942897498+sum(x['score']-x['before_score'] for x in records)/59,'prior_including_q057_usd':str(prior),'settled_new_cost_usd':str(settled),'new_unresolved_reservations_usd':str(unresolved),'total_committed_usd':str(committed),'remaining_usd':str(Decimal(ledger['cap'])-committed),'completed_requests':sum(x['status']=='completed' for x in ledger['entries'])}
(O/'M1_CONSTRUCTOR_EVALUATION_RESULTS.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n');print(json.dumps({k:v for k,v in out.items() if k!='details'},indent=2,ensure_ascii=False))
