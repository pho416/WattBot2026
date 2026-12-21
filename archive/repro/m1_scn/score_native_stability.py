"""Score retained stability repetitions against previously saved native CP observations."""
import ast,collections,csv,gzip,importlib.util,json,re
from pathlib import Path
from wattbot.generation.native_answer import parse_native_answer, ModelResponseError
from wattbot.pipeline.builder import METADATA_CSV, load_metadata_index, validate_and_ground_citations
OUT=Path('outputs/research/cp_native_stability_20261128')
def main():
 m=json.loads((OUT/'NATIVE_STABILITY_REPEAT_MANIFEST.json').read_text());ledger=json.loads((OUT/'NATIVE_STABILITY_EXECUTION_LEDGER.json').read_text());fresh=[json.loads(x) for x in (OUT/'NATIVE_STABILITY_NEW_RESPONSES.jsonl').read_text().splitlines()] if (OUT/'NATIVE_STABILITY_NEW_RESPONSES.jsonl').exists() else []
 req={x['canonical_sha256']:x['request'] for x in map(json.loads,gzip.open(m['request_origin'],'rt'))};ids=set(m['question_order']);gold={x['id']:x for x in csv.DictReader(open('data/raw/train_QA.csv',encoding='utf-8-sig')) if x['id'] in ids}
 spec=importlib.util.spec_from_file_location('official','data/raw/Score.py');sc=importlib.util.module_from_spec(spec);spec.loader.exec_module(sc);meta=load_metadata_index(METADATA_CSV)
 old=json.loads((OUT/'HISTORICAL_STABILITY_OBSERVATIONS.json').read_text());oldrows={r['response_fingerprint']:r for g in old['exact_repeat_groups']+old['model_visible_groups'] for r in g['observations'] if r['question_id'] in ids}
 results={}
 for q in m['question_order']:
  expected=next(x['canonical_sha256'] for x in m['requests'] if x['question_id']==q);body=req[expected];g=gold[q];records=[]
  for r in oldrows.values():
   if r['question_id']==q:
    a={k:r[k] for k in ['request_sha256','request_kind','source','line','answer_value','answer_correct','citations','citation_f1','citation_precision','citation_recall','official_score','abstained']};a['provenance']='historical_exact' if r['request_sha256']==expected else 'historical_model_visible_routing_different';records.append(a)
  for r in fresh:
   if r['question_id']!=q:continue
   assert r['request_sha256']==expected
   try:p=parse_native_answer(r['raw_content'],g['question'],g['answer_unit'],deterministic_v2=True);parse_ok=True
   except ModelResponseError:p={'answer':'is_blank','answer_value':'is_blank','answer_unit':g['answer_unit'],'ref_id':'is_blank','ref_url':'is_blank','supporting_materials':'is_blank','explanation':''};parse_ok=False
   refs=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)',body['messages'][1]['content']));p,_=validate_and_ground_citations(p,visible_refs=refs,metadata_index=meta);bits=sc.row_bits(g,{**p,'answer_unit':g['answer_unit']});pr,rec,f=sc.ref_prf(g['ref_id'],p['ref_id']);cit=p['ref_id']
   if isinstance(cit,str) and cit.startswith('['):
    try:cit=ast.literal_eval(cit)
    except (ValueError,SyntaxError):pass
   if isinstance(cit,list):cit=sorted(cit)
   records.append({'request_sha256':expected,'request_kind':'pinned','provenance':'new_exact','replicate':r['replicate'],'answer_value':p['answer_value'],'answer_correct':bool(bits['val']),'citations':cit,'citation_f1':f,'citation_precision':pr,'citation_recall':rec,'official_score':round(.75*float(bits['val'])+.2*float(bits['ref'])+.05*float(bits['na']),6),'abstained':p['answer_value']=='is_blank','parse_ok':parse_ok,'actual_cost_usd':r['actual_cost_usd'],'usage':r['usage'],'finish_reason':r['finish_reason'],'response_id':r['response_id']})
  exact=[x for x in records if x['request_sha256']==expected];normalize=lambda x:json.dumps(x,sort_keys=True,ensure_ascii=False)
  counts=lambda key:dict(collections.Counter(normalize(x[key]) for x in exact))
  results[q]={'exact_request_sha256':expected,'n_exact':len(exact),'n_fresh':sum(x['provenance']=='new_exact' for x in exact),'correct_count':sum(x['answer_correct'] for x in exact),'answer_value_counts':counts('answer_value'),'citation_set_counts':counts('citations'),'score_counts':counts('official_score'),'abstention_count':sum(x['abstained'] for x in exact),'observations':records}
 result={'execution_status':ledger['status'],'completed_new_responses':len(fresh),'total_actual_cost_usd':str(sum(__import__('decimal').Decimal(x['actual_cost_usd']) for x in fresh)),'semantics':'Exact full body repeats only in main counts. Routing-only historical observations are retained separately. Correctness is official scorer agreement, not scientific ground truth.','questions':results}
 (OUT/'NATIVE_STABILITY_EXPERIMENT_RESULTS.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
 print(json.dumps({q:{k:v for k,v in x.items() if k not in ('observations','exact_request_sha256')} for q,x in results.items()},indent=2))
if __name__=='__main__':main()
