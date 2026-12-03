"""Read-only reconstruction of frozen CP + exact adaptive E5 (policy A0) and prefix-joint oracle on the 59 exposed questions."""
import sys,json,collections
from pathlib import Path
R=Path(__file__).resolve().parents[3];sys.path.insert(0,str(R));import Score as sc
P=R/'outputs/research'
D=json.load(open(P/'cp_full60_stability_prep_20261128/STABILITY_59_F1_RESULTS.json'));G=json.load(open(P/'cp_offline_review_20261128/gold_exposed_60.json'));Q=D['questions']
assert len(Q)==59 and all(len(q['samples'])==5 for q in Q) and 'q057' not in {q['question_id'] for q in Q}
val=lambda s:s['parsed']['answer_value']
def choose(ss):
    used=[];win=None
    for s in ss:
        used.append(s);c=collections.Counter(map(val,used))
        if max(c.values())>=3:
            v=c.most_common(1)[0][0];win=next(x for x in used if val(x)==v);break
    if win is None:win=used[0]
    return win,len(used)
def met(s,g):
    b=sc.row_bits(g,{'answer_value':val(s),'answer_unit':g['answer_unit'],'ref_id':s['parsed']['ref_id']});p,r,f=sc.ref_prf(g['ref_id'],s['parsed']['ref_id'])
    return {'answer':float(b['val']),'na':float(b['na']),'precision':p,'recall':r,'f1':f,'score':.75*b['val']+.2*f+.05*b['na'],'abstained':bool(s.get('abstained'))}
rows={}
for q in Q:
    qid=q['question_id'];ss=q['samples'];g=G[qid];ms=[met(s,g) for s in ss];assert all(abs(m['score']-s['official_score'])<1e-9 for m,s in zip(ms,ss))
    sel,k=choose(ss);si=next(i for i,s in enumerate(ss) if s is sel);pi=max(range(k),key=lambda i:ms[i]['score'])
    rows[qid]={'e5_selected_index':si+1,'consumed':k,'e5_score':ms[si]['score'],'oracle_score':ms[pi]['score'],'oracle_index':pi+1,'candidates':[{'i':i+1,**ms[i],'answer_bit':ms[i]['answer'],'answer':val(s),'refs':s['parsed']['ref_id']} for i,s in enumerate(ss)],'gold_answer':g['answer_value'],'gold_refs':g['ref_id'],'question':g['question'],'answer_unit':g['answer_unit'],'gold_is_NA':sc.is_blank(g['answer_value']),
               'vote_counts_consumed':dict(collections.Counter(val(s) for s in ss[:k])),'stop_reason':'3-vote early stop' if k<5 or max(collections.Counter(val(s) for s in ss).values())>=3 and k<=5 and max(collections.Counter(val(s) for s in ss[:k]).values())>=3 else 'no 3-vote by 5: first-response fallback'}
E5=sum(r['e5_score'] for r in rows.values())/59;OR=sum(r['oracle_score'] for r in rows.values())/59
if __name__=='__main__':
    print('E5',E5,'oracle',OR,'sel gap pts',59*(OR-E5),'resid pts',59*(1-OR),'lost pts',59*(1-E5))
    for qid,r in rows.items():
        if r['e5_score']<1-1e-9 or r['oracle_score']<1-1e-9:
            print(qid,'E5 %.3f OR %.3f k=%d sel=%d'%(r['e5_score'],r['oracle_score'],r['consumed'],r['e5_selected_index']),'gold',str(r['gold_answer'])[:25],str(r['gold_refs'])[:40],'|',[(str(c['answer'])[:14],round(c['score'],2),c['refs'] if isinstance(c['refs'],str) else c['refs']) for c in r['candidates']])
