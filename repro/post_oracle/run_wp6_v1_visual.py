"""WP6 — Local GPU Comparative Visual Extraction Evaluation (A1-E0 vs V1-Prompt on Qwen3.5-9B).

Uses restored /tmp/wattbot-stage14.VJejE4/venv-vlm and Qwen/Qwen3.5-9B (rev c202236235762e1c871ad0ccb60c8ee5ba337b9a).
Zero paid API calls, zero new visual model, V1-Layer2 kept OFF.
Evaluates q410 (target stacked bar extrema) + 3 exposed visual controls (q264, q219, q515).
"""
from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from repro.stage17 import live_visual_runtime as lvr  # noqa: E402
from repro.stage18d.visual_v1 import A1_E0_PROMPT_V1  # noqa: E402

CACHE_DIR = ROOT / "outputs/research/stage18_rafr_reconciliation_20261127/v6_live_cache"
# Historical receipts live in post_oracle_dev_20261127/v1_visual_receipts and must not be overwritten: pass a fresh dir.
OUT_DIR = Path(os.environ.get("WATTBOT_V1_OUT_DIR") or ROOT / "outputs/research/post_oracle_dev_20261127/v1_visual_receipts")
ONLY_QIDS = set(filter(None, os.environ.get("WATTBOT_V1_QIDS", "").split(",")))

TARGETS = [
    ("q410", "wpf2026::p2::xref4", "ee10e5e19f2a3ef3aef9ca5d475aad3236e9a3dfdc6634d210c48e504cf87120", "3c42dc297fc910105a4b2b74"),
    ("q264", "wpf2026::p1::xref242", "13d1d655d99aea120be7eb1be562800bfcb2e1221bb4faf0306adaba48695725", "4aead910bfdfbea27b01464f"),
    ("q219", "jegham2025::p8::fig2", "3f6f3d42a24a6c8e5b36497799015981d06e54fb492d0f1a51325eeda8ac2c93", "04652bd151732f7393dbfc6f"),
    ("q515", "wpf2026::p3::xref9", "d1b00d8459fe15b45a3a0e7c562d7763874e55863fe7511d4d1c1514baa2745a", "e40e9916266e6cb91590fba0"),
]


def main() -> None:
    if (OUT_DIR / "v1_eval_outputs.json").exists():
        sys.exit(f"refusing to overwrite existing {OUT_DIR}/v1_eval_outputs.json; set WATTBOT_V1_OUT_DIR to a fresh directory")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    assert lvr.VLM_PYTHON.exists() and lvr.QWEN_V6_MODEL_DIR.is_dir(), "VLM runtime not restored; run: python -m repro.cp_runtime.visual_setup install"
    idle3 = lvr.select_idle_gpus(3)
    gpu_str = ",".join(g[1] for g in idle3)
    train = {r["id"]: r for r in csv.DictReader((ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig"))}

    items = []
    for qid, fid, img_sha, base_key in TARGETS:
        if ONLY_QIDS and qid not in ONLY_QIDS:
            continue
        img_path = CACHE_DIR / "images" / f"{img_sha}.png"
        base_rec = json.loads((CACHE_DIR / "a1_e0_receipts" / f"{base_key}.json").read_text(encoding="utf-8"))
        items.append({
            "question_id": qid,
            "figure_id": fid,
            "question": train[qid]["question"],
            "image_path": str(img_path),
            "image_sha256": img_sha,
            "base_receipt_key": base_key,
            "base_evidence": base_rec.get("evidence_json"),
            "prompt": A1_E0_PROMPT_V1.format(question=train[qid]["question"]),
        })

    in_path = OUT_DIR / "v1_eval_inputs.json"
    out_path = OUT_DIR / "v1_eval_outputs.json"
    in_path.write_text(json.dumps(items, indent=2), encoding="utf-8")

    # Single model load across all 4 images on 2 idle GPUs (fast!)
    worker_code = f"""
import json, pathlib, re, time, torch
from PIL import Image
from transformers import AutoProcessor, Qwen3_5ForConditionalGeneration

model_dir = {str(lvr.QWEN_V6_MODEL_DIR)!r}
t_load = time.monotonic()
processor = AutoProcessor.from_pretrained(model_dir, local_files_only=True, min_pixels=256*28*28, max_pixels=2097152)
model = Qwen3_5ForConditionalGeneration.from_pretrained(
    model_dir, dtype=torch.float16, device_map="auto", max_memory={{0: "8GiB", 1: "8GiB", 2: "8GiB"}}, local_files_only=True
).eval()
load_s = round(time.monotonic() - t_load, 2)
print(f"Loaded Qwen3.5-9B in {{load_s}}s", flush=True)

items = json.loads(pathlib.Path({str(in_path)!r}).read_text(encoding="utf-8"))
results = []
for it in items:
    t0 = time.monotonic()
    img = Image.open(it["image_path"]).convert("RGB")
    msgs = [{{"role": "user", "content": [{{"type": "image", "image": img}}, {{"type": "text", "text": it["prompt"]}}]}}]
    text = processor.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    inputs = processor(text=[text], images=[img], return_tensors="pt").to(model.device)
    with torch.inference_mode():
        gen = model.generate(**inputs, max_new_tokens=1800, do_sample=False)
    out_ids = gen[0][inputs["input_ids"].shape[1]:]
    out_txt = processor.decode(out_ids, skip_special_tokens=True).strip()
    m = re.search(r"\\{{.*\\}}", out_txt, re.S)
    parsed = None
    if m:
        try:
            parsed = json.loads(m.group(0))
        except Exception:
            parsed = None
    sec = round(time.monotonic() - t0, 2)
    print(f"  {{it['question_id']}}: {{sec}}s parsed={{parsed is not None}} obs={{len((parsed or {{}}).get('observations') or [])}} rels={{len((parsed or {{}}).get('relations') or [])}}", flush=True)
    results.append({{
        "question_id": it["question_id"],
        "figure_id": it["figure_id"],
        "image_sha256": it["image_sha256"],
        "model_revision": pathlib.Path(model_dir).name,
        "load_seconds": load_s,
        "infer_seconds": sec,
        "output_text": out_txt,
        "v1_evidence": parsed,
        "base_evidence": it["base_evidence"],
    }})
pathlib.Path({str(out_path)!r}).write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
"""
    env = os.environ.copy()
    env["CUDA_VISIBLE_DEVICES"] = gpu_str
    env["HF_HUB_OFFLINE"] = "1"
    proc = subprocess.run([str(lvr.VLM_PYTHON), "-c", worker_code], env=env, capture_output=True, text=True, timeout=600)
    print(proc.stdout)
    if proc.returncode != 0:
        print("STDERR:", proc.stderr[-1000:])
        sys.exit(proc.returncode)


if __name__ == "__main__":
    main()
