"""Offline: apply frozen Qwen-v2 to the 6 cohort contexts, verify integrity, prepare (not dispatch) matched A/B requests, forecast budget."""
import json,gzip,hashlib,math,sys,statistics as st,collections
from decimal import Decimal as D
sys.path.insert(0,'/tmp/claude-1013');sys.path.insert(0,'outputs/research/cp_transfer_audit_20261129')
from ld import C
from wattbot.common import digest
from selective_promotion_policy_v2 import promote,_parse_main
O='outputs/research/cp_transfer_audit_20261129/'
sha=lambda s:hashlib.sha256(s.encode()).hexdigest()
coh=json.load(open(O+'VAL6_COHORT.json'));QS=coh['cohort']
recs=[json.loads(l) for f in ['VAL6_SCORES_REUSED.jsonl','VAL6_SCORES_p1.jsonl','VAL6_SCORES_p2.jsonl'] for l in open(O+f)]
instr="Retrieve documents relevant to the user's question.";snap='4bd860ac4f15ad1897a214615cccc700f8f71818'
res={};reqs=[];tot_new=0
for q in QS:
    req=C[q]['request'];msg=req['messages'][1]['content'];a,b,c,pre,bl,gp=_parse_main(msg)
    exp={'question_sha256':coh['contexts'][q]['question_sha256'],'instruction_sha256':sha(instr),'checkpoint':'Qwen3-VL-Reranker-2B@'+snap}
    by={r['ordinal']:r for r in recs if r['qid']==q}
    miss=[o for o in range(len(bl)) if o not in by or by[o]['status']!='ok' or not math.isfinite(by[o].get('score',float('nan')))]
    sc={o:{'score':by[o]['score'],'evidence_sha256':sha(bl[o]+gp[o]),'evidence_scope':'block+following_separator',**exp} for o in by if o not in miss}
    out,rep=promote(req,scores=sc,expected=exp,enabled=True,allow_unverified_closure=True)
    roundtrip='n/a'
    if rep['changed']:
        try:_parse_main(out['messages'][1]['content']);roundtrip='ok'
        except Exception as e:
            # v2's own post-checks do not re-run the terminator rule; enforce the existing fail-closed contract here without modifying the policy
            roundtrip='FAILED: '+str(e);rep={**rep,'fail_closed':'roundtrip_reparse_failed_unterminated_block_moved_mid_region','changed':False};out=req
    off,offr=promote(req)
    kd=0;order=rep.get('order',list(range(len(bl))))
    kd=sum(1 for i in range(len(order)) for j in range(i+1,len(order)) if order[i]>order[j])
    s=[sc[o]['score'] for o in sc]
    mo,mn=msg,out['messages'][1]['content']
    chk={'canonical_matches_frozen':digest(req)==C[q]['canonical_sha256'],'coverage':f'{len(sc)}/{len(bl)}','missing':miss,'roundtrip_reparse':roundtrip,'fail_closed':rep['fail_closed'],'changed':rep['changed'],'default_off_identical':off is req,
      'multiset_same':collections.Counter(_parse_main(mn)[4])==collections.Counter(bl) if rep['changed'] else True,'length_same':len(mo)==len(mn),'config_same':{k:v for k,v in req.items() if k!='messages'}=={k:v for k,v in out.items() if k!='messages'},'fixed_regions_same':mo[:a]==mn[:a] and mo[b:]==mn[b:]}
    res[q]={'checks':chk,'n_positive':sum(v>0 for v in s),'frac_positive':sum(v>0 for v in s)/max(1,len(s)),'promoted_by_policy':rep.get('promoted',[]),'kendall_pairs':kd,'kendall_norm':kd/(len(bl)*(len(bl)-1)/2),'wire_bytes':len(json.dumps(req,ensure_ascii=False).encode()),'reused_scores':sum(by[o].get('origin')=='reused_cache' for o in by if o in by)}
    reqs.append({'question_id':q,'arm':'A','request':req});
    if rep['changed'] and not rep['fail_closed']:reqs.append({'question_id':q,'arm':'B','request':out})
json.dump(res,open(O+'VAL6_OFFLINE_VALIDATION.json','w'),indent=1)
for r in reqs:r['canonical_sha256']=digest(r['request']);r['wire_sha256']=hashlib.sha256(json.dumps(r['request'],ensure_ascii=False).encode()).hexdigest()
with gzip.open(O+'VAL6_PREPARED_REQUESTS_NOT_RUN.jsonl.gz','wt') as f:
    for r in reqs:f.write(json.dumps(r,ensure_ascii=False)+'\n')
by2={(r['question_id'],r['arm']):r for r in reqs};qs=[q for q in QS if (q,'B') in by2];sched=[]
for k in (1,2,3):
    for i,q in enumerate(qs):
        for arm in (('A','B') if (k+i)%2==1 else ('B','A')):
            r=by2[q,arm];sched.append({'question_id':q,'arm':arm,'replicate':k,'canonical_sha256':r['canonical_sha256'],'wire_sha256':r['wire_sha256']})
json.dump({'requests':sched,'unchanged_not_dispatched':[q for q in QS if q not in qs],'n_calls':len(sched)},open(O+'VAL6_PROPOSED_SCHEDULE_NOT_DISPATCHED.json','w'),indent=1)
# budget
L=json.load(open('outputs/research/cp_transfer_audit_20261129/QWEN_V2_SCREEN_EXECUTION_LEDGER.json'))
committed=D(L['prior'])+sum(D(e['cost']) for e in L['entries'] if e['status']=='completed');assert all(e['status']=='completed' for e in L['entries'])
pin,pout=D('0.000000036'),D('0.0000005');ceil={q:D(res[q]['wire_bytes'])*pin+8192*pout for q in QS}
tot_ceiling=sum(ceil[x['question_id']] for x in sched)
hist=[D(e['cost']) for e in L['entries']];mean_h=sum(hist)/len(hist);max_h=max(hist)
bud={'committed_usd':str(committed),'q057_liability':'0.008842312 included once in prior committed total','caps':{'0.350':{'note':'cap of the level1 MATCHED ledger (earlier experiment)','remaining':str(D('0.350')-committed)},'0.374011996':{'note':'explicitly stated by the user in the session as the cap for the completed 12-call screen (additional 0.12 over 0.254011996); scope-limited to that screen','remaining':str(D('0.374011996')-committed)}},
 'proposed_calls':len(sched),'per_call_hard_ceiling_usd':{q:str(v) for q,v in ceil.items()},'sum_hard_ceilings_all_calls_usd':str(tot_ceiling),'sequential_peak_exposure_usd':str(committed+max(ceil.values())),
 'expected_actual_usd_mean_of_12_screen_calls':str(mean_h*len(sched)),'expected_actual_usd_max_observed_x_calls':str(max_h*len(sched)),'hard_cap_retained_for_new_experiment':'0.350 (0.374011996 not re-authorized for a new experiment)'}
json.dump(bud,open(O+'VAL6_BUDGET_FORECAST.json','w'),indent=1)
print(json.dumps(res,indent=1)[:6000]);print(json.dumps(bud,indent=1))
