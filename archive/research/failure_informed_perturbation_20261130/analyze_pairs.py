import collections,gzip,hashlib,json,re,sys,statistics
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];P=ROOT/'outputs/research';O=Path(__file__).parent
sys.path[:0]=[str(ROOT),str(P/'qwen_continuous_signal_audit_20261129')];from offline_policy import _parse_main
from repro.post_oracle.evidence_prioritization_segmented import _segments,_TAG
from wattbot.common import digest
J=lambda f:json.load(open(P/f)); G=lambda f:[json.loads(x) for x in gzip.open(P/f,'rt')]
canon={x['question_id']:x for x in G('cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz')};qstats=J('qwen_continuous_signal_audit_20261129/CONTINUOUS_SIGNAL_RESULTS.json')['contexts'];sal=G('level1_evidence_ranking_20261128/MATCHED_REQUESTS_10Q.jsonl.gz');manual=G('unified_evidence_organization_20261128/INTERLEAVED_POSITION_REQUESTS.jsonl.gz');screen=G('cp_transfer_audit_20261129/QWEN_V2_SCREEN_REQUESTS.jsonl.gz');factor=G('qwen_three_arm_staged_20261129/FROZEN_REQUESTS.jsonl.gz');salmeta={x['question_id']:x for x in J('level1_evidence_ranking_20261128/SALIENCE_OFFLINE_59.json')['questions']}
sha=lambda s:hashlib.sha256(s.encode()).hexdigest()
for row in canon.values():
 assert digest(row['request'])==row['canonical_sha256']
for row in sal+manual+screen+factor:
 body=row['request'];assert digest(body)==row['canonical_sha256'];assert hashlib.sha256(json.dumps(body,ensure_ascii=False).encode()).hexdigest()==row['wire_sha256']
def parse(msg):
 a,b,c=_segments(msg);ms=[m for m in _TAG.finditer(msg) if a<=m.start()<b];prefix=msg[a:ms[0].start()];bl=[];gp=[]
 for i,m in enumerate(ms):
  end=ms[i+1].start() if i+1<len(ms) else b;raw=msg[m.start():end];body=raw.rstrip('\n');bl.append(body);gp.append(raw[len(body):])
 assert msg[:a]+prefix+''.join(x+g for x,g in zip(bl,gp))+msg[b:]==msg
 return a,b,c,prefix,bl,gp

def strict(m):
 try:_parse_main(m);return True
 except Exception:return False

def compute(q,label,A,B,active=None,order_hint=None):
 a=A['messages'][1]['content'];b=B['messages'][1]['content'];aa,ab,ac,ap,bs,gs=parse(a);ba,bb,bc,bp,ts,tg=parse(b);n=len(bs);dq=collections.defaultdict(collections.deque)
 for i,x in enumerate(bs):dq[x].append(i)
 try:order=[dq[t].popleft() for t in ts]
 except (KeyError,IndexError):return {'question_id':q,'condition':label,'excluded':'main-block multiset differs; no fabricated pairing'}
 assert len(order)==n and not any(dq.values())
 if order_hint is not None and order!=order_hint:raise ValueError((q,label,'recorded order mismatch'))
 loc={x:i for i,x in enumerate(order)};gcount=lambda s:len(re.findall(r'\w+|[^\w\s]',s,re.UNICODE)); lengths=[gcount(x) for x in bs];gaps=[gcount(g) for g in gs];start=[];k=0
 for i in range(n):start.append(k);k+=lengths[i]+gaps[i]
 t=k;new={};k=0
 for j,i in enumerate(order):new[i]=k;k+=lengths[i]+gaps[j]
 delta={i:abs(start[i]-new[i]) for i in range(n)};weights={i:lengths[i]*delta[i] for i in range(n)};changed=[i for i in range(n) if loc[i]!=i];inv=sum(order[i]>order[j] for i in range(n) for j in range(i+1,n));pres=set(active or []);weighted=sum(weights.values());
 pairs=[i for i in range(n-1) if loc[i+1]!=loc[i]+1];
 known=[]
 for row in qstats.get(q,{}).get('full_ranking',[]):
  if row.get('existing_annotation') or row.get('matched_prior_roles'):
   i=row['occurrence_1based']-1;known.append({'occurrence':i+1,'ref':row['source_tag'],'score_rank':row['score_rank'],'annotation':row.get('existing_annotation'),'prior_roles':row.get('matched_prior_roles'),'original':i+1,'new':loc[i]+1})
 out={'question_id':q,'condition':label,'n_main':n,'strict_original':strict(a),'strict_output':strict(b),'fixed_prefix':a[:aa]==b[:ba] and ap==bp,'fixed_tail':a[ab:]==b[bb:],'separators_identical':gs==tg,'source_tag_multiset':collections.Counter(re.findall(r'\[ref_id=([^\]]+)',a))==collections.Counter(re.findall(r'\[ref_id=([^\]]+)',b)),'occurrence_identity':'exact block bytes; identical duplicates matched in first-unmatched original order','pairwise_inversions':inv,'kendall_normalized':inv/(n*(n-1)/2),'changed_occurrences':len(changed),'max_ordinal_displacement':max(abs(loc[i]-i) for i in range(n)),'mean_ordinal_displacement':statistics.mean(abs(loc[i]-i) for i in range(n)),'original_adjacent_pairs_separated':[i+1 for i in pairs],'count_original_adjacent_pairs_separated':len(pairs),'token_proxy':'regex word/punctuation, blockwise additive; fixed-slot gaps counted, not native model tokenizer','total_region_proxy_tokens':t,'token_weighted_displacement':weighted/(t*t),'max_token_displacement':max(delta.values()),'total_weighted_numerator':weighted,'active_promoted_occurrences':None if active is None else [i+1 for i in active],'promoted_weighted_numerator':None if active is None else sum(weights[i] for i in pres),'collateral_weighted_numerator':None if active is None else sum(weights[i] for i in range(n) if i not in pres),'retrospective_annotated_occurrences':known,'occurrences':[{'original':i+1,'new':loc[i]+1,'ref':re.match(r'\[ref_id=([^\]]+)',bs[i]).group(1),'sha256':sha(bs[i]),'token_length_proxy':lengths[i],'original_token_start_proxy':start[i],'new_token_start_proxy':new[i],'actively_promoted':None if active is None else i in pres} for i in range(n)]}
 return out
pairs=[]
for q in [x['question_id'] for x in sal if x['arm']=='A']:
 ar={x['arm']:x for x in sal if x['question_id']==q};pairs.append(compute(q,'salience_matched',ar['A']['request'],ar['B']['request']))
for q in ('q029','q004','q052','q183'):
 ar={x['arm']:x for x in manual if x['question_id']==q};pairs.append(compute(q,'historical_manual_interleaved',ar['A']['request'],ar['P']['request']))
for q in ('q029','q004'):
 ar={x['arm']:x for x in screen if x['question_id']==q};active=[i-1 for i in [r['occurrence_1based'] for r in qstats[q]['full_ranking'] if r['positive']]];pairs.append(compute(q,'qwen_v2_screen',ar['A']['request'],ar['P']['request'],active,qstats[q]['arms']['B']['order']))
for q in ('q009','q176','q052','q025'):
 ar={x['arm']:x for x in factor if x['question_id']==q};active=[r['occurrence_1based']-1 for r in qstats[q]['full_ranking'] if r['positive']]
 for name in ('B','C'):pairs.append(compute(q,'factorial_'+name,ar['A']['request'],ar[name]['request'],active,qstats[q]['arms'][name]['order']))
# Reconstruct exactly the already validated, previously recorded orders, no new policy.
import copy
for q in ('q183','q150','q029','q004'):
 original=canon[q]['request'];x=qstats[q];text=original['messages'][1]['content'];a,b,c,pre,blocks,gaps=parse(text)
 for name in (('C',) if q in ('q029','q004') else ('B','C')):
  order=x['arms'][name]['order'];out=copy.deepcopy(original);out['messages'][1]['content']=text[:a]+pre+''.join(blocks[i]+gaps[j] for j,i in enumerate(order))+text[b:]
  assert sha(out['messages'][1]['content'])==x['arms'][name]['output_sha256']
  active=None if x['arms'][name]['fail_closed'] else [r['occurrence_1based']-1 for r in x['full_ranking'] if r['positive']]
  r=compute(q,'offline_qwen_'+name,original,out,active,order);r['historical_fail_closed']=x['arms'][name]['fail_closed'];r['downstream']='not evaluated for this ordering';pairs.append(r)
(O/'PAIRWISE_PERTURBATION_METRICS.json').write_text(json.dumps({'pairs':pairs,'identity_verification':'exact request bodies, exact main block multiset, duplicates occurrence matched in order','limitations':'manual historic output fails current strict reparse; active attribution not inferred for unconstrained sorting','paid_calls':0},indent=2)+'\n')
for x in pairs:
 if 'pairwise_inversions'in x:print(x['question_id'],x['condition'],x['pairwise_inversions'],round(x['kendall_normalized'],4),round(x['token_weighted_displacement'],5),x['changed_occurrences'],'reparse',x['strict_output'],'tail',x['fixed_tail'])
 else:print(x['question_id'],x['condition'],'offline/excluded',x.get('excluded',''))
