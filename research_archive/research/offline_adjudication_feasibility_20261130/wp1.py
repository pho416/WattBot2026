import sys,json,csv,collections,ast
sys.path.insert(0,'.')
from lib import *
R=base59.rows
def cs(x):
    if isinstance(x,str):
        try:x=ast.literal_eval(x)
        except Exception:return (x,)
    return tuple(sorted(x)) if isinstance(x,(list,tuple)) else (x,)
inv=[]
for q,r in R.items():
    c=r['candidates'];ans=[x['answer'] for x in c];cit=[cs(x['refs']) for x in c];da=set(ans);dc=set(cit)
    if len(da)==1 and len(dc)==1:cls='unanimous_answer_and_citations'
    elif len(da)==1:cls='citation_only_disagreement'
    else:cls='answer_level_disagreement'
    cons=r['consumed'];da_c=set(ans[:cons])
    inv.append({'question_id':q,'class_full5':cls,'class_consumed_prefix':('unanimous_or_citation_only' if len(da_c)==1 else 'answer_level_disagreement'),'answers':ans,'answer_counts':dict(collections.Counter(ans)),'distinct_citation_sets':len(dc),'has_blank_answer':'is_blank' in da,'blank_mixed_with_nonblank':'is_blank' in da and len(da)>1,
        'e5_official':round(r['e5_score'],4),'oracle_official':round(r['oracle_score'],4),'selection_gap_pts':round(r['oracle_score']-r['e5_score'],4),'e5_consumed':cons,'e5_selected_answer':ans[r['e5_selected_index']-1],
        'negative_control':(cls!='unanimous_answer_and_citations' and r['e5_score']>=1-1e-9),'e5_wins_but_imperfect':(cls!='unanimous_answer_and_citations' and r['e5_score']>=r['oracle_score']-1e-9)})
cnt=collections.Counter(x['class_full5'] for x in inv)
ans_lvl=[x for x in inv if x['class_full5']=='answer_level_disagreement']
# ---- cross-context A vs C
S2=json.load(open(P/'qwen_original_c_s2_20261130/S2_RESULTS.json'));S1=json.load(open(P/'qwen_original_c_s1_screen_20261130/S1_RESULTS.json'))['questions']
led=json.load(open(P/'qwen_original_c_s2_20261130/EXECUTION_LEDGER.json'))['entries']
def ledger_cits(e):
    cont=e['response']['choices'][0]['message']['content'];m=re.search(r'"ref_id"\s*:\s*(\[[^\]]*\]|"[^"]*")',cont);return cs(m.group(1).replace('"is_blank"','"is_blank"')) if m else ()
extra={}
for e in led[:4]:extra[e['question_id'],e['arm']]=(e['answer_value'],ledger_cits(e))
ac=[]
for q,v in S2['S1_completed']['per_question_S1'].items():
    if q in S2['questions']:
        sm=S2['questions'][q]['samples'];A_=[(r['answer'],cs(r['citations'])) for r in sm['A']];C_=[(r['answer'],cs(r['citations'])) for r in sm['C']];n=3
    else:
        if q in S1:a_,c_=S1[q]['A'],S1[q]['C'];A_=[(a_['answer'],cs(a_['citations']))];C_=[(c_['answer'],cs(c_['citations']))]
        else:A_=[extra[q,'A']];C_=[extra[q,'C']]
        n=1
    ansA={x[0] for x in A_};ansC={x[0] for x in C_};citA={x[1] for x in A_};citC={x[1] for x in C_}
    # S1 sample-level
    s1A,s1C=A_[0],C_[0]
    if ansA!=ansC:lvl='answer_level' ;
    elif citA!=citC:lvl='citation_level_only'
    else:lvl='none'
    blank=('is_blank' in ansA)!=('is_blank' in ansC)
    ac.append({'question_id':q,'n_samples_per_arm':n,'A_answers':[x[0] for x in A_],'C_answers':[x[0] for x in C_],'level':lvl,'abstention_vs_answer':blank,'S1_sample_answers_differ':s1A[0]!=s1C[0],'S1_citations_differ':s1A[1]!=s1C[1],
       'class':('REPLICATED_SUBSTANTIVE' if q in('q029','q009','q252','q025') else ('NOISE_generation_rounding_string' if lvl=='answer_level' else 'S1_ONLY_CITATION_DIFFERENCE_unreplicated') if lvl!='none' else 'agree'),'A_citation_sets':[list(x) for x in citA],'C_citation_sets':[list(x) for x in citC]})
res={'within_A':{'counts_full5':dict(cnt),'answer_level_questions':[x['question_id'] for x in ans_lvl],'citation_only_questions':[x['question_id'] for x in inv if x['class_full5']=='citation_only_disagreement'],
     'negative_controls_answer_level_E5_perfect':[x['question_id'] for x in ans_lvl if x['negative_control']],'answer_level_E5_wins_or_ties_oracle':[x['question_id'] for x in ans_lvl if x['e5_wins_but_imperfect'] or x['negative_control']],
     'rows':inv},'A_vs_C':{'rows':ac,'counts':dict(collections.Counter((x['level'],x['class']) for x in ac).items().__iter__().__class__ and collections.Counter(f"{x['level']}|{x['class']}" for x in ac))}}
json.dump(res,open('WP1_DISAGREEMENT_INVENTORY.json','w'),indent=1,ensure_ascii=False,default=str)
with open('WP1_DISAGREEMENT_INVENTORY.csv','w',newline='') as fh:
    w=csv.writer(fh);w.writerow(['section','question_id','class','answers_or_A_vs_C','e5_official','oracle_official','negative_control_or_class'])
    for x in inv:w.writerow(['within_A_pool',x['question_id'],x['class_full5'],json.dumps(x['answer_counts']),x['e5_official'],x['oracle_official'],x['negative_control']])
    for x in ac:w.writerow(['A_vs_C',x['question_id'],x['level'],f"A={x['A_answers']} C={x['C_answers']}",'','',x['class']])
if __name__=='__main__':
    print(dict(cnt));print('answer-level',[(x['question_id'],x['e5_official'],x['oracle_official'],x['answer_counts']) for x in ans_lvl]);print('citation-only',res['within_A']['citation_only_questions'])
    print('neg ctrl',res['within_A']['negative_controls_answer_level_E5_perfect'])
    for x in ac:
        if x['level']!='none':print(x['question_id'],x['level'],x['class'],x['A_answers'],x['C_answers'],'blank' if x['abstention_vs_answer'] else '')
    print(collections.Counter(f"{x['level']}" for x in ac))
