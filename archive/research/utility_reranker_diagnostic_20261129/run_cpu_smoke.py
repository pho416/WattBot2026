import json,time,torch,resource
from pathlib import Path
from transformers import AutoProcessor,Qwen3VLForConditionalGeneration
from repro.stage14_rafr.vl_reranker import SYSTEM_PROMPT
p=Path('../wattbot_external/stage14_rafr/hf_cache/hub/models--Qwen--Qwen3-VL-Reranker-2B/snapshots/4bd860ac4f15ad1897a214615cccc700f8f71818');O=Path('outputs/research/utility_reranker_diagnostic_20261129');q=json.load(open(O/'SMOKE_COHORT.json'));ins={'C':'Retrieve documents relevant to the user\'s question.','D':'Determine whether the evidence contributes information useful for answering the original question. Consider requested facts, numerical operands, statistical quantities, definitions, measurement boundaries, qualifiers, comparison benchmarks, table headers and supporting relationships. Distinguish answer-supporting information from merely topical discussion. Evidence supporting a scientifically plausible alternative interpretation may also be useful when the question is ambiguous.'};t=time.monotonic();pr=AutoProcessor.from_pretrained(p,local_files_only=True);m=Qwen3VLForConditionalGeneration.from_pretrained(p,local_files_only=True,dtype=torch.float32,attn_implementation='sdpa').eval();tok=pr.tokenizer;yes=tok.encode('yes',add_special_tokens=False);no=tok.encode('no',add_special_tokens=False);assert len(yes)==len(no)==1
for a in ('C','D'):
 for i,doc in enumerate(q['evidence']):
  messages=[{'role':'system','content':SYSTEM_PROMPT},{'role':'user','content':f"<Instruct>: {ins[a]}\n<Query>: {q['question']}\n<Document>: {doc}"}];text=pr.apply_chat_template(messages,tokenize=False,add_generation_prompt=True);inputs=pr(text=[text],return_tensors='pt',padding=True,truncation=False);n=int(inputs['input_ids'].shape[-1]);t0=time.monotonic()
  with torch.inference_mode():logits=m(**inputs).logits[0,-1,:];diff=float((logits[yes[0]]-logits[no[0]]).item())
  x={'arm':a,'item':i,'yes_minus_no':diff,'input_tokens':n,'seconds':time.monotonic()-t0,'maxrss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'truncated':False}
  with (O/'SMOKE_RESULTS.jsonl').open('a') as f:f.write(json.dumps(x)+'\n');f.flush()
  print(x,flush=True)
print('DONE',round(time.monotonic()-t,1),flush=True)
