"""Full answer-stage replay (E5 -> [verifier] -> Layer 2) over authenticated production contexts. Cache-only transport: NO network, NO paid call.
Layer 2 responses are replayed ONLY when the exact request body was recorded; a corrected answer yields a new Layer 2 request that has no
recorded response, so it is reported as 'layer2_not_replayable' (Layer 2 falls back to unchanged, exactly its documented failure path).
Gold is read only in score()."""
import json,csv,glob,re,sys,collections
sys.path.insert(0,'.')
import Score as sc
from functools import partial
from repro.stage15.stage15_runner import parse_native_answer
from repro.stage17.submit_pipeline import parse_ref_id_list, validate_and_ground_citations, load_metadata_index
from repro.cp_runtime.verifier_stage import apply_verifier
from repro.cp_runtime.mock_pipeline import digest, PROVIDER
from wattbot.cp_api_verifier import CITATION_VERIFIER_SYSTEM
from wattbot.cp_inference import run_cp_answer_stage
R='outputs/research/'; B=R+'final_verifier_integration_20261201/'
gold={r['id']:r for r in csv.DictReader(open('data/raw/train_QA.csv',encoding='utf-8-sig'))}
dev={r['qid']:r for r in json.load(open(R+'canonical_candidate_v2_59q_dev_20261201/DEV_59Q_RESULTS.json'))}
meta=load_metadata_index()
cache={}
for f in glob.glob(R+'canonical_candidate_v2_*/mock_responses.json'):
    try: cache.update(json.load(open(f)))
    except Exception: pass
def score(q,v,refs):
    g=gold[q]; rl=list(refs); r='is_blank' if not rl else json.dumps(rl)
    b=sc.row_bits(g,{'answer_value':v,'answer_unit':g.get('answer_unit') or '','ref_id':r}); _,_,f1=sc.ref_prf(g['ref_id'],r)
    return round(0.75*float(b['val'])+0.20*float(f1)+0.05*float(b.get('na',0)),4)
inv=json.load(open('/tmp/claude-1013/inv.json'))['have']
ctx={}
for q,f in inv.items(): ctx[q]=f
for f in glob.glob(B+'build_q*/checkpoint_validate_dry_run.jsonl'):
    q=f.split('build_')[1].split('/')[0]; ctx.setdefault(q,f)
def load_ctx(q):
    for l in open(ctx[q]):
        r=json.loads(l)
        if (r.get('qid') or r.get('question_id'))==q and 'final_request' in r: return r
rows=[];unverifiable=[]
for q in sorted(dev):
    d=dev[q]; g=gold[q]; unit=g['answer_unit']; question=g['question']
    rec=load_ctx(q) if q in ctx else None
    if rec is None or rec['receipt']['final_request_sha256']!=d['request_sha256']:
        unverifiable.append((q,'no context' if rec is None else 'reconstructed request identity mismatch')); continue
    request=rec['final_request']
    def make(enabled):
        st={'n':0,'l2_miss':0,'l2_hit':0,'m1_miss':0}
        def dispatch(body):
            st['n']+=1; is_l2=body['messages'][0]['content']==CITATION_VERIFIER_SYSTEM
            b2=json.loads(json.dumps(body)); b2['provider']=PROVIDER
            key=f"{'layer2' if is_l2 else 'm1'}:{st['n']}:{q}:{digest(b2)}"
            if key in cache:
                st['l2_hit' if is_l2 else 'm1_hit']=st.get('l2_hit' if is_l2 else 'm1_hit',0)+1; return cache[key]
            if is_l2: st['l2_miss']+=1; return {'choices':[{'finish_reason':'length','message':{'content':''}}]}
            raise KeyError('m1 cache miss '+key)
        def verifier(effective,raw):
            vis=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)',effective['messages'][1]['content']))
            return apply_verifier(effective,raw,question,unit,parse_native_answer=parse_native_answer,validate_and_ground_citations=validate_and_ground_citations,visible=vis,metadata_index=meta)
        out=run_cp_answer_stage(request,question,unit,candidate_v2=True,metadata_index=meta,dispatch=dispatch,parse_native_answer=parse_native_answer,validate_and_ground_citations=validate_and_ground_citations,serialize=lambda x:x,verifier=verifier if enabled else None)
        return out,st
    try:
        off,so=make(False); on,sn=make(True)
    except Exception as e:
        unverifiable.append((q,'replay error '+repr(e)[:100])); continue
    refs_off=parse_ref_id_list(off['output'].get('ref_id')); refs_on=parse_ref_id_list(on['output'].get('ref_id'))
    s_off=score(q,off['output'].get('answer_value'),refs_off); s_on=score(q,on['output'].get('answer_value'),refs_on)
    v=on['verifier'] or {}
    rows.append({'qid':q,'recorded_score':d['score'],'replay_off_score':s_off,'replay_on_score':s_on,'delta':round(s_on-s_off,4),
        'parity_replay_off_vs_recorded':abs(s_off-d['score'])<5e-4 and str(off['output'].get('answer_value'))==str(d['answer_value']),
        'decision':v.get('decision'),'status':v.get('status'),'applied':v.get('applied'),'answer_off':off['output'].get('answer_value'),'answer_on':on['output'].get('answer_value'),
        'refs_off':refs_off,'refs_on':refs_on,'layer2_on_replay':('not_replayable' if sn['l2_miss'] else ('replayed' if sn.get('l2_hit') else 'not_invoked')),'layer2_off_replay':('replayed' if so.get('l2_hit') else 'not_invoked'),
        'extra_dispatches':sn['n']-so['n'],'receipt':{k:v.get(k) for k in ('reason','diagnosis','replacement_evidence','new_answer_value','checks','correction_notes','original_raw','corrected_raw')} if v.get('status') not in ('keep',) else None})
json.dump({'rows':rows,'unverifiable':unverifiable},open(B+'REPLAY_RESULTS.json','w'),indent=1,ensure_ascii=False,default=str)
c=collections.Counter(r['status'] for r in rows); print('covered',len(rows),'unverifiable',len(unverifiable),unverifiable); print('status',dict(c))
print('parity replay-off vs recorded:',sum(r['parity_replay_off_vs_recorded'] for r in rows),'/',len(rows),[r['qid'] for r in rows if not r['parity_replay_off_vs_recorded']])
print('regressions',[r['qid'] for r in rows if r['delta']<0],'changed',[(r['qid'],r['answer_off'],r['answer_on'],r['delta']) for r in rows if r['applied']])
print('extra dispatches on vs off',sum(r['extra_dispatches'] for r in rows))
print('mean recorded %.6f off %.6f on %.6f'%(sum(r['recorded_score'] for r in rows)/len(rows),sum(r['replay_off_score'] for r in rows)/len(rows),sum(r['replay_on_score'] for r in rows)/len(rows)))
