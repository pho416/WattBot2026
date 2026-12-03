import collections,gzip,json,re
from decimal import Decimal,InvalidOperation
from pathlib import Path
P=Path('outputs/research');O=P/'e5_tolerance_and_q176_audit_20261201';B=P/'cp_full60_stability_prep_20261128';D=P/'e5_aggregation_audit_20261129'
raw=json.loads((B/'STABILITY_59_F1_RESULTS.json').read_text(),parse_float=Decimal);questions=raw['questions'];assert len(questions)==59 and all(len(q['samples'])==5 for q in questions)
qid='q176';req=None
with gzip.open(B/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt') as f:
 for line in f:
  if '"q176"' not in line:continue
  z=json.loads(line)
  if z['question_id']==qid:req=z['request'];break
assert req is not None
msg=req['messages'][1]['content'];question=msg.split('Question: ',1)[1].split('\n\nContext:',1)[0].strip();unit=json.loads(msg.split('Additional info (JSON): ',1)[1].split('\n',1)[0])['answer_unit']
q176=next(q for q in questions if q['question_id']==qid);hist=json.loads((D/'E5_BASELINE_REPRODUCTION.json').read_text());prefix={q['question_id']:q for q in hist['actual_prefixes']};assert set(prefix)=={q['question_id'] for q in questions}
NUM=re.compile(r'^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$')
def key(s):return str(s['parsed']['answer_value'])
def num(k):
 if not NUM.fullmatch(k):return None
 try:
  x=Decimal(k)
  return x if x.is_finite() else None
 except InvalidOperation:return None
def exact(samples):
 votes=collections.Counter()
 for i,s in enumerate(samples):
  k=key(s);votes[k]+=1
  if votes[k]>=3:return next(j for j,t in enumerate(samples[:i+1]) if key(t)==k),i+1
 return 0,len(samples)
def choose(samples,tol,selection):
 clusters=[]
 for i,s in enumerate(samples):
  k=key(s);v=num(k);found=None
  for c in clusters:
   if v is None:
    match=c['num'] is None and c['key']==k
   elif c['num'] is None:match=False
   else:match=all(abs(v-p)/max(abs(v),abs(p),Decimal('1e-12'))<=tol for p in c['nums'])
   if match:found=c;break
  if found is None:
   found={'key':k,'num':v,'nums':[],'members':[]};clusters.append(found)
  found['members'].append(i)
  if v is not None:found['nums'].append(v)
  if len(found['members'])>=3:
   if selection=='earliest' or v is None:chosen=found['members'][0]
   else:
    values=sorted(found['nums']);n=len(values);median=values[n//2] if n%2 else (values[n//2-1]+values[n//2])/2
    chosen=min(found['members'],key=lambda j:(abs(num(key(samples[j]))-median),j))
   return chosen,i+1,clusters
 return 0,len(samples),clusters
cases=[];stats=[]
for q in questions:
 i,n=exact(q['samples']);p=prefix[q['question_id']];assert i+1==p['selected_index'] and list(range(1,n+1))==p['consumed_indices']
for tol in map(Decimal,['0.005','0.01','0.02']):
 for method in ('earliest','median_closest'):
  out=[];c=collections.Counter();score_delta=Decimal(0)
  for q in questions:
   samples=q['samples'];oi,on=exact(samples);ni,nn,clusters=choose(samples,tol,method);a,b=samples[oi],samples[ni];delta=Decimal(b['official_score'])-Decimal(a['official_score']);outcome='win' if delta>0 else 'loss' if delta<0 else 'tie';c[outcome]+=1;score_delta+=delta
   if oi!=ni or on!=nn or delta!=0:
    out.append({'question_id':q['question_id'],'old_selected_index':oi+1,'old_answer':key(a),'old_calls':on,'old_score':str(a['official_score']),'new_selected_index':ni+1,'new_answer':key(b),'new_calls':nn,'new_score':str(b['official_score']),'delta_official_score':str(delta),'outcome':outcome,'winning_clusters':[[j+1 for j in z['members']] for z in clusters]})
  stats.append({'tolerance':str(tol),'selection':method,'wins':c['win'],'ties':c['tie'],'losses':c['loss'],'net_delta_official_score':str(score_delta),'changed_questions':len(out),'changes':out})
A=json.loads((P/'screen_a_m1_scope_v2_20261201/SCREEN_A_10Q_RESULTS.json').read_text());s1=next(x for x in A['rows'] if x['question_id']=='q009')['scope_v2'];S=json.loads((P/'screen_a_v2_stability_7call_20261201/V2_STABILITY_7CALL_RESULTS.json').read_text());ns=sorted([x for x in S['rows'] if x['question_id']=='q009' and x['status']=='completed'],key=lambda x:x['sample_idx']);assert len(ns)==2
q009=[{'parsed':{'answer_value':x['answer_value']},'official_score':Decimal(str(x['official_score']))} for x in [s1]+[r['scope_v2'] for r in ns]]
qresults=[]
for tol in map(Decimal,['0.005','0.01','0.02']):
 for method in ('earliest','median_closest'):
  i,n,clusters=choose(q009,tol,method);qresults.append({'tolerance':str(tol),'selection':method,'observed_samples':3,'clusters':[[j+1 for j in c['members']] for c in clusters],'three_vote_consensus':max(len(c['members']) for c in clusters)>=3,'next_action':'stop' if max(len(c['members']) for c in clusters)>=3 else 'request samples 4–5','selected_index_if_stopped':i+1 if max(len(c['members']) for c in clusters)>=3 else None})
diff=abs(Decimal('119.5')-Decimal('119.3'))/max(Decimal('119.5'),Decimal('119.3'),Decimal('1e-12'))
s176=[{'sample_idx':i+1,'answer_value':s['parsed']['answer_value'],'answer':s['parsed']['answer'],'official_score':str(s['official_score'])} for i,s in enumerate(q176['samples'])]
result={'committed_usd':'0.571698360','paid_calls':0,'local_inference':0,'question_count':59,'q176':{'question':question,'answer_unit':unit,'samples':s176,'historical_e5':prefix['q176']},'clustering':'Within each question, process samples in original order; scalar decimal syntax only; greedily assign to the first existing scalar cluster if within tolerance of every member (complete-link), otherwise create a cluster. Non-scalars use exact parser-output string equality. Stop on the first cluster reaching three; at five without a third vote use sample 1. Median-closest uses median of the winning cluster at stopping and earliest member on equal distance. Selection keeps the entire chosen response.','q009':{'answer_values':[key(s) for s in q009],'relative_difference':str(diff),'scenarios':qresults},'scenarios':stats}
(O/'TOLERANCE_BACKTEST.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
L=['# q176 historical split and offline tolerance backtest','','Zero paid calls and zero local inference; cumulative committed spend remains **$0.571698360**. This is an offline counterfactual over the previously exposed 59-question historical sample pools; production E5 was not changed.','', '## q176 frozen request','','**Question:**', '', '> '+question.replace('\n','\n> '),'','**answer_unit:** `'+str(unit)+'`','','| Sample | answer_value | answer | official_score |','|---:|---|---|---:|']
for s in s176:L.append(f"| {s['sample_idx']} | `{s['answer_value']}` | {s['answer'].replace('|',chr(92)+'|')} | {s['official_score']} |")
L+=['','**The baseline was not unanimous.** The first three samples were three distinct answers: `transparency and accountability`, `public oversight and market responses`, and a combined formulation. Samples 4 and 5 repeated the first answer, giving it a third exact vote at sample 5. Historical E5 selected sample 1 after consuming all five.','', '## Method','',result['clustering'],'','Complete-link prevents a chain of near numbers from merging endpoints that exceed tolerance; first matching cluster and earliest-member tie rules resolve otherwise ambiguous overlaps. Scalar detection accepts signed decimals and scientific notation; ranges, lists, categorical answers and `is_blank` remain exact parser-output strings. Numeric proximity does not imply equivalent precision or correctness. We use each saved response’s precomputed official score, so selected citations and other fields remain attached to that response. Baseline A0 selections and stopping counts were independently checked against all 59 saved historical prefixes.','', '| Tolerance | Member | Wins | Ties | Losses | Net Δ official score | Changed questions |','|---:|---|---:|---:|---:|---:|---:|']
for t in stats:L.append(f"| {t['tolerance']} | {t['selection']} | {t['wins']} | {t['ties']} | {t['losses']} | {t['net_delta_official_score']} | {t['changed_questions']} |")
for t in stats:
 L+=['',f"### Tolerance {t['tolerance']}, {t['selection']}",'']
 if not t['changes']:L+=['No selection, call-count or score changes.'];continue
 L+=['| QID | Old sample / answer / calls / score | New sample / answer / calls / score | Δ official |','|---|---|---|---:|']
 for z in t['changes']:L.append(f"| {z['question_id']} | {z['old_selected_index']} / `{z['old_answer']}` / {z['old_calls']} / {z['old_score']} | {z['new_selected_index']} / `{z['new_answer']}` / {z['new_calls']} / {z['new_score']} | {z['delta_official_score']} |")
L+=['','## q009 M1-Scope v2 samples','','The values are `119.5`, `119.3`, and `[117,129]`. Their scalar relative difference is **'+str(diff*100)+'%**; `119.5` and `119.3` cluster at all three tolerances, while the range remains a separate exact-string cluster. At all three tolerances and for both representative rules, the observed clusters contain two and one samples: **no cluster reaches three**, so E5 would request samples 4–5 and no response has yet been selected. A two-vote scalar cluster does not satisfy the unchanged three-vote stopping rule.','', 'The JSON includes the per-scenario changed questions, their original and counterfactual selected samples, stop counts, exact score deltas and cluster membership. No additional calls were made.']
(O/'AUDIT_REPORT.md').write_text('\n'.join(L)+'\n');print('q176',repr(question),repr(unit));print('scenarios',[(s['tolerance'],s['selection'],s['wins'],s['ties'],s['losses'],s['changed_questions'],s['net_delta_official_score']) for s in stats]);print('q009',diff)
