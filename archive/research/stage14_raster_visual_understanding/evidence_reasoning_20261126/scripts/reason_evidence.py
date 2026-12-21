"""Text-only Qwen reasoner for frozen A1-S/A1-E evidence; no image input."""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import torch
from transformers import AutoProcessor, Qwen3_5ForConditionalGeneration

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[3]
FUSION = ROOT / "outputs/research/stage14_raster_visual_understanding/fusion_20261125"
MODEL = Path("/tmp/wattbot-stage14.VJejE4/models/R1/c202236235762e1c871ad0ccb60c8ee5ba337b9a")
QF = json.loads((FUSION / "frozen/QUESTIONS_FROZEN.json").read_text())
PROMPT = (HERE / "frozen/pilot_h1_v2/REASONER_PROMPT.txt").read_text()
qset, evidence_path, out_path, arm = sys.argv[1:5]
questions = QF["dev"] if qset == "pilot" else QF[qset]
pilot_ids = set(json.loads((HERE / "frozen/pilot_h1_v2/PROTOCOL.json").read_text())["pilot_qids"]["ordered"])

processor = AutoProcessor.from_pretrained(MODEL, local_files_only=True)
placement = {"model.visual": 0, "model.language_model.embed_tokens": 0, "model.language_model.rotary_emb": 0,
             "model.language_model.norm": 1, "lm_head": 1}
placement.update({f"model.language_model.layers.{i}": int(i >= 15) for i in range(32)})
model = Qwen3_5ForConditionalGeneration.from_pretrained(
    MODEL, dtype=torch.float16, attn_implementation="sdpa", device_map=placement,
    local_files_only=True).eval()

def parse_a1(text):
    dec, i, found = json.JSONDecoder(), 0, None
    while (i := text.find("{", i)) >= 0:
        try:
            obj, end = dec.raw_decode(text[i:])
            if isinstance(obj, dict):
                found = obj
            i += max(end, 1)
        except json.JSONDecodeError:
            i += 1
    return found

done = set()
if Path(out_path).exists():
    done = {r["qid"] for l in Path(out_path).read_text().splitlines()
            if l.strip() and (r := json.loads(l)).get("status") == "ok"}
with open(out_path, "a") as out:
    for line in Path(evidence_path).read_text().splitlines():
        source = json.loads(line)
        qid = source["qid"]
        if qset == "pilot" and qid not in pilot_ids:
            continue
        if qid in done:
            continue
        began = time.perf_counter()
        rec = {"arm": arm, "qid": qid, "fig": source["fig"], "set": qset,
               "dtype": "fp16", "thinking": False, "image_used": False,
               "source_record_sha256": hashlib.sha256(line.encode()).hexdigest()}
        try:
            evidence_value = source["evidence_json"]
            evidence = json.loads(evidence_value) if isinstance(evidence_value, str) else evidence_value
            if not isinstance(evidence, dict):
                raise TypeError("evidence_json must decode to an object")
            prompt = PROMPT.format(question=questions[qid]["question"], evidence=json.dumps(evidence, ensure_ascii=False))
            conversation = [{"role": "user", "content": [{"type": "text", "text": prompt}]}]
            inputs = processor.apply_chat_template(conversation, tokenize=True, add_generation_prompt=True,
                return_dict=True, return_tensors="pt", enable_thinking=False).to(model.device)
            for d in range(torch.cuda.device_count()):
                torch.cuda.reset_peak_memory_stats(d)
            with torch.inference_mode():
                result = model.generate(**inputs, do_sample=False, max_new_tokens=256)
            ids = result[0, inputs["input_ids"].shape[-1]:].tolist()
            rec.update(status="ok", input_tokens=int(inputs["input_ids"].shape[-1]),
                output_token_ids=ids, n_tokens=len(ids), eos=bool(ids) and ids[-1] == 248044,
                output_text=processor.decode(ids, skip_special_tokens=True), evidence_json=evidence)
        except torch.OutOfMemoryError as exc:
            rec.update(status="failed", error=f"OOM: {str(exc)[:160]}")
        except Exception as exc:
            rec.update(status="failed", error=f"{type(exc).__name__}: {str(exc)[:200]}")
        rec["seconds"] = time.perf_counter() - began
        rec["peak_allocated_gib"] = [round(torch.cuda.max_memory_allocated(d) / 2**30, 2)
                                     for d in range(torch.cuda.device_count())]
        torch.cuda.empty_cache()
        out.write(json.dumps(rec, ensure_ascii=False) + "\n")
        out.flush()
        print(arm, qset, qid, rec["status"], rec.get("n_tokens"), round(rec["seconds"], 1), flush=True)
