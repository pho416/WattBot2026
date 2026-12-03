"""Score saved matched results; does not call a provider."""
import gzip,json,re
from pathlib import Path
from decimal import Decimal
import Score as sc
from repro.stage15.stage15_runner import ModelResponseError,parse_native_answer
from repro.stage17.submit_pipeline import load_metadata_index,validate_and_ground_citations
P=Path('outputs/research/level1_evidence_ranking_20261128');state=json.load(open(P/'MATCHED_EXECUTION_LEDGER.json'));gold=json.load(open('outputs/research/cp_offline_review_20261128/gold_exposed_60.json'));req={(x['question_id'],x['arm']):x['request'] for x in map(json.loads,gzip.open(P/'MATCHED_REQUESTS_10Q.jsonl.gz','rt'))};stability={x['question_id']:x for x in json.load(open('outputs/research/cp_full60_stability_prep_20261128/STABILITY_59_F1_RESULTS.json'))['questions']};meta=load_metadata_index();logical=[]
for e in state['entries']:
 if e['status']!='completed':continue
 q=e['question_id'];g=gold[q];res=e['response'];choice=(res.get('choices') or [{}])[0];content=(choice.get('message') or {}).get('content') or '';arm='A' if e['arm']=='shared_A_B' else e['arm'];visible=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)',req[q,arm]['messages'][1]['content']));ok=True
 try:parsed=parse_native_answer(content,g['question'],g['answer_unit'],deterministic_v2=True)
 except (ModelResponseError,ValueError,KeyError):ok=False;parsed={'answer':'is_blank','answer_value':'is_blank','answer_unit':g['answer_unit'],'ref_id':'is_blank','ref_url':'is_blank','supporting_materials':'is_blank','explanation':'parse failure'}
 parsed,cit=validate_and_ground_citations(parsed,visible_refs=visible,metadata_index=meta);bits=sc.row_bits(g,{'answer_value':parsed['answer_value'],'answer_unit':g['answer_unit'],'ref_id':parsed['ref_id']});pr,rc,f1=sc.ref_prf(g['ref_id'],parsed['ref_id']);v=parsed['answer_value'];gold_na=str(g['answer_value']).lower().strip()=='is_blank';abstain=str(v).lower().strip()=='is_blank';shared=e['arm']=='shared_A_B'
 for arm_out in (('A','B') if shared else (e['arm'],)):
  logical.append({'question_id':q,'arm':arm_out,'replicate':e['replicate'],'physical_ordinal':e['ordinal'],'shared':shared,'correct':bool(bits['val']),'answerability_correct':bool(bits['na']),'answer_value':v,'answer':parsed.get('answer'),'explanation':parsed.get('explanation'),'refs':parsed['ref_id'],'citation_precision':pr,'citation_recall':rc,'citation_f1':f1,'official_score':.75*float(bits['val'])+.2*float(f1)+.05*float(bits['na']),'abstained':abstain,'gold_na':gold_na,'false_abstention':abstain and not gold_na,'parse_ok':ok,'finish_reason':choice.get('finish_reason'),'response_id':res.get('id'),'usage':res.get('usage'),'latency_seconds':e.get('latency_seconds'),'cost_usd':e['cost'],'citation_audit':cit})
mean=lambda a:sum(a)/len(a) if a else None
questions={};allpairs=[]
for q in sorted({x['question_id'] for x in logical}):
 arms={a:sorted([x for x in logical if x['question_id']==q and x['arm']==a],key=lambda z:z['replicate']) for a in ('A','B')};pairs=[]
 for a,b in zip(arms['A'],arms['B']):
  if a['replicate']!=b['replicate']:raise RuntimeError('unmatched replicate')
  pairs.append({'replicate':a['replicate'],'answer_flip':'positive' if b['correct'] and not a['correct'] else 'negative' if a['correct'] and not b['correct'] else 'tie','official_delta':b['official_score']-a['official_score'],'citation_f1_delta':b['citation_f1']-a['citation_f1'],'shared':a['shared']})
 allpairs.extend([dict(p,question_id=q) for p in pairs]);questions[q]={'shared_unchanged':any(x['shared'] for x in arms['A']),'previous_e5_success':bool(stability[q]['ensemble']['correct']),'gold_na':str(gold[q]['answer_value']).lower().strip()=='is_blank','arms':arms,'paired':pairs}

aggregates={}
for label,selector in [('changed',lambda q:not q['shared_unchanged']),('identical',lambda q:q['shared_unchanged']),('all',lambda q:True)]:
 subset={qid:q for qid,q in questions.items() if selector(q)};summary={'question_count':len(subset)}
 for arm in ('A','B'):
  values=[x for q in subset.values() for x in q['arms'][arm]];summary[arm]={'n':len(values),'accuracy':mean([float(x['correct']) for x in values]),'citation_precision':mean([x['citation_precision'] for x in values]),'citation_recall':mean([x['citation_recall'] for x in values]),'citation_f1':mean([x['citation_f1'] for x in values]),'official_score':mean([x['official_score'] for x in values]),'false_abstentions':sum(x['false_abstention'] for x in values),'abstentions':sum(x['abstained'] for x in values)}
 pairs=[p for q in subset.values() for p in q['paired']];summary['pairs']={'positive_answer_flips':sum(x['answer_flip']=='positive' for x in pairs),'negative_answer_flips':sum(x['answer_flip']=='negative' for x in pairs),'answer_ties':sum(x['answer_flip']=='tie' for x in pairs),'score_wins':sum(x['official_delta']>1e-9 for x in pairs),'score_losses':sum(x['official_delta']< -1e-9 for x in pairs),'score_ties':sum(abs(x['official_delta'])<=1e-9 for x in pairs)};aggregates[label]=summary
cost=sum((Decimal(x['cost']) for x in state['entries'] if x['status']=='completed'),Decimal(0));out={'physical_calls':sum(x['status']=='completed' for x in state['entries']),'unresolved':[x for x in state['entries'] if x['status']!='completed'],'cost_usd':str(cost),'committed_usd':str(Decimal(state['prior'])+cost),'cap_usd':state['cap'],'questions':questions,'aggregates':aggregates,'q004_historical_regression_unwaived':True};(P/'MATCHED_RESULTS.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n');print(json.dumps({'physical_calls':out['physical_calls'],'cost':out['cost_usd'],'committed':out['committed_usd'],'aggregates':aggregates},indent=2))
