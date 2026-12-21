"""WP5: one revised diagnostic request D per eligible context.
Unit = seed block + its KVault-authenticated parent paragraph (sentence node -> parent_id paragraph node, both emitted
as intact wire blocks). Placement: all seed blocks first (original order, so operand-operand adjacency equals B),
then the authenticated parents in a tail directly after the seeds, then everything else unchanged. Seed selection is
fixed (same seeds as the earlier A/B/C); no scores are used to choose anything here."""
import sys,gzip,json,collections,copy
sys.path[:0]=['.','outputs/research/hierarchical_localization_20261130','outputs/research/hierarchical_group_promotion_20261130']
import builder as B
from builder import _parse_main,digest,_Closed,_segments
from map_nodes import frozen,map_context
D='outputs/research/hierarchical_localization_20261130/'
CTX={'q029':[3,60,99],'q004':[1,39],'q025':[15],'q052':[10]}     # seeds reused from the existing A/B/C contexts (1-based)
def auth_parents(res,seeds):
    byn={r['node_id']:r['occ'] for r in res if r['status']=='exact_text_unique_node'}
    out={}
    for s in seeds:
        r=res[s-1]
        if r['status']=='exact_text_unique_node' and r['kind']=='sentence' and r['parent_id'] in byn: out[s]=byn[r['parent_id']]
    return out
def build_D(request,seeds0,parents0):
    msg=request['messages'][1]['content']; a,b,c,pre,bl,gp=_parse_main(msg); n=len(bl)
    seeds=sorted(s-1 for s in seeds0); par=sorted({p-1 for p in parents0}-set(seeds))
    order=seeds+par+[i for i in range(n) if i not in set(seeds)|set(par)]
    new=msg[:a]+pre+''.join(bl[i]+gp[j] for j,i in enumerate(order))+msg[b:]
    B._check(msg,new,order,set(seeds+par),(a,b,c),bl,gp)
    out=copy.deepcopy(dict(request)); out['messages'][1]['content']=new; return out,order,bl
def metrics(bl,order,seeds,parents):
    pos={i:j for j,i in enumerate(order)}; mv,lens=B.movement(bl,order)
    ts={};acc=0
    for i in order: ts[i]=acc;acc+=lens[i]
    return {'seed_parent':[{'seed':s,'parent':p,'token_gap':abs(ts[s-1]-ts[p-1]),'block_gap':abs(pos[s-1]-pos[p-1])} for s,p in parents.items()],
            'operand_operand':[{'a':x,'b':y,'token_gap':abs(ts[x-1]-ts[y-1]),'block_gap':abs(pos[x-1]-pos[y-1])} for k,x in enumerate(seeds) for y in seeds[k+1:]],
            'D_token_proxy':sum(lens[i]*mv[i] for i in range(len(bl)))/sum(lens)**2,'seed_positions':{s:pos[s-1]+1 for s in seeds},'parent_positions':{p:pos[p-1]+1 for p in parents.values()}}
if __name__=='__main__':
    fr=frozen(); out=[]; recs=[]
    for q,seeds in CTX.items():
        req=fr[q]['request']; bl0,nodes,res=map_context(req); par=auth_parents(res,seeds)
        wl=B.wire_literal_relations(bl0)
        agree=all(wl[s-1]['parents']==[p-1] for s,p in par.items())
        arms={}
        arms['B'],_=B.build_arm(req,[s-1 for s in seeds],contextualize=False)
        arms['C'],_=B.build_arm(req,[s-1 for s in seeds],contextualize=True)
        if par: arms['D'],order,bl=build_D(req,seeds,par.values())
        rec={'question_id':q,'seeds':seeds,'authenticated_parents':par,'authenticated_equals_wire_literal':agree,
             'seed_nodes':{s:res[s-1].get('node_id') for s in seeds},'eligible_for_D':bool(par)}
        for k,body in arms.items():
            a,b,c,pre,bls,gp=_parse_main(body['messages'][1]['content']); o=B.occurrence_order(bl0,bls)
            rec[k]={'canonical_sha256':digest(body),**metrics(bl0,o,seeds,par)}
        if par:
            rec['D_equals_B']=rec['D']['canonical_sha256']==rec['B']['canonical_sha256']; rec['D_equals_C']=rec['D']['canonical_sha256']==rec['C']['canonical_sha256']
            out.append({'question_id':q,'arm':'D','canonical_sha256':digest(arms['D']),'request':arms['D']})
        else: rec['note']='no authenticated sentence->paragraph parent among seeds: D undefined (B==C by atomicity)'
        recs.append(rec)
    with gzip.open(D+'REVISED_D_REQUESTS.jsonl.gz','wt') as f:
        for x in out: f.write(json.dumps(x,ensure_ascii=False)+'\n')
    json.dump(recs,open(D+'REVISED_D_METRICS.json','w'),indent=1)
    for r in recs:
        print(r['question_id'],'auth parents',r['authenticated_parents'],'agree',r['authenticated_equals_wire_literal'],'D=B',r.get('D_equals_B'),'D=C',r.get('D_equals_C'))
        for k in 'BCD':
            if k in r: print('  ',k,'seed-parent',[(x['seed'],x['parent'],x['token_gap']) for x in r[k]['seed_parent']],'operand-operand',[(x['a'],x['b'],x['token_gap']) for x in r[k]['operand_operand']],'D',round(r[k]['D_token_proxy'],4))
