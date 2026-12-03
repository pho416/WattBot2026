"""Bounded A1-E0/A1-E1 image evidence pilot; append-only JSONL output.

Usage: python evidence_pilot.py A1-E0|A1-E1 OUTPUT.jsonl
"""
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
FUSION = ROOT / "outputs/research/stage14_raster_visual_understanding/fusion_20261125"
FREEZE = HERE / "frozen/pilot_h1_v2"
MODEL = Path("/tmp/wattbot-stage14.VJejE4/models/R1/c202236235762e1c871ad0ccb60c8ee5ba337b9a")
MAX_PIXELS = 2_097_152
arm, out_path = sys.argv[1:3]
if arm not in {"A1-E0", "A1-E1"}:
    raise SystemExit("arm must be A1-E0 or A1-E1")
protocol = json.loads((FREEZE / "PROTOCOL.json").read_text())
pilot_ids = protocol["pilot_qids"]["ordered"]
questions = json.loads((FUSION / "frozen/QUESTIONS_FROZEN.json").read_text())["dev"]
prompt_path = FREEZE / ("A1_E0_PROMPT.txt" if arm == "A1-E0" else "A1_E1_PROMPT.txt")
template = prompt_path.read_text()

processor = AutoProcessor.from_pretrained(MODEL, local_files_only=True)
placement = {"model.visual": 0, "model.language_model.embed_tokens": 0, "model.language_model.rotary_emb": 0,
             "model.language_model.norm": 1, "lm_head": 1}
placement.update({f"model.language_model.layers.{i}": int(i >= 15) for i in range(32)})
model = Qwen3_5ForConditionalGeneration.from_pretrained(
    MODEL, dtype=torch.float16, attn_implementation="sdpa", device_map=placement,
    local_files_only=True).eval()

done = set()
if Path(out_path).exists():
    done = {json.loads(line)["qid"] for line in Path(out_path).read_text().splitlines() if line.strip()}

def parse_json(text):
    # Accept a single top-level JSON object (optionally fenced). Never salvage a
    # nested observation from a truncated outer record and call it valid output.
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

Path(out_path).parent.mkdir(parents=True, exist_ok=True)
with open(out_path, "a") as handle:
    for qid in pilot_ids:
        if qid in done:
            continue
        q = questions[qid]
        image_path = ROOT / q["image"]
        source_hash = hashlib.sha256(image_path.read_bytes()).hexdigest()
        if source_hash != q["image_sha256"]:
            raise ValueError(f"source image hash mismatch for {qid}")
        with Image.open(image_path) as im:
            image = im.convert("RGB")
        if image.width * image.height > MAX_PIXELS:
            scale = (MAX_PIXELS / (image.width * image.height)) ** 0.5
            image = image.resize((max(1, int(image.width * scale)), max(1, int(image.height * scale))), Image.Resampling.BICUBIC)
        prompt = template.format(question=q["question"])
        row = {"arm": arm, "qid": qid, "fig": q["fig"], "set": "dev", "dtype": "fp16",
               "thinking": False, "do_sample": False, "max_new_tokens": 1800,
               "image_sha256": source_hash, "inference_image_px": list(image.size),
               "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest()}
        started = time.perf_counter()
        try:
            content = [{"type": "image", "image": image}, {"type": "text", "text": prompt}]
            inputs = processor.apply_chat_template([{"role": "user", "content": content}], tokenize=True,
                add_generation_prompt=True, return_dict=True, return_tensors="pt", enable_thinking=False).to(model.device)
            for d in range(torch.cuda.device_count()):
                torch.cuda.reset_peak_memory_stats(d)
            with torch.inference_mode():
                result = model.generate(**inputs, do_sample=False, max_new_tokens=1800)
            ids = result[0, inputs["input_ids"].shape[-1]:].tolist()
            output = processor.decode(ids, skip_special_tokens=True)
            parsed = parse_json(output)
            row.update(status="ok", input_tokens=int(inputs["input_ids"].shape[-1]),
                       output_token_ids=ids, n_tokens=len(ids), eos=bool(ids) and ids[-1] == 248044,
                       output_text=output, evidence_parse_ok=parsed is not None,
                       evidence_json=parsed, answer_fields_present=bool(parsed and
                           {"answer", "answer_unit", "answerable", "selected_answer"} & set(parsed)))
        except torch.OutOfMemoryError as exc:
            row.update(status="failed", error=f"OOM: {str(exc)[:200]}")
        except Exception as exc:
            row.update(status="failed", error=f"{type(exc).__name__}: {str(exc)[:200]}")
        row["seconds"] = time.perf_counter() - started
        row["peak_allocated_gib"] = [round(torch.cuda.max_memory_allocated(d) / 2**30, 2)
                                     for d in range(torch.cuda.device_count())]
        torch.cuda.empty_cache()
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        handle.flush()
        print(arm, qid, row["status"], row.get("n_tokens"), round(row["seconds"], 1), flush=True)
