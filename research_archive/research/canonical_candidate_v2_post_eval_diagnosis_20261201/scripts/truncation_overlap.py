import json,gzip,re,csv,collections,statistics as st,sys
sys.path.insert(0,'.')
R='outputs/research/'; OUT=R+'canonical_candidate_v2_post_eval_diagnosis_20261201/'
G=R+'stage17_finalization/stage17_20261126/gate3_ind_val_60q/'
gold={r['id']:r for r in csv.DictReader(open('data/raw/train_QA.csv',encoding='utf-8-sig'))}
L=json.load(open(G+'ledger_validate.json'))['entries']
hist_trunc={e['question_id'] for e in L if e['arm_id']=='unified_stage17_planner' and e['completion_tokens']==256}
hist_ct={e['question_id']:e['completion_tokens'] for e in L if e['arm_id']=='unified_stage17_planner'}
D=json.load(open(OUT+'REPRESENTATIVE_ORACLE_RESULTS.json')); 
comp=json.load(open(OUT+'COMPONENT_ISOLATION_RESULTS.json'))
pl={r['qid']:r for r in comp['planner']['rows']}
fresh_trunc={q for q,r in pl.items() if r['p0_finish_reason']=='length'}
# score info
fin={r['qid']:r for r in D['R1']['rows']}
lin={x['qid']:x for x in json.load(open(R+'authoritative_pipeline_lineage_20261201/REQUEST_LINEAGE_59Q.json'))['rows']}
# gold-ref recall in context: fresh (receipt visible refs) vs historical pinned request text
P=R+'cp_full60_stability_prep_20261128/'; histvis={}
for l in gzip.open(P+'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt'):
    z=json.loads(l); histvis[z['question_id']]=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)',z['request']['messages'][1]['content']))
freshvis={}
import glob
for d in ['canonical_candidate_v2_59q_dev_20261201','canonical_candidate_v2_5q_smoke_20261201','canonical_candidate_v2_wiring_and_q334_20261201']:
    for l in open(R+d+'/mock_predictions.jsonl'):
        r=json.loads(l); freshvis[r['question_id']]=set(r['receipt']['visible_ref_ids'])
import ast
def grefs(q):
    g=gold[q]['ref_id']; 
    try: return set(ast.literal_eval(g))
    except Exception: return set()
qs=sorted(lin)
rows=[]
for q in qs:
    gr=grefs(q); 
    rec=lambda vis: (len(gr&vis)/len(gr)) if gr else None
    rows.append({'qid':q,'hist_trunc':q in hist_trunc,'fresh_trunc':q in fresh_trunc,'hist_p0_completion_tokens':hist_ct.get(q),'fresh_repair_source':pl[q]['repair_source'],'hist_repair_source':pl[q]['hist_repair_source'],
      'gold_ref_recall_ctx_hist':rec(histvis[q]),'gold_ref_recall_ctx_fresh':rec(freshvis[q]),'ctx_parity':fin[q] is not None and None,'hist_score':lin[q]['selected_official_score'],'fresh_score':fin[q]['final_score'],'delta':round(fin[q]['final_score']-lin[q]['selected_official_score'],4)})
cells={'both':[r for r in rows if r['hist_trunc'] and r['fresh_trunc']],'only_historical':[r for r in rows if r['hist_trunc'] and not r['fresh_trunc']],'only_fresh':[r for r in rows if r['fresh_trunc'] and not r['hist_trunc']],'neither':[r for r in rows if not r['hist_trunc'] and not r['fresh_trunc']]}
def mean(xs): xs=[x for x in xs if x is not None]; return round(st.mean(xs),4) if xs else None
summ={}
for k,v in cells.items():
    summ[k]={'n':len(v),'qids':[r['qid'] for r in v],'mean_hist_score':mean(r['hist_score'] for r in v),'mean_fresh_score':mean(r['fresh_score'] for r in v),'mean_delta':mean(r['delta'] for r in v),'mean_gold_ref_recall_ctx_hist':mean(r['gold_ref_recall_ctx_hist'] for r in v),'mean_gold_ref_recall_ctx_fresh':mean(r['gold_ref_recall_ctx_fresh'] for r in v),
      'losses(<-0.0005)':[r['qid'] for r in v if r['delta']<-5e-4],'wins(>0.0005)':[r['qid'] for r in v if r['delta']>5e-4]}
from math import comb
n=len(rows); a=len(cells['both']);b=len(cells['only_historical']);c=len(cells['only_fresh']);d=len(cells['neither'])
# Fisher exact 2x2 one-sided (association) 
def fisher(a,b,c,d):
    n=a+b+c+d;r1=a+b;c1=a+c;tot=comb(n,r1); p=0
    for x in range(max(0,r1+c1-n),min(r1,c1)+1):
        pr=comb(c1,x)*comb(n-c1,r1-x)/tot
        if x>=a: p+=pr
    return round(p,4)
res={'n':n,'historical_truncated':len(hist_trunc&set(qs)),'fresh_truncated':len(fresh_trunc),'cells':summ,'fisher_one_sided_association_p':fisher(a,b,c,d),'expected_both_if_independent':round(len(hist_trunc&set(qs))*len(fresh_trunc)/n,2),
     'hist_completion_tokens_nontruncated_max':max(v for q,v in hist_ct.items() if q not in hist_trunc),'rows':rows}
# downstream: truncated-fresh questions: evidence loss vs hist and score
tf=[r for r in rows if r['fresh_trunc']]; nf=[r for r in rows if not r['fresh_trunc']]
res['fresh_truncated_vs_not']={'n_trunc':len(tf),'mean_delta_trunc':mean(r['delta'] for r in tf),'mean_delta_not':mean(r['delta'] for r in nf),'mean_recall_loss_trunc':mean((r['gold_ref_recall_ctx_hist']-r['gold_ref_recall_ctx_fresh']) if r['gold_ref_recall_ctx_hist'] is not None else None for r in tf),'mean_recall_loss_not':mean((r['gold_ref_recall_ctx_hist']-r['gold_ref_recall_ctx_fresh']) if r['gold_ref_recall_ctx_hist'] is not None else None for r in nf)}
json.dump(res,open(OUT+'TRUNCATION_OVERLAP.json','w'),indent=1)
print({k:v for k,v in res.items() if k not in('rows','cells')}); [print(k,{a:b for a,b in v.items() if a!='qids'}) for k,v in summ.items()]
print('qids',{k:v['qids'] for k,v in summ.items() if k!='neither'})
