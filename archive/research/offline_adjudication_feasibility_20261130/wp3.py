import sys,json,csv,ast
sys.path.insert(0,'.')
from lib import *
import runpy
cs=runpy.run_path('wp1.py')['cs'];R=base59.rows
Q=['q086','q138','q150','q156','q171','q190','q252','q025']          # 7 residual-oracle questions + selection-gap q025,q156,q190 => 8 UNIQUE questions
def goldrefs(q):
    g=R[q]['gold_refs'];g=ast.literal_eval(g) if isinstance(g,str) and g.startswith('[') else g;return g if isinstance(g,list) else [g]
def supports(q,doc,ans):
    ba=blocks(A[q]);bl=[b for b in ba if tag(b)==doc]
    nums=re.findall(r'\d[\d,]*(?:\.\d+)?',str(ans));t=re.sub(r'\s+','',' '.join(bl)).lower()
    if nums and all(len(n.replace(',','').replace('.',''))<=1 for n in nums):return None   # trivial one-digit answer: test uninformative
    return all(re.sub(r'\s+','',n).lower() in t for n in nums) if nums else re.sub(r'\s+','',str(ans)).lower() in t
rows=[];tot={}
for q in Q:
    r=R[q];g=set(goldrefs(q));sel=r['candidates'][r['e5_selected_index']-1];orc=r['candidates'][r['oracle_index']-1]
    ba=blocks(A[q]);present={d for d in g if any(tag(b)==d for b in ba)}
    sel_pts=r['oracle_score']-r['e5_score'];res_pts=1-r['oracle_score'];oc=set(cs(orc['refs']))
    FP=sorted(oc-g);FN=sorted(g-oc);items=[]
    n=len(FP)+len(FN)
    for d in FP:
        if q=='q025':typ='extra_competing_scope_citation'     # verified verbatim: Wu says 30% of cumulative renewable *capacity*; question asks share of PPAs purchased
        else:typ='extra_redundant_or_unsupported_citation'
        items.append({'doc':d,'type':typ,'doc_contains_answer_value':supports(q,d,orc['answer']),'points':res_pts/n if n else 0})
    for d in FN:items.append({'doc':d,'type':'missing_citation_present_in_cp' if d in present else 'missing_citation_absent_from_cp','points':res_pts/n if n else 0})
    if sel_pts>1e-9:items.append({'doc':None,'type':'selection_voting_only','points':sel_pts,'detail':'E5 selected sample %d (F1 %.2f); saved candidate %d has F1 %.2f with the same-or-scorer-correct answer'%(r['e5_selected_index'],sel['f1'],orc['i'],orc['f1'])})
    for it in items:tot[it['type']]=tot.get(it['type'],0)+it['points']
    rows.append({'question_id':q,'e5_official':round(r['e5_score'],4),'oracle_official':round(r['oracle_score'],4),'loss_total_pts':round(1-r['e5_score'],4),'selection_pts':round(sel_pts,4),'residual_pts':round(res_pts,4),
      'e5_selected_cited':list(cs(sel['refs'])),'e5_precision':round(sel['precision'],3),'e5_recall':round(sel['recall'],3),'e5_f1':round(sel['f1'],3),'oracle_cited':sorted(oc),'oracle_f1':round(orc['f1'],3),'gold_cited':sorted(g),'gold_docs_present_in_CP':sorted(present),'items':[{**i,'points':round(i['points'],4)} for i in items]})
total=sum(1-R[x['question_id']]['e5_score'] for x in rows)
assert abs(total-sum(tot.values()))<1e-9,(total,tot)
selpts=tot.get('selection_voting_only',0);absent=tot.get('missing_citation_absent_from_cp',0)
tiers={'A_selection_among_saved_candidates':round(selpts,4),'B_theoretically_recoverable_under_frozen_CP (all except absent_from_CP)':round(total-absent,4),'C_hard_retrieval_ceiling (gold co-reference absent from CP)':round(absent,4),
       'D_FP_items_whose_cited_doc_lacks_the_answer_value (identifiable without gold)':round(sum(i['points'] for x in rows for i in x['items'] if i['type']=='extra_redundant_or_unsupported_citation' and i.get('doc_contains_answer_value') is False),4),
       'E_FP_items_whose_doc_contains_the_answer_value (redundant or competing, not separable by text)':round(sum(i['points'] for x in rows for i in x['items'] if i['type'].startswith('extra_') and i.get('doc_contains_answer_value') is True),4),
       'F_FP_items_with_uninformative_value_test (q086 answer is 0)':round(sum(i['points'] for x in rows for i in x['items'] if i['type'].startswith('extra_') and i.get('doc_contains_answer_value') is None),4)}
out={'note':'8 unique questions, not 10: q156 and q190 appear in both the residual-oracle list and the selection-gap list (each carries both components). Sum is 0.819 points.','total_points':round(total,4),'bucket_points':{k:round(v,4) for k,v in tot.items()},'recoverability':tiers,'questions':rows,
     'attribution_rule':'selection part (oracle-E5) = selection_voting_only; residual part split equally across the false-positive and false-negative documents of the oracle candidate'}
json.dump(out,open('WP3_CITATION_LOSS_10Q.json','w'),indent=1)
with open('WP3_CITATION_LOSS_10Q.csv','w',newline='') as fh:
    w=csv.writer(fh);w.writerow(['question_id','e5_official','oracle_official','e5_P','e5_R','e5_F1','e5_cited','gold_cited','bucket','doc','points'])
    for x in rows:
        for i in x['items']:w.writerow([x['question_id'],x['e5_official'],x['oracle_official'],x['e5_precision'],x['e5_recall'],x['e5_f1'],'|'.join(x['e5_selected_cited']),'|'.join(x['gold_cited']),i['type'],i['doc'] or '',i['points']])
print(json.dumps({k:out[k] for k in('total_points','bucket_points','recoverability')},indent=1))
for x in rows:print(x['question_id'],x['e5_official'],x['oracle_official'],'E5 P/R/F1',x['e5_precision'],x['e5_recall'],x['e5_f1'],x['e5_selected_cited'],'gold',x['gold_cited'],[(i['type'][:22],i['doc'],i['points'],i.get('doc_contains_answer_value')) for i in x['items']])
