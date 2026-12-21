"""Score saved 59q native samples with official F1; no network or new inference."""
import collections,gzip,json,linecache,re,statistics,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
import Score as sc
from wattbot.generation.native_answer import parse_native_answer, ModelResponseError
from wattbot.pipeline.builder import load_metadata_index, validate_and_ground_citations
P=ROOT/'outputs/research/cp_full60_stability_prep_20261128';G=ROOT/'outputs/research/cp_offline_review_20261128/gold_exposed_60.json'
def mean(xs):return sum(xs)/len(xs) if xs else None
def main():
 inv=json.load(open(P/'STABILITY_EXACT_REUSE_INVENTORY.json'));ledger=json.load(open(P/'STABILITY_59_EXECUTION_LEDGER.json'));fresh=[json.loads(l) for l in open(P/'STABILITY_59_FRESH_RESPONSES.jsonl')];assert len(fresh)==len([e for e in ledger['entries'] if e['status']=='completed'])
 gold=json.load(open(G));meta=load_metadata_index();req={r['question_id']:r['request'] for r in map(json.loads,gzip.open(P/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt'))};byq=collections.defaultdict(list)
 for r in inv['rows']:
  q=r['question_id']
  if q=='q057':continue
  for z in r['reused_responses']:
   rec=json.loads(linecache.getline(str(ROOT/z['source']),z['line']));assert rec['request_sha256']==r['request_sha256'];byq[q].append({'origin':'reused','source':z['source'],'line':z['line'],'response_id':z['response_id'],'raw':rec['raw_content'],'usage':rec.get('usage'),'cost':rec.get('actual_cost_usd')})
 for x in fresh:
  q=x['question_id'];assert q!='q057';byq[q].append({'origin':'fresh','sample_number':x['sample_number'],'response_id':x.get('response_id'),'raw':x['raw_content'],'usage':x.get('usage'),'cost':x['actual_cost_usd'],'latency':x.get('elapsed_seconds')})
 results=[]
 for rr in inv['rows']:
  q=rr['question_id']
  if q=='q057':continue
  g=gold[q];visible=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)',req[q]['messages'][1]['content']));samples=[]
  for z in byq[q]:
   try:p=parse_native_answer(z['raw'],g['question'],g['answer_unit'],deterministic_v2=True);parse_ok=True
   except ModelResponseError:p={'answer':'is_blank','answer_value':'is_blank','answer_unit':g['answer_unit'],'ref_id':'is_blank','ref_url':'is_blank','supporting_materials':'is_blank','explanation':'parse failure'};parse_ok=False
   p,_=validate_and_ground_citations(p,visible_refs=visible,metadata_index=meta);sub={'answer_value':p['answer_value'],'answer_unit':g['answer_unit'],'ref_id':p['ref_id']};bits=sc.row_bits(g,sub);pr,rc,f=sc.ref_prf(g['ref_id'],p['ref_id']);j=sc.ref_overlap_score(g['ref_id'],p['ref_id']);score=.75*bits['val']+.2*f+.05*bits['na'];old=.75*bits['val']+.2*j+.05*bits['na'];samples.append({**z,'parsed':p,'parse_ok':parse_ok,'correct':bool(bits['val']),'f1':f,'precision':pr,'recall':rc,'jaccard':j,'official_score':score,'historical_jaccard_score':old,'abstained':sc.is_blank(p['answer_value'])})
  vals=collections.Counter(x['parsed']['answer_value'] for x in samples);refsets=collections.Counter('|'.join(sorted(sc.canon_refs(x['parsed']['ref_id']))) for x in samples);scorecounts=collections.Counter(f"{x['official_score']:.8f}" for x in samples)
  if samples:
   max_count=max(vals.values());major=[v for v,n in vals.items() if n==max_count];winner=next(x for x in samples if x['parsed']['answer_value'] in major) if max_count>len(samples)/2 else samples[0]
   oracle_score=max(x['official_score'] for x in samples);oracle_correct=any(x['correct'] for x in samples)
  else:winner=None;oracle_score=None;oracle_correct=False
  reduced=[x for x in samples if not (x['origin']=='reused' and not x['response_id'])]
  results.append({'question_id':q,'expected_samples':5,'n':len(samples),'n_missing':max(0,5-len(samples)),'answer_values':dict(vals),'citation_sets':dict(refsets),'official_score_distribution':dict(scorecounts),'accuracy':mean([x['correct'] for x in samples]),'citation_f1_mean':mean([x['f1'] for x in samples]),'score_mean':mean([x['official_score'] for x in samples]),'abstention_count':sum(x['abstained'] for x in samples),'ensemble':{'policy':'strict majority answer_value; no majority uses first frozen sample; preserve chosen citations','answer':winner['parsed']['answer_value'],'score':winner['official_score'],'correct':winner['correct'],'refs':winner['parsed']['ref_id'],'max_vote_count':max_count,'fallback_no_majority':max_count<=len(samples)/2} if winner else None,'oracle':{'any_correct':oracle_correct,'best_score':oracle_score},'sensitivity_no_unidentified_reused':{'n':len(reduced),'accuracy':mean([x['correct'] for x in reduced]),'citation_f1_mean':mean([x['f1'] for x in reduced]),'score_mean':mean([x['official_score'] for x in reduced])},'samples':samples})
 valid=[x for x in results if x['n']]; reduced=[x for x in results if x['sensitivity_no_unidentified_reused']['n']];complete=[x for x in results if x['n']==5];e=[x for x in complete if x['ensemble']];summary={'ledger_status':ledger['status'],'n_questions':len(results),'questions_with_any_samples':len(valid),'five_sample_complete':len(complete),'fresh_responses':len(fresh),'reused_responses':sum(sum(s['origin']=='reused' for s in x['samples']) for x in results),'missing_provider_id_reused':sum(sum(s['origin']=='reused' and not s['response_id'] for s in x['samples']) for x in results),'equal_question_weighted':{'accuracy':mean([x['accuracy'] for x in valid]),'citation_f1':mean([x['citation_f1_mean'] for x in valid]),'official_score':mean([x['score_mean'] for x in valid])},'sensitivity_no_unidentified_reused':{'questions_with_samples':len(reduced),'accuracy':mean([x['sensitivity_no_unidentified_reused']['accuracy'] for x in reduced]),'citation_f1':mean([x['sensitivity_no_unidentified_reused']['citation_f1_mean'] for x in reduced]),'official_score':mean([x['sensitivity_no_unidentified_reused']['score_mean'] for x in reduced])},'ensemble_complete_questions':{'n':len(e),'accuracy':mean([x['ensemble']['correct'] for x in e]),'official_score':mean([x['ensemble']['score'] for x in e]),'no_majority_fallbacks':sum(x['ensemble']['fallback_no_majority'] for x in e)},'oracle_complete_questions':{'n':len(complete),'any_correct_count':sum(x['oracle']['any_correct'] for x in complete),'best_score_mean':mean([x['oracle']['best_score'] for x in complete])},'q057':'excluded: unresolved reservation, no retry','scoring':'Score.py document F1; Jaccard only historical diagnostic','caveats':['oracle uses gold and cannot be deployed','reused records without response IDs may not prove independent observations','historical generation/backend revisions unknown','ensemble is a post-hoc descriptive replay, not validated policy']}
 out={'summary':summary,'questions':results};(P/'STABILITY_59_F1_RESULTS.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n');print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
