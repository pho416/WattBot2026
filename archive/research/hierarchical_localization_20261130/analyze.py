"""WP3/WP4: fine vs whole discrimination + vertical-context vs incidental share. Development diagnostics only."""
import sys,re,json,collections
sys.path.insert(0,'outputs/research/hierarchical_localization_20261130')
from units import load,D
Q=['q029','q004','q025','q052']; U=load(Q)
# Unit-level development labels. Block-level labels come from the existing role store; sub-block labels below are
# manual diagnostic labels derived from the SAME stored annotation notes (gold-assisted; never used for selection).
SUB={ # (qid, level, regex on text, must-not-match) -> role
 'q029':[('O','U3_table_row',r'\|U\.S\. Average\|'),('Q','U2_sentence',r'off-site scope-2 WUE at time t as')],
 'q004':[('O','U2_sentence',r'^Model Hardware Power \(W\) Hours kWh')],
 'q025':[('O','block',r'almost 30% of all PPAs purchased by corporations worldwide')], 'q052':[]}
def lab(q,u):
    if u['level']=='block' and u['role'] and u['role']['role']: return u['role']['role'][0]
    for r,lv,pat in SUB[q]:
        if u['level']==lv and re.search(pat,u['text']): return r
    return None
res={}
for q in Q:
    us=U[q]; fine=[u for u in us if u['level']!='block' or u['kind']=='sentence']
    whole=[u for u in us if u['level']=='block']
    def rank(pool,u): return 1+sum(v['score']>u['score'] for v in pool)
    rows=[]
    for u in us:
        r=lab(q,u)
        if r: rows.append({'role':r,'level':u['level'],'kind':u['kind'],'occ':u['occ'],'node':u['node'],'score':round(u['score'],3),
                           'whole_rank_in_%d_blocks'%len(whole):rank(whole,u) if u['level']=='block' else None,
                           'fine_rank_in_%d_units'%len(fine):rank(fine,u) if u in fine else None,'text':u['text'][:100]})
    # pairwise ordering O/S vs C/H in each pool
    def pairs(pool):
        pos=[u for u in pool if lab(q,u) in('O','S')]; neg=[u for u in pool if lab(q,u) in('C','H')]
        n=len(pos)*len(neg); ok=sum(p['score']>c['score'] for p in pos for c in neg); return {'pos':len(pos),'neg':len(neg),'ordered_correctly':ok,'pairs':n}
    # parent incidental share (vertical context): sentences of each seed-parent paragraph, all scored
    par={}
    sents=collections.defaultdict(list)
    for u in us:
        if u['level']=='U2_sentence': sents[u['parent']].append(u)
        elif u['level']=='block' and u['kind']=='sentence': sents[u['parent']].append(u)
    for pn,ss in sents.items():
        pb=[b for b in whole if b['node']==pn]
        if not pb: continue
        pos=[s for s in ss if s['score']>0]; tot=sum(s['chars'] for s in ss) or 1
        par[pn]={'parent_occ':pb[0]['occ'],'parent_block_score':round(pb[0]['score'],3),'n_sentences':len(ss),'n_positive':len(pos),'positive_char_share':round(sum(s['chars'] for s in pos)/tot,3),'best_sentence':round(max(s['score'] for s in ss),3)}
    res[q]={'labelled_units':sorted(rows,key=lambda r:-r['score']),'pairwise_whole_blocks':pairs(whole),'pairwise_fine_units':pairs(fine),
            'parent_paragraphs':{k:v for k,v in par.items() if v['parent_occ'] in {'q029':[4,61],'q004':[2,39],'q025':[2,16],'q052':[6]}[q]},
            'n_whole':len(whole),'n_fine':len(fine),'n_fine_new':sum(u['level']!='block' for u in us),'positive_fine':sum(u['score']>0 for u in fine),'positive_whole':sum(u['score']>0 for u in whole)}
json.dump(res,open(D+'FINE_VS_WHOLE_ANALYSIS.json','w'),indent=1,ensure_ascii=False)
for q,r in res.items():
    print('\n##',q,{k:r[k] for k in('n_whole','n_fine','n_fine_new','positive_whole','positive_fine')},'whole pairs',r['pairwise_whole_blocks'],'fine pairs',r['pairwise_fine_units'])
    for x in r['labelled_units']: print('  ',x['role'],x['level'],x['occ'],x['score'],[v for k,v in x.items() if 'rank' in k],repr(x['text'][:70]))
    for k,v in r['parent_paragraphs'].items(): print('   parent',k,v)
