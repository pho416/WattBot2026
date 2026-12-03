"""Run frozen D vs A1-E0 + identical text-only reasoner; reads no labels."""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import torch
from PIL import Image
from transformers import AutoProcessor, Qwen3_5ForConditionalGeneration

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[3]
FREEZE = HERE / "frozen/new_figure_holdout_e0_v2"
INPUTS = json.loads((FREEZE / "HOLDOUT_INPUTS.json").read_text())
FUSION = ROOT / "outputs/research/stage14_raster_visual_understanding/fusion_20261125"
PROMPTS = json.loads((FUSION / "frozen/PROMPTS.json").read_text())
E0_TEMPLATE = (HERE / "frozen/pilot_h1_v2/A1_E0_PROMPT.txt").read_text()
REASONER_TEMPLATE = (HERE / "frozen/pilot_h1_v2/REASONER_PROMPT.txt").read_text()
MODEL_PATH = Path("/tmp/wattbot-stage14.VJejE4/models/R1/c202236235762e1c871ad0ccb60c8ee5ba337b9a")
MAX_PIXELS = 2_097_152
out_path = Path(sys.argv[1])

if not torch.cuda.is_available():
    raise SystemExit("CUDA unavailable; no inference launched")

processor = AutoProcessor.from_pretrained(MODEL_PATH, local_files_only=True)
placement = {"model.visual": 0, "model.language_model.embed_tokens": 0,
             "model.language_model.rotary_emb": 0, "model.language_model.norm": 1,
             "lm_head": 1}
placement.update({f"model.language_model.layers.{i}": int(i >= 15) for i in range(32)})
model = Qwen3_5ForConditionalGeneration.from_pretrained(
    MODEL_PATH, dtype=torch.float16, attn_implementation="sdpa",
    device_map=placement, local_files_only=True).eval()

def strict_json(text: str):
    body = text.strip()
    if body.startswith("```"):
        lines = body.splitlines()
        if len(lines) < 3 or not lines[-1].strip().startswith("```"):
            return None
        body = "\n".join(lines[1:-1]).strip()
    try:
        value = json.loads(body)
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None

def generate(qid, fig, stage, question, image, max_tokens, prompt):
    content = ([{"type": "image", "image": image}] if image is not None else [])
    content.append({"type": "text", "text": prompt})
    inputs = processor.apply_chat_template(
        [{"role": "user", "content": content}], tokenize=True,
        add_generation_prompt=True, return_dict=True, return_tensors="pt",
        enable_thinking=False).to(model.device)
    for d in range(torch.cuda.device_count()):
        torch.cuda.reset_peak_memory_stats(d)
    started = time.perf_counter()
    try:
        with torch.inference_mode():
            result = model.generate(**inputs, do_sample=False, max_new_tokens=max_tokens)
        ids = result[0, inputs["input_ids"].shape[-1]:].tolist()
        text = processor.decode(ids, skip_special_tokens=True)
        parsed = strict_json(text)
        row = {"qid": qid, "fig": fig, "stage": stage, "status": "ok",
               "dtype": "fp16", "thinking": False, "do_sample": False,
               "max_new_tokens": max_tokens, "input_tokens": int(inputs["input_ids"].shape[-1]),
               "output_token_ids": ids, "n_tokens": len(ids),
               "eos": bool(ids) and ids[-1] == 248044, "output_text": text,
               "parsed_json": parsed, "parse_ok": parsed is not None,
               "seconds": time.perf_counter() - started,
               "peak_allocated_gib": [round(torch.cuda.max_memory_allocated(d) / 2**30, 2)
                                       for d in range(torch.cuda.device_count())]}
        return row
    except Exception as exc:
        return {"qid": qid, "fig": fig, "stage": stage, "status": "failed",
                "error": f"{type(exc).__name__}: {str(exc)[:240]}",
                "seconds": time.perf_counter() - started,
                "peak_allocated_gib": [round(torch.cuda.max_memory_allocated(d) / 2**30, 2)
                                       for d in range(torch.cuda.device_count())]}

out_path.parent.mkdir(parents=True, exist_ok=True)
done = set()
if out_path.exists():
    done = {(r["qid"], r["stage"]) for line in out_path.read_text().splitlines()
            if line.strip() and (r := json.loads(line))}
with out_path.open("a") as out:
    for item in INPUTS["items"]:
        qid, fig, question = item["qid"], item["figure"], item["question"]
        path = ROOT / item["image"]
        source_hash = hashlib.sha256(path.read_bytes()).hexdigest()
        if source_hash != item["image_sha256"]:
            raise ValueError(f"image hash mismatch for {qid}")
        with Image.open(path) as src:
            image = src.convert("RGB")
        if image.width * image.height > MAX_PIXELS:
            scale = (MAX_PIXELS / (image.width * image.height)) ** 0.5
            image = image.resize((max(1, int(image.width * scale)),
                                  max(1, int(image.height * scale))), Image.Resampling.BICUBIC)
        if (qid, "D") not in done:
            prompt = PROMPTS["D_direct"].format(question=question)
            row = generate(qid, fig, "D", question, image, 1200, prompt)
            row.update(image_sha256=source_hash, prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest())
            out.write(json.dumps(row, ensure_ascii=False) + "\n"); out.flush()
            print(qid, "D", row["status"], row.get("n_tokens"), flush=True)
        if (qid, "A1-E0") not in done:
            prompt = E0_TEMPLATE.format(question=question)
            row = generate(qid, fig, "A1-E0", question, image, 1800, prompt)
            row.update(image_sha256=source_hash, prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),
                       evidence_json=row.get("parsed_json"))
            out.write(json.dumps(row, ensure_ascii=False) + "\n"); out.flush()
            print(qid, "A1-E0", row["status"], row.get("n_tokens"), flush=True)
            done.add((qid, "A1-E0"))
        if (qid, "A1-E0-R") not in done:
            evidence_rows = [json.loads(l) for l in out_path.read_text().splitlines()
                             if l.strip() and json.loads(l).get("qid") == qid
                             and json.loads(l).get("stage") == "A1-E0"]
            evrow = evidence_rows[-1]
            evidence = evrow.get("evidence_json")
            if evrow.get("status") != "ok" or not isinstance(evidence, dict):
                row = {"qid": qid, "fig": fig, "stage": "A1-E0-R", "status": "skipped",
                       "reason": "evidence generation failed or did not parse as an object"}
            else:
                prompt = REASONER_TEMPLATE.format(question=question,
                    evidence=json.dumps(evidence, ensure_ascii=False))
                row = generate(qid, fig, "A1-E0-R", question, None, 256, prompt)
                row.update(prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),
                           evidence_record_sha256=hashlib.sha256(json.dumps(evrow, sort_keys=True).encode()).hexdigest())
            out.write(json.dumps(row, ensure_ascii=False) + "\n"); out.flush()
            print(qid, "A1-E0-R", row["status"], row.get("n_tokens"), flush=True)
        torch.cuda.empty_cache()
