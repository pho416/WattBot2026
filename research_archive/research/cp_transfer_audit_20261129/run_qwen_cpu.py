import os,json,hashlib,time,torch,resource
from pathlib import Path
from transformers import AutoProcessor,Qwen3VLForConditionalGeneration
from repro.stage14_rafr.vl_reranker import SYSTEM_PROMPT
O=Path('outputs/research/cp_transfer_audit_20261129');D=json.load(open(O/'FROZEN_CP_COHORT.json'));p=Path('../wattbot_external/stage14_rafr/hf_cache/hub/models--Qwen--Qwen3-VL-Reranker-2B/snapshots/4bd860ac4f15ad1897a214615cccc700f8f71818');proc=AutoProcessor.from_pretrained(p,local_files_only=True);m=Qwen3VLForConditionalGeneration.from_pretrained(p,local_files_only=True,dtype=torch.float32,attn_implementation='sdpa').eval();tok=proc.tokenizer;y=tok.encode('yes',add_special_tokens=False);n=tok.encode('no',add_special_tokens=False);assert len(y)==len(n)==1
ins={'C':"Retrieve documents relevant to the user's question.",'D':'Determine whether the evidence contributes information useful for answering the original question. Consider requested facts, numerical operands, statistical quantities, definitions, measurement boundaries, qualifiers, comparison benchmarks, table headers and supporting relationships. Distinguish answer-supporting information from merely topical discussion. Evidence supporting a scientifically plausible alternative interpretation may also be useful when the question is ambiguous.'};out=O/'QWEN_SCORES.jsonl';seen={(z['id'],z['side'],z['arm'],z['repeat']) for z in map(json.loads,out.read_text().splitlines())} if out.exists() else set()
for row in D['pairs']:
 for side in ('x',):
  for arm in ('C','D'):
   for rep in ([0,1] if row['pair_id'] in ('q183_inv4','q171_gb18') else [0]):
    k=(row['pair_id'],side,arm,rep)
    if k in seen:continue
    doc=row['evidence_text'];msg=[{'role':'system','content':SYSTEM_PROMPT},{'role':'user','content':f"<Instruct>: {ins[arm]}\n<Query>: {row['question']}\n<Document>: {doc}"}];text=proc.apply_chat_template(msg,tokenize=False,add_generation_prompt=True);inp=proc(text=[text],return_tensors='pt',padding=True,truncation=False);nt=int(inp['input_ids'].shape[-1]);r={'id':row['pair_id'],'side':side,'arm':arm,'repeat':rep,'question_sha256':hashlib.sha256(row['question'].encode()).hexdigest(),'evidence_sha256':hashlib.sha256(doc.encode()).hexdigest(),'input_tokens':nt,'truncated':False};start=time.monotonic()
    try:
     if nt>32768:raise ValueError('model input too long')
     with torch.inference_mode():logits=m(**inp).logits[0,-1,:];r['yes_logit']=float(logits[y[0]]);r['no_logit']=float(logits[n[0]]);r['score']=r['yes_logit']-r['no_logit'];r['status']='ok'
    except Exception as e:r.update(status='error',error=type(e).__name__)
    r['latency_seconds']=time.monotonic()-start;r['peak_rss_kib']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    with out.open('a') as f:f.write(json.dumps(r)+'\n');f.flush();os.fsync(f.fileno())
    print(len(seen)+1,'/',76,flush=True);seen.add(k)
