"""Score only completed, frozen screening responses; no inference."""
import csv,gzip,importlib.util,json,re
from pathlib import Path
from repro.m1_scn.wafer_preflight import OUT,canonical
from wattbot.generation.native_answer import ModelResponseError, parse_native_answer
from wattbot.pipeline.builder import load_metadata_index, METADATA_CSV, validate_and_ground_citations
ROOT=Path('.')
def main():
 m=json.loads((OUT/'M1_SCN_WAFER_MANIFEST.json').read_text()); req={r['canonical_sha256']:r for r in map(json.loads,gzip.open(OUT/'M1_SCN_WAFER_REQUESTS.jsonl.gz','rt'))}; rows=[json.loads(x) for x in (OUT/'M1_SCN_SCREENING_RESPONSES.jsonl').open()]
 gold={r['id']:r for r in csv.DictReader((ROOT/'data/raw/train_QA.csv').open(encoding='utf-8-sig')) if r['id'] in m['cohort']}
 spec=importlib.util.spec_from_file_location('official_score',ROOT/'data/raw/Score.py');sc=importlib.util.module_from_spec(spec);spec.loader.exec_module(sc);meta=load_metadata_index(METADATA_CSV);cells={}
 for r in rows:
  q,a=r['question_id'],r['arm']; b=req[r['request_sha256']]['request'];assert canonical(b)==r['request_sha256'];g=gold[q]
  try:p=parse_native_answer(r['raw_content'],g['question'],g['answer_unit'],deterministic_v2=True);parse_ok=True
  except ModelResponseError:p={'answer':'is_blank','answer_value':'is_blank','answer_unit':g['answer_unit'],'ref_id':'is_blank','ref_url':'is_blank','supporting_materials':'is_blank','explanation':''};parse_ok=False
  refs=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)',b['messages'][1]['content']));p,_=validate_and_ground_citations(p,visible_refs=refs,metadata_index=meta)
  bits=sc.row_bits(g,{**p,'answer_unit':g['answer_unit']});pr,rec,f1=sc.ref_prf(g['ref_id'],p['ref_id']);score=.75*float(bits['val'])+.20*float(bits['ref'])+.05*float(bits['na'])
  cells[q,a]={'official_score':score,'answer_correct':bool(bits['val']),'answer_value':p.get('answer_value'),'ref_id':p.get('ref_id'),'citation_precision':pr,'citation_recall':rec,'citation_f1':f1,'false_abstention':p.get('answer_value')=='is_blank' and q not in ('q061','q112'),'parse_ok':parse_ok,'usage':r['usage'],'actual_cost_usd':r['actual_cost_usd'],'elapsed_seconds':r['elapsed_seconds'],'finish_reason':r['finish_reason']}
 comparisons={}
 for a in ('M1_S','M1_C','M1_N'):
  qs=[q for q in m['cohort'] if (q,'A') in cells and (q,a) in cells];trans=[]
  for q in qs:
   base=cells[q,'A'];v=cells[q,a];trans.append({'question_id':q,'A':base,'treatment':v,'score_delta':round(v['official_score']-base['official_score'],6),'correct_to_wrong':base['answer_correct'] and not v['answer_correct']})
  def avg(arm,key):return sum(float(cells[q,arm][key]) for q in qs)/len(qs) if qs else None
  comparisons[a]={'matched_question_count':len(qs),'baseline':{k:avg('A',k) for k in ('official_score','answer_correct','citation_precision','citation_recall','citation_f1','false_abstention')},'treatment':{k:avg(a,k) for k in ('official_score','answer_correct','citation_precision','citation_recall','citation_f1','false_abstention')},'transitions':trans}
 result={'execution':json.loads((OUT/'M1_SCN_SCREENING_EXECUTION_LEDGER.json').read_text()),'completed_responses':len(rows),'comparisons':comparisons,'note':'Partial matched results are descriptive, not full-screen acceptance decisions. Official citation agreement does not establish semantic source support.'}
 (OUT/'M1_SCN_SCREENING_RESULTS.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print('scored',len(rows),'matched',{a:comparisons[a]['matched_question_count'] for a in comparisons})
if __name__=='__main__':main()
