"""Bounded CPU scoring of the FROZEN inventory with the existing Qwen3-VL-Reranker-2B, generic instruction C.
Mirrors cp_transfer_audit_20261129/wp2_run_qwen.py exactly (same prompt template, yes-no logit margin). Stops when
cumulative inference seconds reach the cap; resumable; one fsync'd record per unit."""
import os,json,hashlib,time,torch,resource,sys
from pathlib import Path
from transformers import AutoProcessor,Qwen3VLForConditionalGeneration
from repro.stage14_rafr.vl_reranker import SYSTEM_PROMPT
CAP=1800.0
O=Path('outputs/research/hierarchical_localization_20261130'); SUF=os.environ.get('INV_SUFFIX',''); out=O/f'FINE_SCORES{SUF}.jsonl'
inv=[json.loads(l) for l in open(O/('INVENTORY_FROZEN'+SUF+'.jsonl'))]
assert hashlib.sha256(open(O/('INVENTORY_FROZEN'+SUF+'.jsonl'),'rb').read()).hexdigest()==open(O/('INVENTORY_FROZEN'+SUF+'.jsonl.sha256')).read().strip()
p=Path('../wattbot_external/stage14_rafr/hf_cache/hub/models--Qwen--Qwen3-VL-Reranker-2B/snapshots/4bd860ac4f15ad1897a214615cccc700f8f71818')
proc=AutoProcessor.from_pretrained(p,local_files_only=True)
m=Qwen3VLForConditionalGeneration.from_pretrained(p,local_files_only=True,dtype=torch.float32,attn_implementation='sdpa').eval()
tok=proc.tokenizer;y=tok.encode('yes',add_special_tokens=False);n=tok.encode('no',add_special_tokens=False);assert len(y)==len(n)==1
INSTR="Retrieve documents relevant to the user's question."
seen={}
if out.exists(): seen={z['id']:z for z in map(json.loads,out.read_text().splitlines())}
spent=sum(z['latency_seconds'] for z in seen.values())
for x in inv:
    if x['id'] in seen: continue
    if spent>=CAP: print('BUDGET EXHAUSTED at order',x['order'],flush=True); break
    msg=[{'role':'system','content':SYSTEM_PROMPT},{'role':'user','content':f"<Instruct>: {INSTR}\n<Query>: {x['question']}\n<Document>: {x['text']}"}]
    text=proc.apply_chat_template(msg,tokenize=False,add_generation_prompt=True)
    inp=proc(text=[text],return_tensors='pt',padding=True,truncation=False); nt=int(inp['input_ids'].shape[-1])
    r={'qid':x['qid'],'id':x['id'],'unit':x['unit'],'order':x['order'],'question_sha256':x['question_sha256'],'evidence_sha256':x['text_sha256'],'input_tokens':nt,'truncated':False}
    t0=time.monotonic()
    try:
        with torch.inference_mode(): lg=m(**inp).logits[0,-1,:]
        r.update(yes_logit=float(lg[y[0]]),no_logit=float(lg[n[0]]),status='ok'); r['score']=r['yes_logit']-r['no_logit']
    except Exception as e: r.update(status='error',error=type(e).__name__)
    r['latency_seconds']=time.monotonic()-t0; spent+=r['latency_seconds']
    with out.open('a') as f: f.write(json.dumps(r)+'\n'); f.flush(); os.fsync(f.fileno())
    print(x['order'],len(inv),round(spent),flush=True)
print('DONE spent',spent)
