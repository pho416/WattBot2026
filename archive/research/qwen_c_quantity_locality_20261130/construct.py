import collections,copy,gzip,hashlib,json,math,re,sys
from pathlib import Path
R=Path(__file__).resolve().parents[3];P=R/'outputs/research';O=Path(__file__).parent;sys.path[:0]=[str(R),str(O),str(P/'qwen_continuous_signal_audit_20261129')]
from offline_policy import _parse_main,promote,_validate_scores
from quantity_locality import ordering
from wattbot.common import digest
H=lambda s:hashlib.sha256(s.encode()).hexdigest()
assert hashlib.sha256((O/'FROZEN_RULE.md').read_bytes()).hexdigest()=='3c42a76953d7700f54db20c28f82ace3c1e1aff4e724bbf0faff7e6a1731511e'
qs=['q009','q025','q052','q176','q029','q004','q150'];base={r['question_id']:r for r in map(json.loads,gzip.open(P/'cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if r['question_id'] in qs};fac={(r['question_id'],r['arm']):r for r in map(json.loads,gzip.open(P/'qwen_three_arm_staged_20261129/FROZEN_REQUESTS.jsonl.gz','rt'))}; prior=json.load(open(P/'qwen_continuous_signal_audit_20261129/CONTINUOUS_SIGNAL_RESULTS.json'))['contexts']; fs=['WP2_FULL_CONTEXT_SCORES.jsonl','VAL6_SCORES_REUSED.jsonl','VAL6_SCORES_p1.jsonl','VAL6_SCORES_p2.jsonl'];allsc=[json.loads(l) for f in fs for l in open(P/'cp_transfer_audit_20261129'/f)];rows=[];results={}
for q in qs:
 A=base[q]['request'];assert digest(A)==base[q]['canonical_sha256'];m=A['messages'][1]['content'];a,b,c,pre,blocks,gaps=_parse_main(m);n=len(blocks);question=m.split('Question: ')[1].split('\n\nContext:')[0];expected={'question_sha256':H(question),'instruction_sha256':H("Retrieve documents relevant to the user's question."),'checkpoint':'Qwen3-VL-Reranker-2B@4bd860ac4f15ad1897a214615cccc700f8f71818'};by={x['ordinal']:x for x in allsc if x['qid']==q};assert len(by)==n;sc={}
 for i in range(n):
  x=by[i];assert x['status']=='ok' and not x.get('truncated',False) and math.isfinite(x['score']) and x['evidence_sha256']==H(blocks[i]+gaps[i]);sc[i]={'score':x['score'],'evidence_sha256':x['evidence_sha256'],'evidence_scope':'block+following_separator',**expected}
 assert len(_validate_scores(sc,blocks,gaps,expected))==n
 C,rep=promote(A,scores=sc,expected=expected,enabled=True,allow_unverified_closure=True,score_order=True)
 if rep['fail_closed']:
  results[q]={'status':'fail_closed','reason':'original C '+rep['fail_closed']};continue
 assert H(C['messages'][1]['content'])==prior[q]['arms']['C']['output_sha256'];assert q not in ('q009','q025','q052','q176') or C==fac[q,'C']['request'];co=rep['order'];order,groups,amb=ordering(question,blocks,co); cr={x:i for i,x in enumerate(co)};members={g['anchor_occurrence']-1 for g in groups}|{g['member_occurrence']-1 for g in groups}; assert [i for i in order if i not in members]==[i for i in co if i not in members]
 msg=m[:a]+pre+''.join(blocks[i]+gaps[j] for j,i in enumerate(order))+m[b:];body=copy.deepcopy(C);body['messages'][1]['content']=msg
 try:
  aa,bb,cc,pp,bbk,gg=_parse_main(msg);assert (a,b,c,pre,gaps)==(aa,bb,cc,pp,gg) and bbk==[blocks[i] for i in order] and collections.Counter(bbk)==collections.Counter(blocks);assert m[:a]==msg[:aa] and m[b:]==msg[bb:] and len(msg)==len(m);assert body['messages'][0]==C['messages'][0] and {k:v for k,v in body.items() if k!='messages'}=={k:v for k,v in C.items() if k!='messages'}; assert len(json.dumps(body,ensure_ascii=False).encode())<256000
 except Exception as e:results[q]={'status':'fail_closed','reason':str(e),'groups_attempted':groups,'returned':'original C'};continue
 lens=[len(re.findall(r'\w+|[^\w\s]',s,re.UNICODE)) for s in blocks];starts={}
 for name,seq in [('A',list(range(n))),('C',co),('QL',order)]:
  d={};t=0
  for i in seq:d[i]=t;t+=lens[i]
  starts[name]=d
 occ=[{'occurrence':i+1,'ref':re.match(r'\[ref_id=([^]]+)\]',blocks[i]).group(1),'A':i+1,'C':cr[i]+1,'QL':order.index(i)+1,'starts_proxy':{k:v[i] for k,v in starts.items()}} for i in range(n)];wire=json.dumps(body,ensure_ascii=False).encode();r={'question_id':q,'arm':'C-QL','canonical_sha256':digest(body),'wire_sha256':hashlib.sha256(wire).hexdigest(),'request':body}; rows.append(r);results[q]={'status':'valid','A_canonical':digest(A),'C_canonical':digest(C),'QL_canonical':r['canonical_sha256'],'QL_wire':r['wire_sha256'],'equals_C':body==C,'equals_A':body==A,'groups':groups,'ambiguity':amb,'changed_occurrences_vs_C':sum(i!=j for i,j in zip(order,co)),'occurrences':occ,'integrity':'strict parser, exact block bytes/multiplicity, source tags, separator slots, instructions, protected tail and configuration; cross-block semantic closure unverified','token_proxy':'regex word/punctuation, blockwise additive'}
with gzip.open(O/'C_QL_REQUESTS.jsonl.gz','wt',encoding='utf8') as f:
 for r in rows:f.write(json.dumps(r,ensure_ascii=False)+'\n')
(O/'OFFLINE_RESULTS.json').write_text(json.dumps(results,indent=2)+'\n')
for q,r in results.items():print(q,r['status'],'groups',len(r.get('groups',[])),'changed',r.get('changed_occurrences_vs_C'),'identical_C',r.get('equals_C'),'ambiguous',r.get('ambiguity'),r.get('reason',''))
