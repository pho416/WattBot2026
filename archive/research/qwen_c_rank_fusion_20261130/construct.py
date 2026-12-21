import collections,copy,gzip,hashlib,json,math,re,sys
from pathlib import Path
R=Path(__file__).resolve().parents[3]; P=R/'outputs/research'; O=Path(__file__).parent
sys.path[:0]=[str(R),str(P/'qwen_continuous_signal_audit_20261129')]
from offline_policy import _parse_main, promote, _validate_scores
from wattbot.common import digest
H=lambda x:hashlib.sha256(x.encode()).hexdigest()
assert hashlib.sha256((O/'FROZEN_METHOD.json').read_bytes()).hexdigest()=='0eef65796aa50f942e851850ca0ec545cd8f250b55c8ca4f7d38baa0b9f267e3'
qs=['q009','q025','q052','q176','q029','q004','q150']; frozen={r['question_id']:r for r in map(json.loads,gzip.open(P/'cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if r['question_id'] in qs}; assert len(frozen)==7
factor={(r['question_id'],r['arm']):r for r in map(json.loads,gzip.open(P/'qwen_three_arm_staged_20261129/FROZEN_REQUESTS.jsonl.gz','rt'))}
prior=json.load(open(P/'qwen_continuous_signal_audit_20261129/CONTINUOUS_SIGNAL_RESULTS.json'))['contexts']
files=['WP2_FULL_CONTEXT_SCORES.jsonl','VAL6_SCORES_REUSED.jsonl','VAL6_SCORES_p1.jsonl','VAL6_SCORES_p2.jsonl'];scores=[json.loads(l) for f in files for l in open(P/'cp_transfer_audit_20261129'/f)]
rows=[]; results={}
for q in qs:
 A=frozen[q]['request'];assert digest(A)==frozen[q]['canonical_sha256'];m=A['messages'][1]['content'];a,b,c,pre,blocks,gaps=_parse_main(m); n=len(blocks);by={r['ordinal']:r for r in scores if r['qid']==q};assert len(by)==n
 expected={'question_sha256':H(m.split('Question: ')[1].split('\n\nContext:')[0]),'instruction_sha256':H("Retrieve documents relevant to the user's question."),'checkpoint':'Qwen3-VL-Reranker-2B@4bd860ac4f15ad1897a214615cccc700f8f71818'};sc={}
 for i in range(n):
  z=by[i];assert z['status']=='ok' and not z.get('truncated',False) and math.isfinite(z['score']) and z['evidence_sha256']==H(blocks[i]+gaps[i]);sc[i]={'score':z['score'],'evidence_sha256':z['evidence_sha256'],'evidence_scope':'block+following_separator',**expected}
 assert len(_validate_scores(sc,blocks,gaps,expected))==n
 C,rep=promote(A,scores=sc,expected=expected,enabled=True,allow_unverified_closure=True,score_order=True)
 if rep['fail_closed']:
  results[q]={'status':'fail_closed','reason':'C permutation unavailable: '+rep['fail_closed'],'original_C_fail_closed':True,'A_canonical':digest(A),'RF_request':None};continue
 cm=C['messages'][1]['content'];assert H(cm)==prior[q]['arms']['C']['output_sha256']; orderC=rep['order'];assert sorted(orderC)==list(range(n)); assert (q not in ['q009','q025','q052','q176']) or (C==factor[q,'C']['request'] and digest(C)==factor[q,'C']['canonical_sha256'])
 cr={i:j for j,i in enumerate(orderC)}; order=sorted(range(n),key=lambda i:(i+cr[i],cr[i]));assert sorted(order)==list(range(n))
 msg=m[:a]+pre+''.join(blocks[i]+gaps[j] for j,i in enumerate(order))+m[b:];body=copy.deepcopy(A);body['messages'][1]['content']=msg
 try:
  aa,bb,cc,pp,nb,ng=_parse_main(msg);assert (a,b,c,pre,gaps)==(aa,bb,cc,pp,ng);assert nb==[blocks[i] for i in order] and collections.Counter(nb)==collections.Counter(blocks);assert m[:a]==msg[:aa] and m[b:]==msg[bb:] and len(m)==len(msg);assert body['messages'][0]==A['messages'][0] and {k:v for k,v in body.items() if k!='messages'}=={k:v for k,v in A.items() if k!='messages'}
 except Exception as e:
  results[q]={'status':'fail_closed','reason':f'output integrity: {type(e).__name__}: {e}','A_canonical':digest(A),'C_canonical':digest(C),'RF_request':None};continue
 wire=json.dumps(body,ensure_ascii=False).encode();assert len(wire)<256000
 starts={};lengths=[len(re.findall(r'\w+|[^\w\s]',x,re.UNICODE)) for x in blocks]
 for name,o in [('A',list(range(n))),('C',orderC),('RF',order)]:
  pos={};t=0
  for i in o:pos[i]=t;t+=lengths[i]
  starts[name]=pos
 occurrences=[{'occurrence':i+1,'ref':re.match(r'\[ref_id=([^]]+)\]',blocks[i]).group(1),'A':i+1,'C':cr[i]+1,'RF':order.index(i)+1,'starts_proxy':{k:v[i] for k,v in starts.items()}} for i in range(n)]
 inv=lambda o:sum(o[i]>o[j] for i in range(len(o)) for j in range(i+1,len(o)))
 canon=digest(body);ws=hashlib.sha256(wire).hexdigest();results[q]={'status':'valid','n':n,'A_canonical':digest(A),'C_canonical':digest(C),'RF_canonical':canon,'RF_wire':ws,'RF_wire_bytes':len(wire),'RF_equals_A':body==A,'RF_equals_C':body==C,'scores_bound':n,'kendall_A_C':inv(orderC),'kendall_A_RF':inv(order),'changed_vs_A':sum(i!=j for j,i in enumerate(order)),'changed_vs_C':sum(i!=j for i,j in zip(orderC,order)),'occurrences':occurrences,'integrity':'pass: strict reparse, evidence bytes, multiplicity, fixed separators/regions, source tags, unchanged request config; no additional authenticated groups in frozen policy; semantic dependency closure unverified','token_proxy':'regex word/punctuation, blockwise additive; starts only'}
 rows.append({'question_id':q,'arm':'C-RF','canonical_sha256':canon,'wire_sha256':ws,'request':body})
with gzip.open(O/'C_RF_REQUESTS.jsonl.gz','wt',encoding='utf8') as f:
 for x in rows:f.write(json.dumps(x,ensure_ascii=False)+'\n')
(O/'PLACEMENT_RESULTS.json').write_text(json.dumps(results,indent=2)+'\n')
for q,r in results.items():print(q,r['status'],r.get('kendall_A_C'),r.get('kendall_A_RF'),r.get('RF_equals_A'),r.get('RF_equals_C'),r.get('reason',''))
