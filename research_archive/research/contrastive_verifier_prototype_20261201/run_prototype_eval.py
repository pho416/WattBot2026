"""Offline evaluation of repro/cp_runtime/contrastive_verifier.py. Gold is read ONLY in score(); verify() never sees it."""
import json,csv,gzip,sys,collections
sys.path.insert(0,'.')
import Score as sc
from repro.cp_runtime.contrastive_verifier import verify
from repro.stage15.stage15_runner import parse_native_answer
from repro.stage17.submit_pipeline import parse_ref_id_list, validate_and_ground_citations, load_metadata_index
R='outputs/research/'; O=R+'contrastive_verifier_prototype_20261201/'
gold={r['id']:r for r in csv.DictReader(open('data/raw/train_QA.csv',encoding='utf-8-sig'))}
dev={r['qid']:r for r in json.load(open(R+'canonical_candidate_v2_59q_dev_20261201/DEV_59Q_RESULTS.json'))}
meta=load_metadata_index()
def score(q,v,refs):
    g=gold[q]; rl=list(refs); r='is_blank' if not rl else json.dumps(rl)
    b=sc.row_bits(g,{'answer_value':v,'answer_unit':g.get('answer_unit') or '','ref_id':r}); _,_,f1=sc.ref_prf(g['ref_id'],r)
    return round(0.75*float(b['val'])+0.20*float(f1)+0.05*float(b.get('na',0)),4)
def rec(path): return json.loads(open(path).read().splitlines()[0])
def pair(label,q,request,raw,final_refs=None):
    g=gold[q]
    try: res=verify(request,raw,g['question'],g['answer_unit'],parse_native_answer=parse_native_answer)
    except Exception as e: res={'decision':'ERROR','reason':repr(e)[:200]}
    resp=json.loads(raw); vis=set(__import__('re').findall(r'\[ref_id=([A-Za-z0-9_.-]+)',request['messages'][1]['content']))
    pa=parse_native_answer(raw,g['question'],g['answer_unit'],deterministic_v2=True); gr,_=validate_and_ground_citations(pa,visible_refs=vis,metadata_index=meta)
    refs=final_refs if final_refs is not None else parse_ref_id_list(gr.get('ref_id')); before=score(q,gr.get('answer_value'),refs)
    after=before; new_refs=refs
    if res['decision']=='CORRECT':
        bsrc=res['diagnosis']['bound_span']['source_id']; rsrc=res['replacement_evidence']['source_id']
        new_refs=[r for r in refs if r!=bsrc] if bsrc in refs and bsrc!=rsrc else list(refs)
        if rsrc not in new_refs: new_refs.append(rsrc)
        after=score(q,res['new_answer_value'],new_refs)
    return {'set':label,'qid':q,'decision':res['decision'],'reason':res.get('reason'),'answer':gr.get('answer_value'),'new_answer':res.get('new_answer_value'),'refs':refs,'new_refs':new_refs,'score_before':before,'score_after':after,'delta':round(after-before,4),
            'mismatch':(res.get('diagnosis') or {}).get('mismatch'),'operand':(res.get('diagnosis') or {}).get('operand'),'bound_span':(res.get('diagnosis') or {}).get('bound_span'),'replacement':res.get('replacement_evidence'),'n_candidates':len(res.get('replacement_candidates') or [])}
rows=[]
# A) fresh Scope v2 answers on their own identity-verified fresh contexts
A={'q009':R+'canonical_candidate_v2_failure_analysis_20261201/build_q009','q029':R+'canonical_candidate_v2_failure_analysis_20261201/build_q029','q052':R+'canonical_candidate_v2_failure_analysis_20261201/build_q052','q293':R+'canonical_candidate_v2_post_eval_diagnosis_20261201/q221_q293/build_q293_fresh'}
for q in ['q183','q138','q555','q176','q156','q150','q104','q004','q221']: A[q]=R+f'canonical_candidate_v2_scope_v21_eval_20261201/build_IN_{q}_A'
for q in ['q056','q324','q415','q529','q191']: A[q]=R+f'canonical_candidate_v2_p1_pilot_prep_20261201/build_IN_{q}_A'
for q,d in sorted(A.items()):
    r=rec(d+'/checkpoint_validate_dry_run.jsonl'); assert r['receipt']['final_request_sha256']==dev[q]['request_sha256'],q
    s=dev[q]; rows.append(pair('fresh_v2',q,r['final_request'],s['samples'][s['selected_index']]['raw'],s['refs']))
# B) production live-P1 answers on their contexts; C) v2.1 / replication / v3 answers on the same contexts
def from_eval(label,evdir,builddir_fn,qs):
    cache=json.load(open(evdir+'/mock_responses.json')); recs={json.loads(l)['question_id']:json.loads(l) for l in open(evdir+'/p1_answer_eval.jsonl')}
    for q in qs:
        if q not in recs or recs[q].get('skipped_not_eligible'): continue
        rr=recs[q]; ks=sorted([k for k in cache if k.startswith('m1:') and k.split(':')[2]==q],key=lambda k:int(k.split(':')[1]))
        raw=cache[ks[rr['selected_index']]]['choices'][0]['message']['content']
        r=rec(builddir_fn(q)+'/checkpoint_validate_dry_run.jsonl'); rows.append(pair(label,q,r['final_request'],raw,parse_ref_id_list(rr['prediction'].get('ref_id'))))
PP=R+'canonical_candidate_v2_p1_pilot_prep_20261201/'; V=R+'canonical_candidate_v2_scope_v21_eval_20261201/'
from_eval('production_live_p1',PP+'answer_eval',lambda q:PP+f'build_IN_{q}_B',['q221','q529','q324','q056','q415','q191'])
from_eval('production_live_p1',R+'canonical_candidate_v2_q293_live_p1_20261201/answer_eval',lambda q:R+'canonical_candidate_v2_q293_live_p1_20261201/build_IN_q293_B',['q293'])
for lab,ev in (('scope_v21_run1',V+'answer_eval'),('scope_v21_replication',V+'answer_eval_conditional'),('scope_v3',V+'answer_eval_v3')):
    from_eval(lab,ev,lambda q:V+f'build_IN_{q}_B',['q052','q029','q009','q183','q138','q555','q176','q221','q156','q150','q104','q004'])
# D) historical: 59 pinned Frozen CP requests + historical selected raw responses (lineage file/line)
lin={x['qid']:x for x in json.load(open(R+'authoritative_pipeline_lineage_20261201/REQUEST_LINEAGE_59Q.json'))['rows']}
pinned={}
for l in gzip.open(R+'cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt'):
    z=json.loads(l)
    if z['question_id'] in lin: pinned[z['question_id']]=z['request']
hist_missing=[]
stab={}
for l in open(R+'cp_full60_stability_prep_20261128/STABILITY_59_FRESH_RESPONSES.jsonl'):
    z=json.loads(l); stab[(z['question_id'],z['sample_number'])]=z
def load_sel(q,x):
    i=x['selected_sample_index_1based']; pv=x['sample_provenance'][i-1]
    if pv.get('source') and pv.get('line') is not None:
        lines=open(pv['source']).read().splitlines()
        for idx in (pv['line']-1,pv['line']):
            if 0<=idx<len(lines):
                z=json.loads(lines[idx])
                if z.get('question_id')==q: return z.get('raw_content') or z.get('content') or z.get('raw')
    if (q,i) in stab: return stab[(q,i)]['raw_content']
    raise ValueError(f"no locatable selected sample (origin={pv.get('origin')}, source={pv.get('source')})")
for q,x in sorted(lin.items()):
    try: rows.append(pair('historical',q,pinned[q],load_sel(q,x)))
    except Exception as e: hist_missing.append((q,repr(e)[:90]))
json.dump({'rows':rows,'historical_missing':hist_missing},open(O+'PROTOTYPE_RESULTS.json','w'),indent=1,ensure_ascii=False,default=str)
by=collections.defaultdict(list)
for r in rows: by[r['set']].append(r)
for s,rs in by.items():
    c=collections.Counter(r['decision'] for r in rs); print(f"\n[{s}] n={len(rs)} decisions {dict(c)} | net score delta {sum(r['delta'] for r in rs):+.4f}")
    for r in rs:
        if r['decision']!='KEEP' or r['delta']: print(f"   {r['qid']}: {r['decision']} {r['mismatch']} operand={r['operand']} {r['answer']!r}->{r['new_answer']!r} refs {r['refs']}->{r['new_refs']} score {r['score_before']}->{r['score_after']} | {r['reason'] or ''}")
print('historical pairs missing:',hist_missing)
