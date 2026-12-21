import ast,collections,copy,gzip,hashlib,json,math,re,statistics,sys
from pathlib import Path
R=Path(__file__).resolve().parents[3];P=R/'outputs/research';O=Path(__file__).parent;sys.path[:0]=[str(R),str(P/'qwen_continuous_signal_audit_20261129')]
from offline_policy import _parse_main,promote,_validate_scores
from wattbot.common import digest
H=lambda s:hashlib.sha256(s.encode()).hexdigest()
base=P/'cp_full60_stability_prep_20261128';transfer=P/'cp_transfer_audit_20261129'; rows=json.load(open(base/'STABILITY_59_F1_RESULTS.json'))['questions'];ids=[r['question_id'] for r in rows];assert len(ids)==len(set(ids))==59 and 'q057' not in ids
refs={r['question_id']:r for r in rows}; reqs={r['question_id']:r for r in map(json.loads,gzip.open(base/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if r['question_id'] in ids};assert set(reqs)==set(ids)
factor={(r['question_id'],r['arm']):r for r in map(json.loads,gzip.open(P/'qwen_three_arm_staged_20261129/FROZEN_REQUESTS.jsonl.gz','rt'))}
cache=[]
for name in ['WP2_FULL_CONTEXT_SCORES.jsonl','VAL6_SCORES_REUSED.jsonl','VAL6_SCORES_p1.jsonl','VAL6_SCORES_p2.jsonl']:cache.extend(json.loads(l) for l in open(transfer/name))
for _p in sorted(O.glob('NEW_SCORES_w*.jsonl')):cache.extend(z for z in map(json.loads,open(_p)) if z.get('status')=='ok')
audit=json.load(open(P/'qwen_continuous_signal_audit_20261129/CONTINUOUS_SIGNAL_RESULTS.json'))['contexts']; outputs={};valid=[]; timings=[float(r['latency_seconds']) for r in cache if r.get('status')=='ok' and isinstance(r.get('latency_seconds'),(float,int))]
for q in ids:
 row=reqs[q];A=row['request'];assert digest(A)==row['canonical_sha256'];msg=A['messages'][1]['content'];wire=json.dumps(A,ensure_ascii=False).encode();rec={'question_id':q,'A_canonical_sha256':digest(A),'A_wire_sha256':hashlib.sha256(wire).hexdigest(),'question_samples':len(refs[q]['samples']),'available_C_stream':None}
 try:a,b,c,pre,blocks,gaps=_parse_main(msg)
 except Exception as e:rec.update(status='unresolved_original_parser',failure=str(e),C_operational='fallback original; scoring inputs unresolved');outputs[q]=rec;continue
 n=len(blocks);by={x['ordinal']:x for x in cache if x['qid']==q};assert len(by)==len([x for x in cache if x['qid']==q]);z={'question_sha256':H(msg.split('Question: ')[1].split('\n\nContext:')[0]),'instruction_sha256':H("Retrieve documents relevant to the user's question."),'checkpoint':'Qwen3-VL-Reranker-2B@4bd860ac4f15ad1897a214615cccc700f8f71818'};sc={};bad=[]
 for i,x in by.items():
  if not (0<=i<n and x['status']=='ok' and not x.get('truncated',False) and math.isfinite(x['score']) and x['evidence_sha256']==H(blocks[i]+gaps[i])):bad.append(i);continue
  sc[i]={'score':x['score'],'evidence_sha256':x['evidence_sha256'],'evidence_scope':'block+following_separator',**z}
 assert not bad,(q,bad);_validate_scores(sc,blocks,gaps,z); cit0=collections.Counter()
 for sample in refs[q]['samples']:
  try:
   v=sample['parsed']['ref_id'];v=ast.literal_eval(v) if isinstance(v,str) else v
   if isinstance(v,list):cit0.update(v)
  except (KeyError,ValueError,SyntaxError):pass
 try:sel=ast.literal_eval(refs[q]['ensemble']['refs'])
 except Exception:sel=[]
 good=collections.Counter()
 for sample in refs[q]['samples']:
  if sample.get('correct'):
   try:
    v=sample['parsed']['ref_id'];v=ast.literal_eval(v) if isinstance(v,str) else v
    if isinstance(v,list):good.update(v)
   except (KeyError,ValueError,SyntaxError):pass
 refs_=[re.match(r'\[ref_id=([^;\]]+)',v).group(1) for v in blocks];presence={ref:[i+1 for i,s in enumerate(refs_) if s==ref] for ref in set(cit0)|set(sel)|set(good)}
 rec.update(n_original=n,n_eligible=n,n_protected_main=0,n_qwen_scores_valid=len(sc),n_qwen_scores_missing=n-len(sc),cache_binding='original occurrence exact text+following separator; original question and frozen instruction',historical_native_cited_sources=dict(cit0),historical_e5_selected_citations=sel,historical_correct_candidate_citations=dict(good),cited_source_original_positions=presence,citation_attribution='document-level association only; no uniquely authenticated occurrence support mapping',historical_e5=refs[q]['ensemble'],question_sha256=z['question_sha256'])
 if len(sc)!=n:
  rec.update(status='unresolved_missing_scores',C_operational='not constructed; missing original Qwen scores');outputs[q]=rec;continue
 C,rep=promote(A,scores=sc,expected=z,enabled=True,allow_unverified_closure=True,score_order=True); assert len(sc)==n
 rec.update(n_qwen_positive=sum(x['score']>0 for x in sc.values()),positive_scores=[x['score'] for x in sc.values() if x['score']>0])
 if rep['fail_closed']:
  rec.update(status='invalid_fail_closed',failure=rep['fail_closed'],C_operational='original CP fallback; do not count as C intervention',actual_promoted=0);outputs[q]=rec;continue
 cm=C['messages'][1]['content'];aa,bb,cc,pp,bbk,gg=_parse_main(cm);assert (a,b,c,pre,gaps)==(aa,bb,cc,pp,gg) and collections.Counter(blocks)==collections.Counter(bbk) and cm[:aa]==msg[:a] and cm[bb:]==msg[b:] and len(cm)==len(msg); assert C['messages'][0]==A['messages'][0] and {k:v for k,v in C.items() if k!='messages'}=={k:v for k,v in A.items() if k!='messages'};assert q not in audit or H(cm)==audit[q]['arms']['C']['output_sha256']
 if (q,'C') in factor:assert C==factor[q,'C']['request'] and digest(C)==factor[q,'C']['canonical_sha256']
 order=rep['order'];assert sorted(order)==list(range(n));pos={i:j for j,i in enumerate(order)};lens=[len(re.findall(r'\w+|[^\w\s]',x,re.UNICODE)) for x in blocks];starts={}
 for typ,seq in [('A',list(range(n))),('C',order)]:
  t=0;d={}
  for i in seq:d[i]=t;t+=lens[i]
  starts[typ]=d
 selset=set(sel); moves=[]
 for i in range(n):moves.append({'occurrence':i+1,'source':refs_[i],'A_position':i+1,'C_position':pos[i]+1,'A_proxy_token_start':starts['A'][i],'C_proxy_token_start':starts['C'][i],'promoted':i in rep['promoted']})
 counts=collections.Counter(refs_[i] for i in rep['promoted']); rec.update(status='valid_changed' if C!=A else 'valid_unchanged',C_canonical_sha256=digest(C),C_wire_sha256=hashlib.sha256(json.dumps(C,ensure_ascii=False).encode()).hexdigest(),actual_promoted=len(rep['promoted']),promoted_source_counts=dict(counts),max_forward_blocks=max((i-pos[i] for i in range(n)),default=0),max_backward_blocks=max((pos[i]-i for i in range(n)),default=0),max_forward_proxy_tokens=max((starts['A'][i]-starts['C'][i] for i in range(n)),default=0),max_backward_proxy_tokens=max((starts['C'][i]-starts['A'][i] for i in range(n)),default=0),A_adjacencies=n-1,C_preserved_A_adjacencies=sum(pos[i]+1==pos[i+1] for i in range(n-1)),cited_source_C_positions={source:[pos[i]+1 for i,x in enumerate(refs_) if x==source] for source in presence},occurrences=moves,structural_checks='strict reparse; exact content/multiplicity, fixed slots/regions, same request configuration; unverified semantic dependency closure')
 if (q,'C') in factor:
  evaluation=json.load(open(P/'qwen_three_arm_staged_20261129/OFFLINE_EVALUATION_RESULTS.json'))['questions'][q]['C'];rec['available_C_stream']={'source':'qwen_three_arm_staged_20261129','n':len(evaluation['observations']),'native_fixed_three':len(evaluation['observations'])>=3,'E5_complete':evaluation['e5_decision']['complete'],'E5_k':evaluation['e5_decision']['used'],'same_request_and_config':True}
 rec['reason_not_placing_other_citations']='document citation alone does not identify supporting occurrence'
 valid.append({'question_id':q,'arm':'C','canonical_sha256':digest(C),'wire_sha256':rec['C_wire_sha256'],'request':C});outputs[q]=rec
assert set(outputs)==set(ids)
with gzip.open(O/'VALID_C_REQUESTS_COMPLETED.jsonl.gz','wt') as f:
 for v in valid:f.write(json.dumps(v,ensure_ascii=False)+'\n')
st=collections.Counter(v['status'] for v in outputs.values());missing=sum(v.get('n_qwen_scores_missing',0) for v in outputs.values());cached=sum(v.get('n_qwen_scores_valid',0) for v in outputs.values());summary={'cohort_count':59,'q057_excluded':True,'statuses':dict(st),'total_main_occurrences_on_parseable_A':sum(v.get('n_original',0) for v in outputs.values()),'cached_generic_original_C_scores':cached,'missing_original_C_inputs':missing,'scored_questions':[q for q,v in outputs.items() if v.get('n_qwen_scores_missing')==0 and 'n_original' in v],'runtime_original_compatible':'restored isolated venv (py3.11.16/torch2.7.1+cu118/torchvision0.22.1/transformers5.3.0), 15/15 reference gate passed (max abs diff 4.8e-6, 0 sign/pair flips)','latency_source_cache_n':len(timings),'historical_cached_cpu_latency_mean_sec':statistics.mean(timings) if timings else None,'estimated_missing_inference_seconds_excluding_model_startup':missing*statistics.mean(timings) if timings else None,'uncertainty':'different passage lengths make estimate rough; exact compatibility not established; no inference started','local_inference_seconds_new':0,'paid_calls_new':0,'cost_usd_new':0}
(O/'ORIGINAL_C_59_INVENTORY_COMPLETED.json').write_text(json.dumps({'summary':summary,'questions':outputs},indent=2)+'\n');print(json.dumps(summary,indent=2))
