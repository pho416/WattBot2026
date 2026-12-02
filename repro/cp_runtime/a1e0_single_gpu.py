"""Live Stage 14 A1-E0 perception on ONE idle GPU (production model, prompt, settings and receipt schema; CPU offload of the layers
that do not fit). Production `run_live_a1_e0_for_candidate` requires two idle GPUs; on a shared server only one may be idle.

Identical: Qwen3.5-9B revision, fp16 weights, A1-E0 prompt template, max_pixels, max_new_tokens, greedy decoding, thinking off,
receipt cache key (computed by the production function, so receipts are shared with the production cache layout).
Different: device placement only (accelerate offload; execution stays on the GPU) - recorded as `placement` outside extraction_config.
Zero paid calls.
"""
from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any, Mapping

from repro.stage17 import live_visual_runtime as lv


def _idle_gpu() -> str:
    out = subprocess.check_output(['nvidia-smi', '--query-gpu=index,uuid,memory.used,utilization.gpu', '--format=csv,noheader,nounits'], text=True)
    for line in out.strip().splitlines():
        idx, uuid, mem, util = [x.strip() for x in line.split(',')]
        if int(mem) <= 128 and int(util) <= 5:
            return uuid
    raise RuntimeError('no idle GPU')


def run_a1_e0_one_gpu(*, cand: Mapping[str, Any], question: str, root: Path, cache_dir: Path, dpi: int = 144,
                      max_pixels: int = 2097152, max_new_tokens: int = 1800, timeout_s: int = 1800, gpu_budget_gib: int = 9):
    from repro.stage14_gave.native_integration import figure_bytes
    t0 = time.monotonic()
    img_dir, rec_dir = cache_dir / 'images', cache_dir / 'a1_e0_receipts'
    for d in (img_dir, rec_dir):
        d.mkdir(parents=True, exist_ok=True)
    png = figure_bytes(dict(cand), root, dpi=dpi)
    img_sha = lv._sha256_bytes(png)
    img_path = img_dir / f'{img_sha}.png'
    if not img_path.is_file():
        img_path.write_bytes(png)
    key = lv.compute_a1_e0_receipt_cache_key(image_sha256=img_sha, question=question, source=cand, model_revision=lv.QWEN_V6_MODEL_DIR.name,
                                             prompt_template_sha256=lv._sha256_file_if_exists(lv.V6_PROMPT_TEMPLATE), dpi=dpi, max_pixels=max_pixels,
                                             max_new_tokens=max_new_tokens, impl_sha256=lv.STAGE17_FROZEN_A1_E0_IMPL_SHA256)
    path = rec_dir / f'{key}.json'
    if path.is_file():
        rec = json.loads(path.read_text(encoding='utf-8'))
        return (rec, img_path, rec.get('extraction_config') or {}), {'source': 'a1_e0_disk_cache', 'figure_id': cand.get('figure_id')}
    try:
        uuid = _idle_gpu()
    except Exception as ex:
        return None, {'source': 'a1_e0_failed', 'reason': f'gpu_unavailable:{ex}', 'figure_id': cand.get('figure_id')}
    env = os.environ.copy()
    env.update({'CUDA_VISIBLE_DEVICES': uuid, 'PYTHONPATH': str(root), 'HF_HUB_OFFLINE': '1'})
    src = {k: cand[k] for k in ('document_id', 'page', 'figure', 'source_sha256', 'region')}
    code = f"""
import hashlib, json, pathlib, time, torch
from PIL import Image
from transformers import AutoProcessor, Qwen3_5ForConditionalGeneration
img_path = pathlib.Path({str(img_path)!r})
sha = hashlib.sha256(img_path.read_bytes()).hexdigest()
tpl = pathlib.Path({str(lv.V6_PROMPT_TEMPLATE)!r}).read_text(encoding='utf-8')
prompt = tpl.format(question={question!r})
model_path = {str(lv.QWEN_V6_MODEL_DIR)!r}
with Image.open(img_path) as f: image = f.convert('RGB')
if image.width * image.height > {max_pixels}:
    s = ({max_pixels} / (image.width * image.height)) ** 0.5
    image = image.resize((max(1, int(image.width * s)), max(1, int(image.height * s))), Image.Resampling.BICUBIC)
proc = AutoProcessor.from_pretrained(model_path, local_files_only=True)
t0 = time.monotonic()
model = Qwen3_5ForConditionalGeneration.from_pretrained(model_path, dtype=torch.float16, attn_implementation='sdpa', device_map='auto',
                                                        max_memory={{0: '{gpu_budget_gib}GiB', 'cpu': '80GiB'}}, local_files_only=True).eval()
inputs = proc.apply_chat_template([{{'role':'user','content':[{{'type':'image','image':image}},{{'type':'text','text':prompt}}]}}], tokenize=True, add_generation_prompt=True, return_dict=True, return_tensors='pt', enable_thinking=False).to('cuda:0')
with torch.inference_mode(): out = model.generate(**inputs, do_sample=False, max_new_tokens={max_new_tokens})
ids = out[0, inputs['input_ids'].shape[-1]:].tolist()
text = proc.decode(ids, skip_special_tokens=True)
body = text.strip()
if body.startswith('```'):
    lines = body.splitlines()
    body = '\\n'.join(lines[1:-1]).strip() if len(lines)>=3 and lines[-1].strip()=='```' else ''
try: ev = json.loads(body)
except Exception: ev = None
psha = hashlib.sha256(prompt.encode('utf-8')).hexdigest()
mrev = pathlib.Path(model_path).name
ec = {{'model_revision':mrev,'prompt_sha256':psha,'max_pixels':{max_pixels},'max_new_tokens':{max_new_tokens},'thinking':False,'do_sample':False,'arm':'A1-E0'}}
row = {{'status':'ok','eos':bool(ids) and ids[-1]==248044,'image_sha256':sha,'model_revision':mrev,'prompt_sha256':psha,'source':{src!r},'extraction_config':ec,'input_tokens':int(inputs['input_ids'].shape[-1]),'output_text':text,'evidence_json':ev,'seconds':round(time.monotonic()-t0,2),'placement':'single_gpu_cpu_offload'}}
pathlib.Path({str(path)!r}).write_text(json.dumps(row, indent=2, ensure_ascii=False) + '\\n', encoding='utf-8')
"""
    p = subprocess.run([str(lv.VLM_PYTHON), '-c', code], cwd=str(root), env=env, capture_output=True, text=True, timeout=timeout_s)
    if p.returncode != 0 or not path.is_file():
        return None, {'source': 'a1_e0_failed', 'returncode': p.returncode, 'stderr_tail': (p.stderr or p.stdout or '')[-400:], 'figure_id': cand.get('figure_id')}
    rec = json.loads(path.read_text(encoding='utf-8'))
    return (rec, img_path, rec['extraction_config']), {'source': 'a1_e0_executed_one_gpu', 'figure_id': cand.get('figure_id'),
                                                        'wall_seconds': round(time.monotonic() - t0, 1)}


def make_provider(*, cached_provider, question: str, cache_dir: Path, root: Path, trace: list):
    """Historical receipt cache first, then single-GPU live A1-E0 (fail-closed: None on any failure)."""
    def _p(cand):
        hit = cached_provider(cand) if cached_provider else None
        if hit is not None:
            trace.append({'source': 'historical_receipt_cache_hit', 'figure_id': cand.get('figure_id')}); return hit
        res, meta = run_a1_e0_one_gpu(cand=cand, question=question, root=root, cache_dir=cache_dir)
        trace.append(meta)
        return res
    return _p
