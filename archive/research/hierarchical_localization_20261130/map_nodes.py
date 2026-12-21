"""WP1: exact wire-block -> Kohaku node mapping (text equality, same document) with authenticated ancestry."""
import sys,gzip,json,re,collections
sys.path[:0]=['outputs/research/hierarchical_localization_20261130','outputs/research/hierarchical_group_promotion_20261130','.']
import kv_nodes, builder as B
from builder import _parse_main,_norm_body
def frozen():
    fr={}
    for l in gzip.open('outputs/research/cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt'):
        r=json.loads(l);fr[r['question_id']]=r
    return fr
def map_context(req):
    bl=_parse_main(req['messages'][1]['content'])[4]
    docs=sorted({_norm_body(b)[0] for b in bl}); nodes=kv_nodes.load(docs)
    idx=collections.defaultdict(list)
    for k,n in nodes.items():
        t=n.get('text')
        if t: idx[re.sub(r'\s+',' ',t.strip())].append(k)
    res=[]
    for i,b in enumerate(bl):
        r,t=_norm_body(b); m=[k for k in idx.get(t,[]) if k.startswith(r+':')]
        if len(m)==1:
            n=nodes[m[0]]; res.append({'occ':i+1,'status':'exact_text_unique_node','node_id':m[0],'kind':n['kind'],'parent_id':n.get('parent_id'),'page':n['metadata'].get('page'),'source_sha256':n['metadata'].get('source_sha256')})
        elif len(m)>1: res.append({'occ':i+1,'status':'ambiguous_nodes','candidates':m})
        else: res.append({'occ':i+1,'status':'unresolved','table_grid':B.TABLE_MARK in b})
    return bl,nodes,res
if __name__=='__main__':
    fr=frozen(); seeds={'q029':[3,4,60,61,99],'q004':[1,2,39,38,34,31],'q025':[1,2,15,16],'q052':[10,6,24,5]}
    out={}
    for q,ss in seeds.items():
        bl,nodes,res=map_context(fr[q]['request']); out[q]=res
        byn={r['node_id']:r['occ'] for r in res if r['status']=='exact_text_unique_node'}
        print('##',q)
        for s in ss:
            r=res[s-1]; par=r.get('parent_id'); 
            print(' ',s,r['status'],r.get('node_id'),r.get('kind'),'parent',par,'parent_in_wire',byn.get(par),'| wire-literal parent',B.wire_literal_relations(bl)[s-1]['parents'])
    json.dump(out,open('outputs/research/hierarchical_localization_20261130/BLOCK_NODE_MAP_target4.json','w'))
