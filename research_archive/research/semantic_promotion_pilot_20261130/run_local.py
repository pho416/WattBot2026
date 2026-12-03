"""CPU-only bounded Qwen yes/no diagnostic. No provider, gold or labels in model input."""
import hashlib,json,os,sys,time,resource,signal
from pathlib import Path
start=time.monotonic();os.environ['HF_HUB_OFFLINE']='1';os.environ['TRANSFORMERS_OFFLINE']='1';os.environ['TOKENIZERS_PARALLELISM']='false'
import torch
from transformers import AutoProcessor,Qwen3VLForConditionalGeneration
R=Path(__file__).resolve().parents[3];sys.path.insert(0,str(R));from repro.stage14_rafr.vl_reranker import SYSTEM_PROMPT
O=Path(__file__).parent;path=O/'FROZEN_MODEL_INPUTS.json';assert hashlib.sha256(path.read_bytes()).hexdigest()=='384e70d625fcfcee4074b7b30a44f0ca77d9d7dacbbed950b36ebee7336e264e';spec=json.load(open(path));modelpath=R.parent/'wattbot_external/stage14_rafr/hf_cache/hub/models--Qwen--Qwen3-VL-Reranker-2B/snapshots/4bd860ac4f15ad1897a214615cccc700f8f71818';assert modelpath.exists();torch.set_num_threads(4);proc=AutoProcessor.from_pretrained(modelpath,local_files_only=True);model=Qwen3VLForConditionalGeneration.from_pretrained(modelpath,local_files_only=True,dtype=torch.float32,attn_implementation='sdpa').eval();tok=proc.tokenizer;y=tok.encode('yes',add_special_tokens=False);n=tok.encode('no',add_special_tokens=False);assert len(y)==len(n)==1
out=O/'LOCAL_SCORES.jsonl';seen={x['id'] for x in map(json.loads,out.read_text().splitlines())} if out.exists() else set();inference_total=0.0
for task in spec['tasks']:
 if task['id'] in seen:continue
 if time.monotonic()-start>1650:print('STOP_WALL_BUDGET',flush=True);break
 # Universal instruction, original question and exact passages only. Diagnostic labels/IDs not passed.
 doc='\n\n'.join(f'Passage {i+1}:\n{p}' for i,p in enumerate(task['documents'])) if len(task['documents'])>1 else task['documents'][0]
 msg=[{'role':'system','content':SYSTEM_PROMPT},{'role':'user','content':f"<Instruct>: {spec['instructions'][task['formulation']]}\n<Query>: {task['question']}\n<Document>: {doc}"}];text=proc.apply_chat_template(msg,tokenize=False,add_generation_prompt=True);inp=proc(text=[text],return_tensors='pt',padding=True,truncation=False);nt=int(inp['input_ids'].shape[-1]);rec={'id':task['id'],'formulation':task['formulation'],'question_sha256':hashlib.sha256(task['question'].encode()).hexdigest(),'document_sha256':[hashlib.sha256(s.encode()).hexdigest() for s in task['documents']],'input_tokens':nt,'truncated':False};t=time.monotonic()
 try:
  if nt>32768:raise ValueError('input_exceeds_model_limit_no_truncation')
  with torch.inference_mode():logits=model(**inp,logits_to_keep=1,use_cache=False).logits[0,-1,:];rec.update(yes_logit=float(logits[y[0]]),no_logit=float(logits[n[0]]),score=float(logits[y[0]]-logits[n[0]]),status='ok')
 except Exception as exc:rec.update(status='error',error=type(exc).__name__+': '+str(exc)[:200])
 dt=time.monotonic()-t;inference_total+=dt;rec.update(inference_seconds=dt,elapsed_seconds=time.monotonic()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
 with out.open('a') as f:f.write(json.dumps(rec)+'\n');f.flush();os.fsync(f.fileno())
 print(len(seen)+1,'/',len(spec['tasks']),task['id'],rec['status'],'%.2fs'%dt,flush=True);seen.add(task['id'])
print('FINISH completed',len(seen),'wall_seconds',round(time.monotonic()-start,2),'inference_seconds_this_process',round(inference_total,2),flush=True)
