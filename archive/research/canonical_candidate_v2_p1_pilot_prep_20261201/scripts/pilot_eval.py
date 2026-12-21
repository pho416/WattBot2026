"""Offline evidence-coverage evaluation of pilot arms. Gold refs are used ONLY here, for scoring; no routing/generation sees them.
No answer scoring is performed: coverage is not an answer-quality claim."""
import json,csv,ast,glob,os,sys
R='outputs/research/'; P=R+'canonical_candidate_v2_p1_pilot_prep_20261201/'
gold={r['id']:r for r in csv.DictReader(open('data/raw/train_QA.csv',encoding='utf-8-sig'))}
man=json.load(open(P+'PILOT_MANIFEST.json')); arms=json.load(open(P+'arm_queries.json'))
def grefs(q):
    try: return set(ast.literal_eval(gold[q]['ref_id']))
    except Exception: return set()
rows=[]
for q in man['cohort']:
    pj=P+f'pilot_{q}.json'; pil=json.load(open(pj)) if os.path.exists(pj) else None
    qa=dict(arms[q]); 
    if pil: qa['B']=pil['arm_B_queries']
    for arm,qs in qa.items():
        f=P+f'build_IN_{q}_{arm}/checkpoint_validate_dry_run.jsonl'
        if not os.path.exists(f): rows.append({'qid':q,'arm':arm,'queries':qs,'context':'not built'}); continue
        r=json.loads(open(f).read().splitlines()[0]); rc=r['receipt']; vis=set(rc['visible_ref_ids']); g=grefs(q)
        rows.append({'qid':q,'arm':arm,'queries':qs,'n_queries':len(qs),'wire_bytes':rc['final_wire_bytes'],'n_sources':len(vis),'gold_refs':sorted(g),'gold_ref_recall':round(len(g&vis)/len(g),3) if g else None,'gold_refs_missing':sorted(g-vis),
                     'recovery_nodes':(rc.get('cp') or {}).get('recovery',{}).get('selected_node_ids'),'request_sha':rc['final_request_sha256'][:12]})
summ={'cohort':man['cohort'],'rows':rows,'p1':{}}
for q in man['cohort']:
    pj=P+f'pilot_{q}.json'
    if os.path.exists(pj):
        d=json.load(open(pj)); b=d['arm_B_repair']; p1=b['p1']
        summ['p1'][q]={'p1_calls':d['p1_calls'],'finish_reason':p1.get('finish_reason'),'planner_status':p1.get('planner_status'),'candidates':p1.get('candidates'),'accepted':b.get('added_queries'),'rejected':b.get('rejected_candidates'),'execution_source':b.get('execution_source'),'usage':p1.get('usage')}
recall={ (r['qid'],r['arm']):r.get('gold_ref_recall') for r in rows}
reg=[]; 
for q in man['cohort']:
    a,b=recall.get((q,'A')),recall.get((q,'B'))
    if a is not None and b is not None and b<a-1e-9: reg.append({'qid':q,'A':a,'B':b})
summ['coverage_regressions_B_vs_A']=reg; summ['q221_luccioni2025c']={arm:('luccioni2025c' in set(grefs('q221'))-set(next((r['gold_refs_missing'] for r in rows if r['qid']=='q221' and r['arm']==arm),[]))) for arm in ('A','B','H') if any(r['qid']=='q221' and r['arm']==arm and r.get('gold_ref_recall') is not None for r in rows)}
json.dump(summ,open(P+'PILOT_EVAL.json','w'),indent=1,ensure_ascii=False)
for r in rows: print(r['qid'],r['arm'],{k:r.get(k) for k in('n_queries','wire_bytes','n_sources','gold_ref_recall','gold_refs_missing','context')})
print('q221 luccioni2025c in context by arm:',summ['q221_luccioni2025c'])
