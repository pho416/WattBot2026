"""WP2: re-score COMPLETE previously authenticated contexts with the restored runtime; compare scores, eligibility,
pairwise order, promoted set and the exact original C request hash. Fresh scores are NOT used for anything else."""
import sys,json,hashlib,itertools,gzip
sys.path[:0]=['.','outputs/research/qwen_original_runtime_restoration_20261130','outputs/research/qwen_continuous_signal_audit_20261129']
import torch; torch.set_num_threads(4)
from ctx import frozen,_parse_main
from qscore import Scorer,INSTR
from offline_policy import promote,_validate_scores
from wattbot.common import digest
R='outputs/research/'; T=R+'cp_transfer_audit_20261129/'; H=lambda s:hashlib.sha256(s.encode()).hexdigest()
cache={}
for f in ['WP2_FULL_CONTEXT_SCORES.jsonl','VAL6_SCORES_REUSED.jsonl','VAL6_SCORES_p1.jsonl','VAL6_SCORES_p2.jsonl']:
    for l in open(T+f):
        z=json.loads(l)
        if z.get('status')=='ok': cache[(z['qid'],z['ordinal'])]=z
fr=frozen(); S=Scorer(); res={}
factor={(r['question_id'],r['arm']):r for r in map(json.loads,gzip.open(R+'qwen_three_arm_staged_20261129/FROZEN_REQUESTS.jsonl.gz','rt'))}
for q in sys.argv[1:]:
    A=fr[q]['request']; msg=A['messages'][1]['content']; qs=msg.split('Question: ')[1].split('\n\nContext:')[0]; a,b,c,pre,bl,gp=_parse_main(msg); n=len(bl)
    exp={'question_sha256':H(qs),'instruction_sha256':H(INSTR),'checkpoint':'Qwen3-VL-Reranker-2B@4bd860ac4f15ad1897a214615cccc700f8f71818'}
    new,old={},{}
    for i in range(n):
        s=S.score(qs,bl[i]+gp[i]); h=cache[(q,i)]; ev=H(bl[i]+gp[i])
        new[i]={'score':s['score'],'evidence_sha256':ev,'evidence_scope':'block+following_separator',**exp}; old[i]={**new[i],'score':h['score']}
        print(q,i,n,flush=True)
    Cn,rn=promote(A,scores=new,expected=exp,enabled=True,allow_unverified_closure=True,score_order=True)
    Co,ro=promote(A,scores=old,expected=exp,enabled=True,allow_unverified_closure=True,score_order=True)
    d=[abs(new[i]['score']-old[i]['score']) for i in range(n)]
    pairs=list(itertools.combinations(range(n),2)); flips=sum((new[i]['score']>new[j]['score'])!=(old[i]['score']>old[j]['score']) for i,j in pairs)
    ties=sum(new[i]['score']==new[j]['score'] for i,j in pairs)
    res[q]={'n':n,'max_abs_diff':max(d),'mean_abs_diff':sum(d)/n,'eligibility_flips':sum((new[i]['score']>0)!=(old[i]['score']>0) for i in range(n)),
            'pair_order_flips':flips,'pairs':len(pairs),'exact_score_ties_restored':ties,'promoted_set_equal':sorted(rn['promoted'])==sorted(ro['promoted']),
            'promoted_order_equal':rn['promoted']==ro['promoted'],'permutation_equal':rn['order']==ro['order'],'C_canonical_equal_to_historical_scores_C':digest(Cn)==digest(Co),
            'C_canonical_sha256':digest(Cn),'equals_frozen_factorial_C':(digest(Cn)==factor[q,'C']['canonical_sha256']) if (q,'C') in factor else None}
    print(json.dumps(res[q]),flush=True)
json.dump(res,open(R+'qwen_original_runtime_restoration_20261130/COMPLETE_CONTEXT_REPRODUCTION.json','w'),indent=1)
