import collections,gzip,hashlib,json,sys
from pathlib import Path
R=Path(__file__).resolve().parents[3];P=R/'outputs/research';O=Path(__file__).parent;sys.path[:0]=[str(R),str(P/'hierarchical_group_promotion_20261130')];from builder import build_arm
from wattbot.common import digest
spec=json.load(open(O/'FROZEN_RANKING_INPUTS.json'));labels=json.load(open(O/'EVALUATION_LABELS.json'));p=O/'B_FULL_CONTEXT_SCORES.jsonl';new=[json.loads(l) for l in open(p)] if p.exists() else [];by={(x['question_id'],x['occurrence_1based']):x for x in new if x['status']=='ok'};assert len(by)==len([x for x in new if x['status']=='ok'])
orig={x['question_id']:x['request'] for x in map(json.loads,gzip.open(P/'cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if x['question_id'] in ('q029','q004')}; results={}
for q,d in spec['cases'].items():
 cands=d['candidates'];n=len(cands);scoreA={x['occurrence_1based']:x['pointwise_A'] for x in cands};scoreB={}
 for x in cands:
  i=x['occurrence_1based'];r=by.get((q,i));cached=x.get('cached_B')
  if r:
   assert r['evidence_sha256']==x['evidence_sha256'] and r['question_sha256']==hashlib.sha256(d['question'].encode()).hexdigest() and not r['truncated'];scoreB[i]=r['score']
  elif cached:scoreB[i]=cached['score']
 orderA=sorted(scoreA,key=lambda i:(-scoreA[i],i));rankA={v:i+1 for i,v in enumerate(orderA)};missing=n-len(scoreB)
 def bounds(i):
  if i not in scoreB:return [1,n]
  lower=1+sum(v>scoreB[i] or (v==scoreB[i] and j<i) for j,v in scoreB.items());return [lower,lower+missing]
 target=labels[q]['support'];comp=labels[q]['competing'];recall={}
 for k in [1,3,5,10]:
  recall[str(k)]={'A':sum(rankA[i]<=k for i in target)/len(target),'B_lower_bound':sum(bounds(i)[1]<=k for i in target)/len(target),'B_upper_bound':sum(bounds(i)[0]<=k for i in target)/len(target)}
 relevant={str(i):{'ref_id':cands[i-1]['ref_id'],'A_rank':rankA[i],'A_score':scoreA[i],'B_score':scoreB.get(i),'B_rank_bounds':bounds(i),'B_rank_exact':bounds(i)[0] if missing==0 else None} for i in target+comp};rankB=sorted(scoreB,key=lambda i:(-scoreB[i],i));topA=orderA[0];topB=rankB[0] if rankB else None
 candidate={'occurrence_1based':topA,'source':cands[topA-1]['ref_id'],'score':scoreA[topA],'original_position':topA,'meaning':'highest generic rank; not proven beneficial; no threshold'}
 generated,rep=build_arm(orig[q],[topA-1],contextualize=False);candidate['would_change']=rep['changed'];candidate['canonical_sha256']=digest(generated);candidate['operator_reparse_failure']=rep.get('fail_closed');candidate['historical_matches']=[]
 for fp in [P/'qwen_three_arm_staged_20261129/FROZEN_REQUESTS.jsonl.gz',P/'evidence_aware_promotion_20261130/COUNTERFACTUAL_REQUESTS.jsonl.gz',P/'hierarchical_group_promotion_20261130/ABC_REQUESTS.jsonl.gz',P/'hierarchical_group_promotion_20261130/targeted_integration/LD_LDW_REQUESTS.jsonl.gz',P/'level1_evidence_ranking_20261128/MATCHED_REQUESTS_10Q.jsonl.gz',P/'unified_evidence_organization_20261128/INTERLEAVED_POSITION_REQUESTS.jsonl.gz',P/'cp_transfer_audit_20261129/QWEN_V2_SCREEN_REQUESTS.jsonl.gz',P/'six_question_factorial_20261130/FROZEN_REQUESTS.jsonl.gz']:
  for z in map(json.loads,gzip.open(fp,'rt')):
   if z.get('question_id')==q and z.get('canonical_sha256')==candidate['canonical_sha256'] and z.get('request')==generated:candidate['historical_matches'].append({'source':str(fp.relative_to(R)),'arm':z.get('arm'),'seed_set':z.get('seed_set')})
 candidate['downstream']='UNMEASURED' if rep['changed'] and not candidate['historical_matches'] else 'identity request, cached baseline not a measured intervention' if not rep['changed'] else 'request body match requires separate exact response verification'
 results[q]={'n':n,'A_coverage':len(scoreA),'B_coverage':len(scoreB),'B_new':sum((q,i) in by for i in scoreB),'B_cached':sum(cands[i-1]['cached_B'] is not None for i in scoreB),'B_missing':missing,'support_and_competitors':relevant,'recall_at_k':recall,'A_top_10':[{'occurrence':i,'ref':cands[i-1]['ref_id'],'score':scoreA[i]} for i in orderA[:10]],'B_top_scored_10':[{'occurrence':i,'ref':cands[i-1]['ref_id'],'score':scoreB[i]} for i in rankB[:10]],'B_top_is_definitive':missing==0,'A_highest_ranked_candidate_operator_probe':candidate}
seconds=sum(x['inference_seconds'] for x in new);out={'results':results,'total_new_model_calls':len(new),'failed_or_incomplete_calls':[x for x in new if x['status']!='ok'],'inference_seconds':seconds,'universe':'all main evidence occurrences; no positive-score or top-k filtering','ranking':'descending margin; ties by earliest original occurrence','recall_denominator':'predeclared annotated support occurrences, not distinct facts; duplicate AWS occurrences count separately','B_bound_note':'rank upper bound assumes all unscored candidates outrank the item; independent recall upper bounds may not be simultaneously attainable','decisions':'only complete scans support full rank or selector evaluation; no-op remains possible'};(O/'RANKING_RESULTS.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps({q:{k:v[k] for k in ('n','B_coverage','B_missing','recall_at_k','A_highest_ranked_candidate_operator_probe')} for q,v in results.items()},indent=2));print('model seconds',seconds)
