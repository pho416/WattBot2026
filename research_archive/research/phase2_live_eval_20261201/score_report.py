"""Official scoring (Score.py row_bits/ref_prf, weights .75/.20/.05) + verifier accounting + verifier-off counterfactual. Gold used only here."""
import json,csv,sys,re,collections
sys.path.insert(0,'.')
import Score as sc
from repro.stage17.submit_pipeline import parse_ref_id_list
O='outputs/research/phase2_live_eval_20261201/'
gold={r['id']:r for r in csv.DictReader(open('data/raw/train_QA.csv',encoding='utf-8-sig'))}
coh=json.load(open(O+'COHORT_FROZEN.json')); ids=set(coh['ids'])
recs={}
for l in open(O+'run/mock_predictions.jsonl'):
    r=json.loads(l); recs[r['question_id']]=r
def score(q,v,refs):
    g=gold[q]; rl=list(refs); r='is_blank' if not rl else json.dumps(rl)
    b=sc.row_bits(g,{'answer_value':v,'answer_unit':g.get('answer_unit') or '','ref_id':r}); _,_,f1=sc.ref_prf(g['ref_id'],r)
    return round(0.75*float(b['val'])+0.20*float(f1)+0.05*float(b.get('na',0)),4),bool(b['val']),float(f1)
def qtype(q):
    g=gold[q]; v=g['answer_value'].strip().lower(); u=g['answer_unit'].strip().lower()
    if v=='is_blank': return 'NA'
    if v in('0','1') and u=='is_blank': return 'boolean'
    try: float(v.replace(',','')); return 'numeric'
    except ValueError: pass
    return 'range' if v.startswith('[') else 'categorical'
rows=[]
for q,r in recs.items():
    p=r['prediction']; refs=parse_ref_id_list(p.get('ref_id')); s,ok,f1=score(q,p.get('answer_value'),refs)
    v=r.get('verifier') or {}
    row={'qid':q,'in_cohort':q in ids,'score':s,'val':ok,'f1':f1,'type':qtype(q),'answer':p.get('answer_value'),'gold':gold[q]['answer_value'],'verifier':v.get('status'),'decision':v.get('decision'),'exposure':coh['exposure'].get(q)}
    if v.get('applied'):   # counterfactual: verifier-off = original selected raw -> (Layer 2 not replayable offline); score the original selected answer with its own citations
        o=json.loads(v['original_raw']); orefs=parse_ref_id_list(o.get('ref_id')); os_,ook,of1=score(q,o.get('answer_value'),orefs)
        row.update(off_answer=o.get('answer_value'),off_refs=orefs,off_score=os_,delta=round(s-os_,4),on_refs=refs)
    row['layer2']=(r.get('layer2') or {}).get('status'); row['sample_count']=r['sample_count']; row['e5']=r['selection'].get('decision')
    rows.append(row)
json.dump(rows,open(O+'PHASE2_RESULTS.json','w'),indent=1,default=str)
def agg(rs,label):
    if not rs: return
    n=len(rs); print(f"{label}: n={n} mean={sum(r['score'] for r in rs)/n:.4f} acc={sum(r['val'] for r in rs)/n:.4f} citF1={sum(r['f1'] for r in rs)/n:.4f} perfect={sum(r['score']>=0.9999 for r in rs)}")
coh_rows=[r for r in rows if r['in_cohort']]
agg(coh_rows,'COHORT60'); agg([r for r in coh_rows if r['exposure'].startswith('audit')],'  audit-touched-only(26)'); agg([r for r in coh_rows if not r['exposure'].startswith('audit')],'  exposed-once(34)')
for t in sorted({r['type'] for r in coh_rows}): agg([r for r in coh_rows if r['type']==t],f'  type {t}')
print('verifier (cohort):',dict(collections.Counter(r['verifier'] for r in coh_rows)))
for r in rows:
    if r['verifier'] not in('keep',None): print('  ',r['qid'],r['in_cohort'],r['verifier'],r.get('off_answer'),'->',r['answer'],'gold',r['gold'],'off',r.get('off_score'),'on',r['score'])
print('failures (<1):',[(r['qid'],r['score'],r['answer'],r['gold']) for r in coh_rows if r['score']<0.9999])
