"""Shared original-Qwen scorer (mirrors cp_transfer_audit_20261129/wp2_run_full_context.py exactly)."""
import os,json,hashlib,time,torch
from pathlib import Path
from transformers import AutoProcessor,Qwen3VLForConditionalGeneration
from repro.stage14_rafr.vl_reranker import SYSTEM_PROMPT
CKPT=Path('../wattbot_external/stage14_rafr/hf_cache/hub/models--Qwen--Qwen3-VL-Reranker-2B/snapshots/4bd860ac4f15ad1897a214615cccc700f8f71818')
INSTR="Retrieve documents relevant to the user's question."
class Scorer:
    def __init__(self):
        self.proc=AutoProcessor.from_pretrained(CKPT,local_files_only=True)
        self.m=Qwen3VLForConditionalGeneration.from_pretrained(CKPT,local_files_only=True,dtype=torch.float32,attn_implementation='sdpa').eval()
        t=self.proc.tokenizer;self.y=t.encode('yes',add_special_tokens=False);self.n=t.encode('no',add_special_tokens=False);assert len(self.y)==len(self.n)==1
    def score(self,question,doc):
        msg=[{'role':'system','content':SYSTEM_PROMPT},{'role':'user','content':f"<Instruct>: {INSTR}\n<Query>: {question}\n<Document>: {doc}"}]
        text=self.proc.apply_chat_template(msg,tokenize=False,add_generation_prompt=True)
        inp=self.proc(text=[text],return_tensors='pt',padding=True,truncation=False); nt=int(inp['input_ids'].shape[-1])
        if nt>32768: raise ValueError('model input too long')
        t0=time.monotonic()
        with torch.inference_mode(): lg=self.m(**inp).logits[0,-1,:]
        y,n=float(lg[self.y[0]]),float(lg[self.n[0]])
        return {'yes_logit':y,'no_logit':n,'score':y-n,'input_tokens':nt,'latency_seconds':time.monotonic()-t0,
                'input_ids_sha256':hashlib.sha256(inp['input_ids'].numpy().tobytes()).hexdigest(),'attention_all_ones':bool(inp['attention_mask'].all())}
