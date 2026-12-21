"""Full-candidate scoring, bounded by wall-clock supervisor; local tokenizer only, no download."""
import hashlib,json,os,sys,time,resource
from pathlib import Path
start=time.monotonic();os.environ['HF_HUB_OFFLINE']='1';os.environ['TRANSFORMERS_OFFLINE']='1';os.environ['TOKENIZERS_PARALLELISM']='false'
import torch
from transformers import AutoTokenizer,Qwen3VLForConditionalGeneration
R=Path(__file__).resolve().parents[3];sys.path.insert(0,str(R));from repro.stage14_rafr.vl_reranker import SYSTEM_PROMPT
O=Path(__file__).parent;file=O/'FROZEN_RANKING_INPUTS.json';assert hashlib.sha256(file.read_bytes()).hexdigest()=='af3c034bd07dc69658a70584524cf1a6e3558e3106fbdca971e11ed2233889fe';d=json.load(open(file));p=R.parent/'wattbot_external/stage14_rafr/hf_cache/hub/models--Qwen--Qwen3-VL-Reranker-2B/snapshots/4bd860ac4f15ad1897a214615cccc700f8f71818';torch.set_num_threads(4);tokenizer=AutoTokenizer.from_pretrained(p,local_files_only=True);model=Qwen3VLForConditionalGeneration.from_pretrained(p,local_files_only=True,dtype=torch.float32,attn_implementation='sdpa').eval();yes=tokenizer.encode('yes',add_special_tokens=False);no=tokenizer.encode('no',add_special_tokens=False);assert len(yes)==len(no)==1
out=O/'B_FULL_CONTEXT_SCORES.jsonl';old=list(map(json.loads,out.read_text().splitlines())) if out.exists() else [];seen={(x['question_id'],x['occurrence_1based']) for x in old};candidates=d['cases'];tasks=[]
for i in range(100):
 for q in ('q029','q004'):
  if i>=len(candidates[q]['candidates']):continue
  x=candidates[q]['candidates'][i]
  if x['cached_B'] is None:tasks.append((q,x))
sum_inference=0.0
for q,x in tasks:
 key=(q,x['occurrence_1based'])
 if key in seen:continue
 if time.monotonic()-start>1690:print('STOP time budget before next model call',flush=True);break
 question=candidates[q]['question'];doc=x['document'];user=f"<Instruct>: {d['instruction_B']}\n<Query>: {question}\n<Document>: {doc}";messages=[{'role':'system','content':SYSTEM_PROMPT},{'role':'user','content':user}];text=tokenizer.apply_chat_template(messages,tokenize=False,add_generation_prompt=True);inputs=tokenizer(text,return_tensors='pt',padding=True,truncation=False);nt=int(inputs['input_ids'].shape[-1]);rec={'question_id':q,'occurrence_1based':key[1],'question_sha256':hashlib.sha256(question.encode()).hexdigest(),'evidence_sha256':x['evidence_sha256'],'input_tokens':nt,'truncated':False};t=time.monotonic()
 try:
  if nt>32768:raise ValueError('model_context_limit_no_truncation')
  with torch.inference_mode():z=model(**inputs,logits_to_keep=1,use_cache=False).logits[0,-1,:];rec.update(yes_logit=float(z[yes[0]]),no_logit=float(z[no[0]]),score=float(z[yes[0]]-z[no[0]]),status='ok')
 except Exception as e:rec.update(status='error',error=type(e).__name__+': '+str(e)[:150])
 sec=time.monotonic()-t;sum_inference+=sec;rec.update(inference_seconds=sec,elapsed_seconds=time.monotonic()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
 with out.open('a') as f:f.write(json.dumps(rec)+'\n');f.flush();os.fsync(f.fileno())
 seen.add(key);print(len(seen),'/',len(tasks),q,key[1],rec['status'],'%.1fs'%sec,flush=True)
print('FINISH new_scored',len(seen),'inference_seconds',round(sum_inference,2),'wall_seconds',round(time.monotonic()-start,2),flush=True)
