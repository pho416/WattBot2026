"""Audit-only VLM probe (ChartVerse / Qwen). Replicates repro/stage14/run.py torch_backend.predict, with switches.

python vlm_probe.py JOBS.json OUT.jsonl
JOBS: {"arm": "R2"|"R1", "dtype": "fp16"|"bf16", "placement": "original"|"rebalanced",
       "hooks": bool, "jobs": [{"figure_id", "task": "classification"|"evidence"|"qa", "question_id"?, "prompt"?,
                                 "max_new_tokens"?, "sampling"?: bool, "first_token_only"?: bool}]}
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import torch
from PIL import Image
from transformers import (AutoProcessor, LogitsProcessor, LogitsProcessorList, Qwen3_5ForConditionalGeneration,
                          Qwen3VLForConditionalGeneration)

AUDIT = Path(__file__).resolve().parents[1]
ROOT = AUDIT.parents[3]
RUN = ROOT / "outputs/research/stage14_raster_visual_understanding/stage14_20261125"
MODELS = Path("/tmp/wattbot-stage14.VJejE4/models")
cfg = json.loads(Path(sys.argv[1]).read_text())
out = Path(sys.argv[2])
arm = cfg["arm"]
pin = json.loads((RUN / "MODEL_REVISION_PINS.json").read_text())[arm]
path = MODELS / arm / pin["revision"]
protocol = json.loads((RUN / ("R2_EVALUATION_PROTOCOL.json" if arm == "R2" else "EVALUATION_PROTOCOL.json")).read_text())
auth = {r["figure_id"]: r for r in json.loads((RUN / "AUTHENTICATED_INPUTS.json").read_text())}
qa = {q["id"]: q for q in json.loads((AUDIT / "experiments/QA_FREEZE.json").read_text())["questions"]}
suffix = json.loads((AUDIT / "experiments/QA_FREEZE.json").read_text())["suffix"]
# "bf16_lm_fp16_vision": BF16 language model (overflow site) with the FP16 vision tower (finite in E1; keeps the
# memory-efficient SDPA kernel, which sm_75 lacks for BF16). Declared audit adaptation, not an upstream configuration.
dtype = {"fp16": torch.float16, "bf16": torch.bfloat16, "bf16_lm_fp16_vision": torch.bfloat16}[cfg["dtype"]]

processor = AutoProcessor.from_pretrained(path, local_files_only=True)
template = processor.chat_template or processor.tokenizer.chat_template
options = {"dtype": dtype, "attn_implementation": "sdpa", "local_files_only": True}
if arm == "R1":
    placement = {"model.visual": 0, "model.language_model.embed_tokens": 0, "model.language_model.rotary_emb": 0,
                 "model.language_model.norm": 1, "lm_head": 1}
    placement.update({f"model.language_model.layers.{i}": int(i >= 15) for i in range(32)})
    options["device_map"] = placement
    model_class = Qwen3_5ForConditionalGeneration
elif cfg["placement"] == "original":
    options.update(device_map="balanced", max_memory={0: "9800MiB", 1: "9800MiB"})
    model_class = Qwen3VLForConditionalGeneration
else:  # rebalanced: 16 decoder layers with vision+embeddings on GPU0, 20 layers + norm + head on GPU1
    placement = {"model.visual": 0, "model.language_model.embed_tokens": 0, "model.language_model.rotary_emb": 0,
                 "model.language_model.norm": 1, "lm_head": 1}
    placement.update({f"model.language_model.layers.{i}": int(i >= 16) for i in range(36)})
    options["device_map"] = placement
    model_class = Qwen3VLForConditionalGeneration
t0 = time.perf_counter()
model = model_class.from_pretrained(path, **options).eval()
if cfg["dtype"] == "bf16_lm_fp16_vision":
    model.model.visual.half()
load_s = time.perf_counter() - t0
device_map = {k: str(v) for k, v in model.hf_device_map.items()}
weights_gib = {d: torch.cuda.memory_allocated(d) / 2**30 for d in range(torch.cuda.device_count())}

first_bad = {}


def hook(name):
    def fn(module, args, output):
        tensor = output[0] if isinstance(output, tuple) else output
        if torch.is_tensor(tensor) and tensor.is_floating_point():
            amax = float(tensor.detach().abs().float().nan_to_num(nan=float("inf")).max())
            stats.setdefault("max_abs", {})[name] = amax if amax != float("inf") else "inf_or_nan"
            if not torch.isfinite(tensor).all() and "first_nonfinite_module" not in first_bad:
                first_bad["first_nonfinite_module"] = name
    return fn


handles = []
if cfg.get("hooks"):
    lm = model.model.language_model
    for i, layer in enumerate(lm.layers):
        handles.append(layer.register_forward_hook(hook(f"language_model.layers.{i}")))
        handles.append(layer.mlp.register_forward_hook(hook(f"language_model.layers.{i}.mlp")))
        handles.append(layer.self_attn.register_forward_hook(hook(f"language_model.layers.{i}.self_attn")))
    for i, block in enumerate(model.model.visual.blocks):
        handles.append(block.register_forward_hook(hook(f"visual.blocks.{i}")))
    handles.append(model.model.visual.register_forward_hook(hook("visual")))


class Capture(LogitsProcessor):
    def __call__(self, input_ids, scores):
        if "first_step_scores" not in stats:
            stats["first_step_scores"] = {"total": int(scores.numel()), "finite": int(torch.isfinite(scores).sum()),
                                          "nan": int(torch.isnan(scores).sum())}
        stats["nonfinite_steps"] = stats.get("nonfinite_steps", 0) + int(not torch.isfinite(scores).all())
        return scores


with out.open("a") as handle:
    for job in cfg["jobs"]:
        first_bad.clear()
        stats = {}
        fid = job["figure_id"]
        row = auth[fid]
        image_path = ROOT / row["relative_image"]
        assert hashlib.sha256(image_path.read_bytes()).hexdigest() == row["image_sha256"]
        with Image.open(image_path) as src:
            image = src.convert("RGB")
        if job.get("max_pixels") and image.width * image.height > job["max_pixels"]:
            # Stage 14 OOM_RECOVERY_PROTOCOL.json: aspect-preserving bicubic downscale (same as run.py)
            scale = (job["max_pixels"] / (image.width * image.height)) ** 0.5
            image = image.resize((max(1, int(image.width * scale)), max(1, int(image.height * scale))),
                                 Image.Resampling.BICUBIC)
            job = {**job, "inference_image_px": list(image.size)}
        if job["task"] == "qa":
            q = qa[job["question_id"]]
            prompt, prefill = q["question"] + suffix, ""
            max_new = job.get("max_new_tokens", 16384 if arm == "R2" else 1200)
        else:
            prompt, prefill = protocol[job["task"]]["prompt"], protocol[job["task"]].get("assistant_prefill", "")
            max_new = protocol[job["task"]]["max_new_tokens"]
        if job.get("first_token_only"):
            max_new = 1
        messages = [{"role": "user", "content": [{"type": "image", "image": image}, {"type": "text", "text": prompt}]}]
        kwargs = {"enable_thinking": False} if arm == "R1" else {}
        if prefill:
            messages.append({"role": "assistant", "content": [{"type": "text", "text": prefill}]})
            kwargs["continue_final_message"] = True
        inputs = processor.apply_chat_template(messages, chat_template=template, add_generation_prompt=not prefill,
                                               tokenize=True, return_dict=True, return_tensors="pt", **kwargs).to(model.device)
        gen = dict(do_sample=False, max_new_tokens=max_new, logits_processor=LogitsProcessorList([Capture()]))
        if job.get("sampling"):  # published ChartVerse generation_config
            torch.manual_seed(0)
            gen.update(do_sample=True, temperature=0.7, top_k=20, top_p=0.8, max_time=job.get("max_time", 1200))
        for d in range(torch.cuda.device_count()):
            torch.cuda.reset_peak_memory_stats(d)
        began = time.perf_counter()
        record = {"arm": arm, "dtype": cfg["dtype"], "placement": cfg["placement"], **{k: v for k, v in job.items()},
                  "prompt": prompt, "assistant_prefill": prefill, "max_new_tokens": max_new,
                  "image_sha256": row["image_sha256"], "input_tokens": int(inputs["input_ids"].shape[-1])}
        try:
            with torch.inference_mode():
                result = model.generate(**inputs, **gen)
            ids = result[0, inputs["input_ids"].shape[-1]:].tolist()
            record.update(status="ok", output_token_ids=ids, n_tokens=len(ids),
                          output_text=prefill + processor.decode(ids, skip_special_tokens=True),
                          eos=bool(ids) and ids[-1] in {151645, 151643, 248044},
                          raw_text_with_special=processor.decode(ids, skip_special_tokens=False)[-200:])
        except torch.OutOfMemoryError as error:
            record.update(status="failed", error=f"OutOfMemoryError: {str(error)[:300]}")
        record.update(seconds=time.perf_counter() - began, probe=stats, **first_bad,
                      peak_allocated_gib=[torch.cuda.max_memory_allocated(d) / 2**30 for d in range(torch.cuda.device_count())],
                      weights_gib=weights_gib, load_seconds=load_s, device_map_summary={
                          "gpu0_layers": sum(1 for k, v in device_map.items() if "layers." in k and v == "0"),
                          "gpu1_layers": sum(1 for k, v in device_map.items() if "layers." in k and v == "1")})
        torch.cuda.empty_cache()
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        handle.flush()
        print(fid, job["task"], job.get("question_id", ""), record["status"], record.get("n_tokens"),
              "eos" if record.get("eos") else "", round(record["seconds"], 1), stats.get("first_step_scores"),
              first_bad.get("first_nonfinite_module"), repr(record.get("output_text", record.get("error", ""))[:160]),
              flush=True)
