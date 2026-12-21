"""Score available saved factorial responses and paired per-question effects; no dispatch."""
import csv,gzip,importlib.util,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from wattbot.generation.native_answer import ModelResponseError, parse_native_answer
from wattbot.pipeline.builder import load_metadata_index, METADATA_CSV, validate_and_ground_citations
from wattbot.common import digest
OUT=ROOT/'outputs/research/post_oracle_placement_20261127'
def main():
 m=json.loads((OUT/'factorial_screening_manifest.json').read_text());req={r['canonical_sha256']:r['request'] for r in map(json.loads,gzip.open(OUT/'factorial_requests.jsonl.gz','rt'))};fresh={}
 fp=OUT/'factorial_fresh_responses.jsonl'
 if fp.exists():fresh={r['request_sha256']:r for r in map(json.loads,fp.open())}
 cache={};train={r['id']:r for r in csv.DictReader((ROOT/'data/raw/train_QA.csv').open(encoding='utf-8-sig'))}
 sp=importlib.util.spec_from_file_location('official_score',ROOT/'data/raw/Score.py');sc=importlib.util.module_from_spec(sp);sp.loader.exec_module(sc);meta=load_metadata_index(METADATA_CSV)
 cells={};raw176={}
 for row in m['requests']:
  sha=row['canonical_sha256'];q=row['question_id'];response=fresh.get(sha)
  if response is None and row['response_store']:
   path=ROOT/row['response_store']
   if path not in cache:cache[path]={r['request_sha256']:r for r in map(json.loads,path.open(encoding='utf8'))}
   response=cache[path].get(sha)
  if response is None:continue
  assert response['request_sha256']==sha and digest(req[sha])==sha
  raw=response['raw_content'];g=train[q]
  try:p=parse_native_answer(raw,g['question'],g['answer_unit'],deterministic_v2=True)
  except ModelResponseError:p={'answer':'is_blank','answer_value':'is_blank','answer_unit':g['answer_unit'],'ref_id':'is_blank','ref_url':'is_blank','supporting_materials':'is_blank','explanation':''}
  refs=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)',req[sha]['messages'][1]['content']));p,_=validate_and_ground_citations(p,visible_refs=refs,metadata_index=meta)
  bits=sc.row_bits(g,{**p,'answer_unit':g['answer_unit']});_,_,f1=sc.ref_prf(g['ref_id'],p['ref_id']);score=round(.75*float(bits['val'])+.20*float(bits['ref'])+.05*float(bits['na']),4)
  cells[q,row['arm']]={'score':score,'answer_correct':bool(bits['val']),'answer_value':p['answer_value'],'citation_f1':round(f1,4),'request_sha256':sha,'response_source':row['response_store'] or 'factorial_fresh_responses.jsonl','finish_reason':response.get('finish_reason')}
  if q=='q176':raw176[row['arm']]={'raw_content':raw,'parsed_answer':p.get('answer'),'parsed_answer_value':p.get('answer_value'),'request_sha256':sha}
 out=[]
 for q in m['design']['qids']:
  if not all((q,a) in cells for a in ('B','P','C','CP')):continue
  b,p,c,cp=[cells[q,a] for a in ('B','P','C','CP')];delta=lambda x,y:round(x['score']-y['score'],4)
  role=next(x['role'] for x in m['requests'] if x['question_id']==q)
  out.append({'question_id':q,'role':role,'cells':dict(zip(('B','P','C','CP'),(b,p,c,cp))),'placement_without_child':delta(p,b),'placement_with_child':delta(cp,c),'child_without_placement':delta(c,b),'child_with_placement':delta(cp,p),'interaction':round(cp['score']-c['score']-p['score']+b['score'],4),'control_answer_regressions':[a for a,x in [('P',p),('C',c),('CP',cp)] if b['answer_correct'] and not x['answer_correct']]})
 result={'execution':json.loads((OUT/'factorial_execution_ledger.json').read_text()),'cell_count':len(cells),'complete_paired_questions':len(out),'results':out,'q176_exact_raw_responses':raw176,'note':'Per-question score contrasts; response generation variance and historical reuse limit causal certainty. q004 remains unresolved regardless of result.'}
 (OUT/'factorial_screening_results.json').write_text(json.dumps(result,indent=2,ensure_ascii=False))
 print('scored cells',len(cells),'complete questions',len(out))
 for x in out:print(x['question_id'],x['role'],*[x[k] for k in ('placement_without_child','placement_with_child','child_without_placement','child_with_placement','interaction')],x['control_answer_regressions'])
if __name__=='__main__':main()
