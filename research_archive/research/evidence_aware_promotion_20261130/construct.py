"""Targeted retrospective interventions only; no paid transport, no inference."""
import collections,copy,gzip,hashlib,json,math,re,sys
from pathlib import Path
from tokenizers import Tokenizer
R=Path(__file__).resolve().parents[3];P=R/'outputs/research';O=Path(__file__).parent;sys.path[:0]=[str(R),str(P/'qwen_continuous_signal_audit_20261129')]
from offline_policy import _parse_main,promote,_validate_scores
from wattbot.common import digest
H=lambda s:hashlib.sha256(s.encode()).hexdigest();rows={r['question_id']:r for r in map(json.loads,gzip.open(P/'cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if r['question_id'] in ('q025','q029')};prior=json.load(open(P/'qwen_continuous_signal_audit_20261129/CONTINUOUS_SIGNAL_RESULTS.json'))['contexts'];T=Tokenizer.from_file(str(R.parent/'wattbot_external/runtime/m1_scn_tokenizer/m1_scn_tokenizer.json'))
assert len(rows)==2
scorefiles=['WP2_FULL_CONTEXT_SCORES.jsonl','VAL6_SCORES_REUSED.jsonl','VAL6_SCORES_p1.jsonl','VAL6_SCORES_p2.jsonl'];records=[json.loads(l) for f in scorefiles for l in open(P/'cp_transfer_audit_20261129'/f)];out=[]
for q in ('q029','q025'):
 base=rows[q]['request'];assert digest(base)==rows[q]['canonical_sha256'];msg=base['messages'][1]['content'];a,b,c,pre,blocks,gaps=_parse_main(msg);n=len(blocks);qm=msg.split('Question: ')[1].split('\n\nContext:')[0]; exp={'question_sha256':H(qm),'instruction_sha256':H("Retrieve documents relevant to the user's question."),'checkpoint':'Qwen3-VL-Reranker-2B@4bd860ac4f15ad1897a214615cccc700f8f71818'};by={x['ordinal']:x for x in records if x['qid']==q};assert len(by)==n;sc={}
 for i in range(n):
  x=by[i];assert x['status']=='ok' and not x.get('truncated',False) and x['evidence_sha256']==H(blocks[i]+gaps[i]) and math.isfinite(x['score']);sc[i]={'score':x['score'],'evidence_sha256':x['evidence_sha256'],'evidence_scope':'block+following_separator',**exp}
 assert len(_validate_scores(sc,blocks,gaps,exp))==n
 if q=='q029':
  assert H(blocks[98])=='ad06101b19a09f9c43d7c8bc100feb292194cc69e7a3d0619aa4c8e05dcd9f3f' and H(blocks[2])=='6846a4dc0fa11480445c006d206aad619b4ff8dea7b97ca99cd0dabfa41c7a1e'
  arms={'A':[], 'L':[98], 'W':[2], 'LW':[98,2]}
  requests={name:(base if not ids else None,ids) for name,ids in arms.items()}
  for name,ids in arms.items():
   if ids:
    order=ids+[i for i in range(n) if i not in ids];new=msg[:a]+pre+''.join(blocks[i]+gaps[j] for j,i in enumerate(order))+msg[b:];body=copy.deepcopy(base);body['messages'][1]['content']=new;requests[name]=(body,ids)
 else:
  wu=[i for i in (14,15) if re.match(r'\[ref_id=wu2021b\]',blocks[i])];assert wu==[14,15]
  c1,rep1=promote(base,scores=sc,expected=exp,enabled=True,allow_unverified_closure=True,score_order=True);c2,rep2=promote(base,scores=sc,expected=exp,enabled=True,allow_unverified_closure=True,protected=wu,score_order=True);assert not rep1['fail_closed'] and not rep2['fail_closed'];assert set(rep2['promoted'])==set(rep1['promoted'])-set(wu)
  origC=next(x for x in map(json.loads,gzip.open(P/'qwen_three_arm_staged_20261129/FROZEN_REQUESTS.jsonl.gz','rt')) if x['question_id']==q and x['arm']=='C');assert digest(c1)==origC['canonical_sha256'] and c1==origC['request'];requests={'A':(base,[]),'C':(c1,rep1['promoted']),'C-minus-Wu':(c2,rep2['promoted'])}
 for name,(body,active) in requests.items():
  new=body['messages'][1]['content'];aa,bb,cc,pp,bs,gs=_parse_main(new);assert (aa,bb,cc)==(a,b,c) and pre==pp and gs==gaps and msg[:a]==new[:a] and msg[b:]==new[bb:] and collections.Counter(bs)==collections.Counter(blocks) and len(new)==len(msg);assert {k:v for k,v in body.items() if k!='messages'}=={k:v for k,v in base.items() if k!='messages'} and body['messages'][0]==base['messages'][0]
  queue=collections.defaultdict(collections.deque)
  for i,t in enumerate(blocks):queue[t].append(i)
  order=[queue[t].popleft() for t in bs];assert not any(queue.values());assert [i for i in order if i not in active]==[i for i in range(n) if i not in active]
  loc={i:j for j,i in enumerate(order)};lens=[len(re.findall(r'\w+|[^\w\s]',x,re.UNICODE)) for x in blocks];old=[];acc=0
  for v in lens:old.append(acc);acc+=v
  newstart={};acc=0
  for i in order:newstart[i]=acc;acc+=lens[i]
  move={i:abs(old[i]-newstart[i]) for i in range(n)};den=sum(lens)**2; nums={i:lens[i]*move[i] for i in range(n)}; ids=set(active);pr=prior[q]['full_ranking'];scoremap={x['original_position']-1:x for x in pr};wire=json.dumps(body,ensure_ascii=False).encode();assert len(wire)<256000
  # Local public tokenizer estimate only, excludes serving-side framing.
  est=sum(len(T.encode(m['content'],add_special_tokens=False).ids) for m in body['messages']);assert est+8192<1048576
  out.append({'question_id':q,'arm':name,'canonical_sha256':digest(body),'wire_sha256':hashlib.sha256(wire).hexdigest(),'wire_bytes':len(wire),'local_m1_tokenizer_message_tokens':est,'max_output_tokens':8192,'active_original_positions':[i+1 for i in active],'order_1based':[i+1 for i in order], 'Kendall_inversions':sum(order[i]>order[j] for i in range(n) for j in range(i+1,n)),'D_token_proxy':sum(nums.values())/den,'promoted_D_proxy':sum(nums[i] for i in ids)/den,'collateral_D_proxy':sum(nums[i] for i in range(n) if i not in ids)/den,'max_proxy_token_displacement':max(move.values()),'changed_occurrences':sum(loc[i]!=i for i in range(n)),'occurrences':[{'original':i+1,'position':loc[i]+1,'ref':scoremap[i]['source_tag'],'score':sc[i]['score'],'rank':scoremap[i]['score_rank'],'block_sha256':H(blocks[i]),'active':i in ids} for i in range(n)],'checks':{'strict_reparse':True,'exact_evidence_multiset_and_multiplicity':True,'source_tag_syntax':True,'fixed_separator_slots':True,'fixed_instruction_and_supplemental':True,'score_evidence_and_context_binding':True,'existing_known_group_constraints':'no authenticated multi-member groups provided; block integrity preserved','semantic_dependency_closure':'unverified','local_tokenizer_context_check':'passes on messages plus 8192; serving framing not attested','wire_ceiling':'passes 256000 bytes'},'request':body})
# Preserve all exact request/config bodies for review; not dispatch-ready authorization.
with gzip.open(O/'COUNTERFACTUAL_REQUESTS.jsonl.gz','wt',encoding='utf8') as f:
 for x in out:f.write(json.dumps(x,ensure_ascii=False)+'\n')
(O/'COUNTERFACTUAL_METRICS.json').write_text(json.dumps([{k:v for k,v in x.items() if k!='request'} for x in out],indent=2)+'\n')
for x in out:print(x['question_id'],x['arm'],x['canonical_sha256'],x['wire_sha256'],'inversions',x['Kendall_inversions'],'token_est',x['local_m1_tokenizer_message_tokens'])
