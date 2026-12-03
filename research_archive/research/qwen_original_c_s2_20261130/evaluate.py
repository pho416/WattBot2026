"""Offline official-scorer evaluation of S1 (completed) + S2. No calls. Gold-assisted fields diagnostic only."""
import ast,collections,gzip,json,re,sys
from decimal import Decimal
from pathlib import Path
O=Path(__file__).parent;S1=O.parent/'qwen_original_c_s1_screen_20261130';R=O.parents[2];P=R/'outputs/research';sys.path[:0]=[str(R),str(P/'qwen_three_arm_staged_20261129')]
import Score as sc
from repro.stage15.stage15_runner import parse_native_answer,ModelResponseError
from repro.stage17.submit_pipeline import load_metadata_index,validate_and_ground_citations
from run_experiment import decision
gold=json.load(open(P/'cp_offline_review_20261128/gold_exposed_60.json'));meta=load_metadata_index()
rows={(x['question_id'],x['arm']):x for x in map(json.loads,gzip.open(S1/'FROZEN_REQUESTS.jsonl.gz','rt'))}
l1=json.load(open(S1/'EXECUTION_LEDGER.json'))['entries'];l2=json.load(open(O/'EXECUTION_LEDGER.json'))['entries'];assert all(e['status']=='completed' for e in l1+l2)
S2Q=json.load(open(O/'FROZEN_S2_MANIFEST.json'))['s2_cohort']
def score(e):
    q,arm=e['question_id'],e['arm'];g=gold[q];msg=rows[q,arm]['request']['messages'][1]['content'];vis=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)',msg))
    content=(((e['response'].get('choices') or [{}])[0].get('message') or {}).get('content')) or '';status='ok'
    try:
        p=parse_native_answer(content,g['question'],g['answer_unit'],deterministic_v2=True);p,_=validate_and_ground_citations(p,visible_refs=vis,metadata_index=meta)
    except (ModelResponseError,ValueError,KeyError) as ex:
        p={'answer_value':'is_blank','ref_id':[],'explanation':None};status='malformed:'+type(ex).__name__
    b=sc.row_bits(g,p);pr,rc,f=sc.ref_prf(g['ref_id'],p['ref_id'])
    return {'replicate':e['replicate'],'answer':p['answer_value'],'citations':p['ref_id'],'explanation':p.get('explanation'),'correct':bool(b['val']),'precision':pr,'recall':rc,'f1':f,
            'official':.75*b['val']+.2*f+.05*b['na'],'abstained':p['answer_value']=='is_blank','gold_is_NA':str(g['answer_value'])=='is_blank','output_status':status,'finish_reason':e.get('finish_reason'),'cost':e['cost'],'raw_content_head':content[:300]}
S=collections.defaultdict(list)
for e in l1+l2: S[e['question_id'],e['arm']].append(score(e))
for k in S: S[k].sort(key=lambda r:r['replicate']);assert [r['replicate'] for r in S[k]]==list(range(1,len(S[k])+1)),k
def mean(rs,k):return sum(r[k] for r in rs)/len(rs)
def summ(rs):
    ans=[r['answer'] for r in rs];return {'n':len(rs),'accuracy':mean(rs,'correct'),'official':mean(rs,'official'),'precision':mean(rs,'precision'),'recall':mean(rs,'recall'),'f1':mean(rs,'f1'),
      'false_abstentions':sum(r['abstained'] and not r['gold_is_NA'] for r in rs),'exact_consistency':max(collections.Counter(ans).values())/len(ans),'distinct_answers':len(set(ans)),'oracle':max(r['official'] for r in rs),'answers':ans}
out={'cost_s2_new':str(sum((Decimal(e['cost']) for e in l2),Decimal())),'calls_new':len(l2),'questions':{}}
def sets(qs,sel):
    res={}
    for arm in 'AC':
        flat=[r for q in qs for r in sel(S[q,arm])]
        res[arm]={'n_responses':len(flat),**{k:mean(flat,k) for k in('correct','official','precision','recall','f1')},'false_abstentions':sum(r['abstained'] and not r['gold_is_NA'] for r in flat),
                  'mean_exact_consistency':sum(max(collections.Counter(r['answer'] for r in sel(S[q,arm])).values())/len(sel(S[q,arm])) for q in qs)/len(qs)}
    res['delta_official']=res['C']['official']-res['A']['official'];res['delta_accuracy']=res['C']['correct']-res['A']['correct'];res['delta_f1']=res['C']['f1']-res['A']['f1'];return res
for q in S2Q:
    a,c=S[q,'A'],S[q,'C'];assert len(a)==3 and len(c)==3
    out['questions'][q]={'replication_only':{'A':summ(a[1:]),'C':summ(c[1:])},'first_three':{'A':summ(a[:3]),'C':summ(c[:3])},'samples':{'A':a,'C':c},
      'delta_official_first3':mean(c,'official')-mean(a,'official'),'delta_official_replication':mean(c[1:],'official')-mean(a[1:],'official'),'delta_correct_first3':mean(c,'correct')-mean(a,'correct'),'delta_f1_first3':mean(c,'f1')-mean(a,'f1')}
out['s2_aggregate_replication_only']=sets(S2Q,lambda rs:rs[1:]);out['s2_aggregate_first_three']=sets(S2Q,lambda rs:rs[:3]);out['s2_aggregate_s1_sample_only']=sets(S2Q,lambda rs:rs[:1])
# Completed S1 (one sample per arm) over 25 valid pairs
inv=json.load(open(P/'qwen_original_runtime_restoration_20261130/ORIGINAL_C_59_INVENTORY_COMPLETED.json'))['questions']
valid=[q for q in sorted({k[0] for k in S}) if (q,'A') in S and (q,'C') in S]
def pair(qs):
    if not qs:return None
    d=[(S[q,'A'][0],S[q,'C'][0]) for q in qs];n=len(d);m=lambda i,k:sum(x[i][k] for x in d)/n
    return {'n_pairs':n,**{f'{a}_{k}':m(i,k) for a,i in(('A',0),('C',1)) for k in('correct','official','precision','recall','f1')},'delta_official':m(1,'official')-m(0,'official'),'delta_accuracy':m(1,'correct')-m(0,'correct'),'delta_f1':m(1,'f1')-m(0,'f1'),
      'transitions':dict(collections.Counter('I->C' if not x[0]['correct'] and x[1]['correct'] else 'C->I' if x[0]['correct'] and not x[1]['correct'] else 'C->C' if x[0]['correct'] else 'I->I' for x in d)),
      'official_W_L_T':[sum(x[1]['official']>x[0]['official']+1e-9 for x in d),sum(x[1]['official']<x[0]['official']-1e-9 for x in d),sum(abs(x[1]['official']-x[0]['official'])<=1e-9 for x in d)],'false_abstentions_A_C':[sum(x[0]['abstained'] and not x[0]['gold_is_NA'] for x in d),sum(x[1]['abstained'] and not x[1]['gold_is_NA'] for x in d)]}
coh=json.load(open(P/'original_c_multiview_derivation_20261130/wp4/SCREEN_COHORT.json'));F,U,Sx,NA,G=map(set,(coh['F'],coh['U'],coh['S_random_sample'],coh['NA_guards'],coh['explicit_guards']))
ch=[q for q in valid if inv[q]['status']=='valid_changed']
out['S1_completed']={'cohort':26,'valid_pairs':len(valid),'fail_closed':['q150'],'all_valid':pair(valid),'changed_context_only':pair(ch),'q112_unchanged_control':pair(['q112']),
   **{n:pair([q for q in ch if q in s]) for n,s in(('baseline_failures',F),('baseline_uncertainty',U),('stable_success_sample',Sx),('guards_q004_q025_q061',G|NA))},
   'per_question_S1':{q:{'A':S[q,'A'][0]['answer'],'C':S[q,'C'][0]['answer'],'A_correct':S[q,'A'][0]['correct'],'C_correct':S[q,'C'][0]['correct'],'A_f1':S[q,'A'][0]['f1'],'C_f1':S[q,'C'][0]['f1']} for q in valid}}
# WP6 offline aggregation (unchanged Exact Adaptive E5 on saved observations only)
def e5(seq):
    vals=[r['answer'] for r in seq];d=decision(vals)
    if not d['complete']:return {'status':'INCOMPLETE','observed':len(seq),'answers':vals}
    sel=seq[d['selected_index']];return {'status':'complete','used':d['used'],'answer':sel['answer'],'correct':sel['correct'],'official':sel['official'],'f1':sel['f1'],'prefix_oracle':max(r['official'] for r in seq[:d['used']])}
wp6={}
for q in S2Q:
    a,c=S[q,'A'],S[q,'C'];mv=[a[0],c[0],a[1],c[1],c[2]]
    wp6[q]={'A_only_E5':e5(a),'C_only_E5':e5(c),'MultiView_A1_C1_A2_C2_C3':e5(mv),'note':'A-only/C-only need A4,A5/C4,C5 when no 3-vote in first 3: INCOMPLETE, not inferred'}
out['offline_E5_inventory']=wp6
(O/'S2_RESULTS.json').write_text(json.dumps(out,indent=1,ensure_ascii=False))
f=lambda x:round(x,3) if isinstance(x,float) else x
print('S1 completed:');[print(' ',k,{x:f(y) for x,y in v.items() if x in('n_pairs','A_official','C_official','delta_official','delta_accuracy','transitions','official_W_L_T')}) for k,v in out['S1_completed'].items() if isinstance(v,dict) and 'n_pairs' in v]
for k in ('s2_aggregate_s1_sample_only','s2_aggregate_replication_only','s2_aggregate_first_three'):print(k,{a:{x:f(y) for x,y in out[k][a].items()} if a in 'AC' else f(out[k][a]) for a in out[k]})
for q,v in out['questions'].items():print(q,'A',v['samples']['A'][0]['answer'],[r['answer'] for r in v['samples']['A']],'C',[r['answer'] for r in v['samples']['C']],'dOff3',f(v['delta_official_first3']),'dOffRep',f(v['delta_official_replication']))
print(json.dumps({q:{k:(v2.get('status'),v2.get('answer'),v2.get('official')) for k,v2 in v.items() if k!='note'} for q,v in wp6.items()}))
print(out['cost_s2_new'],out['calls_new'])
