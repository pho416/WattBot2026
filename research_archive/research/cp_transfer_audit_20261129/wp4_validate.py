import json,re,math,time,hashlib,statistics as st,collections,sys,resource
sys.path.insert(0,'/tmp/claude-1013');sys.path.insert(0,'outputs/research/cp_transfer_audit_20261129')
from ld import C,inv,blocks
from selective_promotion_policy_v2 import promote,_parse_main
O='outputs/research/cp_transfer_audit_20261129/'
sha=lambda s:hashlib.sha256(s.encode()).hexdigest()
D=json.load(open(O+'WP2_FULL_CONTEXT_COHORT.json'))
recs=[json.loads(l) for l in open(O+'WP2_FULL_CONTEXT_SCORES.jsonl')]
instr="Retrieve documents relevant to the user's question."
assert instr in open('outputs/research/utility_reranker_diagnostic_20261129/FROZEN_OBJECTIVES.md').read()
script=open(O+'wp2_run_full_context.py').read();snap='4bd860ac4f15ad1897a214615cccc700f8f71818'
assert instr in script and snap in script
EXPV=lambda q:{'question_sha256':sha(D['contexts'][q]['question']),'instruction_sha256':sha(instr),'checkpoint':'Qwen3-VL-Reranker-2B@'+snap}
from transformers import AutoTokenizer
tok=AutoTokenizer.from_pretrained('../wattbot_external/stage14_rafr/hf_cache/hub/models--Qwen--Qwen3-VL-Reranker-2B/snapshots/'+snap,local_files_only=True)
old=[json.loads(l) for l in open(O+'QWEN_SCORES.jsonl')]
oldmap={(r['id'],r['arm']):r['score'] for r in old if r['status']=='ok' and r['repeat']==0 and r['arm']=='C'}
res={'contexts':{}}
for q,ctx in D['contexts'].items():
    req=C[q]['request'];msg=req['messages'][1]['content'];a,b,c,pre,bl,gaps=_parse_main(msg)
    assert len(bl)==ctx['n_main_blocks']
    by={r['ordinal']:r for r in recs if r['qid']==q}
    miss=[o for o in range(len(bl)) if o not in by or by[o]['status']!='ok' or not math.isfinite(by[o].get('score',float('nan')))]
    for o,r in by.items():
        assert r['evidence_sha256']==sha(bl[o]+gaps[o]),('hash binding',q,o)
    scores={o:{'score':by[o]['score'],'evidence_sha256':by[o]['evidence_sha256'],'evidence_scope':'block+following_separator',**EXPV(q)} for o in by if o not in miss}
    # determinism vs earlier cache
    det=[abs(by[o]['score']-oldmap[(f'{q}_inv{o}','C')]) for o in by if (f'{q}_inv{o}','C') in oldmap and o not in miss]
    t0=time.monotonic();out,rep=promote(req,scores=scores,expected=EXPV(q),enabled=True,allow_unverified_closure=True);dt=time.monotonic()-t0
    off,offrep=promote(req);off2,_=promote(req,scores=scores,expected=EXPV(q),enabled=True)  # closure not acknowledged -> original
    s=sorted(scores[o]['score'] for o in scores)
    pos=[o for o in scores if scores[o]['score']>0]
    order=rep['order'] if rep['fail_closed'] is None else list(range(len(bl)))
    newpos={o:i for i,o in enumerate(order)}
    # kendall distance = discordant pairs
    kd=sum(1 for i in range(len(order)) for j in range(i+1,len(order)) if order[i]>order[j])
    tl=[len(tok.encode(bl[o]+gaps[o],add_special_tokens=False)) for o in range(len(bl))]
    off_old=[sum(tl[:o]) for o in range(len(bl))]
    new_off={};acc=0
    for o in order:new_off[o]=acc;acc+=tl[o]
    tdisp={o:new_off[o]-off_old[o] for o in range(len(bl))}
    ranks={o:r+1 for r,o in enumerate(sorted(scores,key=lambda o:(-scores[o]['score'],o)))}
    origins=[inv[q]['blocks'][o]['origin'] for o in range(len(bl))]
    is_table=[bool(re.search(r'Pinned-PDF table grid|\|---\||Table \d',bl[o])) for o in range(len(bl))]
    def grp(pred):
        idx=[o for o in range(len(bl)) if pred(o)];return {'n':len(idx),'scored':sum(o in scores for o in idx),'promoted':sum(o in set(rep.get('promoted',[])) for o in idx)}
    prom=set(rep.get('promoted',[]))
    nonprom=[o for o in range(len(bl)) if o not in prom]
    r={'n_main_blocks':len(bl),'coverage':f"{len(scores)}/{len(bl)}",'missing_or_invalid':miss,'fail_closed':rep['fail_closed'],'changed':rep['changed'],
     'n_positive':len(pos),'frac_positive_of_scored':len(pos)/max(1,len(scores)),
     'score_quantiles':{k:s[int(p*(len(s)-1))] for k,p in [('min',0),('q25',.25),('median',.5),('q75',.75),('max',1)]} if s else None,
     'promoted_ordinals':sorted(prom),'promoted_original_to_final':{o:[o,newpos[o]] for o in sorted(prom)},
     'qwen_rank_of_promoted':{o:ranks[o] for o in sorted(prom)},
     'kendall_distance_pairs':kd,'kendall_normalised':kd/(len(bl)*(len(bl)-1)/2),
     'token_displacement':{'total_blocks_tokens':sum(tl),'mean_abs_all':st.mean(abs(v) for v in tdisp.values()),'max_abs':max(abs(v) for v in tdisp.values()),
        'mean_abs_promoted':st.mean(abs(tdisp[o]) for o in prom) if prom else 0,'mean_abs_nonpromoted':st.mean(abs(tdisp[o]) for o in nonprom),'max_abs_nonpromoted':max(abs(tdisp[o]) for o in nonprom),
        'max_ordinal_shift_nonpromoted':max(abs(newpos[o]-o) for o in nonprom)},
     'origin_movement':{k:grp(lambda o,k=k:origins[o]==k) for k in set(origins)},'table_movement':grp(lambda o:is_table[o]),
     'nonpromoted_relative_order_preserved':[o for o in order if o not in prom]==nonprom,
     'post_instruction_region_byte_identical':(out['messages'][1]['content'][b:]==msg[b:]),
     'default_off_byte_identical':off is req and offrep['changed'] is False,
     'unacknowledged_closure_returns_original':off2 is req,
     'determinism_vs_earlier_cache':{'n':len(det),'max_abs_diff':max(det) if det else None},
     'policy_seconds':dt,'scoring_latency_s':{'mean':st.mean(by[o]['latency_seconds'] for o in by),'max':max(by[o]['latency_seconds'] for o in by),'total':sum(by[o]['latency_seconds'] for o in by)},
     'tokens_per_input':{'mean':st.mean(by[o]['input_tokens'] for o in by),'max':max(by[o]['input_tokens'] for o in by)},'peak_rss_gib':max(by[o]['peak_rss_kib'] for o in by)/1048576}
    if q=='q029':
        def find(pat,src=None):
            return [o for o in range(len(bl)) if re.search(pat,bl[o]) and (src is None or f'[ref_id={src}]' in bl[o][:40])]
        sel={'li_table_3.142':find(r'\|U\.S\. Average\|1\.170\|0\.550\|3\.142','li2025b'),'aws_wue_0.18':find(r'0\.18\s+liters','amazon2023'),'talukder_hydro_excluded_1.8':find(r'1\.8\s*L/kWh','talukder2026'),'li_prose_3.1':find(r'3\.1 L/kWh','li2025b')}
        r['q029_named']={k:[{'ordinal':o,'score':scores[o]['score'] if o in scores else None,'qwen_rank':ranks.get(o),'chars':len(bl[o]),'original_pos':o,'final_pos':newpos[o],'promoted':o in prom} for o in v] for k,v in sel.items()}
    res['contexts'][q]=r
# full-submission cost estimate from measured
allr=[x for x in recs if x['status']=='ok'];tot_lat=sum(x['latency_seconds'] for x in allr);mean_lat=tot_lat/len(allr)
res['cost_estimate']={'measured_inputs':len(allr),'mean_latency_s':mean_lat,'mean_tokens':st.mean(x['input_tokens'] for x in allr),
 'est_4417_blocks_cpu_hours':4417*mean_lat/3600,'note':'linear extrapolation from 2 contexts on shared 4-thread CPU; q029/q004 mean block size may differ from corpus; GPU not used/authorised; peak RSS ~15.6GiB model-resident, model load ~seconds from local cache'}
json.dump(res,open(O+'WP4_ORDERING_VALIDATION.json','w'),indent=1,default=str)
for q,r in res['contexts'].items():
    print(q,{k:r[k] for k in ['coverage','missing_or_invalid','fail_closed','changed','n_positive','frac_positive_of_scored','kendall_distance_pairs','kendall_normalised','nonpromoted_relative_order_preserved','post_instruction_region_byte_identical','default_off_byte_identical']})
    print(' promoted',r['promoted_ordinals'][:40],len(r['promoted_ordinals']));print(' tokdisp',r['token_displacement']);print(' origin',r['origin_movement'],'table',r['table_movement']);print(' det',r['determinism_vs_earlier_cache'],'latency',r['scoring_latency_s'],'peak',r['peak_rss_gib'])
    if 'q029_named' in r:print(json.dumps(r['q029_named'],indent=1))
print(res['cost_estimate'])
