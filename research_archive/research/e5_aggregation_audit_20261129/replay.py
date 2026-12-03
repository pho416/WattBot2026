import sys,json,collections,hashlib,statistics
from pathlib import Path
R=Path(__file__).resolve().parents[3]; sys.path.insert(0,str(R)); import Score as sc
P=R/'outputs/research/cp_full60_stability_prep_20261128'; O=Path(__file__).parent
D=json.load(open(P/'STABILITY_59_F1_RESULTS.json')); G=json.load(open(R/'outputs/research/cp_offline_review_20261128/gold_exposed_60.json')); Q=D['questions']
assert len(Q)==59 and all(len(q['samples'])==5 and q['question_id']!='q057' for q in Q)
def write(n,d): (O/n).write_text(json.dumps(d,indent=2,ensure_ascii=False)+'\n')
def val(s):return s['parsed']['answer_value']
def cost(s):
 c=s.get('cost'); u=s.get('usage') or {}; return float(c if c is not None else u.get('cost') if u.get('cost') is not None else (u.get('prompt_tokens') or 0)*3.6e-8+(u.get('completion_tokens') or 0)*5e-7)
def choose(ss,pol):
 used=[]; winner=None
 for s in ss:
  used.append(s); c=collections.Counter(map(val,used))
  if pol in ('A0','A2') and max(c.values())>=3:
   v=c.most_common(1)[0][0]; winner=next(x for x in used if val(x)==v); break
 c=collections.Counter(map(val,used))
 if winner is None:
  m=max(c.values())
  if m>=3 or pol in ('A2','A3'): winner=next(x for x in used if c[val(x)]==m)
  else:winner=used[0]
 return winner,len(used)
def metrics(s,g):
 b=sc.row_bits(g,{'answer_value':val(s),'answer_unit':g['answer_unit'],'ref_id':s['parsed']['ref_id']}); p,r,f=sc.ref_prf(g['ref_id'],s['parsed']['ref_id']); return dict(answer=float(b['val']),na=float(b['na']),precision=p,recall=r,f1=f,score=.75*b['val']+.2*f+.05*b['na'],abstained=sc.is_blank(val(s)))
for q in Q:
 for s in q['samples']:
  m=metrics(s,G[q['question_id']]); assert abs(m['score']-s['official_score'])<1e-9 and m['answer']==s['correct']
policies={'A0':'adaptive exact third vote, first response fallback','A1':'fixed five exact majority, first response fallback','A2':'adaptive exact third vote, plurality fallback at five, earliest tie','A3':'fixed five plurality, earliest tie','A4':'HOLD: no independently established precision-preserving representation contract beyond existing parser','A5':'HOLD: no independently justified answer-type equivalence contract'}
write('FROZEN_ALTERNATIVE_POLICIES.json',{'policy_freeze':'Definitions fixed before aggregate replay; no gold-dependent selection','policies':policies,'selected_response_citations':'unchanged','paid_calls':0})
base={q['question_id']:choose(q['samples'],'A0') for q in Q}
def aggregate(rows):
 out={k:sum(m[k] for _,m,_,_ in rows)/len(rows) for k in ('score','answer','precision','recall','f1','na')}; out['false_abstentions']=sum(m['abstained'] and not sc.is_blank(G[qid]['answer_value']) for qid,m,_,_ in rows);out['response_consumption']=sum(k for _,_,k,_ in rows);out['estimated_cost_usd']=sum(c for _,_,_,c in rows);out['stopping_distribution']=dict(collections.Counter(str(k) for _,_,k,_ in rows));return out
results={}
for pol in ('A0','A1','A2','A3'):
 rows=[];changes=[]
 for q in Q:
  qid=q['question_id'];s,k=choose(q['samples'],pol);m=metrics(s,G[qid]); b=metrics(base[qid][0],G[qid]); rows.append((qid,m,k,sum(cost(x) for x in q['samples'][:k]))); delta=m['score']-b['score']
  if abs(delta)>1e-9:changes.append({'question_id':qid,'delta':delta,'answer_before':val(base[qid][0]),'answer_after':val(s),'metrics_before':b,'metrics_after':m})
 a=aggregate(rows);a.update({'changes':changes,'improved':sum(x['delta']>0 for x in changes),'degraded':sum(x['delta']<0 for x in changes),'positive_answer_flips':sum(not x['metrics_before']['answer'] and x['metrics_after']['answer'] for x in changes),'negative_answer_flips':sum(x['metrics_before']['answer'] and not x['metrics_after']['answer'] for x in changes)});results[pol]=a
orows={x:[] for x in ('prefix_joint','full_joint','full_answer_first_citation','same_answer_citation')}; details=[]
for q in Q:
 qid=q['question_id'];ss=q['samples'];b,k=base[qid]; bm=metrics(b,G[qid]); ms=[metrics(s,G[qid]) for s in ss]
 # Answer-only oracle picks best answer correctness, tie by first occurrence; keeps that response intact.
 ai=max(range(5),key=lambda i:ms[i]['answer']); ci=max((i for i in range(k) if val(ss[i])==val(b) and ms[i]['na']==bm['na']),key=lambda i:ms[i]['score']); pi=max(range(k),key=lambda i:ms[i]['score']); fi=max(range(5),key=lambda i:ms[i]['score'])
 for name,i in [('prefix_joint',pi),('full_joint',fi),('full_answer_first_citation',ai),('same_answer_citation',ci)]:orows[name].append((qid,ms[i],0,0))
 if bm['score']<1-1e-9 or ms[fi]['score']>bm['score']+1e-9:
  counts=collections.Counter(map(val,ss[:k])); correct=any(m['answer'] for m in ms); best=ms[fi]['score']>bm['score']+1e-9
  tags=[]
  if not correct:tags.append('no scorer-correct candidate in full pool')
  if any(ms[i]['score']>bm['score']+1e-9 for i in range(k,5)) and not any(ms[i]['score']>bm['score']+1e-9 for i in range(k)):tags.append('better candidate only after stopping')
  if not bm['answer'] and counts[val(b)]>=3:tags.append('wrong-answer exact consensus')
  if max(counts.values())<3 and best:tags.append('fallback with better full-pool candidate')
  if ms[ci]['score']>bm['score']+1e-9:tags.append('same-answer citation selection opportunity')
  if qid in ('q009','q029','q052'):tags.append('source interpretation or precision ambiguity; see prior audit')
  if qid=='q156':tags.append('scorer-accepted alternative has different reported value and citation score')
  details.append({'question_id':qid,'ordered_candidates':[{'index':i+1,'answer':val(s),'refs':s['parsed']['ref_id'],'metrics':ms[i]} for i,s in enumerate(ss)],'stop':k,'selected_index':next(i+1 for i,s in enumerate(ss) if s is b),'better_candidate_indices':[i+1 for i,m in enumerate(ms) if m['score']>bm['score']+1e-9],'mechanisms':tags or ['citation mismatch; no better existing candidate'],'recoverable_by_existing_candidate':best,'source_validity':'See existing E5 failure and answer-conditioned citation audits; scorer agreement alone is not scientific validity.'})
ors={n:aggregate(v) for n,v in orows.items()};baseagg=results['A0'];
for n,a in ors.items():a['score_gain_vs_e5']=a['score']-baseagg['score'];a['component_delta_vs_e5']={x:a[x]-baseagg[x] for x in ('answer','f1','na')}
for a in results.values():a['gap_to_full_candidate_oracle']=ors['full_joint']['score']-a['score']
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
freeze=json.load(open(P/'FREEZE_SHA256.json')); checks={n:{'expected':h,'actual':sha(P/n),'matches':sha(P/n)==h} for n,h in freeze.items()}; assert all(x['matches'] for x in checks.values())
baseline={'artifact_hashes':{'stability_results':sha(P/'STABILITY_59_F1_RESULTS.json'),'replay_implementation':sha(R/'repro/m1_scn/replay_adaptive_e5.py'),'official_scorer':sha(R/'Score.py')},'frozen_manifest_checks':checks,'reproduced':results['A0'],'sample_count':295,'fresh_physical_calls':215,'historically_reused':80,'missing_reused_provider_ids':38,'q057':'excluded; unresolved $0.008842312 liability counted once in historical committed exposure, not in replay cost','historical_fresh_settled_cost_usd':0.1553319,'historical_committed_including_q057_usd':0.164174212,'replay_cost_note':'sum saved per-response recorded costs; counterfactual not new spend, cache/order may change future costs','all_295_individually_rescored_with_official_row_bits_and_ref_prf':True,'zero_new_calls':True}
assert abs(results['A0']['score']-.9428974979822438)<1e-10 and results['A0']['response_consumption']==189 and not results['A1']['changes']
write('E5_BASELINE_REPRODUCTION.json',baseline);write('AGGREGATION_FAILURE_ATTRIBUTION.json',{'scope':'all imperfect E5 and any lower than full candidate','questions':details,'prior_source_audits':['adaptive_e5_failure_audit_20261128/ADAPTIVE_E5_FAILURE_AUDIT.md','e5_answer_conditioned_citation_audit_20261128/ANSWER_CONDITIONED_CITATION_REPORT.md']});write('CONDITIONAL_ORACLE_HEADROOM.json',{'label':'gold-assisted diagnostics, not deployable; original candidates only','definitions':{'prefix_joint':'best score within consumed prefix','full_joint':'best original answer and citation candidate among five','full_answer_first_citation':'first candidate with maximum answer correctness; keeps its citations; tie is not score-optimized','same_answer_citation':'best scoring same exact answer and answerability within consumed prefix'},'oracles':ors,'additional_calls_only_score_gain':ors['full_joint']['score']-ors['prefix_joint']['score'],'residual_score_loss':1-ors['full_joint']['score'],'component_deltas_are_not_independent_and_must_not_be_added':True});write('OFFLINE_AGGREGATION_REPLAY_RESULTS.json',{'results':results,'paid_calls':0,'maximum_budget_per_question':5,'per_question_regressions_in_changes':True})
print(json.dumps({'results':results,'oracles':ors,'affected':[x['question_id'] for x in details]},indent=2))
