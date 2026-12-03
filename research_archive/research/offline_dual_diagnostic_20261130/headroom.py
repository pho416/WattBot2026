import sys,json
sys.path.insert(0,'.')
from ctxlib import P
import base59
S2=json.load(open(P/'qwen_original_c_s2_20261130/S2_RESULTS.json'));D=json.load(open('WP3_BASELINE_59_LOSS_DECOMPOSITION.json'));S=D['summary']
S1q=S2['S1_completed']['per_question_S1'];E=base59.rows
def c_mean(q):
    if q in S2['questions']:return sum(r['official'] for r in S2['questions'][q]['samples']['C'])/3,max(r['official'] for r in S2['questions'][q]['samples']['C']),3
    s=S1q[q];o=.75*s['C_correct']+.2*s['C_f1']+.05;return o,o,1
valid=[q for q in S1q];always=[];
for q in valid:
    m,b,n=c_mean(q);always.append({'q':q,'E5':round(E[q]['e5_score'],4),'C_mean_official':round(m,4),'delta':round(m-E[q]['e5_score'],4),'n_C_samples':n})
net=sum(x['delta'] for x in always)
ideal={q:{'E5':round(E[q]['e5_score'],4),'C_mean':round(c_mean(q)[0],4),'C_best_of_3':round(c_mean(q)[1],4),'gain_if_C_applied_only_here_mean':round(c_mean(q)[0]-E[q]['e5_score'],4)} for q in('q029','q009')}
ideal_pts=sum(v['gain_if_C_applied_only_here_mean'] for v in ideal.values())
loss_if_misfired={q:round(c_mean(q)[0]-E[q]['e5_score'],4) for q in('q252','q025')}
tgt=S['distance_to_target_points']
M={'baseline':{k:S[k] for k in('E5_mean','oracle_mean','selection_gap_points','oracle_gap_points','distance_to_target_points','distance_to_target_mean')},
 'bucket_points':S['bucket_points'],'bucket_pp_of_59':S['bucket_mean_pp'],
 'selective_C':{'ideal_gating_ceiling_points':round(ideal_pts,4),'ideal_gating_ceiling_pp':round(ideal_pts/59*100,3),'per_question':ideal,'covers_gap_to_0.960':ideal_pts>=tgt,'share_of_gap_points':round(ideal_pts/tgt,3),
   'caveats':['ceiling assumes perfect gold-free activation exactly on q029/q009 (n=2, selected post hoc, gold-assisted)','q009 improvement is 2/3 replicated, not 3/3','C-only E5 on q029 is INCOMPLETE under exact strings (17.2,17.2,17.22); first-response fallback would still pick 17.2',f'misfire cost if C applied to q252/q025 (points): {loss_if_misfired}'],
   'always_apply_C_over_25_valid_screened_points':round(net,4),'always_apply_C_per_question':always},
 'headroom_outside_reordering':{'q052_minority_correct_selection_points':0.75,'q052_pp':round(.75/59*100,3),'note_q052':'gold-assisted: prefers 2.9 (prose) over 2.907 (table); prior audits preserved the distinction; no gold-free rule established',
   'citation_only_total_points':round(S['bucket_points']['RES:citation_attribution_only']+S['bucket_points']['SEL:citation_only_split'],4),'citation_only_pp':round((S['bucket_points']['RES:citation_attribution_only']+S['bucket_points']['SEL:citation_only_split'])/59*100,3),
   'citation_recoverable_from_existing_saved_candidates_points':0.1,'citation_recoverable_note':'same-answer citation oracle (q025,q190) per the existing answer-conditioned citation audit = 0.0017 mean; remaining citation loss needs a new attribution mechanism and for q190/q138/q009 depends on gold co-references absent from CP',
   'over_citation_points':round(.0857+.0667+.0667+.0667,4),'over_citation_items':['q150 .0857','q171 .0667','q252 .0667','q025 .0667 (selection)']},
 'unrecoverable_or_ambiguous':{'q009_scope_ambiguity_points':0.95,'note':'question does not fix household benchmark; gold ref patterson2021 absent from CP'},
 'WP2_decision':'no single structural signal separates gains from losses/stable successes; do not run $0 Qwen scoring on the remaining 32 questions on this basis'}
json.dump(M,open('HEADROOM_DECISION_MATRIX.json','w'),indent=1)
print(json.dumps({k:M['selective_C'][k] for k in('ideal_gating_ceiling_points','ideal_gating_ceiling_pp','share_of_gap_points','always_apply_C_over_25_valid_screened_points')}),M['selective_C']['per_question'],loss_if_misfired);print(M['headroom_outside_reordering'])
