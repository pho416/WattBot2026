import csv,json,re,sys
from decimal import Decimal
from pathlib import Path
R=Path.cwd();sys.path.insert(0,str(R));P=R/'outputs/research';O=P/'candidate_v2_v2f_reduce_replay_20261130'
import Score as sc
from repro.stage17.submit_pipeline import load_metadata_index,validate_and_ground_citations
Q=['q029','q252','q025','q052','q183','q009','q061'];ledger=json.loads((O/'EXECUTION_LEDGER.json').read_text());goldall=json.loads((P/'cp_offline_review_20261128/gold_exposed_60.json').read_text());gold={q:goldall[q] for q in Q};old=json.loads((P/'candidate_v2_chunked_extraction_step2_20261130/PHASE_B_7Q_RESULTS.json').read_text());oldrows={r['question_id']:r for r in old['rows']};meta=load_metadata_index();rows=[]
for q in Q:
 prev=oldrows[q];entry=next((e for e in ledger['entries'] if e['question_id']==q),None);r={'question_id':q,'status':'not_started','baseline_e5':prev['baseline_e5'],'step2':{k:prev.get(k) for k in ('answer','citations','official','precision','recall','f1','status')}}
 if entry:
  r.update(status=entry['status'],finish_reason=entry.get('finish_reason'),cost=entry.get('cost'),raw_response=entry.get('raw_content'))
  if 'parsed' in entry:
   vis=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)',entry['request']['messages'][1]['content']));p,receipt=validate_and_ground_citations(entry['parsed'],visible_refs=vis,metadata_index=meta);g=gold[q];bits=sc.row_bits(g,p);pr,rc,f=sc.ref_prf(g['ref_id'],p['ref_id']);r.update(status='completed',answer=p['answer_value'],citations=p['ref_id'],is_blank=p['answer_value']=='is_blank',answer_correct=bool(bits['val']),precision=pr,recall=rc,f1=f,official=.75*bits['val']+.2*f+.05*bits['na'],parsed=p,grounding=receipt,gold_answer=g.get('answer_value'),gold_citations=g.get('ref_id'),gold_is_NA=g.get('is_NA'))
 rows.append(r)
spent=sum((Decimal(e['cost']) for e in ledger['entries'] if e['status']=='settled'),Decimal());out={'status':ledger['status'],'starting_committed_usd':ledger['starting_committed_including_q057_once'],'incremental_usd':str(spent),'cumulative_settled_usd':str(Decimal(ledger['starting_committed_including_q057_once'])+spent),'unsettled_reservations':sum(e['status']=='uncertain' for e in ledger['entries']),'rows':rows}
(O/'V2F_7Q_RESULTS.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
cols=['question_id','status','answer','citations','official','precision','recall','f1','finish_reason','is_blank','cost','baseline_e5','step2']
with (O/'V2F_7Q_RESULTS.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=cols);w.writeheader()
 for r in rows:w.writerow({k:json.dumps(r.get(k),ensure_ascii=False) if isinstance(r.get(k),(dict,list)) else r.get(k) for k in cols})
for r in rows:print(r['question_id'],r['status'],'answer',r.get('answer'),'refs',r.get('citations'),'gold',r.get('gold_answer'),r.get('gold_citations'),'score',r.get('official'),'p/r/f',r.get('precision'),r.get('recall'),r.get('f1'))
print('spend',out['cumulative_settled_usd'],'status',out['status'])
