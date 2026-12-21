"""Unified unit table: reused short-block scores + new fine scores, with whole-block scores and node mapping."""
import sys,json,re,collections
sys.path[:0]=['.','outputs/research/hierarchical_localization_20261130','outputs/research/hierarchical_group_promotion_20261130']
from map_nodes import frozen,map_context,B,_parse_main
from inventory import whole_scores
D='outputs/research/hierarchical_localization_20261130/'
sig=json.load(open('outputs/research/qwen_continuous_signal_audit_20261129/CONTINUOUS_SIGNAL_RESULTS.json'))['contexts']
def load(qs):
    fr=frozen(); ws=whole_scores(); fine={}
    for f in ('FINE_SCORES.jsonl','FINE_SCORES_q052.jsonl'):
        for l in open(D+f):
            r=json.loads(l)
            if r['status']=='ok': fine[(r['qid'],r['id'])]=r
    inv={}
    for f in ('INVENTORY_FROZEN.jsonl','INVENTORY_FROZEN_q052.jsonl'):
        for l in open(D+f):
            x=json.loads(l); inv[(x['qid'],x['id'])]=x
    out={}
    for q in qs:
        bl,nodes,res=map_context(fr[q]['request']); roles={}
        for r in sig[q]['full_ranking']:
            rs=[x['role'] for x in r['matched_prior_roles']]
            if r['existing_annotation'] or rs: roles[r['original_position']]={'ann':r['existing_annotation'],'role':rs}
        units=[]
        for r in res:                               # blocks (whole) -- U1 are sentence-level units too
            i=r['occ']-1; s=ws[q][i]['score']
            units.append({'level':'block','kind':r.get('kind') or ('table' if r.get('table_grid') else 'unresolved'),'occ':r['occ'],'node':r.get('node_id'),
                          'parent':r.get('parent_id'),'score':s,'text':B._norm_body(bl[i])[1],'chars':len(bl[i]),'role':roles.get(r['occ'])})
        for (qq,uid),sc in fine.items():
            if qq!=q: continue
            x=inv[(qq,uid)]
            units.append({'level':x['unit'],'kind':x['unit'],'occ':x['parent_occ'],'node':uid,'parent':x['parent_node'],'score':sc['score'],'text':x['text'],'chars':len(x['text']),'role':None})
        out[q]=units
    return out
