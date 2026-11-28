"""Optional multimodal figure reranker using Qwen/Qwen3-VL-Reranker-2B (Apache 2.0).

Takes authenticated rendered candidate figure images plus caption, source context,
and localized question requirement, and computes pointwise P(yes) from the
official yes/no next-token logits in FP16 on a single GPU.

Weights are stored ONLY under /mmlab_students/storageStudents/nguyenvd/utrg-tribc/.
Never mutates frozen V6 perception or canonical retrieval.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import resource
import time
from pathlib import Path
from typing import Any, Mapping, Sequence

MODEL_ID = "Qwen/Qwen3-VL-Reranker-2B"
DEFAULT_HF_HOME = Path("/mmlab_students/storageStudents/nguyenvd/utrg-tribc/wattbot_external/stage14_rafr/hf_cache")
SYSTEM_PROMPT = (
    'Judge whether the Document meets the requirements based on the Query and the Instruct provided. '
    'Note that the answer can only be "yes" or "no".'
)
INSTRUCT = (
    "Given a scientific question and localized information requirement, determine whether "
    "this candidate figure (image, caption, and source context) directly provides relevant "
    "visual or quantitative evidence for answering the requirement."
)


def _resize_bounded(image, max_pixels: int = 393216):
    from PIL import Image
    w, h = image.size
    if w * h <= max_pixels:
        return image
    scale = (max_pixels / float(w * h)) ** 0.5
    nw, nh = max(28, int(w * scale)), max(28, int(h * scale))
    return image.resize((nw, nh), Image.Resampling.BICUBIC)


class Qwen3VLReranker:
    """FP16 single-GPU wrapper around Qwen/Qwen3-VL-Reranker-2B."""

    def __init__(
        self,
        model_id: str = MODEL_ID,
        cache_dir: Path | str = DEFAULT_HF_HOME,
        device: str = "cuda:0",
        max_pixels: int = 393216,
    ):
        self.model_id = model_id
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        os.environ["HF_HOME"] = str(self.cache_dir)
        os.environ["HF_HUB_CACHE"] = str(self.cache_dir / "hub")
        self.device = device
        self.max_pixels = max_pixels
        self.processor = None
        self.model = None
        self.yes_id: int | None = None
        self.no_id: int | None = None
        self.load_seconds: float = 0.0
        self.revision: str | None = None

    def load(self) -> dict[str, Any]:
        import torch
        from transformers import AutoConfig, AutoProcessor

        t0 = time.monotonic()
        # Load Qwen3VLForConditionalGeneration (or AutoModelForImageTextToText / AutoModelForMultimodalLM)
        import transformers
        model_cls = (
            getattr(transformers, "Qwen3VLForConditionalGeneration", None)
            or getattr(transformers, "AutoModelForImageTextToText", None)
            or getattr(transformers, "AutoModelForMultimodalLM", None)
        )
        if model_cls is None:
            raise RuntimeError(f"No Qwen3-VL model class in transformers {transformers.__version__}")

        self.processor = AutoProcessor.from_pretrained(self.model_id, cache_dir=str(self.cache_dir / "hub"))
        self.model = model_cls.from_pretrained(
            self.model_id,
            torch_dtype=torch.float16,
            attn_implementation="sdpa",
            cache_dir=str(self.cache_dir / "hub"),
        ).to(self.device).eval()

        tok = self.processor.tokenizer
        yes_ids = tok.encode("yes", add_special_tokens=False)
        no_ids = tok.encode("no", add_special_tokens=False)
        self.yes_id = yes_ids[0]
        self.no_id = no_ids[0]
        self.load_seconds = round(time.monotonic() - t0, 2)

        # Record resolved HF snapshot revision if available
        hub_dir = self.cache_dir / "hub" / f"models--{self.model_id.replace('/', '--')}" / "snapshots"
        if hub_dir.is_dir():
            snaps = sorted(p.name for p in hub_dir.iterdir() if p.is_dir())
            self.revision = snaps[-1] if snaps else None

        mem_mib = round(torch.cuda.memory_allocated(self.device) / (1024 ** 2), 1) if torch.cuda.is_available() else 0.0
        return {
            "model_id": self.model_id,
            "license": "Apache-2.0",
            "revision": self.revision,
            "transformers_version": transformers.__version__,
            "torch_version": torch.__version__,
            "dtype": str(next(self.model.parameters()).dtype),
            "device": str(self.device),
            "yes_token_id": self.yes_id,
            "no_token_id": self.no_id,
            "load_seconds": self.load_seconds,
            "model_allocated_mib": mem_mib,
        }

    def score_one(
        self,
        question: str,
        requirement: str,
        image_path: Path | str,
        caption: str,
        source_context: str,
    ) -> dict[str, Any]:
        import torch
        from PIL import Image

        if self.model is None:
            self.load()
        t0 = time.monotonic()
        with Image.open(image_path) as im:
            img = _resize_bounded(im.convert("RGB"), self.max_pixels)

        doc_text = f"Caption: {caption[:500]}\nSource context: {source_context[:700]}".strip()
        query_text = f"Question: {question}\nLocalized requirement: {requirement}".strip()
        messages = [
            {"role": "system", "content": [{"type": "text", "text": SYSTEM_PROMPT}]},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": f"<Instruct>: {INSTRUCT}\n<Query>: {query_text}\n<Document>: "},
                    {"type": "image", "image": img},
                    {"type": "text", "text": f"\n{doc_text}"},
                ],
            },
        ]
        text = self.processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        # Ensure assistant prompt does not open a thinking block if template supports it
        inputs = self.processor(
            text=[text], images=[img], padding=True, return_tensors="pt"
        ).to(self.device)

        with torch.inference_mode():
            logits = self.model(**inputs).logits[0, -1, :]
            yes_logit = float(logits[self.yes_id].item())
            no_logit = float(logits[self.no_id].item())
            diff = yes_logit - no_logit
            prob = 1.0 / (1.0 + math.exp(-max(-40.0, min(40.0, diff))))

        return {
            "vl_prob": round(prob, 6),
            "vl_logit_diff": round(diff, 4),
            "yes_logit": round(yes_logit, 4),
            "no_logit": round(no_logit, 4),
            "seconds": round(time.monotonic() - t0, 3),
            "input_size": list(img.size),
        }


def apply_vl_scores(
    candidates: Sequence[Mapping[str, Any]],
    vl_scores_by_figure_id: Mapping[str, Mapping[str, Any]],
    *,
    rafr_weight: float = 0.30,
    vl_weight: float = 0.70,
) -> list[dict[str, Any]]:
    """Combine bounded RAFR candidate scores with Qwen3-VL-Reranker-2B probabilities.

    Preserves all compatibility/contradiction audits and never overrides admission gates.
    """
    reranked: list[dict[str, Any]] = []
    for cand in candidates:
        item = dict(cand)
        fid = item.get("figure_id")
        vl = vl_scores_by_figure_id.get(fid) if fid else None
        base_score = float(item.get("score", item.get("rafr_score", 0.0)))
        if vl is not None and "vl_prob" in vl:
            vl_prob = float(vl["vl_prob"])
            fused = round(min(1.0, max(0.0, rafr_weight * base_score + vl_weight * vl_prob)), 4)
            item["rafr_base_score"] = base_score
            item["vl_reranker"] = {
                "model_id": MODEL_ID,
                "vl_prob": vl_prob,
                "vl_logit_diff": vl.get("vl_logit_diff"),
            }
            item["score"] = fused
        reranked.append(item)
    reranked.sort(key=lambda x: (-float(x.get("score", 0.0)), str(x.get("document_id", "")), int(x.get("page", 0)), str(x.get("figure_id", ""))))
    return reranked


def run_batch_file(inputs_json: Path, output_json: Path, device: str = "cuda:0") -> dict[str, Any]:
    import torch

    payload = json.loads(inputs_json.read_text(encoding="utf-8"))
    reranker = Qwen3VLReranker(device=device)
    meta = reranker.load()

    if torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats(device)

    results = []
    t_all = time.monotonic()
    for item in payload["items"]:
        scored_cands = []
        for cand in item["candidates"]:
            s = reranker.score_one(
                question=item["question"],
                requirement=item["requirement"],
                image_path=cand["image_path"],
                caption=cand.get("caption") or "",
                source_context=cand.get("source_context") or "",
            )
            scored_cands.append({**cand, **s})
        results.append({
            "question_id": item["question_id"],
            "cohort": item["cohort"],
            "is_figure_dependent": item["is_figure_dependent"],
            "candidates": scored_cands,
        })

    peak_mib = round(torch.cuda.max_memory_allocated(device) / (1024 ** 2), 1) if torch.cuda.is_available() else 0.0
    out = {
        "schema": "wattbot-rafr-vl-reranker-eval-v1",
        "model_meta": meta,
        "peak_gpu_allocated_mib": peak_mib,
        "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "total_scoring_seconds": round(time.monotonic() - t_all, 2),
        "total_candidates_scored": sum(len(r["candidates"]) for r in results),
        "items": results,
    }
    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--device", default="cuda:0")
    ap.add_argument("--gpu-index", type=int, default=1)
    args = ap.parse_args()
    if "CUDA_VISIBLE_DEVICES" not in os.environ and args.device.startswith("cuda"):
        os.environ["CUDA_VISIBLE_DEVICES"] = str(args.gpu_index)
    res = run_batch_file(Path(args.inputs), Path(args.output), device=args.device)
    print(json.dumps({
        "model_meta": res["model_meta"],
        "peak_gpu_allocated_mib": res["peak_gpu_allocated_mib"],
        "total_scoring_seconds": res["total_scoring_seconds"],
        "total_candidates_scored": res["total_candidates_scored"],
    }, indent=2))
