import json,random,hashlib,sys
from pathlib import Path
R=Path(__file__).resolve().parents[4];O=Path(__file__).parent
assert hashlib.sha256((O/'PREDECLARED_STRATA.json').read_bytes()).hexdigest()=='8972c82155d19c0bdba3774e1588589a5874e566e19f842a6062d8efff405db2'
x=json.load(open(R/'outputs/research/cp_full60_stability_prep_20261128/STABILITY_59_F1_RESULTS.json'))['questions'];y=json.load(open(R/'outputs/research/e5_aggregation_audit_20261129/E5_BASELINE_REPRODUCTION.json'))['actual_prefixes'];g=json.load(open(R/'outputs/research/cp_offline_review_20261128/gold_exposed_60.json'));prefix={v['question_id']:v for v in y};assert len(x)==len(prefix)==59 and 'q057' not in prefix
F=[];U=[];S=[];NA=[];details=[]
for r in x:
 q=r['question_id'];p=prefix[q];selected=r['samples'][p['selected_index']-1];xs=[r['samples'][i-1] for i in p['consumed_indices']];score=selected['official_score'];vals=[s['parsed']['answer_value'] for s in xs];false_na=any(s['abstained'] and str(g[q].get('is_NA'))!='1' for s in xs);assert all(s['parse_ok'] for s in xs)
 failure=score<1-1e-12;unstable=len(set(vals))>1 or false_na;stable=not failure and len(set(vals))==1
 if failure:F.append(q)
 if unstable:U.append(q)
 if stable:S.append(q)
 if str(g[q].get('is_NA'))=='1':NA.append(q)
 details.append({'question_id':q,'F':failure,'U':unstable,'S':stable,'e5_score':score,'consumed':len(xs),'observed_prefix_values':vals,'any_false_abstention_in_prefix':false_na,'gold_NA':q in NA})
F.sort();U.sort();S.sort();NA.sort();assert len(S)>=10;sample=sorted(random.Random(20261130).sample(S,10));guard=['q004','q025'];chosen=sorted(set(F)|set(U)|set(sample)|set(guard)|set(NA));out={'n_population':len(x),'F':F,'U':U,'S_eligible':S,'S_random_sample':sample,'NA_guards':NA,'explicit_guards':guard,'selected_ids':chosen,'n_selected':len(chosen),'strata_details':details,'selection_seed':20261130,'no_C_placement_used':True,'cohort_selection_only_not_new_inference':True};(O/'SCREEN_COHORT.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps({k:v for k,v in out.items() if k not in ['strata_details','S_eligible']},indent=2))
