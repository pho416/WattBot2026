import sys,json,gzip,hashlib,re,collections,decimal
from pathlib import Path
R=Path(__file__).resolve().parents[3]; P=R/'outputs/research/cp_transfer_audit_20261129'; O=Path(__file__).parent
sys.path[:0]=[str(R),str(R/'outputs/research/qwen_continuous_signal_audit_20261129')]
from offline_policy import promote,_parse_main
from wattbot.common import digest
sha=lambda x:hashlib.sha256(x.encode()).hexdigest()
Q=['q009','q176','q052','q025']; val=json.load(open(P/'VAL6_COHORT.json')); original={x['question_id']:x for x in map(json.loads,gzip.open(R/'outputs/research/cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt'))}; cache=[json.loads(l) for f in ['VAL6_SCORES_REUSED.jsonl','VAL6_SCORES_p1.jsonl','VAL6_SCORES_p2.jsonl'] for l in open(P/f)]
expected0={'instruction_sha256':sha("Retrieve documents relevant to the user's question."),'checkpoint':'Qwen3-VL-Reranker-2B@4bd860ac4f15ad1897a214615cccc700f8f71818'}
old={(x['question_id'],x['arm']):x for x in map(json.loads,gzip.open(P/'VAL6_PREPARED_REQUESTS_NOT_RUN.jsonl.gz','rt'))}
rows=[];checks={}
for q in Q+['q150']:
 A=original[q]['request'];msg=A['messages'][1]['content'];a,b,c,pre,blocks,gaps=_parse_main(msg); assert digest(A)==original[q]['canonical_sha256']==val['contexts'][q]['canonical_sha256']; assert promote(A)[0] is A
 question=msg.split('Question: ')[1].split('\n\nContext:')[0]; exp={**expected0,'question_sha256':sha(question)};assert exp['question_sha256']==val['contexts'][q]['question_sha256'];rec={x['ordinal']:x for x in cache if x['qid']==q};assert len(rec)==len(blocks)
 scores={}
 for i in range(len(blocks)):
  x=rec[i];assert x['status']=='ok' and not x.get('truncated',False) and x['evidence_sha256']==sha(blocks[i]+gaps[i]);scores[i]={'score':x['score'],'evidence_sha256':x['evidence_sha256'],'evidence_scope':'block+following_separator',**exp}
 arm={};checks[q]={'binding_count':len(scores),'default_off_identity':True,'original_canonical_verified':True}
 for name,sort in [('B',False),('C',True)]:
  output,rep=promote(A,scores=scores,expected=exp,enabled=True,allow_unverified_closure=True,score_order=sort)
  if q=='q150':assert output is A and rep['fail_closed'].startswith('output_reparse_failed');checks[q][name]={'fail_closed':rep['fail_closed'],'excluded':True};continue
  assert not rep['fail_closed'] and rep['changed']; m=output['messages'][1]['content'];aa,bb,cc,pp,bs,gs=_parse_main(m);assert (aa,bb,cc)==(a,b,c) and pp==pre and gs==gaps and collections.Counter(bs)==collections.Counter(blocks) and m[:a]==msg[:a] and m[b:]==msg[b:];assert output['messages'][0]==A['messages'][0] and {k:v for k,v in output.items() if k!='messages'}=={k:v for k,v in A.items() if k!='messages'}
  if name=='B':assert digest(output)==old[q,'B']['canonical_sha256']
  arm[name]=(output,rep);checks[q][name]={'fail_closed':None,'reparse':True,'blocks_multiplicity':True,'separator_slots':True,'fixed_regions':True,'original_B_identity':name=='B','promoted':rep['promoted']}
 if q=='q150':continue
 assert set(arm['B'][1]['promoted'])==set(arm['C'][1]['promoted']); checks[q]['promoted_set_equal']=True
 for name,body in [('A',A),('B',arm['B'][0]),('C',arm['C'][0])]:
  wire=json.dumps(body,ensure_ascii=False).encode();rows.append({'question_id':q,'arm':name,'canonical_sha256':digest(body),'wire_sha256':hashlib.sha256(wire).hexdigest(),'request':body})
assert len(rows)==12
with gzip.open(O/'FROZEN_REQUESTS.jsonl.gz','wt',encoding='utf8') as f:
 for row in rows:f.write(json.dumps(row,ensure_ascii=False)+'\n')
s=[]
for qi,q in enumerate(Q):
 for rep in range(1,4):
  arms='ABC';shift=(qi+rep-1)%3;order=arms[shift:]+arms[:shift]
  for name in order:
   r=next(x for x in rows if x['question_id']==q and x['arm']==name);s.append({k:r[k] for k in ('question_id','arm','canonical_sha256','wire_sha256')}|{'replicate':rep,'ordinal':len(s)})
manifest={'cohort':Q,'excluded_from_dispatch':{'q150':'both reorderings fail reparsing; retained as unchanged fail-closed no-op','q183':'omitted before dispatch for budget; shared-source near-duplicate of q052, no downstream selection'},'stage1_schedule':s,'stage1_calls':len(s),'stage2':'only after separate authorization; sequential E5 continuation on all unfinished arms, max five','max_total_calls':60,'prior_committed_including_q057':'0.266164148','cap':'0.350','reservation_per_call':'0.041844736','question_block_order':Q,'arms':'ABC','replay':'frozen Exact Adaptive E5, earliest selected response citations','dependency_closure':'unverified; no authenticated extra dependency groups were supplied to frozen V2; protected post-instruction region byte-identical'}
(O/'FROZEN_SCHEDULE.json').write_text(json.dumps(manifest,indent=2)+'\n');(O/'INTEGRITY_CHECKS.json').write_text(json.dumps(checks,indent=2)+'\n')
for name in ['FROZEN_REQUESTS.jsonl.gz','FROZEN_SCHEDULE.json','INTEGRITY_CHECKS.json']:
 print(name,hashlib.sha256((O/name).read_bytes()).hexdigest())
