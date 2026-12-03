"""Pre-dispatch sizing; token counts local tokenizer only, no model inference."""
import gzip,json,math,sys
from decimal import Decimal
from pathlib import Path
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(R));from experiments.candidate_v2_chunked_extraction.core import chunk,make_map_request
from tokenizers import Tokenizer
P=R/'outputs/research';D=P/'cp_full60_stability_prep_20261128';O=P/'candidate_v2_chunked_extraction_step1_20261130';qs={x['question_id'] for x in json.load(open(D/'STABILITY_59_F1_RESULTS.json'))['questions']};probe=['q029','q009','q052','q183','q252','q025','q061'];T=Tokenizer.from_file(str(R.parent/'wattbot_external/runtime/m1_scn_tokenizer/m1_scn_tokenizer.json'));rows={}
for z in map(json.loads,gzip.open(D/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')):
 q=z['question_id']
 if q not in qs:continue
 req=z['request'];plan=chunk(req);assert plan['status']=='READY_OFFLINE';cp=sum(len(T.encode(m['content'],add_special_tokens=False).ids) for m in req['messages']); maps=[]
 for c in plan['chunks']:
  b=make_map_request(req,c);ct=sum(len(T.encode(m['content'],add_special_tokens=False).ids) for m in b['messages']);maps.append({'chunk_id':c['chunk_id'],'source_id':c['source_id'],'local_content_input_tokens':ct,'generation_max_output_tokens':b['max_tokens']})
 rows[q]={'map_calls':len(maps),'map_local_content_input_tokens':sum(x['local_content_input_tokens'] for x in maps),'A_local_content_input_tokens':cp,'chunks':maps}
assert len(rows)==59
pmap=sum(rows[q]['map_calls'] for q in probe);pin=sum(rows[q]['map_local_content_input_tokens'] for q in probe);pcp=sum(rows[q]['A_local_content_input_tokens'] for q in probe);assert pmap==155
allmaps=sum(x['map_calls'] for x in rows.values());assert allmaps==1159
mapout=512;reduceout=1024; prior=Decimal('.469280512');res=Decimal('.041844736');inprice=Decimal('.000000036');outprice=Decimal('.0000005')
def compute(nmap,nreduce,mapinputs,reduceinputs):
 inp=mapinputs+reduceinputs;out=nmap*mapout+nreduce*reduceout;cost=Decimal(inp)*inprice+Decimal(out)*outprice;calls=nmap+nreduce
 return {'map_calls':nmap,'reduce_calls':nreduce,'total_calls':calls,'assumed_input_tokens':inp,'assumed_output_tokens':out,'uncached_estimate_usd':str(cost),'estimated_last_reservation_peak_usd':str(prior+(Decimal(calls-1)*cost/Decimal(calls))+res),'guaranteed_worst_case_completion_cap_usd':str(prior+Decimal(calls)*res)}
# The map output and its selected evidence are unmeasured. 25% is an
# explicit scenario, not a measured or guaranteed compression factor.
probe_once=compute(pmap,7,pin,math.ceil(pcp*.25));probe_three=compute(pmap,21,pin,math.ceil(pcp*.25)*3);all_in=sum(x['map_local_content_input_tokens'] for x in rows.values());base_in=sum(x['A_local_content_input_tokens'] for x in rows.values());full189=compute(allmaps,189,all_in,math.ceil(base_in*.25*189/59));full295=compute(allmaps,295,all_in,math.ceil(base_in*.25*5))
out={'status':'DESIGN_ONLY_NOT_AUTHORIZED','questions':probe,'per_question':{q:rows[q] for q in probe},'probe_map_calls':pmap,'probe_map_local_content_input_tokens':pin,'probe_original_A_content_tokens':pcp,'probe_one_sample_scenario':probe_once,'probe_three_samples_total_scenario':probe_three,'full_59_map_calls':allmaps,'full_59_map_local_content_input_tokens':all_in,'full_59_original_A_content_tokens_sum':base_in,'full_59_historical_189_reduce_scenario':full189,'full_59_max_295_reduce_scenario':full295,'pricing':{'model':'same frozen M1 for Map and Reduce','prompt_per_token_usd':str(inprice),'completion_per_token_usd':str(outprice),'prior_committed_including_q057_once':str(prior),'sequential_reservation_per_call':str(res),'first_call_minimum_cap':str(prior+res),'existing_lighter_map_model':'none authenticated/configured; no cheaper-model assumption'},'assumptions':['Map 512 output tokens, Reduce 1024 output tokens per call: hypothetical, not observed','Reduce input equals 25% of original message-content tokens: hypothetical only, not measured or guaranteed; includes neither cards overhead nor provider framing','all Map chunks succeed without retries, each question has one final response; invalid or empty maps cause original CP fallback and can increase Reduce input','local tokenizer counts message contents, no provider framing; actual tokenization, caching, routing, model pricing and protocol overhead can differ','E5 189 is historical baseline consumption, not a predicted result on new answers; maximum 5 per question 295','Map outputs are reused for Reduce samples; repeated Reduce samples are not independent of shared Map outputs'],'no_paid_calls':True,'no_model_inference':True}
(O/'WP4_STEP2_PROBE_PLAN_AND_BUDGET.json').write_text(json.dumps(out,indent=2)+'\n');print('probe',probe_once,'three',probe_three);print('full189',full189,'full295',full295)
