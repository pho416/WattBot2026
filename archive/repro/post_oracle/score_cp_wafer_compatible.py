"""Score the saved compatible-reuse comparison; no paid calls."""
import csv,gzip,importlib.util,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from wattbot.common import digest
from wattbot.generation.native_answer import ModelResponseError, parse_native_answer
from wattbot.pipeline.builder import METADATA_CSV, load_metadata_index, validate_and_ground_citations
OUT=ROOT/'outputs/research/post_oracle_cp_60q_prep_20261127'
def main():
 m=json.loads((OUT/'CP_60Q_WAFER_COMPAT_RUN_MANIFEST.json').read_text());ledger=json.loads((OUT/'CP_60Q_WAFER_EXECUTION_LEDGER.json').read_text());reqs={r['effective_sha256']:r['request'] for r in map(json.loads,gzip.open(OUT/'CP_60Q_WAFER_REQUESTS.jsonl.gz','rt'))};train={r['id']:r for r in csv.DictReader((ROOT/'data/raw/train_QA.csv').open(encoding='utf-8-sig'))};hist={r['question_id']:r for r in csv.DictReader((ROOT/'outputs/research/post_oracle_rv2_s_20261127/rv2_tbl_60q_prep/RV2_TBL_60Q_PAIRED.csv').open())}
 spec=importlib.util.spec_from_file_location('official_score',ROOT/'data/raw/Score.py');sc=importlib.util.module_from_spec(spec);spec.loader.exec_module(sc);meta=load_metadata_index(METADATA_CSV);caches={};cells={}
 for row in m['rows']:
  q=row['question_id'];p=ROOT/row['store'];sha=row['response_sha256']
  if not p.exists():continue
  if p not in caches:
   records=list(map(json.loads,p.open(encoding='utf8')));caches[p]={}
   for r in records:caches[p].setdefault(r['request_sha256'],[]).append(r)
  candidates=caches[p].get(sha,[]);sourceq=row.get('source_question_id',q)
  candidates=[r for r in candidates if (r.get('question_id')==sourceq or [sourceq,row['arm']] in r.get('rows',[]) or any(x[0]==sourceq for x in r.get('rows',[]))) and r.get('provider')=='Wafer']
  if not candidates:continue
  r=candidates[0];effective=row['effective_sha256'];assert digest(reqs[effective])==effective and r['request_sha256']==sha
  g=train[q]
  try:ans=parse_native_answer(r['raw_content'],g['question'],g['answer_unit'],deterministic_v2=True)
  except ModelResponseError:ans={'answer':'is_blank','answer_value':'is_blank','answer_unit':g['answer_unit'],'ref_id':'is_blank','ref_url':'is_blank','supporting_materials':'is_blank','explanation':''}
  visible=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)',reqs[effective]['messages'][1]['content']));ans,_=validate_and_ground_citations(ans,visible_refs=visible,metadata_index=meta)
  bits=sc.row_bits(g,{**ans,'answer_unit':g['answer_unit']});_,_,f1=sc.ref_prf(g['ref_id'],ans['ref_id']);score=round(.75*float(bits['val'])+.20*float(bits['ref'])+.05*float(bits['na']),4)
  cells[q,row['arm']]={'score':score,'answer_correct':bool(bits['val']),'answer_value':ans['answer_value'],'ref_id':ans['ref_id'],'citation_f1':round(f1,4),'false_abstention':not sc.is_blank(g['answer_value']) and sc.is_blank(ans['answer_value']),'raw_content':r['raw_content'],'effective_sha256':effective,'response_sha256':sha,'reuse_class':row['reuse_class'],'response_store':row['store'],'finish_reason':r.get('finish_reason')}
 rows=[]
 for q in sorted({r['question_id'] for r in m['rows']}):
  if (q,'baseline') not in cells or (q,'cp') not in cells:continue
  b=cells[q,'baseline'];c=cells[q,'cp'];screen=any('screen' in x['response_store'].lower() or 'factorial_fresh_responses' in x['response_store'] for x in (b,c))
  rows.append({'question_id':q,'baseline':b,'cp':c,'delta':round(c['score']-b['score'],4),'answer_regression':b['answer_correct'] and not c['answer_correct'],'answer_correction':c['answer_correct'] and not b['answer_correct'],'citation_f1_delta':round(c['citation_f1']-b['citation_f1'],4),'false_abstention_regression':c['false_abstention'] and not b['false_abstention'],'screening_response_reused':screen,'historical_backbone_score':float(hist[q]['tbl_score']),'historical_backbone_answer':hist[q]['tbl_pred']})
 def aggregate(rs):
  n=len(rs)
  if not n:return {'n':0}
  return {'n':n,'baseline_official':round(sum(r['baseline']['score'] for r in rs)/n,4),'cp_official':round(sum(r['cp']['score'] for r in rs)/n,4),'paired_delta':round(sum(r['delta'] for r in rs)/n,4),'baseline_answer_correct':sum(r['baseline']['answer_correct'] for r in rs),'cp_answer_correct':sum(r['cp']['answer_correct'] for r in rs),'baseline_citation_f1':round(sum(r['baseline']['citation_f1'] for r in rs)/n,4),'cp_citation_f1':round(sum(r['cp']['citation_f1'] for r in rs)/n,4),'baseline_false_abstentions':sum(r['baseline']['false_abstention'] for r in rs),'cp_false_abstentions':sum(r['cp']['false_abstention'] for r in rs),'wins':[{'question_id':r['question_id'],'delta':r['delta']} for r in rs if r['delta']>0],'losses':[{'question_id':r['question_id'],'delta':r['delta']} for r in rs if r['delta']<0],'answer_regressions':[r['question_id'] for r in rs if r['answer_regression']],'answer_corrections':[r['question_id'] for r in rs if r['answer_correction']],'false_abstention_regressions':[r['question_id'] for r in rs if r['false_abstention_regression']]}
 excluded=[r['question_id'] for r in rows if r['screening_response_reused']];out={'execution_status':ledger['status'],'complete_pairs':len(rows),'expected_pairs':60,'primary':aggregate(rows),'historical_frozen_backbone_official':0.8934,'sensitivity_excluding_reused_screening_responses':{'excluded_question_ids':excluded,'result':aggregate([r for r in rows if not r['screening_response_reused']]),'note':'exclude a pair if either selected baseline or CP response comes from a screening store; remaining development questions are not untouched'},'q004_historical_regression_unwaived':True,'reuse_group_counts':m['reuse_group_counts'],'unresolved_ledger_entries':[e for e in ledger['entries'] if e['status'] not in ('completed','cancelled')],'pairs':rows}
 (OUT/'CP_60Q_WAFER_COMPAT_RESULTS.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')
 print(json.dumps({k:v for k,v in out.items() if k!='pairs'},indent=2))
if __name__=='__main__':main()
