import os,json,hashlib,time,torch,resource
from pathlib import Path
from transformers import AutoProcessor,Qwen3VLForConditionalGeneration
from repro.stage14_rafr.vl_reranker import SYSTEM_PROMPT
O=Path('outputs/research/cp_transfer_audit_20261129')
D=json.load(open(O/'VAL6_COHORT.json'))
p=Path('../wattbot_external/stage14_rafr/hf_cache/hub/models--Qwen--Qwen3-VL-Reranker-2B/snapshots/4bd860ac4f15ad1897a214615cccc700f8f71818')
proc=AutoProcessor.from_pretrained(p,local_files_only=True)
m=Qwen3VLForConditionalGeneration.from_pretrained(p,local_files_only=True,dtype=torch.float32,attn_implementation='sdpa').eval()
tok=proc.tokenizer;y=tok.encode('yes',add_special_tokens=False);n=tok.encode('no',add_special_tokens=False);assert len(y)==len(n)==1
INSTR="Retrieve documents relevant to the user's question."
import sys
SEL=sys.argv[1].split(',');out=O/f'VAL6_SCORES_{sys.argv[2]}.jsonl'
seen={(z['qid'],z['ordinal']) for z in map(json.loads,out.read_text().splitlines())} if out.exists() else set()
total=sum(len(D['contexts'][q]['pairs']) for q in SEL)
done=len(seen)
for qid in SEL:
    ctx=D['contexts'][qid]
    question=ctx['question']
    for row in ctx['pairs']:
        k=(qid,row['ordinal'])
        if k in seen: continue
        doc=row['text']
        msg=[{'role':'system','content':SYSTEM_PROMPT},{'role':'user','content':f"<Instruct>: {INSTR}\n<Query>: {question}\n<Document>: {doc}"}]
        text=proc.apply_chat_template(msg,tokenize=False,add_generation_prompt=True)
        inp=proc(text=[text],return_tensors='pt',padding=True,truncation=False)
        nt=int(inp['input_ids'].shape[-1])
        r={'qid':qid,'ordinal':row['ordinal'],'arm':'C','origin':row['origin'],'evidence_sha256':row['sha256'],'input_tokens':nt,'truncated':False}
        start=time.monotonic()
        try:
            if nt>32768: raise ValueError('model input too long')
            with torch.inference_mode():
                logits=m(**inp).logits[0,-1,:]
                r['yes_logit']=float(logits[y[0]]);r['no_logit']=float(logits[n[0]]);r['score']=r['yes_logit']-r['no_logit'];r['status']='ok'
        except Exception as e:
            r.update(status='error',error=type(e).__name__)
        r['latency_seconds']=time.monotonic()-start
        r['peak_rss_kib']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        with out.open('a') as f: f.write(json.dumps(r)+'\n'); f.flush(); os.fsync(f.fileno())
        done+=1
        print(done,'/',total,qid,row['ordinal'],flush=True)
        seen.add(k)
print('DONE', done, '/', total)
