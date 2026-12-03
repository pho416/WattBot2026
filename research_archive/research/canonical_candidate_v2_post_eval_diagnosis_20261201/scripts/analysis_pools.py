"""Offline analysis of the saved fresh candidate pools. Zero API calls. Gold is used ONLY for oracle scoring, never as a selector feature.
Run from WattBot2026/: PYTHONPATH=. python outputs/research/canonical_candidate_v2_post_eval_diagnosis_20261201/scripts/analysis_pools.py"""
import json,csv,sys,collections,statistics as st
sys.path.insert(0,'.')
import Score as sc
from decimal import Decimal
from repro.stage17.submit_pipeline import parse_ref_id_list, validate_and_ground_citations, load_metadata_index
from repro.stage15.stage15_runner import parse_native_answer
from wattbot.cp_vote import select_exact_adaptive_e5
from wattbot.cp_tolerance import select_e5_vote, normalize_exact_value
R='outputs/research/'
OUT=R+'canonical_candidate_v2_post_eval_diagnosis_20261201/'
DIRS=['canonical_candidate_v2_59q_dev_20261201','canonical_candidate_v2_5q_smoke_20261201','canonical_candidate_v2_wiring_and_q334_20261201']
gold={r['id']:r for r in csv.DictReader(open('data/raw/train_QA.csv',encoding='utf-8-sig'))}
lin={x['qid']:x for x in json.load(open(R+'authoritative_pipeline_lineage_20261201/REQUEST_LINEAGE_59Q.json'))['rows']}
meta=load_metadata_index()
def score(g,value,refs):
    rl=list(refs); r='is_blank' if not rl else json.dumps(rl)
    b=sc.row_bits(g,{'answer_value':value,'answer_unit':g.get('answer_unit') or '','ref_id':r}); _,_,f1=sc.ref_prf(g['ref_id'],r)
    return round(0.75*float(b['val'])+0.20*float(f1)+0.05*float(b.get('na',0)),6),float(b['val']),float(f1)
Q={}
for d in DIRS:
    cache=json.load(open(R+d+'/mock_responses.json'))
    for l in open(R+d+'/mock_predictions.jsonl'):
        r=json.loads(l); q=r['question_id']; g=gold[q]; visible=set(r['receipt']['visible_ref_ids'])
        ks=sorted([k for k in cache if k.startswith('m1:') and k.split(':')[2]==q],key=lambda k:int(k.split(':')[1]))
        smp=[]
        for k in ks:
            raw=cache[k]['choices'][0]['message']['content']
            parsed=parse_native_answer(raw,g['question'],g['answer_unit'],deterministic_v2=True)
            grounded,rc=validate_and_ground_citations(parsed,visible_refs=visible,metadata_index=meta)
            refs=parse_ref_id_list(grounded.get('ref_id')); s,v,f=score(g,grounded.get('answer_value'),refs)
            smp.append({'i':len(smp),'call':k.split(':')[1],'raw':raw,'parsed':grounded,'answer_value':grounded.get('answer_value'),'exact':normalize_exact_value(grounded.get('answer_value')),'refs':refs,'score':s,'val':v,'f1':f,'explanation':grounded.get('explanation'),'usage':cache[k].get('usage')})
        fs,fv,ff=score(g,r['prediction'].get('answer_value'),parse_ref_id_list(r['prediction'].get('ref_id')))
        Q[q]={'qid':q,'run_dir':d,'rec':r,'samples':smp,'sel':r['selected_index'],'final':{'score':fs,'val':fv,'f1':ff,'value':r['prediction'].get('answer_value'),'refs':parse_ref_id_list(r['prediction'].get('ref_id'))},
              'hist':lin[q]['selected_official_score'],'parity':r['request_sha256']==lin[q]['cp_unpinned_sha256'],'selection':r['selection'],'layer2':r['layer2']}
assert len(Q)==59
# sanity: no-Layer2 questions: selected sample score == final score
bad=[q for q,x in Q.items() if not (x['layer2'] and x['layer2'].get('changed')) and abs(x['samples'][x['sel']]['score']-x['final']['score'])>1e-6]
print('selected-sample vs final mismatches (no Layer2 change):',bad)
def best_of(idx,x,key='score'):
    c=[x['samples'][i] for i in idx]; return max(c,key=lambda s:(s['score'],s['f1']))
def oracle(name,elig_fn):
    rows=[];
    for q,x in Q.items():
        idx=elig_fn(x); sel=x['samples'][x['sel']]; b=best_of(idx,x)
        refsets={tuple(sorted(x['samples'][i]['refs'])) for i in idx}
        rows.append({'qid':q,'n_samples':len(x['samples']),'eligible':idx,'n_eligible':len(idx),'distinct_citation_sets':len(refsets),'distinct_answer_values':len({x['samples'][i]['exact'] for i in idx}),
          'selected_raw_score':sel['score'],'final_score':x['final']['score'],'best_score':b['score'],'best_index':b['i'],'best_f1':b['f1'],'best_value':b['answer_value'],'selected_value':sel['answer_value'],
          'gain_raw':round(b['score']-sel['score'],6),'gain_over_final':round(max(0.0,b['score']-x['final']['score']),6),'answer_value_changed':b['exact']!=sel['exact'],'val_changed':b['val']!=sel['val']})
    n=len(rows); m=lambda k:st.mean(r[k] for r in rows)
    ceil_final=st.mean(max(r['final_score'],r['best_score']) for r in rows)
    ceil_f1=st.mean((Q[r['qid']]['samples'][r['best_index']]['f1'] if r['best_score']>r['final_score'] else Q[r['qid']]['final']['f1']) for r in rows)
    return {'name':name,'questions':n,'with_alternative':sum(r['n_eligible']>1 for r in rows),'with_differing_citation_sets':sum(r['distinct_citation_sets']>1 for r in rows),
      'with_positive_gain_raw':sum(r['gain_raw']>1e-9 for r in rows),'with_positive_gain_over_final':sum(r['gain_over_final']>1e-9 for r in rows),
      'mean_selected_raw':round(m('selected_raw_score'),6),'mean_final_candidate_v2':round(m('final_score'),6),'mean_oracle_raw':round(m('best_score'),6),'mean_oracle_over_final':round(ceil_final,6),
      'citation_f1_final':round(st.mean(Q[r['qid']]['final']['f1'] for r in rows),6),'citation_f1_oracle_over_final':round(ceil_f1,6),
      'answer_value_changes':[r['qid'] for r in rows if r['answer_value_changed']],'numeric_correctness_changes':[r['qid'] for r in rows if r['val_changed']],'rows':rows}
def r1(x):
    s=x['samples'][x['sel']]; d=x['selection']['decision']
    if d.startswith('FALLBACK'): return [x['sel']]
    win=set(x['selection'].get('winning_cluster_indices') or [x['sel']])
    return [i for i in sorted(win) if x['samples'][i]['exact']==s['exact']]
def r1_alt_fallback(x):  # alternative: for fallback cases allow exact duplicates of sample 1's value
    s=x['samples'][x['sel']]; return [i for i,c in enumerate(x['samples']) if c['exact']==s['exact']] if x['selection']['decision'].startswith('FALLBACK') else r1(x)
def r2(x):
    d=x['selection']['decision']
    return [x['sel']] if d.startswith('FALLBACK') else sorted(set(x['selection'].get('winning_cluster_indices') or [x['sel']]))
def r3(x): return list(range(len(x['samples'])))
O={'R1':oracle('R1 exact-answer representative (fallback preserved)',r1),'R1_alt_fallback':oracle('R1 alternative: fallback allows exact duplicates of sample-1 value',r1_alt_fallback),'R2':oracle('R2 winning tolerance cluster',r2),'R3':oracle('R3 full observed pool',r3)}
base=st.mean(x['hist'] for x in Q.values()); O['context']={'historical_frozen_cp_exact_e5_mean':round(base,6),'candidate_v2_final_mean':round(st.mean(x['final']['score'] for x in Q.values()),6)}
# R3: generation vs selection failures
fail=[]
for q,x in Q.items():
    if x['final']['score']<1-5e-4:
        pool_best=best_of(range(len(x['samples'])),x); correct_exists=any(s['val']==1.0 for s in x['samples'])
        fail.append({'qid':q,'final_score':x['final']['score'],'hist':x['hist'],'pool_values':[s['answer_value'] for s in x['samples']],'pool_scores':[s['score'] for s in x['samples']],'gold':gold[q]['answer_value'],'gold_refs':gold[q]['ref_id'],
          'correct_value_in_pool':correct_exists,'best_pool_score':pool_best['score'],'type':('selection_failure' if correct_exists and x['final']['val']<1 else ('generation_failure' if x['final']['val']<1 else 'citation_only')),
          'value_correct_final':x['final']['val']==1.0,'ref_f1_final':round(x['final']['f1'],3),'best_pool_f1':round(max(s['f1'] for s in x['samples']),3),'decision':x['selection']['decision'],'parity':x['parity']})
json.dump({'failures':fail,'type_counts':collections.Counter(f['type'] for f in fail)},open(OUT+'FRESH_POOL_FAILURE_TAXONOMY.json','w'),indent=1,default=str)
# Component replay
def mk(x): return [{'raw':s['raw'],'parsed':s['parsed'],'grounding':None} for s in x['samples']]
comp=[]
for q,x in Q.items():
    S=mk(x); ex=None; tl=None
    for k in range(1,len(S)+1):
        r=select_exact_adaptive_e5(S[:k]) if True else None
        if r['selected_index'] is not None: ex=(r['selected_index'],k); break
    ex_cens=ex is None  # exact needs more samples than ever generated
    for k in range(1,len(S)+1):
        try: r=select_e5_vote([dict(s,grounding={'grounded_ids':x['samples'][j]['refs'],'accepted':x['samples'][j]['refs']}) for j,s in enumerate(S[:k])])
        except Exception as e: r={'selected_index':None,'err':repr(e)}
        if r['selected_index'] is not None: tl=(r['selected_index'],k); break
    exs=x['samples'][ex[0]] if ex else None; tls=x['samples'][tl[0]] if tl else None
    comp.append({'qid':q,'parity':x['parity'],'observed_samples':len(S),'exact_e5':{'selected_index':ex[0] if ex else None,'stops_at':ex[1] if ex else None,'censored_needs_more_samples':ex_cens,'value':exs['answer_value'] if exs else None,'score':exs['score'] if exs else None},
      'tolerance_e5_replay':{'selected_index':tl[0] if tl else None,'stops_at':tl[1] if tl else None,'value':tls['answer_value'] if tls else None,'score':tls['score'] if tls else None},
      'actual_selected_index':x['sel'],'actual_stop':x['selection'].get('stopped_at'),'actual_decision':x['selection']['decision'],'selection_differs':(ex is not None and tl is not None and ex[0]!=tl[0]),'value_differs':(ex is not None and tl is not None and exs['exact']!=tls['exact']),
      'layer2_pre_score':x['samples'][x['sel']]['score'],'layer2_post_score':x['final']['score'],'layer2_status':(x['layer2'] or {}).get('status'),'hist_score':x['hist'],'final_score':x['final']['score']})
def subset(rows):
    if not rows: return {}
    return {'n':len(rows),'baseline_hist_mean':round(st.mean(r['hist_score'] for r in rows),6),'candidate_v2_mean':round(st.mean(r['final_score'] for r in rows),6),'delta':round(st.mean(r['final_score']-r['hist_score'] for r in rows),6),
            'exact_e5_replay_on_fresh_pool_mean':round(st.mean(r['exact_e5']['score'] if r['exact_e5']['score'] is not None else r['final_score'] for r in rows),6),
            'wins':sum(r['final_score']-r['hist_score']>5e-4 for r in rows),'losses':sum(r['final_score']-r['hist_score']<-5e-4 for r in rows)}
cr=comp
iso={'per_question':comp,'changed_selections_exact_vs_tolerance':[c['qid'] for c in comp if c['selection_differs']],'changed_values_exact_vs_tolerance':[c['qid'] for c in comp if c['value_differs']],
 'censored_exact_needs_more_samples':[c['qid'] for c in comp if c['exact_e5']['censored_needs_more_samples']],
 'exact_replay_mean_where_defined':round(st.mean(c['exact_e5']['score'] for c in comp if c['exact_e5']['score'] is not None),6),
 'layer2':{'invoked':[c['qid'] for c in comp if c['layer2_status']],'applied':[c['qid'] for c in comp if c['layer2_status']=='applied'],'unchanged':[c['qid'] for c in comp if c['layer2_status']=='unchanged'],
           'applied_effect':{c['qid']:[round(c['layer2_pre_score'],4),round(c['layer2_post_score'],4)] for c in comp if c['layer2_status']=='applied'},'net_total_points':round(sum(c['layer2_post_score']-c['layer2_pre_score'] for c in comp if c['layer2_status']=='applied'),4)},
 'subsets':{'historical_request_match_15':subset([c for c in cr if c['parity']]),'mismatch_44':subset([c for c in cr if not c['parity']]),'all_59':subset(cr)}}
# planner / P1 (profile-level planner_repair is authoritative; the builder receipt re-evaluates already-repaired queries and says preserved_valid_p0)
pl=[]
for q,x in Q.items():
    pr=x['rec'].get('planner_repair') or {}; cache=json.load(open(R+x['run_dir']+'/mock_responses.json'))
    k=[k for k in cache if k.startswith('planner:') and k.split(':')[1]==q][0]; ch=cache[k]['choices'][0]
    pl.append({'qid':q,'p0_finish_reason':ch.get('finish_reason'),'p0_content_empty':not ch['message'].get('content'),'repair_triggered':pr.get('repair_triggered'),'repair_reasons':pr.get('reasons'),'repair_source':pr.get('source'),
      'p1_cache_miss':pr.get('p1_cache_miss'),'p1_rejected':[c for c in (pr.get('rejected_candidates') or [])][:2],'hist_repair_source':lin[q]['p_repair_source'],'hist_branch':lin[q]['base_branch'],'receipt_builder_source':(x['rec']['receipt'].get('prv_planner') or {}).get('source')})
iso['planner']={'rows':pl,'p0_finish_counts':dict(collections.Counter(r['p0_finish_reason'] for r in pl)),'repair_source_counts':dict(collections.Counter(r['repair_source'] for r in pl)),
  'p1_activated':[r['qid'] for r in pl if r['repair_source']=='eligible_p1_receipt_guarded'],'p1_historically_eligible':[r['qid'] for r in pl if r['hist_repair_source']=='eligible_p1_receipt_guarded'],
  'repaired_qids':[r['qid'] for r in pl if r['repair_triggered']],'hist_repaired_qids':[r['qid'] for r in pl if r['hist_repair_source']],
  'repaired_now_not_hist':[r['qid'] for r in pl if r['repair_triggered'] and not r['hist_repair_source']],'repaired_hist_not_now':[r['qid'] for r in pl if (not r['repair_triggered']) and r['hist_repair_source']]}
json.dump(iso,open(OUT+'COMPONENT_ISOLATION_RESULTS.json','w'),indent=1,default=str)
json.dump(O,open(OUT+'REPRESENTATIVE_ORACLE_RESULTS.json','w'),indent=1,default=str)
# compact printout
for k in ('R1','R1_alt_fallback','R2','R3'):
    o=O[k]; print(k,{a:o[a] for a in ('with_alternative','with_differing_citation_sets','with_positive_gain_raw','with_positive_gain_over_final','mean_selected_raw','mean_final_candidate_v2','mean_oracle_raw','mean_oracle_over_final','citation_f1_final','citation_f1_oracle_over_final','answer_value_changes','numeric_correctness_changes')})
print(O['context']); print('failure types',collections.Counter(f['type'] for f in fail))
print('subsets',json.dumps(iso['subsets'])); print('changed selections',iso['changed_selections_exact_vs_tolerance'],'values',iso['changed_values_exact_vs_tolerance'],'censored',iso['censored_exact_needs_more_samples']); print('layer2',iso['layer2']['applied_effect'],iso['layer2']['net_total_points'])
P=iso['planner']; print('PLANNER',{k:P[k] for k in ('p0_finish_counts','repair_source_counts','p1_activated','p1_historically_eligible','repaired_now_not_hist','repaired_hist_not_now')})
# ---- adjudication-risk addendum: pools with >1 distinct exact answer
dis=[]
for q,x in Q.items():
    vals=collections.Counter(s['exact'] for s in x['samples'])
    if len(vals)>1:
        maj=vals.most_common(1)[0][0]; tie=sum(1 for v in vals.values() if v==vals[maj])>1
        majs=[s for s in x['samples'] if s['exact']==maj][0]; mins=[s for s in x['samples'] if s['exact']!=maj]
        dis.append({'qid':q,'values':dict(vals),'majority':maj,'tie_for_majority':tie,'majority_val_correct':majs['val']==1.0,'minority_any_correct':any(s['val']==1.0 for s in mins),'selected_val_correct':x['samples'][x['sel']]['val']==1.0})
adj={'disagreeing_pools':len(dis),'rows':dis,'majority_correct_minority_wrong':sum(d['majority_val_correct'] and not d['minority_any_correct'] for d in dis),'minority_correct_majority_wrong':sum((not d['majority_val_correct']) and d['minority_any_correct'] for d in dis),
     'both_correct_present':sum(d['majority_val_correct'] and d['minority_any_correct'] for d in dis),'neither_correct':sum((not d['majority_val_correct']) and (not d['minority_any_correct']) for d in dis)}
json.dump(adj,open(OUT+'ADJUDICATION_RISK.json','w'),indent=1)
print('ADJ',{k:v for k,v in adj.items() if k!='rows'}); [print(' ',d) for d in dis]
