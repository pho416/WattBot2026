"""Illustrative predeclared relevance/perturbation frontier; never selects a runtime action."""
import collections,gzip,json,math,re,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];P=ROOT/'outputs/research';O=Path(__file__).parent;sys.path[:0]=[str(ROOT),str(P/'qwen_continuous_signal_audit_20261129')];from offline_policy import _parse_main
qdata=json.load(open(P/'qwen_continuous_signal_audit_20261129/CONTINUOUS_SIGNAL_RESULTS.json'))['contexts'];orig={x['question_id']:x['request'] for x in map(json.loads,gzip.open(P/'cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt'))};nTok=lambda s:len(re.findall(r'\w+|[^\w\s]',s,re.UNICODE));out={}
for q,x in qdata.items():
 text=orig[q]['messages'][1]['content'];a,b,c,pre,blocks,gaps=_parse_main(text);n=len(blocks);r=sorted(x['full_ranking'],key=lambda z:z['original_position']);assert len(r)==n;scores=[v['score'] for v in r];p=[1/(1+math.exp(-s)) for s in scores];lengths=[nTok(t) for t in blocks];gs=[nTok(g) for g in gaps];assert sum(gs)==0;total=sum(lengths);candidates=[];bad=0
 for i in range(n):
  if scores[i]<=0:continue
  for j in range(i):
   order=list(range(n));order.insert(j,order.pop(i));new=text[:a]+pre+''.join(blocks[k]+gaps[k2] for k2,k in enumerate(order))+text[b:]
   try:_parse_main(new)
   except Exception:bad+=1;continue
   gain=(p[i]*(i-j)-sum(p[j:i]))/(n*(n-1));cross=sum(lengths[j:i]);d=2*lengths[i]*cross/(total*total)
   if gain>1e-15:candidates.append({'occurrence':i+1,'destination':j+1,'source_tag':r[i]['source_tag'],'score':scores[i],'relevance_gain':gain,'D_token':d,'lambda_break_even':gain/d if d else None})
 # Non-dominated frontier, identity included separately. No lambda chosen.
 candidates.sort(key=lambda z:(z['D_token'],-z['relevance_gain'],z['occurrence'],z['destination']));front=[];best=0
 for z in candidates:
  if z['relevance_gain']>best+1e-15:front.append(z);best=z['relevance_gain']
 out[q]={'n_blocks':n,'proxy_tokens':total,'positive_gain_insertions':len(candidates),'strict_reparse_rejected':bad,'identity':{'relevance_gain':0,'D_token':0},'pareto_frontier':front,'conditional_limit':'only source-block and reparse admissibility; semantic dependency closure unverified; not a runtime approved candidate'}
(O/'ILLUSTRATIVE_PARETO_FRONTIERS.json').write_text(json.dumps({'definition':{'qwen_normalization':'sigmoid of cached yes-minus-no logit; relative relevance proxy, not answer entailment','position_weight':'(N-1-position)/(N-1) with 0-based ordinal, averaged over N blocks','D':'blockwise regex-proxy-token weighted absolute start displacement / total squared','scope':'original and one forward insertion of a frozen positive-score block; no lambda selected','identity':'always allowed and has (0,0)','ties':'not selected; deterministic ordering of displayed frontier by D then gain then original ordinal then destination'},'results':out},indent=2)+'\n')
for q,x in out.items():print(q,'candidates',x['positive_gain_insertions'],'front',len(x['pareto_frontier']),'invalid',x['strict_reparse_rejected'],'example_max_gain',x['pareto_frontier'][-1] if x['pareto_frontier'] else None)
