import json,glob,collections
R='../'
inv=json.load(open(R+'original_c_multiview_derivation_20261130/wp1/ORIGINAL_C_59_INVENTORY.json'))['questions']
scr=set(json.load(open(R+'original_c_multiview_derivation_20261130/wp4/SCREEN_COHORT.json'))['selected_ids'])
c=collections.Counter(); 
for f in glob.glob('NEW_SCORES_w*.jsonl'):
    for l in open(f):
        z=json.loads(l); c[z['qid']]+=z['status']=='ok'
done=[q for q,r in inv.items() if r['status']=='unresolved_missing_scores' and c[q]>=r['n_qwen_scores_missing']]
need=sum(r['n_qwen_scores_missing'] for q,r in inv.items() if q in scr and r['status']=='unresolved_missing_scores')
got=sum(c[q] for q in scr)
print('new scores',sum(c.values()),'screening',got,'/',need,'complete questions',len(done),'screen complete',len([q for q in done if q in scr]),'/19')
