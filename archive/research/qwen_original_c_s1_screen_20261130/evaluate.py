"""Official-scorer evaluation of the S1 ledger (offline). Gold-assisted fields are diagnostic only."""
import collections,gzip,json,re,sys
from decimal import Decimal
from pathlib import Path
R=Path(__file__).resolve().parents[3];P=R/'outputs/research';O=Path(__file__).parent;sys.path[:0]=[str(R)]
import Score as sc
from repro.stage15.stage15_runner import parse_native_answer,ModelResponseError
from repro.stage17.submit_pipeline import load_metadata_index,validate_and_ground_citations
gold=json.load(open(P/'cp_offline_review_20261128/gold_exposed_60.json'));meta=load_metadata_index()
led=json.load(open(O/'EXECUTION_LEDGER.json'));es=led['entries'];assert all(e['status']=='completed' for e in es)
rows={(x['question_id'],x['arm']):x for x in map(json.loads,gzip.open(O/'FROZEN_REQUESTS.jsonl.gz','rt'))}
coh=json.load(open(P/'original_c_multiview_derivation_20261130/wp4/SCREEN_COHORT.json'));inv=json.load(open(P/'qwen_original_runtime_restoration_20261130/ORIGINAL_C_59_INVENTORY_COMPLETED.json'))['questions']
F,U,S,NA,G=set(coh['F']),set(coh['U']),set(coh['S_random_sample']),set(coh['NA_guards']),set(coh['explicit_guards'])
TAG=lambda b:re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)',b)
res={}
for e in es:
    q,arm=e['question_id'],e['arm'];g=gold[q];body=rows[q,arm]['request'];msg=body['messages'][1]['content'];vis=set(TAG(msg))
    content=(((e['response'].get('choices') or [{}])[0].get('message') or {}).get('content')) or ''
    status='ok'
    try:
        p=parse_native_answer(content,g['question'],g['answer_unit'],deterministic_v2=True);p,_=validate_and_ground_citations(p,visible_refs=vis,metadata_index=meta)
    except (ModelResponseError,ValueError,KeyError) as ex:
        p={'answer_value':'is_blank','ref_id':[],'explanation':None};status='malformed:'+type(ex).__name__
    bits=sc.row_bits(g,p);pr,rc,f=sc.ref_prf(g['ref_id'],p['ref_id']);official=.75*bits['val']+.2*f+.05*bits['na']
    main=msg.split('Context:',1)[1] if 'Context:' in msg else msg;pos=collections.defaultdict(list)
    for i,t in enumerate(TAG(main)):pos[t].append(i+1)
    import ast;gr=g['ref_id'];gr=ast.literal_eval(gr) if isinstance(gr,str) and gr.startswith('[') else gr;gref=gr if isinstance(gr,list) else [gr]
    res[q,arm]={'answer':p['answer_value'],'citations':p['ref_id'],'explanation':p.get('explanation'),'correct':bool(bits['val']),'answerability_bit':float(bits['na']),'precision':pr,'recall':rc,'f1':f,'official':official,
      'abstained':p['answer_value']=='is_blank','output_status':status,'finish_reason':e.get('finish_reason'),'provider':e['response'].get('provider'),'response_id':e['response'].get('id'),'cost':e['cost'],
      'gold_answer':g['answer_value'],'gold_refs':gref,'gold_ref_positions_in_arm_context':{r:pos.get(r,[]) for r in gref},'cited_positions':{r:pos.get(r,[]) for r in p['ref_id']},'ordinal':e['ordinal']}
qs=sorted({q for q,_ in res});out={'questions':{},'cost_total':str(sum((Decimal(e['cost']) for e in es),Decimal())),'calls':len(es),'cumulative_including_q057':str(Decimal(led['prior_including_q057'])+sum((Decimal(e['cost']) for e in es),Decimal()))}
def stratum(q):return [n for n,s in (('baseline_failure',F),('baseline_uncertainty',U),('stable_success_sample',S),('NA_guard',NA),('explicit_guard',G)) if q in s]
trans=collections.Counter();wins=collections.Counter()
for q in qs:
    if (q,'A') not in res or (q,'C') not in res:out['questions'][q]={'complete':False,'arms':{k:res[q,k] for k in 'AC' if (q,k) in res}};continue
    a,c=res[q,'A'],res[q,'C'];d={'complete':True,'strata':stratum(q),'status':inv[q]['status'],'unchanged_context':inv[q]['status']=='valid_unchanged','A':a,'C':c,
      'answer_transition':('I->C' if not a['correct'] and c['correct'] else 'C->I' if a['correct'] and not c['correct'] else 'C->C' if a['correct'] else 'I->I'),
      'citation_f1_delta':c['f1']-a['f1'],'official_delta':c['official']-a['official'],'promoted':inv[q].get('actual_promoted')};out['questions'][q]=d
def agg(qset,label):
    ds=[out['questions'][q] for q in qset if out['questions'][q].get('complete')]
    if not ds:return None
    n=len(ds);m=lambda arm,k:sum(x[arm][k] for x in ds)/n
    return {'label':label,'n_pairs':n,'questions':[q for q in qset if out['questions'][q].get('complete')],**{f'{arm}_{k}':m(arm,k) for arm in 'AC' for k in ('correct','official','precision','recall','f1')},
      'delta_official':m('C','official')-m('A','official'),'delta_accuracy':m('C','correct')-m('A','correct'),'delta_f1':m('C','f1')-m('A','f1'),
      'transitions':dict(collections.Counter(x['answer_transition'] for x in ds)),'official_W_L_T':[sum(x['official_delta']>1e-9 for x in ds),sum(x['official_delta']<-1e-9 for x in ds),sum(abs(x['official_delta'])<=1e-9 for x in ds)],
      'citation_F1_up_down_same':[sum(x['citation_f1_delta']>1e-9 for x in ds),sum(x['citation_f1_delta']<-1e-9 for x in ds),sum(abs(x['citation_f1_delta'])<=1e-9 for x in ds)],'abstentions_A_C':[sum(x['A']['abstained'] for x in ds),sum(x['C']['abstained'] for x in ds)]}
valid=[q for q in qs if inv[q]['status'] in('valid_changed','valid_unchanged')];changed=[q for q in valid if inv[q]['status']=='valid_changed']
out['aggregates']={'all_valid_pairs':agg(valid,'all 25 valid (incl. q112 unchanged control)'),'changed_context_only':agg(changed,'changed contexts (excl. q112)'),'q112_unchanged_control':agg(['q112'],'q112 unchanged-context variability control'),
  **{n:agg([q for q in changed if q in s],n) for n,s in (('baseline_failures',F),('baseline_uncertainty',U),('stable_success_sample',S),('mandatory_guards_q004_q025_q061',G|NA))}}
out['cohort_vs_pairs']={'cohort':26,'valid_pairs':len(valid),'ineligible':['q150 (structural fail-closed, no C dispatched)']}
(O/'S1_RESULTS.json').write_text(json.dumps(out,indent=1,ensure_ascii=False))
for k,v in out['aggregates'].items():
    if v:print(k,{x:(round(y,3) if isinstance(y,float) else y) for x,y in v.items() if x in('n_pairs','A_official','C_official','delta_official','delta_accuracy','delta_f1','transitions','official_W_L_T')})
print(out['calls'],out['cost_total'],out['cumulative_including_q057'])
