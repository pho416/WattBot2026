"""Score available pinned response pairs; no paid calls or dispatch."""
import csv,gzip,importlib.util,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from wattbot.common import digest
from wattbot.generation.native_answer import ModelResponseError, parse_native_answer
from wattbot.pipeline.builder import METADATA_CSV, load_metadata_index, validate_and_ground_citations
OUT=ROOT/'outputs/research/post_oracle_cp_60q_prep_20261127'
def main():
 m=json.loads((OUT/'CP_60Q_WAFER_PREFLIGHT.json').read_text());old=json.loads((OUT/'CP_60Q_MANIFEST.json').read_text());ledger=json.loads((OUT/'CP_60Q_WAFER_EXECUTION_LEDGER.json').read_text());reqs={r['effective_sha256']:r['request'] for r in map(json.loads,gzip.open(OUT/'CP_60Q_WAFER_REQUESTS.jsonl.gz','rt'))}
 path=OUT/'CP_60Q_WAFER_NEW_RESPONSES.jsonl';responses={r['request_sha256']:r for r in map(json.loads,path.open())} if path.exists() else {};train={r['id']:r for r in csv.DictReader((ROOT/'data/raw/train_QA.csv').open(encoding='utf-8-sig'))}
 historical={r['question_id']:r for r in csv.DictReader((ROOT/'outputs/research/post_oracle_rv2_s_20261127/rv2_tbl_60q_prep/RV2_TBL_60Q_PAIRED.csv').open())};meta=load_metadata_index(METADATA_CSV)
 spec=importlib.util.spec_from_file_location('official_score',ROOT/'data/raw/Score.py');sc=importlib.util.module_from_spec(spec);spec.loader.exec_module(sc)
 results={}
 for row in m['rows']:
  sha=row['effective_sha256'];q=row['question_id'];r=responses.get(sha)
  if r is None:continue
  assert digest(reqs[sha])==sha and r['provider']=='Wafer';g=train[q]
  try:p=parse_native_answer(r['raw_content'],g['question'],g['answer_unit'],deterministic_v2=True)
  except ModelResponseError:p={'answer':'is_blank','answer_value':'is_blank','answer_unit':g['answer_unit'],'ref_id':'is_blank','ref_url':'is_blank','supporting_materials':'is_blank','explanation':''}
  vis=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)',reqs[sha]['messages'][1]['content']));p,_=validate_and_ground_citations(p,visible_refs=vis,metadata_index=meta)
  bits=sc.row_bits(g,{**p,'answer_unit':g['answer_unit']});_,_,f1=sc.ref_prf(g['ref_id'],p['ref_id']);s=round(.75*float(bits['val'])+.20*float(bits['ref'])+.05*float(bits['na']),4)
  results.setdefault(q,{})[row['arm']]={'score':s,'answer_correct':bool(bits['val']),'answer_value':p['answer_value'],'ref_id':p['ref_id'],'citation_f1':round(f1,4),'false_abstention':not sc.is_blank(g['answer_value']) and sc.is_blank(p['answer_value']),'raw_content':r['raw_content'],'request_sha256':sha,'finish_reason':r['finish_reason']}
 paired=[]
 for q,arms in sorted(results.items()):
  if not {'baseline','cp'}<=arms.keys():continue
  b=arms['baseline'];c=arms['cp'];paired.append({'question_id':q,'baseline':b,'cp':c,'delta':round(c['score']-b['score'],4),'answer_regression':b['answer_correct'] and not c['answer_correct'],'answer_correction':c['answer_correct'] and not b['answer_correct'],'citation_f1_delta':round(c['citation_f1']-b['citation_f1'],4),'false_abstention_regression':c['false_abstention'] and not b['false_abstention'],'historical_score':float(historical[q]['tbl_score']),'historical_answer_value':historical[q]['tbl_pred']})
 def summary(rows):
  n=len(rows)
  if not n:return {'n':0}
  return {'n':n,'baseline_official':round(sum(r['baseline']['score'] for r in rows)/n,4),'cp_official':round(sum(r['cp']['score'] for r in rows)/n,4),'paired_delta':round(sum(r['delta'] for r in rows)/n,4),'baseline_correct':sum(r['baseline']['answer_correct'] for r in rows),'cp_correct':sum(r['cp']['answer_correct'] for r in rows),'answer_regressions':[r['question_id'] for r in rows if r['answer_regression']],'answer_corrections':[r['question_id'] for r in rows if r['answer_correction']],'score_regressions':[{'question_id':r['question_id'],'delta':r['delta']} for r in rows if r['delta']<0],'score_gains':[{'question_id':r['question_id'],'delta':r['delta']} for r in rows if r['delta']>0],'false_abstention_regressions':[r['question_id'] for r in rows if r['false_abstention_regression']]}
 exclude=set(old['sensitivity_excluding_reused_screening_responses']['excluded_question_ids']);result={'status':ledger['status'],'completed_unique_responses':len(responses),'complete_pairs':len(paired),'total_pairs':60,'primary':summary(paired),'primary_is_complete':len(paired)==60,'historical_reference':0.8934,'sensitivity_excluding_old_screening_questions':{'excluded_ids':sorted(exclude),'summary':summary([r for r in paired if r['question_id'] not in exclude]),'note':'All pinned responses are fresh; this sensitivity additionally removes questions with screening-response reuse in the former unpinned plan. Development questions remain exposed.'},'q004':'mandatory and unwaived; see row','paired':paired,'ledger_status':ledger['status']}
 (OUT/'CP_60Q_WAFER_RESULTS.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
 print(json.dumps({k:v for k,v in result.items() if k!='paired'},indent=2))
if __name__=='__main__':main()
