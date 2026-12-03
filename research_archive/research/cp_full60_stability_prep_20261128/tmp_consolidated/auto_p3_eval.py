import json,hashlib,contextlib,io
from decimal import Decimal
from pathlib import Path
from repro.m1_scn.auto_p3_safe_dispatch import P,PRIOR,CAP,RES,frozen_requests
from repro.m1_scn.auto_p3_safe_evaluator import decide,freeze_decisions,evaluate_frozen_decisions
cohort=('q009','q029','q004','q086'); rows=frozen_requests(); ledger=json.loads((P/'AUTO_P3_REMEDIATED_EXECUTION_LEDGER.json').read_text());entries={e['sha']:e for e in ledger['entries']};sets=json.loads((P/'AUTO_P3_REMEDIATED_OPTION_MAPPING.json').read_text())['cases']
def parse(r):
 e=entries.get(r['canonical_sha256']);
 if not e or e['status']!='completed':return {'finish_reason':'missing','parsed':None,'execution_status':e['status'] if e else 'not_dispatched'}
 response=e['response'];choice=(response.get('choices') or [{}])[0];content=(choice.get('message') or {}).get('content')
 try:parsed=json.loads(content)
 except (ValueError,TypeError):parsed=None
 return {'finish_reason':choice.get('finish_reason'),'parsed':parsed,'execution_status':'completed','response_id':response.get('id'),'cost':e['cost']}
decisions=[];observations={}
for q in cohort:
 rr=[r for r in rows if r['question_id']==q]; f,b=map(parse,rr);result=decide(sets[q]['options'],f,b);result['question_id']=q;decisions.append(result)
 fp=f.get('parsed');bp=b.get('parsed');agreement=(fp.get('resolved_option_id')==bp.get('resolved_option_id')) if isinstance(fp,dict) and isinstance(bp,dict) and f['finish_reason']=='stop' and b['finish_reason']=='stop' else None
 observations[q]={'forward':f,'reverse':b,'agreement':agreement}
decision_path=P/'AUTO_P3_4Q_FROZEN_DECISIONS.json';sha=freeze_decisions(decision_path,decisions)
# Gold is loaded only after the gold-independent decision file is frozen and hashed.
goldpath=Path('outputs/research/cp_offline_review_20261128/review_package/gold_exposed_60.json');scores=evaluate_frozen_decisions(decision_path,sha,goldpath);gold=json.loads(goldpath.read_text());base={x['question_id']:x['ensemble'] for x in json.loads((P/'STABILITY_59_F1_RESULTS.json').read_text())['questions'] if x['question_id'] in cohort}
import Score
records=[]
for q,d,s in zip(cohort,decisions,scores):
 g=gold[q];z=base[q]; refs=repr(d['refs']) if isinstance(d['refs'],list) else d['refs'];sub={'answer_value':str(d['answer_value']),'answer_unit':g['answer_unit'],'ref_id':refs};bits=Score.row_bits(g,sub);before_prf=Score.ref_prf(g['ref_id'],z['refs']);after_prf=Score.ref_prf(g['ref_id'],refs)
 records.append({'question_id':q,'baseline_answer':z['answer'],'baseline_refs':z['refs'],'baseline_score':z['score'],'baseline_correct':z['correct'],'answer':d['answer_value'],'refs':d['refs'],'score':s['score'],'correct':bool(bits['val']),'action':d['action'],'candidate_id':d['candidate_id'],'citation_f1_before':before_prf[2],'citation_f1_after':after_prf[2],'agreement':observations[q]['agreement']})
settled=sum((Decimal(e['cost']) for e in ledger['entries'] if e['status']=='completed'),Decimal(0));unresolved=sum((Decimal(e['reservation']) for e in ledger['entries'] if e['status'] not in ('completed','cancelled')),Decimal(0));committed=PRIOR+settled+unresolved
out={'label':'exposed development diagnostic, not independent generalization','decisions_sha256':sha,'records':records,'observations':observations,'target_recovery':sum(r['correct'] for r in records if r['question_id'] in ('q009','q029')),'control_preservation':sum(r['correct'] and r['score']>=r['baseline_score']-1e-12 for r in records if r['question_id'] in ('q004','q086')),'forward_reverse_agreement':sum(r['agreement'] is True for r in records),'agreement_unresolved':sum(r['agreement'] is None for r in records),'harmful_replacements':sum(r['action']=='apply_b2_candidate' and (r['score']<r['baseline_score']-1e-12 or (r['baseline_correct'] and not r['correct'])) for r in records),'unnecessary_interventions':sum(r['action']=='apply_b2_candidate' and r['baseline_correct'] for r in records),'conditional_59q_score':0.942897498+sum(r['score']-r['baseline_score'] for r in records)/59,'actual_settled_cost_usd':str(settled),'prior_including_q057_usd':str(PRIOR),'unresolved_new_reservations_usd':str(unresolved),'total_committed_usd':str(committed),'remaining_cap_usd':str(CAP-committed)}
(P/'AUTO_P3_4Q_EVALUATION_RESULTS.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n');print(json.dumps({k:v for k,v in out.items() if k!='observations'},indent=2,ensure_ascii=False))
