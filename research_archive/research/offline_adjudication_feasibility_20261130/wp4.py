import sys,json
sys.path.insert(0,'.')
from lib import *
import runpy
W1=json.load(open('WP1_DISAGREEMENT_INVENTORY.json'));W2=json.load(open('WP2_EVIDENCE_SUFFICIENCY_PACKETS.json'));W3=json.load(open('WP3_CITATION_LOSS_10Q.json'));R=base59.rows
within=set(W1['within_A']['answer_level_questions']);cross={x['question_id'] for x in W1['A_vs_C']['rows'] if x['level']=='answer_level'}
cons={x['question_id'] for x in W1['within_A']['rows'] if x['class_consumed_prefix']=='answer_level_disagreement'}
uni=sorted(within|cross);nc=[q for q in uni if R[q]['e5_score']>=1-1e-9]
S2=json.load(open(P/'qwen_original_c_s2_20261130/S2_RESULTS.json'))
def pool_scores(q):
    s=[c['score'] for c in R[q]['candidates']]
    if q in S2['questions']:s+=[r['official'] for arm in 'AC' for r in S2['questions'][q]['samples'][arm]]
    return s
worst={q:round(R[q]['e5_score']-min(pool_scores(q)),4) for q in nc}
# trigger exposures
exp={'T_within_A_full5':{'questions':sorted(within),'n':len(within),'negative_controls_E5_perfect':sorted(q for q in within if R[q]['e5_score']>=1-1e-9)},
     'T_within_A_consumed_prefix':{'questions':sorted(cons),'n':len(cons)},
     'T_cross_context_A_vs_C_answer_level (25 screened only)':{'questions':sorted(cross),'n':len(cross),'negative_controls_E5_perfect':sorted(q for q in cross if R[q]['e5_score']>=1-1e-9)},
     'union':{'questions':uni,'n':len(uni),'negative_controls':nc,'n_negative_controls':len(nc),'worst_case_loss_points_if_adjudicator_picks_worst_saved_candidate':worst,'worst_case_total_points':round(sum(worst.values()),4)}}
gap=1.009047619047616;q029=0.85;citsel=W3['recoverability']['A_selection_among_saved_candidates']
head={'gap_to_0.960_points':gap,'resolvable_by_sufficient_packets':{'q029_cross_context_only':q029,'citation_selection_among_saved_candidates':citsel,'sum':round(q029+citsel,4),'shortfall_vs_gap':round(gap-(q029+citsel),4),'shortfall_pp':round((gap-(q029+citsel))/59*100,3)},
 'ambiguous_in_source_text':{'q052':0.75,'q009':0.95,'note':'q052 is mirrored by negative control q183 (same pool, opposite gold); q009 benchmark is not fixed by the question'},
 'identifiable_citation_pruning_subset_points':W3['recoverability']['D_FP_items_whose_cited_doc_lacks_the_answer_value (identifiable without gold)'],
 'q029_requires':'a C pool for every question (only 25 of 59 are scored); within-A pool is unanimous 5/5 so a within-A trigger never fires on it'}
rate=3.6e-8,5e-7;pk=[W2[q]['packet_union_proxy_tokens'] for q in uni if q in W2]
in_tok=lambda proxy:int(proxy*2+800);cost=lambda proxy:in_tok(proxy)*rate[0]+400*rate[1]
exp_cost=sum(cost(W2[q]['packet_union_proxy_tokens']) if q in W2 else cost(1500) for q in uni)
prior=0.431103080;res=0.041844736;n=len(uni)
budget={'calls':n,'unique_questions':uni,'basis':'one adjudicator call per triggered question using saved A/C candidates; zero new answer-generation calls; adjudicator is an LLM call, so the calls are paid','assumed_tokens':'input = 2 x proxy packet tokens + 800 instruction/candidate overhead; output 400','price_per_token':{'in':rate[0],'out':rate[1]},
 'expected_total_cost_usd':round(exp_cost,5),'replicated_x2_expected_usd':round(2*exp_cost,5),'reservation_per_call':res,'first_call_min_cumulative_cap':round(prior+res,9),'expected_peak_reservation_cumulative':round(prior+(n-1)*exp_cost/n+res,6),'worst_case_all_calls_at_reservation_cumulative':round(prior+n*res,6),
 'recommended_cap_if_ever_authorized':'>= 0.48 (single pass, expected costs) ; 0.50 for margin; the conservative per-call reservation must not be weakened','committed_now':prior,'dispatched':False}
contract={'domain_general':True,'prohibited':['question-specific keywords or entities','gold tolerances','answer-string normalisation to match gold'],
 'trigger':{'rule':'activate only if the exact-answer pool of the saved A samples (or the selected A and C answers) contains >=2 distinct exact non-identical answers; never when all exact answers agree (citation-only differences do not trigger answer adjudication); abstain from intervening otherwise','default':'Exact Adaptive E5 result'},
 'packet':{'contents':['question text','each distinct candidate answer with its vote count and one representative explanation','blocks selected by a deterministic rule: cited-document blocks containing the number+unit-word claims of that explanation verbatim (content-word overlap fallback when no numbers); for candidates with empty citations (abstentions) the claims are matched against the whole context and unioned with the non-abstaining candidates cited blocks'],'max_blocks_per_candidate':3,'max_tokens_per_candidate':1500,'observed_union_tokens':{q:W2[q]['packet_union_proxy_tokens'] for q in W2},'observed_full_CP_tokens':{q:W2[q]['full_cp_proxy_tokens'] for q in W2}},
 'verification_criteria':['target entity matches the question','metric definition matches','qualifier / timeframe matches','direct vs proxy grounding','valid vs spurious abstention: absence of evidence vs a competing figure with a different qualifier'],
 'safe_fallback':'if the criteria do not select exactly one candidate with verbatim support, keep the Baseline A / E5 selection unchanged'}
verdict='DEPRIORITIZE'
reasons=['q052 (0.75), the largest within-A selection loss, is ambiguous in source text: prose range end 2.9 and Table 2 mean 2.907 sit in the same block, and q183 has the identical pool with the opposite gold, so a general rule that fixes one breaks the other',
 f'the only verifiably resolvable gains (q029 0.85 cross-context + citation selection {citsel}) total {q029+citsel:.4f} points, short of the {gap:.4f}-point gap, and q029 needs a C pool for every question',
 f'the within-A trigger exposes {len(exp["T_within_A_full5"]["negative_controls_E5_perfect"])} of {len(within)} questions that E5 already scores 1.0; worst-case regression across the union is {sum(worst.values()):.2f} points',
 '6 of 12 audited disagreement cases are AMBIGUOUS_IN_SOURCE_TEXT; 5 are sufficient from cited blocks, but 4 of those 5 are low-stakes (format/phrase/citation-only)']
out={'verdict':verdict,'reasons':reasons,'trigger_exposure':exp,'headroom_vs_risk':head,'contract':contract,'pilot_budget_not_executed':budget}
json.dump(out,open('WP4_PILOT_DESIGN_AND_BUDGET.json','w'),indent=1);print(json.dumps({'verdict':verdict,'exposure':{k:(v['n'],v.get('negative_controls_E5_perfect') or v.get('negative_controls')) for k,v in exp.items()},'worst':worst,'head':head['resolvable_by_sufficient_packets'],'budget':{k:budget[k] for k in('calls','expected_total_cost_usd','first_call_min_cumulative_cap','expected_peak_reservation_cumulative','worst_case_all_calls_at_reservation_cumulative')}},indent=1))
