"""WP2 predeclared candidate inventory (frozen BEFORE any new scoring).

Rules (fixed, gold-free except the explicitly labelled annotation inclusion):
 U1 existing short emitted blocks (wire blocks mapped to Kohaku *sentence* nodes): reuse the cached
    whole-block Qwen score; it IS the sentence-unit score (the unit text == the emitted block). Not rescored.
 U2 sentences inside long blocks: for every wire block mapped to a Kohaku paragraph/section node whose cached
    block margin is > 0 (existing promotion eligibility), plus the annotated seed-parent paragraphs (development
    inclusion, labelled), take the node's authenticated child sentence nodes (child_ids). A sentence whose text
    equals an emitted block is U1 (reused). Unit text = sentence text exactly as stored.
 U3 source-native table rows: for each Pinned-PDF table grid block, every pipe row after the markdown separator
    line, scored as table-id line + all header lines above the separator + that row (headers/units retained).
Scoring instance: cached Qwen3-VL-Reranker-2B, generic instruction C, full question text as query.
"""
import sys,json,re,hashlib,collections
sys.path[:0]=['.','outputs/research/hierarchical_localization_20261130','outputs/research/hierarchical_group_promotion_20261130']
from map_nodes import frozen,map_context,B,_parse_main
import kv_nodes
P='outputs/research/cp_transfer_audit_20261129/'
SEED_PARENTS={'q029':[4,61,99],'q004':[2,39],'q025':[2,16],'q052':[6]}   # development inclusion (existing role store)
H=lambda s:hashlib.sha256(s.encode()).hexdigest()
def whole_scores():
    s=collections.defaultdict(dict)
    for f in ('WP2_FULL_CONTEXT_SCORES.jsonl','VAL6_SCORES_p1.jsonl','VAL6_SCORES_p2.jsonl','VAL6_SCORES_REUSED.jsonl'):
        for l in open(P+f):
            r=json.loads(l)
            if r.get('status')=='ok' and 'ordinal' in r: s[r['qid']][r['ordinal']]=r
    return s
def table_rows(block,tag):
    lines=block.split('\n'); pipes=[(i,l) for i,l in enumerate(lines) if l.startswith('|')]
    sep=[k for k,(i,l) in enumerate(pipes) if re.fullmatch(r'\|[-| :]+\|',l)]
    if not sep: return None
    k=sep[0]; head=[l for _,l in pipes[:k]]; rows=[l for _,l in pipes[k+1:]]
    tid=re.search(r'Pinned-PDF table grid (\S+)',block).group(1)
    return tid,head,rows
def build(qs):
    fr=frozen(); ws=whole_scores(); inv=[]
    for q in qs:
        req=fr[q]['request']; msg=req['messages'][1]['content']
        question=msg.split('Question: ')[1].split('\n\nContext:')[0]
        bl,nodes,res=map_context(req); emitted={re.sub(r'\s+',' ',B._norm_body(b)[1]) for b in bl}
        seen=set()
        for r in res:
            i=r['occ']-1; sc=ws[q].get(i)
            if r['status']=='exact_text_unique_node' and r['kind'] in('paragraph','section'):
                if not (sc and sc['score']>0 or r['occ'] in SEED_PARENTS.get(q,[])): continue
                why='positive_block_margin' if sc and sc['score']>0 else 'annotated_seed_parent'
                for cid in nodes[r['node_id']].get('child_ids',[]):
                    n=nodes.get(cid)
                    if not n or n['kind']!='sentence' or cid in seen: continue
                    seen.add(cid); t=n['text'].strip()
                    if re.sub(r'\s+',' ',t) in emitted: continue     # U1: reuse
                    inv.append({'qid':q,'unit':'U2_sentence','id':cid,'parent_occ':r['occ'],'parent_node':r['node_id'],'inclusion':why,'text':t})
            elif r['status']=='unresolved' and r.get('table_grid'):
                tr=table_rows(bl[i],None)
                if not tr: continue
                tid,head,rows=tr
                for k,row in enumerate(rows):
                    inv.append({'qid':q,'unit':'U3_table_row','id':f'{tid}#row{k}','parent_occ':r['occ'],'parent_node':None,'inclusion':'all_rows','text':f'Pinned-PDF table grid {tid}\n'+'\n'.join(head)+'\n'+row})
        for x in inv:
            if x['qid']==q: x['question']=question
        inv_q=[x for x in inv if x['qid']==q]
        u1=sum(1 for r in res if r['status']=='exact_text_unique_node' and r['kind']=='sentence')
        print(q,'U1 reuse',u1,'U2',sum(x['unit']=='U2_sentence' for x in inv_q),'U3',sum(x['unit']=='U3_table_row' for x in inv_q))
    return inv
if __name__=='__main__':
    inv=build(['q029','q004','q025'])
    tot=sum(len(x['text'])//3.2+120 for x in inv); print('units',len(inv),'est tokens',int(tot),'est s',int(tot*0.0244))

def freeze():
    import gzip
    inv=build(['q004','q025','q029'])     # smallest-first so each question completes under the 30-min cap
    for k,x in enumerate(inv): x['order']=k; x['text_sha256']=H(x['text']); x['question_sha256']=H(x['question'])
    p='outputs/research/hierarchical_localization_20261130/INVENTORY_FROZEN.jsonl'
    open(p,'w').write(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in inv))
    h=hashlib.sha256(open(p,'rb').read()).hexdigest(); open(p+'.sha256','w').write(h+'\n'); print('frozen',len(inv),h)

def freeze_q052():
    inv=build(['q052'])
    for k,x in enumerate(inv): x['order']=k; x['text_sha256']=H(x['text']); x['question_sha256']=H(x['question'])
    p='outputs/research/hierarchical_localization_20261130/INVENTORY_FROZEN_q052.jsonl'
    open(p,'w').write(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in inv))
    h=hashlib.sha256(open(p,'rb').read()).hexdigest(); open(p+'.sha256','w').write(h+'\n'); print('frozen q052',len(inv),h)
