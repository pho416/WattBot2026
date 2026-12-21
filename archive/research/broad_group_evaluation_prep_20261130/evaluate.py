"""Offline official scorer, 3-sample native and unchanged E5; no inference."""
import collections,json,re,statistics,sys
from pathlib import Path
R=Path(__file__).resolve().parents[3];P=R/'outputs/research';O=Path(__file__).parent;sys.path[:0]=[str(R),str(O),str(P/'qwen_three_arm_staged_20261129')]
import Score as sc
from repro.stage15.stage15_runner import parse_native_answer,ModelResponseError
from repro.stage17.submit_pipeline import load_metadata_index,validate_and_ground_citations
from run_experiment import decision
import run_authorized as runner
plan,requests=runner.verify();st=runner.state();es=st['entries'];complete=len(es)==30 and all(e['status']=='completed' for e in es);gold=json.load(open(P/'cp_offline_review_20261128/gold_exposed_60.json'));meta=load_metadata_index();stable=json.load(open(P/'cp_full60_stability_prep_20261128/STABILITY_59_F1_RESULTS.json'));stable={q['question_id']:q['samples'] for q in stable['questions'] if q['question_id'] in plan['cohort']}
allby={}
for q,ss in stable.items():
 h=next(x['canonical_sha256'] for x in plan['reuse'] if x['question_id']==q);allby[h]=[]
 for i,s in enumerate(ss):
  b=sc.row_bits(gold[q],{'answer_value':s['parsed']['answer_value'],'answer_unit':gold[q]['answer_unit'],'ref_id':s['parsed']['ref_id']});p,r,f=sc.ref_prf(gold[q]['ref_id'],s['parsed']['ref_id']);score=.75*b['val']+.2*f+.05*b['na'];assert abs(score-s['official_score'])<1e-9
  allby[h].append({'replicate':i+1,'answer':s['parsed']['answer_value'],'refs':s['parsed']['ref_id'],'explanation':s['parsed']['explanation'],'correct':bool(b['val']),'na':bool(b['na']),'precision':p,'recall':r,'f1':f,'score':score,'false_abstention':sc.is_blank(s['parsed']['answer_value']) and not sc.is_blank(gold[q]['answer_value']),'response_id':s['response_id'],'provenance':'historical_59_pool'})
for e in es:
 if e['status']!='completed':continue
 h=e['canonical_sha256'];q=e['question_id'];body=requests[h]['request'];g=gold[q];raw=(((e['response'].get('choices') or [{}])[0].get('message') or {}).get('content') or '');visible=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)',body['messages'][1]['content']))
 try:p=parse_native_answer(raw,g['question'],g['answer_unit'],deterministic_v2=True);ok=True
 except (ModelResponseError,ValueError,KeyError):p={'answer':'is_blank','answer_value':'is_blank','answer_unit':g['answer_unit'],'ref_id':'is_blank','ref_url':'is_blank','supporting_materials':'is_blank','explanation':'parse failure'};ok=False
 p,_=validate_and_ground_citations(p,visible_refs=visible,metadata_index=meta);bits=sc.row_bits(g,p);pr,rc,f=sc.ref_prf(g['ref_id'],p['ref_id']);allby.setdefault(h,[]).append({'replicate':e['replicate'],'answer':p['answer_value'],'refs':p['ref_id'],'explanation':p['explanation'],'correct':bool(bits['val']),'na':bool(bits['na']),'precision':pr,'recall':rc,'f1':f,'score':.75*bits['val']+.2*f+.05*bits['na'],'false_abstention':sc.is_blank(p['answer_value']) and not sc.is_blank(g['answer_value']),'response_id':e['response'].get('id'),'parse_ok':ok,'finish':(e['response'].get('choices') or [{}])[0].get('finish_reason'),'provenance':'fresh_broad','cost_usd':e['cost']})
def summary(ss):
 if len(ss)<3:return {'n':len(ss),'incomplete_native':True}
 s=ss[:3];z={k:statistics.mean(x[k] for x in s) for k in ('correct','na','precision','recall','f1','score')};z.update({'n':3,'false_abstentions':sum(x['false_abstention'] for x in s),'consistency':max(collections.Counter(x['answer'] for x in s).values())/3,'oracle':max(x['score'] for x in s),'oracle_correct':any(x['correct'] for x in s),'answers':[x['answer'] for x in s]});return z
uni={}
for h,ss in allby.items():
 ss.sort(key=lambda x:x['replicate']);d=decision([x['answer'] for x in ss]);r={'native':summary(ss),'chronological_observations':ss,'e5_decision':d}
 if d['complete']:
  sel=ss[d['selected_index']];pool=ss[:d['used']];r['e5']={'selected':sel,'oracle_prefix':max(x['score'] for x in pool),'selection_loss':max(x['score'] for x in pool)-sel['score']}
 uni[h]=r
logical={}
for a in plan['logical_arm_instances']:
 k=a['question_id']+'/'+a['seed_set'];logical.setdefault(k,{})[a['arm']]=a['canonical_sha256']
comparisons={}
for k,v in logical.items():
 out={}
 for lhs,rhs in [('B','A'),('C','B'),('C','A')]:
  x=uni.get(v[lhs],{}).get('native',{});y=uni.get(v[rhs],{}).get('native',{})
  if x.get('n')==3 and y.get('n')==3:
   out[lhs+'-'+rhs]={key:x[key]-y[key] for key in ('score','correct','precision','recall','f1','consistency','oracle')};out[lhs+'-'+rhs]['false_abstention_delta']=x['false_abstentions']-y['false_abstentions'];out[lhs+'-'+rhs]['same_body']=v[lhs]==v[rhs]
   if 'e5' in uni[v[lhs]] and 'e5' in uni[v[rhs]]:out[lhs+'-'+rhs]['e5_score_delta']=uni[v[lhs]]['e5']['selected']['score']-uni[v[rhs]]['e5']['selected']['score']
 comparisons[k]=out
primary=[q+'/S1' for q in plan['cohort']];aggregates={}
for a in 'ABC':
 vals=[uni[logical[k][a]]['native'] for k in primary]
 if all(x.get('n')==3 for x in vals):aggregates[a]={key:statistics.mean(x[key] for x in vals) for key in ('score','correct','precision','recall','f1','na','consistency','oracle')};aggregates[a]['false_abstentions']=sum(x['false_abstentions'] for x in vals)
output={'completed_calls':len(es),'complete_native_schedule':complete,'primary':'five question S1 only, equal question weights; S2 stress cases separate; historical A is not freshly matched','logical_hashes':logical,'unique_streams':uni,'per_seed_comparisons':comparisons,'primary_aggregate':aggregates,'e5_unique_streams_complete':sum('e5' in x for x in uni.values()),'e5_unique_streams_total':len(uni),'e5_full_comparison_complete':all('e5' in uni[logical[k][a]] for k in primary for a in 'ABC') if complete else False,'historical_controls_not_freshly_matched':True}
(O/'BROAD_EVALUATION_RESULTS.json').write_text(json.dumps(output,indent=2,ensure_ascii=False)+'\n');print('complete',complete,'streams',len(uni),'E5 complete',output['e5_unique_streams_complete'],'/',len(uni),'aggregate',json.dumps(aggregates,indent=2))
