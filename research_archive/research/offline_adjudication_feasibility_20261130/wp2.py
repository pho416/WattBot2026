import sys,json,collections,ast
sys.path.insert(0,'.')
from lib import *
import runpy
W1=runpy.run_path('wp1.py');cs=W1['cs']
S2=json.load(open(P/'qwen_original_c_s2_20261130/S2_RESULTS.json'));S1=json.load(open(P/'qwen_original_c_s1_screen_20261130/S1_RESULTS.json'))['questions']
CASES=['q029','q009','q052','q252','q025','q137','q138','q156','q176','q183','q293','q515']   # 5 anchors + every other answer-level disagreement (WP1)
def pool(q):
    """All saved candidates: A baseline 5 samples (+ S1/S2 A,C samples where they exist), each with explanation."""
    out=[]
    for s in next(x for x in base59.D['questions'] if x['question_id']==q)['samples']:out.append({'arm':'A5','answer':s['parsed']['answer_value'],'cites':cs(s['parsed']['ref_id']),'expl':s['parsed'].get('explanation') or ''})
    if q in S2['questions']:
        for arm in 'AC':
            for r in S2['questions'][q]['samples'][arm]:out.append({'arm':arm+'_S','answer':r['answer'],'cites':cs(r['citations']),'expl':r['explanation'] or ''})
    elif q in S1 and S1[q].get('complete'):
        for arm in 'AC':out.append({'arm':arm+'_S1','answer':S1[q][arm]['answer'],'cites':cs(S1[q][arm]['citations']),'expl':S1[q][arm]['explanation'] or ''})
    return out
NUM=re.compile(r'(?<![\w.])(\d[\d,]*(?:\.\d+)?)\s*([A-Za-z%][\w/%·-]*)?')
def claims(expl,answer):
    toks=set()
    for m in NUM.finditer(expl):
        n=m.group(1).rstrip(',');w=(m.group(2) or '').lower()
        if len(n.replace(',','').replace('.',''))>=1:toks.add((n,w))
    return toks
def canon(s):return re.sub(r'\s+','',s).lower()
def packet(q,cluster,ba):
    """General rule: blocks (of cited docs; whole context if no citations) containing the explanation's number+unit-word claims verbatim; top-2 per claim by matches; <=1500 proxy tokens."""
    docs=set(c for c in cluster['cites'] if c!='is_blank');cand=[i for i,b in enumerate(ba) if (not docs or tag(b) in docs)]
    cl=claims(cluster['expl'],cluster['answer']);score=collections.Counter()
    for i in cand:
        t=canon(norm(ba[i]))
        for n,w in cl:
            if canon(n+(w or '')) in t or (not w and len(n)>=3 and canon(n) in t):score[i]+=1
    if not score:   # general lexical fallback when the explanation has no numeric claims: content-word overlap with explanation+answer
        STOP=set('the a an of to and in is are was were that this for with as by on or from it its be been which context states answer value unit given'.split())
        W=lambda t:{w for w in re.findall(r'[a-z]{4,}',t.lower()) if w not in STOP}
        ew=W(cluster['expl']+' '+str(cluster['answer']))
        for i in cand:
            o=len(ew&W(ba[i]))
            if o>=3:score[i]=o/ (1+tok(ba[i])/400)
    chosen=[];budget=1500
    for i,s in sorted(score.items(),key=lambda x:(-x[1],tok(ba[x[0]]))):
        if len(chosen)>=3 or tok(ba[i])>budget:continue
        chosen.append(i);budget-=tok(ba[i])
    return chosen,score
def grounded(ans,blks):
    if ans=='is_blank':return None
    nums=re.findall(r'\d[\d,]*(?:\.\d+)?',str(ans))
    t=canon(' '.join(norm(b) for b in blks))
    if nums:return all(canon(n) in t for n in nums)
    return canon(str(ans)) in t
res={}
for q in CASES:
    ba=blocks(A[q]);full=sum(tok(b) for b in ba);pl=pool(q);cl=collections.OrderedDict()
    for p in pl:
        k=p['answer'];c=cl.setdefault(k,{'answer':k,'n':0,'arms':collections.Counter(),'cites':set(),'expl':p['expl']});c['n']+=1;c['arms'][p['arm']]+=1;c['cites']|=set(p['cites'])
    out=[];allp=set()
    for k,c in cl.items():
        ch,sc_=packet(q,c,ba);allp|=set(ch)
        empty=(k=='is_blank' or not [x for x in c['cites'] if x!='is_blank'])
        out.append({'answer':k,'n_candidates':c['n'],'arms':dict(c['arms']),'formal_citations':sorted(x for x in c['cites'] if x!='is_blank'),'empty_citation_abstention':empty,'packet_rule':'whole-context numeric-claim match (no citations)' if empty else 'cited-doc blocks with numeric-claim match',
            'packet_blocks':[{'A_ordinal':i+1,'source':tag(ba[i]),'proxy_tokens':tok(ba[i]),'head':norm(ba[i])[:100]} for i in ch],'answer_value_verbatim_in_packet':grounded(k,[ba[i] for i in ch]),'explanation':c['expl'][:360]})
    ptoks=sum(tok(ba[i]) for i in allp)
    res[q]={'question':base59.rows[q]['question'],'gold_answer':base59.rows[q]['gold_answer'],'candidate_clusters':out,'packet_union_blocks':len(allp),'packet_union_proxy_tokens':ptoks,'full_cp_proxy_tokens':full,'reduction_x':round(full/max(ptoks,1),1),
      'e5_official':base59.rows[q]['e5_score'],'negative_control':q in W1['res']['within_A']['negative_controls_answer_level_E5_perfect']}
json.dump(res,open('_wp2_auto.json','w'),indent=1,ensure_ascii=False)
for q,r in res.items():
    print('##',q,'gold',r['gold_answer'],'E5',round(r['e5_official'],3),'packet',r['packet_union_proxy_tokens'],'/',r['full_cp_proxy_tokens'],'x',r['reduction_x'])
    for c in r['candidate_clusters']:print('   ',c['answer'][:28],c['n_candidates'],c['formal_citations'],'EMPTYCITE' if c['empty_citation_abstention'] else '','verbatim' ,c['answer_value_verbatim_in_packet'],'blocks',[(b['source'],b['A_ordinal']) for b in c['packet_blocks']])
