import collections,copy,gzip,hashlib,json,math,re,sys
from pathlib import Path
R=Path(__file__).resolve().parents[3];P=R/'outputs/research';O=Path(__file__).parent;sys.path[:0]=[str(R),str(O),str(P/'qwen_continuous_signal_audit_20261129')]
from offline_policy import _parse_main,promote,_validate_scores
from run_policy import build_runs,sort_runs
from wattbot.common import digest
H=lambda s:hashlib.sha256(s.encode()).hexdigest()
assert hashlib.sha256((O/'FROZEN_RUN_RULE.md').read_bytes()).hexdigest()=='65078244471e70d08d7d623cece6cf37de356833e8e70a9c3a859cd47d6ab2fa'
qs=['q009','q025','q052','q176','q029','q004','q150'];Arows={r['question_id']:r for r in map(json.loads,gzip.open(P/'cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if r['question_id'] in qs};factor={(r['question_id'],r['arm']):r for r in map(json.loads,gzip.open(P/'qwen_three_arm_staged_20261129/FROZEN_REQUESTS.jsonl.gz','rt'))};prior=json.load(open(P/'qwen_continuous_signal_audit_20261129/CONTINUOUS_SIGNAL_RESULTS.json'))['contexts'];fs=['WP2_FULL_CONTEXT_SCORES.jsonl','VAL6_SCORES_REUSED.jsonl','VAL6_SCORES_p1.jsonl','VAL6_SCORES_p2.jsonl'];allsc=[json.loads(l) for f in fs for l in open(P/'cp_transfer_audit_20261129'/f)];rows=[];results={}
for q in qs:
 A=Arows[q]['request'];assert digest(A)==Arows[q]['canonical_sha256'];m=A['messages'][1]['content'];a,b,c,pre,blocks,gaps=_parse_main(m);n=len(blocks);runs=build_runs(blocks);lens=[len(re.findall(r'\w+|[^\w\s]',x,re.UNICODE)) for x in blocks];rr=[{'id':i+1,'source':r['source'],'start':r['indices'][0]+1,'end':r['indices'][-1]+1,'occurrences':len(r['indices']),'tokens_proxy':sum(lens[j] for j in r['indices'])} for i,r in enumerate(runs)]
 exp={'question_sha256':H(m.split('Question: ')[1].split('\n\nContext:')[0]),'instruction_sha256':H("Retrieve documents relevant to the user's question."),'checkpoint':'Qwen3-VL-Reranker-2B@4bd860ac4f15ad1897a214615cccc700f8f71818'};by={x['ordinal']:x for x in allsc if x['qid']==q};assert len(by)==n;sc={}
 for i in range(n):
  x=by[i];assert x['status']=='ok' and not x.get('truncated',False) and math.isfinite(x['score']) and x['evidence_sha256']==H(blocks[i]+gaps[i]);sc[i]={'score':x['score'],'evidence_sha256':x['evidence_sha256'],'evidence_scope':'block+following_separator',**exp}
 assert len(_validate_scores(sc,blocks,gaps,exp))==n
 C,rep=promote(A,scores=sc,expected=exp,enabled=True,allow_unverified_closure=True,score_order=True)
 if rep['fail_closed']:
  results[q]={'status':'fail_closed','reason':'original C '+rep['fail_closed'],'runs':rr,'n_occurrences':n,'n_runs':len(rr),'original_run_order':list(range(1,len(rr)+1))};continue
 assert H(C['messages'][1]['content'])==prior[q]['arms']['C']['output_sha256'];assert q not in ('q009','q025','q052','q176') or C==factor[q,'C']['request'];co=rep['order'];order,oruns=sort_runs(runs,co);cr={i:j for j,i in enumerate(co)};newr={i:j for j,i in enumerate(order)}
 msg=m[:a]+pre+''.join(blocks[i]+gaps[j] for j,i in enumerate(order))+m[b:];body=copy.deepcopy(C);body['messages'][1]['content']=msg
 try:
  aa,bb,cc,pp,bbk,gg=_parse_main(msg);assert (a,b,c,pre,gaps)==(aa,bb,cc,pp,gg) and bbk==[blocks[i] for i in order] and collections.Counter(bbk)==collections.Counter(blocks) and m[:a]==msg[:aa] and m[b:]==msg[bb:] and len(msg)==len(m);assert body['messages'][0]==C['messages'][0] and {k:v for k,v in body.items() if k!='messages'}=={k:v for k,v in C.items() if k!='messages'};assert len(json.dumps(body,ensure_ascii=False).encode())<256000
 except Exception as e:results[q]={'status':'fail_closed','reason':'output integrity '+repr(e),'runs':rr,'n_occurrences':n,'n_runs':len(rr),'returned':'original C'};continue
 starts={}
 for name,seq in [('A',list(range(n))),('C',co),('RUN',order)]:
  d={};t=0
  for i in seq:d[i]=t;t+=lens[i]
  starts[name]=d
 cpos={v:j for j,v in enumerate(co)};pres=lambda o:sum(o.index(i)+1==o.index(i+1) for i in range(n-1));cnt=collections.Counter(len(r['indices']) for r in runs); carry=[{'occurrence':i+1,'source':rr[next(j for j,r in enumerate(runs) if i in r['indices'])]['source'],'A':i+1,'C':cpos[i]+1,'RUN':newr[i]+1} for i in range(n) if newr[i]<i and cpos[i]>=i];promoted=[r for r in runs if newr[r['indices'][0]]<r['indices'][0]]
 occ=[{'occurrence':i+1,'ref':next(r['source'] for r in runs if i in r['indices']),'run_id':next(j+1 for j,r in enumerate(runs) if i in r['indices']),'A':i+1,'C':cr[i]+1,'RUN':newr[i]+1,'starts_proxy':{k:v[i] for k,v in starts.items()}} for i in range(n)];wire=json.dumps(body,ensure_ascii=False).encode();row={'question_id':q,'arm':'C-RUN','canonical_sha256':digest(body),'wire_sha256':hashlib.sha256(wire).hexdigest(),'request':body};rows.append(row);results[q]={'status':'valid','n_occurrences':n,'n_runs':len(rr),'run_size_distribution':dict(sorted(cnt.items())),'runs':rr,'original_run_order':list(range(1,len(rr)+1)),'result_run_order':[i+1 for i in oruns],'A_canonical':digest(A),'C_canonical':digest(C),'RUN_canonical':row['canonical_sha256'],'RUN_wire':row['wire_sha256'],'equals_A':body==A,'equals_C':body==C,'original_adjacencies_preserved':{'A':n-1,'C':pres(co),'RUN':pres(order)},'max_promoted_run_size':max([len(r['indices']) for r in promoted],default=0),'carried_forward_vs_A_despite_C_not_forward':carry,'occurrences':occ,'integrity':'strict parser; block bytes/multiplicity, source tags, fixed slots and regions, unchanged effective configuration; dependency closure unverified','token_proxy':'regex word/punctuation, blockwise additive'}
with gzip.open(O/'C_RUN_REQUESTS.jsonl.gz','wt',encoding='utf8') as f:
 for r in rows:f.write(json.dumps(r,ensure_ascii=False)+'\n')
(O/'RUN_RESULTS.json').write_text(json.dumps(results,indent=2)+'\n')
for q,r in results.items():print(q,r['status'],'runs',r.get('n_runs'),'distribution',r.get('run_size_distribution'),'same C',r.get('equals_C'),'max promoted size',r.get('max_promoted_run_size'),r.get('reason',''))
