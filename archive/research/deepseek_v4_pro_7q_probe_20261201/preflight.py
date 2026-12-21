import difflib,hashlib,json,sys,urllib.request
from decimal import Decimal
from pathlib import Path
R=Path.cwd();sys.path.insert(0,str(R));P=R/'outputs/research';O=P/'deepseek_v4_pro_7q_probe_20261201';D=P/'p0_clean_impl_v2_20261130'
from experiments.model_probe_v1.harness import load_frozen
from experiments.m1_scope_and_citation_v1.scope_prompt_v2 import make_scope_v2_request
from tokenizers import Tokenizer
Q=['q029','q052','q009','q252','q183','q061','q176'];model='deepseek/deepseek-v4-pro-0813';M=json.loads((D/'P0_CLEAN_IMPL_MANIFEST.json').read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
for k in ('unchanged_baseline_files',):
 for p,h in M[k].items():assert sha(p)==h
assert sha('experiments/m1_scope_and_citation_v1/scope_prompt_v2.py')==M['new_or_updated_files']['experiments/m1_scope_and_citation_v1/scope_prompt_v2.py'];assert sha(D/'M1_SCOPE_V2_PROMPT_DIFF.patch')==M['new_or_updated_files'][str(D/'M1_SCOPE_V2_PROMPT_DIFF.patch')]
prior=json.loads((P/'screen_a_v2_stability_7call_20261201/EXECUTION_LEDGER.json').read_text());assert all(e['status']=='settled' for e in prior['entries']);assert Decimal(prior['starting_committed_including_q057_once'])+sum(Decimal(e['cost']) for e in prior['entries'])==Decimal('.571698360')
req=load_frozen(Q);T=Tokenizer.from_file(str(R.parent/'wattbot_external/runtime/m1_scn_tokenizer/m1_scn_tokenizer.json'));counts={}
for q in Q:
 old=req[q];b=make_scope_v2_request(old,enabled=True);orig=old['messages'][0]['content'];v2=b['messages'][0]['content'];diff=''.join(difflib.unified_diff(orig.splitlines(keepends=True),v2.splitlines(keepends=True),fromfile='original-system',tofile='scope-v2-system'));assert diff==(D/'M1_SCOPE_V2_PROMPT_DIFF.patch').read_text() and b['messages'][1:]==old['messages'][1:] and {k:v for k,v in b.items() if k!='messages'}=={k:v for k,v in old.items() if k!='messages'};counts[q]=sum(len(T.encode(m['content'],add_special_tokens=False).ids) for m in b['messages']);assert counts[q]+2048<=65536
with urllib.request.urlopen('https://openrouter.ai/api/v1/models/'+model+'/endpoints',timeout=30) as f:data=json.load(f)
e=next(e for e in data['data']['endpoints'] if e.get('tag')=='wafer/us' and e.get('provider_name')=='Wafer');p=e['pricing'];required={'temperature','reasoning','reasoning_effort','max_tokens'};assert e['status']==0 and int(e['context_length'])>=65536 and int(e['max_completion_tokens'])>=8192 and required<=set(e['supported_parameters']) and not p.get('overrides');ip=Decimal(p['prompt']);op=Decimal(p['completion']);cache=Decimal(p['input_cache_read']);assert all(z.is_finite() and z>=0 for z in (ip,op,cache)) and cache<=ip and Decimal(str(p.get('request','0')))==0
res=Decimal(65536)*ip+Decimal(8192)*op;est=Decimal(sum(counts.values()))*ip+Decimal(7*1024)*op;assert Decimal('.571698360')+res<=Decimal('.750') and Decimal('.571698360')+est<=Decimal('.750')
x={'model':model,'route':'wafer/us','provider':'Wafer','status':e['status'],'context_length':e['context_length'],'max_completion_tokens':e['max_completion_tokens'],'supported_parameters':e['supported_parameters'],'pricing_per_token':p,'input_ceiling':65536,'framing_margin':2048,'local_input_tokens':counts,'reservation':str(res),'expected_7_calls_assuming_1024_output_uncached':str(est),'prior':'0.571698360','cap':'0.750','qualification':'M1 tokenizer plus margin is a preflight estimate, not a provider-enforced input token bound; actual usage must be checked after settlement.'};(O/'LIVE_PREFLIGHT.json').write_text(json.dumps(x,indent=2)+'\n');print(json.dumps(x,indent=2))
