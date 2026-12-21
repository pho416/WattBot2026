"""Qwen3.5-9B fusion arms (research prototype; never writes outside fusion_20261125).

python -I fusion_run.py CONFIG.json OUT.jsonl
CONFIG: {"set": "dev"|"holdout", "dtype": "fp16"|"bf16_lm_fp16_vision", "thinking": bool,
         "max_new_tokens": int, "arms": [...], "only": [question ids]?}
Arms: D, A1, A2, A3t, A3v, A0x (question-independent Stage 14 extraction), A0r (text-only reasoning over A0 JSON),
      A3t_corrupt, A3v_corrupt, A2_corrupt (table numeric cells x1.3; controlled diagnostic).
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import time
from pathlib import Path

import torch
from PIL import Image
from transformers import AutoProcessor, Qwen3_5ForConditionalGeneration

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[3]
S14 = ROOT / "outputs/research/stage14_raster_visual_understanding/stage14_20261125"
AUDIT = ROOT / "outputs/research/stage14_raster_visual_understanding/validity_audit_20261125"
MODEL = Path("/tmp/wattbot-stage14.VJejE4/models/R1/c202236235762e1c871ad0ccb60c8ee5ba337b9a")
MAX_PIXELS = 2_097_152
cfg = json.loads(Path(sys.argv[1]).read_text())
out = Path(sys.argv[2])
Q = json.loads((HERE / "frozen/QUESTIONS_FROZEN.json").read_text())[cfg["set"]]
P = json.loads((HERE / "frozen/PROMPTS.json").read_text())
S14_PROTOCOL = json.loads((S14 / "EVALUATION_PROTOCOL.json").read_text())


def load_tables():
    tables = {}
    if cfg["set"] == "dev":
        for line in (AUDIT / "experiments/paddle_fp32_gpu_all18.jsonl").read_text().splitlines():
            r = json.loads(line)
            tables[r["figure_id"]] = r["result"]
    else:
        for line in (HERE / "experiments/paddle_fp32_holdout.jsonl").read_text().splitlines():
            r = json.loads(line)
            tables[r["fig"]] = r["table"]
    return tables


def load_a0():
    a0 = {}
    if cfg["set"] == "dev":
        for line in (S14 / "R1_QWEN_RAW_PREDICTIONS.jsonl").read_text().splitlines():
            r = json.loads(line)
            if r["task"] == "evidence" and r["status"] == "ok":
                a0[r["figure_id"]] = r["output_text"]
    path = HERE / f"experiments/A0x_{cfg['set']}.jsonl"
    if path.exists():
        for line in path.read_text().splitlines():
            r = json.loads(line)
            a0.setdefault(r["fig"], r["output_text"])
    return a0


def corrupt(table):
    """Controlled diagnostic: scale every numeric data cell by 1.3 (simulates a mis-calibrated axis)."""
    rows = table.split("\n")

    def scale(m):
        text = m.group(0)
        value = float(text.replace(",", "")) * 1.3
        decimals = len(text.split(".")[1]) if "." in text else 0
        return f"{value:.{max(decimals, 1)}f}"

    return "\n".join([rows[0]] + [" | ".join([cells[0]] + [re.sub(r"-?\d[\d,]*\.?\d*", scale, c) for c in cells[1:]])
                                  for cells in (r.split(" | ") for r in rows[1:])])


tables, a0 = load_tables(), load_a0()
dtype = torch.float16 if cfg["dtype"] == "fp16" else torch.bfloat16
placement = {"model.visual": 0, "model.language_model.embed_tokens": 0, "model.language_model.rotary_emb": 0,
             "model.language_model.norm": 1, "lm_head": 1}
placement.update({f"model.language_model.layers.{i}": int(i >= 15) for i in range(32)})
processor = AutoProcessor.from_pretrained(MODEL, local_files_only=True)
t0 = time.perf_counter()
model = Qwen3_5ForConditionalGeneration.from_pretrained(MODEL, dtype=dtype, attn_implementation="sdpa",
                                                        device_map=placement, local_files_only=True).eval()
if cfg["dtype"] == "bf16_lm_fp16_vision":
    model.model.visual.half()
load_s = time.perf_counter() - t0


def image_for(q):
    p = ROOT / q["image"]
    assert hashlib.sha256(p.read_bytes()).hexdigest() == q["image_sha256"]
    with Image.open(p) as src:
        im = src.convert("RGB")
    if im.width * im.height > MAX_PIXELS:
        s = (MAX_PIXELS / (im.width * im.height)) ** 0.5
        im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.Resampling.BICUBIC)
    return im


def build(arm, q):
    table = tables.get(q["fig"], "")
    if arm.endswith("_corrupt"):
        table = corrupt(table)
    key = arm.replace("_corrupt", "")
    if key == "D":
        return P["D_direct"].format(question=q["question"]), True
    if key == "A0x":
        return S14_PROTOCOL["evidence"]["prompt"], True
    if key == "A0r":
        text = ("You cannot see the figure. Below is a structured extraction that a vision model produced from it; it may "
                "contain errors or omissions. Answer the question using only this extraction, and set answerable to false "
                f"if it does not contain the needed information.\nExtraction:\n{a0.get(q['fig'], '(none)')}\n"
                f"Question: {q['question']}\n{P['output_contract']}")
        return text, False
    template = {"A1": "A1_image", "A2": "A2_table", "A3t": "A3t_tfgr", "A3v": "A3v_verify"}[key]
    return P[template].format(question=q["question"], table=table, contract=P["output_contract"]), key != "A2"


def generate(prompt, im, max_new):
    content = ([{"type": "image", "image": im}] if im is not None else []) + [{"type": "text", "text": prompt}]
    inputs = processor.apply_chat_template([{"role": "user", "content": content}], tokenize=True,
                                           add_generation_prompt=True, return_dict=True, return_tensors="pt",
                                           enable_thinking=cfg.get("thinking", False)).to(model.device)
    for d in range(torch.cuda.device_count()):
        torch.cuda.reset_peak_memory_stats(d)
    with torch.inference_mode():
        res = model.generate(**inputs, do_sample=False, max_new_tokens=max_new)
    ids = res[0, inputs["input_ids"].shape[-1]:].tolist()
    return ids, int(inputs["input_ids"].shape[-1])


done = set()
if out.exists():
    done = {(json.loads(l)["arm"], json.loads(l)["qid"]) for l in out.read_text().splitlines()}
with out.open("a") as handle:
    for arm in cfg["arms"]:
        items = list(Q.items())
        if arm == "A0x":  # one extraction per figure
            seen, items = set(), [(k, v) for k, v in items if not (v["fig"] in seen or seen.add(v["fig"]))]
        for qid, q in items:
            if cfg.get("only") and qid not in cfg["only"] or (arm, qid) in done:
                continue
            prompt, use_image = build(arm, q)
            im = image_for(q) if use_image else None
            max_new = cfg.get("max_new_tokens", 1200) if arm != "A0x" else S14_PROTOCOL["evidence"]["max_new_tokens"]
            began = time.perf_counter()
            rec = {"arm": arm, "qid": qid, "fig": q["fig"], "set": cfg["set"], "dtype": cfg["dtype"],
                   "thinking": cfg.get("thinking", False), "prompt": prompt, "image_sha256": q["image_sha256"] if use_image else None,
                   "inference_image_px": list(im.size) if im else None, "max_new_tokens": max_new, "load_seconds": load_s}
            try:
                ids, n_in = generate(prompt, im, max_new)
                rec.update(status="ok", input_tokens=n_in, output_token_ids=ids, n_tokens=len(ids),
                           eos=bool(ids) and ids[-1] == 248044, output_text=processor.decode(ids, skip_special_tokens=True))
            except torch.OutOfMemoryError as error:
                rec.update(status="failed", error=f"OOM: {str(error)[:200]}")
            rec.update(seconds=time.perf_counter() - began,
                       peak_allocated_gib=[round(torch.cuda.max_memory_allocated(d) / 2**30, 2) for d in range(torch.cuda.device_count())])
            torch.cuda.empty_cache()
            handle.write(json.dumps(rec, ensure_ascii=False) + "\n")
            handle.flush()
            print(arm, qid, rec["status"], rec.get("n_tokens"), round(rec["seconds"], 1),
                  repr(rec.get("output_text", "")[-120:]), flush=True)
