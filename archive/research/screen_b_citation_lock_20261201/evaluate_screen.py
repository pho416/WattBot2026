import collections,csv,gzip,json,re,sys
from decimal import Decimal
from pathlib import Path
R=Path.cwd();sys.path.insert(0,str(R));P=R/'outputs/research';O=P/'screen_b_citation_lock_20261201';B=P/'cp_full60_stability_prep_20261128';D=P/'p0_clean_impl_v2_20261130'
import Score as sc
from repro.stage15.stage15_runner import parse_native_answer
from repro.stage17.submit_pipeline import load_metadata_index,validate_and_ground_citations
Q=['q086','q138','q150','q156','q171','q190','q252','q025','q004','q029','q009','q052','q061'];ledger=json.loads((O/'EXECUTION_LEDGER.json').read_text());records=[json.loads(l) for l in (D/'CITATION_VERIFIER_DRYRUN_PACKETS.jsonl').read_text().splitlines()];packets={r['question_id']:r for r in records};base=json.loads((B/'STABILITY_59_F1_RESULTS.json').read_text());prefix=json.loads((P/'e5_aggregation_audit_20261129/E5_BASELINE_REPRODUCTION.json').read_text());ix={z['question_id']:z['selected_index'] for z in prefix['actual_prefixes'] if z['question_id'] in Q};samples={z['question_id']:z['samples'][ix[z['question_id']]-1] for z in base['questions'] if z['question_id'] in Q};allgold=json.loads((P/'cp_offline_review_20261128/gold_exposed_60.json').read_text());gold={q:allgold[q] for q in Q};meta=load_metadata_index();reqs={}
with gzip.open(B/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt') as f:
 for line in f:
  if not any('"question_id": "'+q+'"' in line or '"question_id":"'+q+'"' in line for q in Q):continue
  z=json.loads(line)
  if z['question_id'] in Q:reqs[z['question_id']]=z['request']
assert set(reqs)==set(Q)
def score(q,raw):
 packet=packets[q]['packet'];p=parse_native_answer(raw,packet['question'],packet['unit'],deterministic_v2=True);visible=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)',reqs[q]['messages'][1]['content']));p,receipt=validate_and_ground_citations(p,visible_refs=visible,metadata_index=meta);g=gold[q];bits=sc.row_bits(g,p);pr,rc,f=sc.ref_prf(g['ref_id'],p['ref_id']);return {'answer':p['answer'],'answer_value':p['answer_value'],'explanation':p['explanation'],'citations':p['ref_id'],'precision':pr,'recall':rc,'f1':f,'official_score':.75*bits['val']+.2*f+.05*bits['na'],'grounding':receipt,'parsed':p}
rows=[]
for q in Q:
 e=next((x for x in ledger['entries'] if x['question_id']==q),None);before=score(q,samples[q]['raw']);row={'question_id':q,'group':packets[q]['cohort'],'status':'not_started','before':before,'baseline_saved_official_score':samples[q]['official_score']};assert abs(before['official_score']-samples[q]['official_score'])<1e-9
 if e:
  row.update(status=e['status'],cost=e.get('cost'),finish_reason=e.get('finish_reason'),raw_model_output=e.get('raw_content'),parsed_proposal=e.get('parsed_proposal'),receipt=e.get('receipt'),answer_lock=e.get('answer_lock'))
  if 'post_lock_response' in e:
   after=score(q,e['post_lock_response']);row.update(status=('proposal_parse_error' if e.get('processing_error') else 'completed'),after=after,delta_official_score=after['official_score']-before['official_score'])
 rows.append(row)
def summary(group):
 xs=[r for r in rows if r['group']==group and 'after' in r];n=len(xs)
 mean=lambda side,k:sum(r[side][k] for r in xs)/n if n else None
 return {'n':n,'before':{k:mean('before',k) for k in ('precision','recall','f1')},'after':{k:mean('after',k) for k in ('precision','recall','f1')},'net_question_points':sum(r['delta_official_score'] for r in xs),'wins':sum(r['delta_official_score']>1e-9 for r in xs),'ties':sum(abs(r['delta_official_score'])<=1e-9 for r in xs),'losses':sum(r['delta_official_score']< -1e-9 for r in xs),'answer_lock_violations':sum(not all(r['answer_lock'].values()) for r in xs),'operations':dict(collections.Counter(op['operation'] for r in xs for op in r['receipt']['operations'])),'rejections':dict(collections.Counter(op['reason'] for r in xs for op in r['receipt']['rejected_operations']))}
spent=sum((Decimal(e['cost']) for e in ledger['entries'] if e['status']=='settled'),Decimal());sums={g:summary(g) for g in ('citation_loss','control')};out={'status':ledger['status'],'starting_committed_usd':ledger['starting_committed_including_q057_once'],'incremental_usd':str(spent),'cumulative_settled_usd':str(Decimal(ledger['starting_committed_including_q057_once'])+spent),'uncertain_reservations':sum(e['status']=='uncertain' for e in ledger['entries']),'summaries':sums,'rows':rows};(O/'SCREEN_B_13Q_RESULTS.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')
cols=['question_id','group','status','before_citations','after_citations','applied_ops','rejected_ops','before_precision','before_recall','before_f1','after_precision','after_recall','after_f1','delta_official_score','cost']
with (O/'SCREEN_B_13Q_RESULTS.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=cols);w.writeheader()
 for r in rows:
  a=r.get('after',{});b=r['before'];rr=r.get('receipt') or {};v={'question_id':r['question_id'],'group':r['group'],'status':r['status'],'before_citations':b['citations'],'after_citations':a.get('citations'),'applied_ops':rr.get('operations'),'rejected_ops':rr.get('rejected_operations'),'before_precision':b['precision'],'before_recall':b['recall'],'before_f1':b['f1'],'after_precision':a.get('precision'),'after_recall':a.get('recall'),'after_f1':a.get('f1'),'delta_official_score':r.get('delta_official_score'),'cost':r.get('cost')};w.writerow({k:json.dumps(x,ensure_ascii=False) if isinstance(x,(dict,list)) else x for k,x in v.items()})
for r in rows:print(r['question_id'],r['status'],r['before']['citations'],'->',r.get('after',{}).get('citations'),'delta',r.get('delta_official_score'),'receipt',r.get('receipt'))
print('summaries',json.dumps(sums),'cumulative',out['cumulative_settled_usd'],'status',out['status'])
