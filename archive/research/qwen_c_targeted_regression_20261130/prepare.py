import collections, copy, gzip, hashlib, json, re, sys
from pathlib import Path
R=Path(__file__).resolve().parents[3]; P=R/'outputs/research'; O=Path(__file__).parent
sys.path[:0]=[str(R),str(P/'qwen_continuous_signal_audit_20261129')]
from offline_policy import _parse_main
from wattbot.common import digest
sha=lambda b:hashlib.sha256(b).hexdigest()
rows={(r['question_id'],r['arm']):r for r in map(json.loads,gzip.open(P/'qwen_three_arm_staged_20261129/FROZEN_REQUESTS.jsonl.gz','rt'))}
A=rows['q009','A']['request']; C=rows['q009','C']['request']
for arm in ('A','C'):
 r=rows['q009',arm]; assert digest(r['request'])==r['canonical_sha256']; assert sha(json.dumps(r['request'],ensure_ascii=False).encode())==r['wire_sha256']
am=A['messages'][1]['content']; cm=C['messages'][1]['content']; a,b,c,pre,ab,ag=_parse_main(am); ca,cb,cc,cp,blocks,gaps=_parse_main(cm)
assert (a,b,c,pre,ag)==(ca,cb,cc,cp,gaps) and am[:a]==cm[:ca] and am[b:]==cm[cb:]
assert collections.Counter(ab)==collections.Counter(blocks)
q=collections.defaultdict(collections.deque)
for i,block in enumerate(ab):q[block].append(i+1)
original=[q[block].popleft() for block in blocks]; assert not any(q.values());
assert original.index(32)+1==3 and original.index(29)+1==39
assert blocks[2].startswith('[ref_id=jegham2025]') and '1,287' in blocks[2]
idx=original.index(29); assert blocks[idx].startswith('[ref_id=jegham2025]') and '377,685' in blocks[idx] and '35,000' in blocks[idx]
order=list(range(len(blocks))); target=order.pop(idx); order.insert(original.index(32)+1,target)
assert [i for i in order if i!=idx]==[i for i in range(len(blocks)) if i!=idx]
newmsg=cm[:ca]+cp+''.join(blocks[i]+gaps[j] for j,i in enumerate(order))+cm[cb:]; new=copy.deepcopy(C); new['messages'][1]['content']=newmsg
na,nb,nc,np,nbk,ng=_parse_main(newmsg)
assert (na,nb,nc,np,ng)==(ca,cb,cc,cp,gaps) and cm[:ca]==newmsg[:na] and cm[cb:]==newmsg[nb:]
assert collections.Counter(nbk)==collections.Counter(blocks) and nbk==[blocks[i] for i in order] and len(newmsg)==len(cm)
assert new['messages'][0]==C['messages'][0] and {k:v for k,v in new.items() if k!='messages'}=={k:v for k,v in C.items() if k!='messages'}
canon=digest(new); wire=sha(json.dumps(new,ensure_ascii=False).encode()); assert len(json.dumps(new,ensure_ascii=False).encode())<256000
neworig=[original[i] for i in order]; lens=[len(re.findall(r'\w+|[^\w\s]',b,re.UNICODE)) for b in ab]
def starts(seq):
 d={}; n=0
 for i in seq:d[i]=n;n+=lens[i-1]
 return d
ost=starts(list(range(1,len(ab)+1))); cst=starts(original); nst=starts(neworig)
changes=[{'occurrence':v,'ref':re.match(r'\[ref_id=([^]]+)\]',ab[v-1]).group(1),'C_position':j+1,'new_position':neworig.index(v)+1} for j,v in enumerate(original) if neworig.index(v)!=j]
rec={'question_id':'q009','arm':'C-plus-denominator','base_C_canonical_sha256':rows['q009','C']['canonical_sha256'],'canonical_sha256':canon,'wire_sha256':wire,'request':new}
with gzip.open(O/'Q009_C_PLUS_DENOMINATOR_REQUEST.jsonl.gz','wt',encoding='utf8') as f:f.write(json.dumps(rec,ensure_ascii=False)+'\n')
result={'canonical_sha256':canon,'wire_sha256':wire,'wire_bytes':len(json.dumps(new,ensure_ascii=False).encode()),'A_canonical_sha256':rows['q009','A']['canonical_sha256'],'C_canonical_sha256':rows['q009','C']['canonical_sha256'],'positions':{str(i):{'A':i,'C':original.index(i)+1,'C_plus':neworig.index(i)+1} for i in (1,29,32,43,26,49)},'numerator_32_denominator_29':{'block_distance':{'A':3,'C':36,'C_plus':1},'proxy_token_start_distance':{'A':abs(ost[32]-ost[29]),'C':abs(cst[32]-cst[29]),'C_plus':abs(nst[32]-nst[29])}},'changes_vs_C':changes,'checks':{'base_is_authenticated_factorial_C':True,'strict_reparse':True,'block_bytes_and_multiplicity':True,'source_tags':True,'same_nonmoved_relative_order':True,'fixed_separator_slots':True,'prefix_instructions_supplemental':True,'generation_provider_configuration':True,'no_authenticated_extra_atomic_groups':'frozen original policy supplied none; each block intact','cross_block_semantic_dependency_closure':'unverified','context_limit':'wire < 256000 bytes; message unchanged in length, framing bound requires provider revalidation'},'paid_calls':0,'inference':0}
(O/'Q009_VALIDATION.json').write_text(json.dumps(result,indent=2)+'\n'); print(json.dumps(result,indent=2))
