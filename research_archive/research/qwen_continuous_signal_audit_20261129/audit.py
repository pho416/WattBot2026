import sys,json,gzip,hashlib,collections,statistics,math,re,copy
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(Path(__file__).parent));from offline_policy import promote,_parse_main
P=ROOT/'outputs/research/cp_transfer_audit_20261129'; O=Path(__file__).parent
sha=lambda s:hashlib.sha256(s.encode()).hexdigest()
reqs={r['question_id']:r for r in map(json.loads,gzip.open(ROOT/'outputs/research/cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt'))}
co=json.load(open(P/'VAL6_COHORT.json'));dev=json.load(open(P/'WP2_FULL_CONTEXT_COHORT.json'));qs=['q029','q004']+co['cohort'];records=[]
for f in ['WP2_FULL_CONTEXT_SCORES.jsonl','VAL6_SCORES_REUSED.jsonl','VAL6_SCORES_p1.jsonl','VAL6_SCORES_p2.jsonl']:
 records += [json.loads(l) for l in open(P/f)]
expected={'instruction_sha256':sha("Retrieve documents relevant to the user's question."),'checkpoint':'Qwen3-VL-Reranker-2B@4bd860ac4f15ad1897a214615cccc700f8f71818'}
# Independently documented evidence occurrence labels from POLICY_V2_VALIDATION_REPORT.md.
labels={'q029':{98:'Li US average table operand 3.142',2:'AWS 0.18 short operand',3:'AWS 0.18 long operand',59:'Li 3.1 short operand',60:'Li 3.1 long operand',29:'Talukder hydro-excluded 1.8 competing measurement',91:'Talukder hydro-excluded 1.8 competing measurement'}}
annotations=json.load(open(P/'FROZEN_CP_COHORT.json'))['pairs']
def inv(o):return sum(o[i]>o[j] for i in range(len(o)) for j in range(i+1,len(o)))
def token(s):return re.findall(r'\w+|[^\w\s]',s,re.UNICODE)
def stats(order,blocks,gaps):
 starts=[];t=0
 for b,g in zip(blocks,gaps):starts.append(t);t+=len(token(b+g))
 new={};t=0
 for k,i in enumerate(order):new[i]=t;t+=len(token(blocks[i]+gaps[k]))
 moves=[abs(new[i]-starts[i]) for i in range(len(order))]
 return {'changed_occurrences':sum(i!=j for j,i in enumerate(order)),'kendall_pairs':inv(order),'kendall_normalized':inv(order)/(len(order)*(len(order)-1)/2),'token_displacement_mean':statistics.mean(moves),'token_displacement_max':max(moves),'tokenization':'regex word/punctuation tokens; proxy, not provider tokenizer','token_starts':new}
out={}
for q in qs:
 request=reqs[q]['request'];msg=request['messages'][1]['content'];a,b,c,pre,blocks,gaps=_parse_main(msg); n=len(blocks);by={r['ordinal']:r for r in records if r['qid']==q};assert len(by)==n and all(i in by for i in range(n)),(q,len(by),n)
 exp={**expected,'question_sha256':sha(msg.split('Question: ')[1].split('\n\nContext:')[0])};
 if q in co['contexts']:assert exp['question_sha256']==co['contexts'][q]['question_sha256']
 sc={}
 for i in range(n):
  r=by[i];assert r['status']=='ok' and not r.get('truncated',False) and math.isfinite(r['score']);assert r['evidence_sha256']==sha(blocks[i]+gaps[i]),(q,i)
  sc[i]={'score':r['score'],'evidence_sha256':r['evidence_sha256'],'evidence_scope':'block+following_separator',**exp}
 disabled,_=promote(request);assert disabled is request
 arms={};reports={}
 for arm,sort in [('B',False),('C',True)]:
  r,rep=promote(request,scores=sc,expected=exp,enabled=True,allow_unverified_closure=True,score_order=sort);reports[arm]=rep
  order=rep.get('order',list(range(n))) if not rep.get('fail_closed') else list(range(n)); m=r['messages'][1]['content']; aa,bb,cc,pp,bs,gs=_parse_main(m)
  assert collections.Counter(bs)==collections.Counter(blocks) and gs==gaps and m[:a]==msg[:a] and m[b:]==msg[b:] and pp==pre
  assert {k:v for k,v in r.items() if k!='messages'}=={k:v for k,v in request.items() if k!='messages'} and r['messages'][0]==request['messages'][0]
  arms[arm]={'order':order,'changed':r is not request,'fail_closed':rep['fail_closed'],'stats':stats(order,blocks,gaps),'output_sha256':sha(m)}
 if reports['B'].get('promoted') and reports['C'].get('promoted'):assert set(reports['B']['promoted'])==set(reports['C']['promoted'])
 rank=sorted(range(n),key=lambda i:(-sc[i]['score'],i));ranks={i:j+1 for j,i in enumerate(rank)}; pa={i:j+1 for j,i in enumerate(arms['B']['order'])};pc={i:j+1 for j,i in enumerate(arms['C']['order'])};positive=[i for i in range(n) if sc[i]['score']>0];ordered=sorted(positive,key=lambda i:(-sc[i]['score'],i)); discrepancies=inv([ordered.index(i) for i in positive]);sorted_scores=sorted(sc[i]['score'] for i in range(n));
 evidence_labels={}
 for entry in annotations:
  if entry['question_id']==q:
   matches=[i for i in range(n) if (blocks[i]+gaps[i]).rstrip('\n')==entry['evidence_text'].rstrip('\n')]
   for i in matches:evidence_labels.setdefault(i,[]).append({'role':entry['role'],'note':entry.get('role_note'),'pair_id':entry['pair_id'],'source':'FROZEN_CP_COHORT.json; roles gold-assisted, diagnostic only'})
 data=[]
 for i in rank:
  data.append({'occurrence_1based':i+1,'source_tag':re.match(r'\[ref_id=([^\]]+)',blocks[i]).group(1),'score':sc[i]['score'],'score_rank':ranks[i],'original_position':i+1,'B_position':pa[i],'C_position':pc[i],'positive':i in positive,'existing_annotation':labels.get(q,{}).get(i),'matched_prior_roles':evidence_labels.get(i,[])})
 bd=arms['B']['stats']['token_starts'];cd=arms['C']['stats']['token_starts'];extra=[abs(cd[i]-bd[i]) for i in range(n)]
 out[q]={'additional_C_vs_B_changed_occurrences':sum(i!=j for i,j in zip(arms['B']['order'],arms['C']['order'])),'additional_C_vs_B_token_displacement_mean':statistics.mean(extra),'additional_C_vs_B_token_displacement_max':max(extra),'cohort':'development' if q in ('q029','q004') else 'validation','n_blocks':n,'n_positive':len(positive),'scores':{'min':min(sorted_scores),'q25':sorted_scores[n//4],'median':statistics.median(sorted_scores),'q75':sorted_scores[(3*n)//4],'max':max(sorted_scores),'top_margin':sorted_scores[-1]-sorted_scores[-2],'nearest_positive_to_zero':min([sc[i]['score'] for i in positive],default=None)},'positive_rank_inversions_in_B':discrepancies,'full_ranking':data,'arms':arms,'additional_C_vs_B_kendall':inv([arms['B']['order'].index(i) for i in arms['C']['order']]),'bindings_verified':n,'default_off_identity':True,'integrity':'exact multiset, slots, source blocks, fixed regions, instructions, output reparse; dependency closure unverified'}
(O/'CONTINUOUS_SIGNAL_RESULTS.json').write_text(json.dumps({'contexts':out,'paid_calls':0,'additional_inference':0,'score_checkpoint':expected['checkpoint'],'binding':'actual cached evidence hash compared to block plus following separator'},indent=2)+'\n')
for q,x in out.items():print(q,x['n_blocks'],x['n_positive'],'inv',x['positive_rank_inversions_in_B'],'CvsB',x['additional_C_vs_B_kendall'],'failed',[(a,x['arms'][a]['fail_closed']) for a in ('B','C')]);print('labels',[(r['existing_annotation'],r['score_rank'],r['original_position'],r['B_position'],r['C_position']) for r in x['full_ranking'] if r['existing_annotation']])
