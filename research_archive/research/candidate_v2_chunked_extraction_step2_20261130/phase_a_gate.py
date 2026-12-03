import gzip,json,sys,hashlib
from pathlib import Path
from decimal import Decimal
R=Path.cwd();sys.path.insert(0,str(R))
from experiments.candidate_v2_chunked_extraction.core import chunk,make_map_request
from tokenizers import Tokenizer
D=R/'outputs/research/cp_full60_stability_prep_20261128';O=R/'outputs/research/candidate_v2_chunked_extraction_step2_20261130';cohort=['q029','q252','q025','q052','q183','q009','q061'];exposed={x['question_id'] for x in json.load(open(D/'STABILITY_59_F1_RESULTS.json'))['questions']};assert set(cohort)<=exposed
requests={x['question_id']:x['request'] for x in map(json.loads,gzip.open(D/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if x['question_id'] in cohort}; T=Tokenizer.from_file(str(R.parent/'wattbot_external/runtime/m1_scn_tokenizer/m1_scn_tokenizer.json'))
items=[]; inputs=0; mx=0
for q in cohort:
 req=requests[q];p=chunk(req)
 for c in p['chunks']:
  m=make_map_request(req,c); n=sum(len(T.encode(v['content'],add_special_tokens=False).ids) for v in m['messages']);inputs+=n;wire=json.dumps(m,ensure_ascii=False).encode();mx=max(mx,len(wire));items.append({'qid':q,'chunk_id':c['chunk_id'],'proxy_tokens':c['proxy_tokens'],'input_tokens_proxy_m1':n,'wire_bytes':len(wire),'sha256':hashlib.sha256(wire).hexdigest()})
cp=sum(sum(len(T.encode(v['content'],add_special_tokens=False).ids) for v in requests[q]['messages']) for q in cohort)
cost=(Decimal(inputs)+Decimal(cp))*Decimal('.000000036')+(Decimal(len(items)*512+7*1024))*Decimal('.0000005')
ledger=json.load(open(R/'outputs/research/m1_scope_v1_lean_screen_20261130/EXECUTION_LEDGER.json'));spent=Decimal(ledger['prior_including_q057'])+sum((Decimal(x['cost']) for x in ledger['entries']),Decimal());assert spent==Decimal('.469280512') and len(ledger['entries'])==26 and all(x['status']=='completed' for x in ledger['entries'])
prompts=(R/'experiments/candidate_v2_chunked_extraction/prompts.py').read_text().lower();forbidden=['gpu','server','hydro','ppa','talukder','jegham','luccioni','li2025','wu2021']
result={'cohort':cohort,'maps':len(items),'reduces':7,'total':len(items)+7,'map_inputs_local_tokenizer':inputs,'reduce_input_assumption':'100% baseline CP content; excludes card overhead and framing','estimated_output_tokens':'512/map and 1024/reduce; unmeasured','expected_cost_usd':str(cost),'expected_plus_one_reservation_and_committed_usd':str(spent+cost+Decimal('.041844736')),'max_map_wire_bytes':mx,'budget_estimate_pass':spent+cost+Decimal('.041844736')<=Decimal('.580'),'call_count_pass':len(items)<=48,'prompt_names_absent':not any(x in prompts for x in forbidden),'prior_committed_verified':str(spent),'map_manifest':items,'caveat':'Estimate does not guarantee completion; 8192 max output and conditional fallback can increase actual cost.'}
(O/'PHASE_A_GATE.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='map_manifest'},indent=2))
