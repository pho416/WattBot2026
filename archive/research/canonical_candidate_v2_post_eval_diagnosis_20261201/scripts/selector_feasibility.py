"""Task 5: gold-blind selector signals on eligible R1 representatives that differ in citations. Gold is used only to report realized scores."""
import json,sys,collections,statistics as st,csv
sys.path.insert(0,'.')
exec(open('outputs/research/canonical_candidate_v2_post_eval_diagnosis_20261201/scripts/analysis_pools.py').read().split('# sanity:')[0])
def feats(x,i):
    s=x['samples'][i]; refs=s['refs']; expl=(s['explanation'] or '').lower(); sm=(s['parsed'].get('supporting_materials') or '')
    return {'i':i,'n_refs':len(refs),'refs':refs,'expl_len':len(expl),'refs_named_in_expl':sum(1 for r in refs if r.lower() in expl),'score':s['score'],'f1':round(s['f1'],3)}
rows=[]
for q,x in Q.items():
    d=x['selection']['decision']; win=[x['sel']] if d.startswith('FALLBACK') else sorted(set(x['selection'].get('winning_cluster_indices') or [x['sel']]))
    elig=[i for i in win if x['samples'][i]['exact']==x['samples'][x['sel']]['exact']]
    sets={tuple(sorted(x['samples'][i]['refs'])) for i in elig}
    if len(elig)>1 and len(sets)>1:
        F=[feats(x,i) for i in elig]
        modal=collections.Counter(tuple(sorted(f['refs'])) for f in F).most_common(); cons=lambda f: modal[0][0]==tuple(sorted(f['refs']))
        pick={'earliest':F[0],'consensus_citation_set':next((f for f in F if cons(f)),F[0]),'fewest_refs':min(F,key=lambda f:(f['n_refs'],f['i'])),'most_refs':max(F,key=lambda f:(f['n_refs'],-f['i'])),'longest_explanation':max(F,key=lambda f:f['expl_len']),'most_refs_named_in_explanation':max(F,key=lambda f:(f['refs_named_in_expl'],-f['i']))}
        rows.append({'qid':q,'gold_refs':gold[q]['ref_id'],'candidates':F,'modal_sets':[(list(a),b) for a,b in modal],'picks':{k:{'i':v['i'],'score':v['score']} for k,v in pick.items()},'oracle':max(f['score'] for f in F)})
agg={k:round(st.mean(r['picks'][k]['score'] for r in rows),4) for k in rows[0]['picks']}; agg['oracle']=round(st.mean(r['oracle'] for r in rows),4)
json.dump({'questions':rows,'mean_over_these_questions':agg},open('outputs/research/canonical_candidate_v2_post_eval_diagnosis_20261201/SELECTOR_FEASIBILITY.json','w'),indent=1,default=str)
for r in rows: print(r['qid'],'gold',r['gold_refs']); [print('   ',c) for c in r['candidates']]; print('    picks',r['picks'],'oracle',r['oracle'])
print('mean over',len(rows),'questions',agg)
