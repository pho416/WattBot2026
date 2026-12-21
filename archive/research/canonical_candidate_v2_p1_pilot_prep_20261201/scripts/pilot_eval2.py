"""Extended OFFLINE evaluation of pilot arms A (deterministic fallback), B (live P1 + guard), H (historical reference).
Gold supporting_materials/ref_id are used ONLY here to score evidence; they never reach generation, the guard or retrieval routing.
No answer generation or answer scoring happens: evidence coverage is not an answer-quality claim."""
import json,csv,re,ast,os,sys,itertools
sys.path.insert(0,'.')
from repro.post_oracle.guarded_planner import _STOPWORDS
R='outputs/research/'; P=R+'canonical_candidate_v2_p1_pilot_prep_20261201/'
gold={r['id']:r for r in csv.DictReader(open('data/raw/train_QA.csv',encoding='utf-8-sig'))}
man=json.load(open(P+'PILOT_MANIFEST.json')); arms=json.load(open(P+'arm_queries.json'))
TAG=re.compile(r'\[ref_id=([A-Za-z0-9_.-]+)(?:;[^\]\n]*)?\]')
def norm_tokens(t): return re.findall(r'[a-z0-9]+',t.lower())
def grefs(q):
    try: return set(ast.literal_eval(gold[q]['ref_id']))
    except Exception: return set()
def context_blocks(req):
    c=req['messages'][1]['content']; a=c.index('Context:')+8; b=c.index('Return STRICT JSON'); ctx=c[a:b]
    ms=list(TAG.finditer(ctx)); out=[]
    for i,m in enumerate(ms):
        end=ms[i+1].start() if i+1<len(ms) else len(ctx); out.append({'ref':m.group(1),'text':ctx[m.end():end].strip()})
    return out
def kind(text):
    lines=[l for l in text.split('\n') if l.strip()]; numeric=sum(1 for l in lines if len(re.findall(r'\d',l))>=2)
    if len(lines)>=4 and numeric>=3: return 'table-like'
    return 'paragraph' if len(text)>=220 else 'sentence'
def spans_of(q):
    s=gold[q]['supporting_materials'] or ''
    quoted=[x for x in re.findall(r"[\"“']([^\"”']{25,})[\"”']",s)]
    if quoted: return quoted
    body=re.sub(r'^\s*(?:[a-z0-9]+(?:,\s*)?)+\s*(?:on|provides)?\s*','',s.lower()) if False else s
    return [c.strip() for c in re.split(r'[;]',body) if len(c.strip())>=40]
def operands_of(q):
    s=gold[q]['supporting_materials'] or ''; ops=[]
    for m in re.finditer(r'(?<![\w.])(\d[\d,]*(?:\.\d+)?)(\s*(?:MWh|MW|million|tCO2e|%))?',s):
        v=m.group(1)
        if len(v.replace(',',''))==4 and v.startswith(('19','20')): continue
        if v in ('1','10') and not m.group(2): continue
        # qualifier words near the operand in the supporting text (capitalised / uppercase tokens)
        win=s[max(0,m.start()-60):m.end()+60]
        qual=sorted({w for w in re.findall(r'\b[A-Z][A-Za-z0-9]{2,}\b',win) if w.lower() not in {'table','appendix','range','row','training','energy','section'}})
        ops.append({'value':v,'unit':(m.group(2) or '').strip(),'qualifiers':qual[:4]})
    return ops
def span_cov(span,blocks,gref):
    sh=lambda toks:{' '.join(toks[i:i+6]) for i in range(max(1,len(toks)-5))}
    st=sh(norm_tokens(span)); 
    def cov(bs): 
        ct=set(); [ct.update(sh(norm_tokens(b['text']))) for b in bs]; return round(len(st&ct)/len(st),3) if st else None
    return cov(blocks),cov([b for b in blocks if b['ref'] in gref])
def operand_check(op,blocks,gref):
    hits=[]
    for b in blocks:
        for m in re.finditer(r'(?<![\w.])'+re.escape(op['value'])+r'(?![\d])',b['text']):
            w=b['text'][max(0,m.start()-250):m.end()+250]
            q_ok=(not op['qualifiers']) or any(x.lower() in w.lower() for x in op['qualifiers'])
            u_ok=(not op['unit']) or op['unit'].lower() in w.lower()
            hits.append({'ref':b['ref'],'in_gold_ref':b['ref'] in gref,'qualifier_preserved':q_ok,'unit_preserved':u_ok,'kind':kind(b['text'])})
    best=[h for h in hits if h['in_gold_ref'] and h['qualifier_preserved'] and h['unit_preserved']]
    return {'value':op['value'],'unit':op['unit'],'qualifiers':op['qualifiers'],'occurrences':len(hits),'preserved_in_gold_doc':bool(best),'kinds':sorted({h['kind'] for h in best})}
def qual(queries,question):
    ct=lambda t:{w for w in norm_tokens(t) if w not in _STOPWORDS and len(w)>2}
    qt=ct(question); extra=queries[1:] if len(queries)>1 else []
    cover=len(qt&set().union(*[ct(x) for x in queries]))/len(qt) if qt else None
    jac=[len(ct(a)&ct(b))/max(1,len(ct(a)|ct(b))) for a,b in itertools.combinations(extra,2)] if len(extra)>1 else []
    return {'n_queries':len(queries),'mean_extra_query_tokens':round(sum(len(norm_tokens(x)) for x in extra)/len(extra),1) if extra else None,'question_term_coverage':round(cover,3) if cover is not None else None,'extra_pairwise_jaccard':round(sum(jac)/len(jac),3) if jac else None}
res={}
for q in man['cohort']:
    g=grefs(q); spans=spans_of(q); ops=operands_of(q); qa=dict(arms[q]); pj=P+f'pilot_{q}.json'
    pil=json.load(open(pj)) if os.path.exists(pj) else None
    if pil: qa['B']=pil['arm_B_queries']
    res[q]={'gold_refs':sorted(g),'spans':spans,'operands':ops,'arms':{}}
    ctxs={}
    for arm,qs in qa.items():
        f=P+f'build_IN_{q}_{arm}/checkpoint_validate_dry_run.jsonl'
        if not os.path.exists(f): continue
        r=json.loads(open(f).read().splitlines()[0]); blocks=context_blocks(r['final_request']); ctxs[arm]=blocks
        res[q]['arms'][arm]={'queries':qs,'decomposition':qual(qs,gold[q]['question']),'wire_bytes':r['receipt']['final_wire_bytes'],'n_blocks':len(blocks),'sources':sorted({b['ref'] for b in blocks}),
            'gold_source_recall':round(len(g&{b['ref'] for b in blocks})/len(g),3) if g else None,
            'span_coverage':[dict(zip(('any_doc','gold_doc'),span_cov(s,blocks,g))) for s in spans],'operands':[operand_check(o,blocks,g) for o in ops],
            'recovery_nodes':(r['receipt'].get('cp') or {}).get('recovery',{}).get('selected_node_ids'),'request_sha':r['receipt']['final_request_sha256'][:12]}
    def diff(x,y):
        kx={(b['ref'],tuple(norm_tokens(b['text'])[:40])) for b in ctxs[x]}; ky={(b['ref'],tuple(norm_tokens(b['text'])[:40])) for b in ctxs[y]}
        added=[k for k in ky-kx]; removed=[k for k in kx-ky]
        def has_hit(blk): 
            t=' '.join(blk[1]); return any(' '.join(norm_tokens(s)[:6]) in t for s in spans) or any(o['value'] in t for o in ops)
        return {'shared_blocks':len(kx&ky),'added':len(added),'removed':len(removed),'added_from_gold_refs':sum(1 for k in added if k[0] in g),'added_distractors(non-gold ref, no span/operand)':sum(1 for k in added if k[0] not in g and not has_hit(k)),
                'removed_gold_ref_blocks':sum(1 for k in removed if k[0] in g),'sources_added':sorted({k[0] for k in added}-{k[0] for k in kx}),'sources_removed':sorted({k[0] for k in removed}-{k[0] for k in ky})}
    if 'A' in ctxs and 'B' in ctxs: res[q]['A_to_B_context_diff']=diff('A','B')
    if 'A' in ctxs and 'H' in ctxs: res[q]['A_to_H_context_diff']=diff('A','H')
    if pil:
        b=pil['arm_B_repair']; p1=b['p1']; res[q]['p1']={'calls':pil['p1_calls'],'new_live_response':b['execution_source']=='live_p1_candidate','historical_receipt_reused':b['execution_source']=='historical_p1_receipt','finish_reason':p1['finish_reason'],'planner_status':p1['planner_status'],'candidates':p1['candidates'],'accepted':b['added_queries'],'rejected':b['rejected_candidates'],'usage':p1['usage'],'execution_source':b['execution_source']}
json.dump(res,open(P+'PILOT_EVAL2.json','w'),indent=1,ensure_ascii=False)
def mean_cov(a): 
    v=[s['gold_doc'] for s in a['span_coverage'] if s['gold_doc'] is not None]; return round(sum(v)/len(v),3) if v else None
for q,d in res.items():
    print('==',q,'gold',d['gold_refs'],'| #spans',len(d['spans']),'| #operands',len(d['operands']))
    for arm,a in d['arms'].items():
        pres=[o['preserved_in_gold_doc'] for o in a['operands']]
        print(f"  {arm}: bytes={a['wire_bytes']:>6} blocks={a['n_blocks']:>3} srcRecall={a['gold_source_recall']} spanCov(gold doc)={mean_cov(a)} operands preserved={sum(pres)}/{len(pres)} {[ (o['value'],o['preserved_in_gold_doc'],o['kinds']) for o in a['operands']]} decomp={a['decomposition']}")
    for k in ('A_to_B_context_diff','A_to_H_context_diff'):
        if k in d: print('  ',k,d[k])
