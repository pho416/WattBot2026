import collections,csv,gzip,hashlib,json,re,sys
from fractions import Fraction
from pathlib import Path
R=Path(__file__).resolve().parents[3];O=Path(__file__).parent;sys.path[:0]=[str(R),str(R/'outputs/research/qwen_continuous_signal_audit_20261129')]
from offline_policy import _parse_main
from wattbot.common import digest
wanted={'q004','q009','q025','q029','q052','q061','q086','q112','q138','q150','q156','q171','q183','q190','q252','q293','q137','q176','q515'}
req={}
with gzip.open(R/'outputs/research/cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt') as f:
 for l in f:
  x=json.loads(l);q=x['question_id']
  if q in wanted:req[q]=x
assert set(req)==wanted
base={x['question_id']:x for x in json.load(open(R/'outputs/research/cp_full60_stability_prep_20261128/STABILITY_59_F1_RESULTS.json'))['questions'] if x['question_id'] in wanted};prefix={x['question_id']:x for x in json.load(open(R/'outputs/research/e5_aggregation_audit_20261129/E5_BASELINE_REPRODUCTION.json'))['actual_prefixes'] if x['question_id'] in wanted}
goldall=json.load(open(R/'outputs/research/cp_offline_review_20261128/gold_exposed_60.json'));gold={q:goldall[q] for q in ['q052','q183','q009']}
sha=lambda b:hashlib.sha256(b).hexdigest(); promptrows={}
for q in sorted(wanted):
 r=req[q];body=r['request'];assert digest(body)==r['canonical_sha256'];m=body['messages'][1]['content'];at=m.index('Context:');start=m.index('Return STRICT JSON');end=m.index('\n\n',start);footer=m[start:end];promptrows[q]={'canonical_sha256':r['canonical_sha256'],'system_sha256':sha(body['messages'][0]['content'].encode()),'before_question':m[:m.index('Additional info (JSON):')],'footer':footer,'config':{k:v for k,v in body.items() if k!='messages'}}
sysmsgs={req[q]['request']['messages'][0]['content'] for q in wanted};assert len(sysmsgs)==1
unique_pre=set(x['before_question'] for x in promptrows.values());unique_footer=set(x['footer'] for x in promptrows.values());assert len(unique_pre)==len(unique_footer)==1
inv={'scope':'19 explicitly requested exposed questions; no zero-touch questions','system_verbatim':next(iter(sysmsgs)),'user_rules_verbatim':next(iter(unique_pre)),'output_schema_verbatim':next(iter(unique_footer)),'sample_request':'FROZEN_60_PINNED_REQUESTS.jsonl.gz q004; authenticated canonical SHA per question','per_question':promptrows,'parser_source':'repro/stage15/stage15_runner.py:205,272,300','grounding_source':'repro/stage17/submit_pipeline.py:193,207,246','prior_frozen_contract_source':'wattbot/kohaku_live.py:413'}
(O/'WP1_M1_PROMPT_INVENTORY.json').write_text(json.dumps(inv,indent=2,ensure_ascii=False)+'\n')
amb={}
for q in ('q052','q183','q009'):
 m=req[q]['request']['messages'][1]['content'];blocks=_parse_main(m)[4];indices={'q052':[6,10,24],'q183':[4,5],'q009':[1,26,29,32,43]}[q]; rows=base[q]['samples'];amb[q]={'question_verbatim':gold[q]['question'],'gold_answer_value':gold[q]['answer_value'],'gold_ref_id':gold[q]['ref_id'],'gold_answer':gold[q]['answer'],'blocks':[{'original_main_occurrence':i,'text_verbatim':blocks[i-1]} for i in indices],'baseline_responses':[{'answer_value':s['parsed']['answer_value'],'citations':s['parsed']['ref_id'],'explanation_verbatim':s['parsed']['explanation'],'official_score':s['official_score']} for s in rows],'class':'IRREDUCIBLE_AMBIGUITY_DO_NOT_OVERFIT' if q in ('q009','q183') else 'ACTIONABLE_BY_GENERAL_SCOPE_RULE','verdict_qualification':'q052 explicitly asks top of range, but also says average and same source rounds the mean; general endpoint-vs-mean hypothesis, not proven unique semantic intent' if q=='q052' else ('q183 asks average but does not specify table or precision; rounded prose mean remains plausible' if q=='q183' else 'question does not specify benchmark, population subclass, year, precision or scalar/range; several source-scoped alternatives')}
(O/'WP2_AMBIGUOUS_CASES_VERBATIM.json').write_text(json.dumps(amb,indent=2,ensure_ascii=False)+'\n')
old=json.load(open(R/'outputs/research/offline_adjudication_feasibility_20261130/WP3_CITATION_LOSS_10Q.json'))
def positions(q,doc):
 msg=req[q]['request']['messages'][1]['content'];a,b,c,pre,blocks,gaps=_parse_main(msg); out=[]; proxy=0
 for i,(block,gap) in enumerate(zip(blocks,gaps),1):
  tag=re.match(r'\[ref_id=([^\]]+)',block).group(1)
  if tag==doc:out.append({'region':'main','ordinal':i,'proxy_token_start':proxy,'block_char_sha256':sha(block.encode())})
  proxy+=len(re.findall(r'\w+|[^\w\s]',block+gap,re.UNICODE))
 # strictly post-instruction region, report occurrence separately; no fake ordinal.
 for match in re.finditer(r'\[ref_id=([A-Za-z0-9_.-]+)\]',msg[b:]):
  if match.group(1)==doc:out.append({'region':'supplemental','message_char_offset':b+match.start(),'proxy_token_offset_full_message':len(re.findall(r'\w+|[^\w\s]',msg[:b+match.start()],re.UNICODE))})
 return out
reason={'q086':{'gao2025':'selected explanation uses as evidence; direct proof for most-facilities claim not established','guidiburden2024':'selected explanation uses capacity range; claim-level proof unresolved'},'q138':{'guidi2026':'selected explanation discusses off-site water but does not bind the claim to this ID; role unresolved','morrison2025':'selected explanation discusses off-site water but does not bind the claim to this ID; role unresolved'},'q150':{'chen2025grid':'may support training operand; gold mismatch is not evidence of lack of support','hybridcluster2024':'secondary support for training operand; non-gold but source-backed','li2025b':'explanation/context may relate; exact claim binding unresolved'},'q156':{'dodge2022':'support for contextual PUE; correct temporal/metric scope unresolved'},'q171':{'glc2025':'related reporting trigger with different scope from direct capacity threshold'},'q190':{'morrison2025':'independent CodeCarbon corroboration; not demonstrably unsupported'},'q252':{'morrison2025':'supports separately stated GPU lifetime assumption; dropping without explanation change can remove support'},'q025':{'wu2021b':'different measure: corporate renewable capacity, not requested PPA share'}}
out=[]
for r in old['questions']:
 q=r['question_id'];P=set(r['e5_selected_cited']);G=set(r['gold_cited']);T=P&G;F=P-G;N=G-P;present=set(r['gold_docs_present_in_CP']);n=len(G);available=len(G&present); f1=Fraction(2*len(T),len(P)+len(G)) if P or G else Fraction(1); loss=Fraction(1,5)*(1-f1); floor=Fraction(1,5)*(1-Fraction(2*available,available+len(G))) if available+len(G) else Fraction(0);recover=loss-floor
 cat='mixed' if F and N else ('precision_only' if F else ('recall_only' if N else 'none'))
 fn=[]
 for doc in sorted(N):
  pos=positions(q,doc);fn.append({'doc':doc,'visibility_class':('present_tag_bibliography_only_not_verified_primary_support' if (q,doc)==('q156','strubell2019') else ('present_as_primary_block_in_cp' if pos else 'absent_as_source_tag_in_cp')),'positions':pos,'claim_support':'not established by source tag alone; bibliography-only possible','coreference_inside_cited_block':'unverified; do not equate absent source-tag with no mention'})
 fp=[{'doc':doc,'reference_class':'FP under scorer only','interpretation':reason.get(q,{}).get(doc,'selected explanation/source link unverified'),'classification':'competing_scope_source' if (q,doc) in [('q025','wu2021b'),('q171','glc2025')] else ('secondary_vs_primary_mismatch' if (q,doc) in [('q150','hybridcluster2024'),('q190','morrison2025')] else ('background_or_unused_source' if (q,doc) in [('q025','wu2021b')] else 'UNRESOLVED')),'positions':positions(q,doc)} for doc in sorted(F)]
 e=base[q]['samples'][prefix[q]['selected_index']-1]['parsed'];out.append({'question_id':q,'e5_official':r['e5_official'],'oracle_official':r['oracle_official'],'precision':str(Fraction(len(T),len(P)) if P else Fraction(0)),'recall':str(Fraction(len(T),len(G)) if G else Fraction(0)),'f1':str(f1),'loss_exact_question_points':float(loss),'fp_docs':fp,'fn_docs':fn,'predicted_citations':sorted(P),'gold_citations':sorted(G),'e5_explanation_verbatim':e['explanation'],'bucket':cat,'gold_present_scorer_ceiling':float(1-floor),'unavoidable_reference_absence_floor':float(floor),'recoverable_reference_ceiling':float(recover),'ceiling_caveat':'gold-assisted scorer diagnostic only; no evidence that each tag supports claim; excludes answer changes, no candidate availability or deployment claim'})
sums={k:sum(x['recoverable_reference_ceiling'] for x in out if x['bucket']==k) for k in ['precision_only','recall_only','mixed']};result={'prior_approximate_loss':old['total_points'],'prior_reported_recoverable_allocation':.719,'prior_reported_missing_allocation':.1,'loss_exact_sum':sum(x['loss_exact_question_points'] for x in out),'exact_gold_reference_only_recovery_ceiling':sum(x['recoverable_reference_ceiling'] for x in out),'exact_missing_tag_floor':sum(x['unavoidable_reference_absence_floor'] for x in out),'disjoint_recoverable_buckets':sums,'warning':'F1 nonlinearity: earlier per-reference equal-cost allocation .719/.100 is not an exact attainable ceiling. A tag is not direct support. Even the corrected bound is gold-assisted and may be scientifically unsuitable. Cited gold IDs per previous inventory are assumed present if any visible ref tag; q156 strubell2019 is bibliography-only, not verified supporting passage. Empty ref scorer edge cases remain unresolved.','questions':out}
(O/'WP3_CITATION_8Q_PRECISION_RECALL.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
with (O/'WP3_CITATION_8Q_PRECISION_RECALL.csv').open('w',newline='') as f:
 fields=['question_id','e5_official','oracle_official','precision','recall','f1','loss_exact_question_points','bucket','unavoidable_reference_absence_floor','recoverable_reference_ceiling'];w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows({k:r[k] for k in fields} for r in out)
print('prompts',len(wanted),'ambiguous',len(amb),'citation',len(out));print('totals',result['loss_exact_sum'],result['exact_gold_reference_only_recovery_ceiling'],result['exact_missing_tag_floor'],sums)
