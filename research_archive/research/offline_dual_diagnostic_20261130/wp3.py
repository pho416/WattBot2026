import sys,json,csv,ast,collections
sys.path.insert(0,'.')
from ctxlib import *
import base59
S2=json.load(open(P/'qwen_original_c_s2_20261130/S2_RESULTS.json'));S1q=S2['S1_completed']['per_question_S1']
rows=base59.rows;N=59
def ctest(q):
    if q=='q150':return 'not tested: structurally ineligible (fail-closed, no C dispatched)'
    if q not in S1q:return 'not in S1/S2'
    if q in S2['questions']:
        v=S2['questions'][q];a=[r['correct'] for r in v['samples']['A']];c=[r['correct'] for r in v['samples']['C']]
        return f"S1+S2 (3 samples/arm): A correct {sum(a)}/3, C correct {sum(c)}/3; Δofficial(first3)={v['delta_official_first3']:+.3f} -> {'C helped' if v['delta_official_first3']>.01 else 'C hurt' if v['delta_official_first3']<-.01 else 'tied'}"
    s=S1q[q];d=(.75*s['C_correct']+.2*s['C_f1'])-(.75*s['A_correct']+.2*s['A_f1'])
    return f"S1 only (1 sample/arm): A {'correct' if s['A_correct'] else 'wrong'} F1 {s['A_f1']:.2f}; C {'correct' if s['C_correct'] else 'wrong'} F1 {s['C_f1']:.2f} -> {'C helped' if d>.01 else 'C hurt' if d<-.01 else 'tied'}"
# --- classification (evidence = directly read from saved candidates/contexts; interpretation = labelled) ---
SEL={ # selection gap: oracle > E5
 'q052':('minority_correct_vs_wrong_consensus',['numeric_rounding_fragmentation (2.9 vs 2.907 are different table-vs-prose measurement roles; prior audits preserved the distinction)'],
         'Pool: 2.907,2.907,2.9,2.907,2.9; E5 stops at k=4 with 3 votes for 2.907 (official .25); scorer-correct 2.9 appears in 2 of 5 samples (official 1.0).','Coherent majority on the more precise table value; gold-assisted knowledge needed to prefer the 2.9 candidate.'),
 'q025':('citation_only_split',[],'All 5 answers 30; samples 1,2 cite luccioni2025a+wu2021b (official .933), sample 3 cites luccioni only (1.0). E5 earliest-winner rule picks sample 1.','Over-citation of Wu (related renewable-capacity measure).'),
 'q156':('citation_only_split',['numeric_rounding_fragmentation (1.45 vs 1.44, both inside the gold range)'],'Pool 1.45,1.45,1.44,1.44,1.45; 3 votes for 1.45 at k=5 (cites dodge2022+patterson2021, .90); 1.44 cites patterson only (.933). Both answers scorer-correct.','Loss comes only from citation F1 of the voted answer.'),
 'q190':('citation_only_split',[],'All 5 answers CodeCarbon; citations vary (zschache+morrison, zschache only, +pronk). E5 picks sample 1 (.90); sample 3 (.933) cites zschache only.','Gold also cites luccioni2024, which is absent from the frozen CP context, so recall caps at .5 for every sample.')}
RES={ # residual gap: 1 - oracle
 'q009':('scope_or_definition_mismatch',['retrieval_or_selection_missing (gold ref patterson2021 is absent from CP)'],'Oracle pool [117,129] (Chen+WPF), 123, 123.5 (Chen+Shehabi): 0/5 scorer-correct; gold cites patterson2021 (0 blocks in CP) and jegham2025 (present, blocks 28,29,32,33,67).','Competing but source-grounded household benchmarks (single-family range vs average household); the question does not fix one.'),
 'q029':('evidence_utilization_placement',['scope_or_definition_mismatch'],'Li (3.1 L/kWh prose block 60/61, table block 99) and AWS 0.18 (blocks 3,4) are present in CP; all 5 A samples answer 10 = Talukder 1.8 / 0.18 (hydro-excluded competing measurement). Gold range 16.9-17.6.','Direct operands are present but the competing Talukder value is used; Original C (3/3 correct) shows placement matters here.'),
 'q086':('citation_attribution_only',[],'Answer 0 scorer-correct in 5/5; cites guidiburden2024 (+gao2025); gold cites wpf2026 (blocks 34,35) and shehabi2024 (present).','Right answer, wrong source documents (F1 0); gold documents are present in CP.'),
 'q138':('citation_attribution_only',[],'Answer "electricity generation" correct in 4/5; cites li2025b + morrison2025 + guidi2026 (P=R=.33); gold also cites shehabi2024 (present) and bolaoszuiga2026 (absent from CP).','Mixed: missing and extra documents; one gold document is not retrievable from CP.'),
 'q150':('citation_attribution_only',[],'Answer [304,360] correct; first sample cites 5 documents (P .40, R 1.0, F1 .57); samples 2-5 cite 2.','Over-citation. C request invalid (fail-closed), so C not tested.'),
 'q156':('citation_attribution_only',[],'Answer 1.44/1.45 correct; best candidate cites patterson only (R .5); gold also strubell2019 (present at block 91, never cited).','Missing co-citation present deep in CP.'),
 'q171':('citation_attribution_only',[],'Answer 100000 correct in 5/5; all cite agl2025+glc2025 (P .5); gold cites agl2025.','Over-citation of glc2025.'),
 'q190':('citation_attribution_only',[],'Best candidate cites zschache2025 only (R .5); gold co-ref luccioni2024 absent from CP.','Ceiling set by retrieval, not by ordering or selection.'),
 'q252':('citation_attribution_only',['abstention_or_na_error (A pool: 2/5 samples is_blank)'],'Oracle candidate answers 4 and cites gao2025 + morrison2025 (P .5); gold cites gao2025 only. Baseline pool also contains 2 is_blank samples.','Over-citation of morrison2025; abstention risk is already present in A (2/5).')}
out=[];tot=collections.defaultdict(float)
for q,r in rows.items():
    sel=r['oracle_score']-r['e5_score'];res=1-r['oracle_score'];o=r['candidates'][r['oracle_index']-1]
    e={'question_id':q,'e5_official':r['e5_score'],'oracle_official':r['oracle_score'],'selection_gap_points':sel,'oracle_gap_points':res,'total_loss_points':1-r['e5_score'],'e5_consumed':r['consumed'],'e5_selected_index':r['e5_selected_index'],'vote_counts_consumed':r['vote_counts_consumed'],
       'candidate_pool':[{'i':c['i'],'answer':c['answer'],'citations':c['refs'],'official':round(c['score'],4),'answer_bit':c['answer_bit'],'f1':round(c['f1'],3)} for c in r['candidates']],
       'oracle_candidate':{'i':o['i'],'answer_loss_pts':round(.75*(1-o['answer_bit']),4),'citation_loss_pts':round(.2*(1-o['f1']),4),'na_loss_pts':round(.05*(1-o['na']),4),'precision':o['precision'],'recall':o['recall']},'C_tested':ctest(q)}
    if sel>1e-9:b=SEL[q];e['selection_gap_class']={'primary':b[0],'secondary':b[1],'observed':b[2],'interpretation':b[3]};tot['SEL:'+b[0]]+=sel
    if res>1e-9:b=RES[q];e['oracle_gap_class']={'primary':b[0],'secondary':b[1],'observed':b[2],'interpretation':b[3]};tot['RES:'+b[0]]+=res
    out.append(e)
E5=sum(r['e5_score'] for r in rows.values())/N;OR=sum(r['oracle_score'] for r in rows.values())/N
sg=sum(e['selection_gap_points'] for e in out);rg=sum(e['oracle_gap_points'] for e in out)
assert abs(E5-0.9428974979822438)<1e-12 and abs(OR-0.9578692493946731)<1e-12 and abs(sg-N*(OR-E5))<1e-9 and abs(rg-N*(1-OR))<1e-9
assert abs(sum(v for k,v in tot.items() if k.startswith('SEL'))-sg)<1e-9 and abs(sum(v for k,v in tot.items() if k.startswith('RES'))-rg)<1e-9
summ={'questions':N,'E5_mean':E5,'oracle_mean':OR,'total_lost_points':N*(1-E5),'selection_gap_points':sg,'selection_gap_mean':sg/N,'oracle_gap_points':rg,'oracle_gap_mean':rg/N,'target':0.96,'distance_to_target_mean':0.96-E5,'distance_to_target_points':N*(0.96-E5),
      'bucket_points':{k:round(v,6) for k,v in tot.items()},'bucket_mean_pp':{k:round(v/N*100,4) for k,v in tot.items()}}
json.dump({'summary':summ,'questions':out},open('WP3_BASELINE_59_LOSS_DECOMPOSITION.json','w'),indent=1,ensure_ascii=False)
with open('WP3_BASELINE_59_LOSS_DECOMPOSITION.csv','w',newline='') as fh:
    w=csv.writer(fh);w.writerow(['question_id','e5_official','oracle_official','selection_gap_points','oracle_gap_points','total_loss_points','selection_class','oracle_class','C_tested'])
    for e in out:w.writerow([e['question_id'],round(e['e5_official'],6),round(e['oracle_official'],6),round(e['selection_gap_points'],6),round(e['oracle_gap_points'],6),round(e['total_loss_points'],6),e.get('selection_gap_class',{}).get('primary',''),e.get('oracle_gap_class',{}).get('primary',''),e['C_tested']])
print(json.dumps(summ,indent=1));print('rows',len(out),'sum e5 pts',sum(e['e5_official'] for e in out),'sum oracle pts',sum(e['oracle_official'] for e in out))
