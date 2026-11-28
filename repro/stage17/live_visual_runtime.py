"""Stage 17 Live Visual Perception & Multimodal Reranker Runtime for GPU154.

Bridges the unified submission pipeline (`repro/stage17/submit_pipeline.py`) to the
frozen Stage 14 visual stack so previously unseen figures execute live perception on
receipt-cache miss (making historical receipts strictly optional acceleration caches):

  1. Bounded candidate reranking: Qwen/Qwen3-VL-Reranker-2B (FP16, 1 idle GPU, venv-vlm)
  2. Live GAVE V6 perception on cache miss:
     - Authenticated PDF figure render (`figure_bytes`, 144 DPI)
     - PP-OCRv5 (`repro.stage14_gave.ocr`, 1 idle GPU, venv-paddle)
     - ChartDete/CACHED structural + bar detectors (`repro.stage14_gave.chartdete`, 1 idle GPU)
     - Frozen Qwen3.5-9B GAVE V6 extractor (`repro.stage14_gave.qwen_evidence`, 2 idle GPUs, venv-vlm)
  3. Durable disk caching of OCR, detections, bar detections, and V6 receipts keyed by
     `(image_sha256, question_sha256)` so repeated/resumed runs never recompute.

Fails closed on any missing asset, unavailable GPU, or subprocess error. Zero paid API calls.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
from typing import Any, Callable, Mapping, Sequence

ROOT = Path(__file__).resolve().parents[2]
STAGE14_TMP = Path("/tmp/wattbot-stage14.VJejE4")
PADDLE_PYTHON = STAGE14_TMP / "venv-paddle/bin/python"
VLM_PYTHON = STAGE14_TMP / "venv-vlm/bin/python"
CHARTDETE_PYTHON = Path("/tmp/wattbot-chartdete-env/bin/python")
CHARTDETE_UPSTREAM = Path("/tmp/wattbot-chartdete-upstream")
CHARTDETE_DIR = (
    ROOT.parent
    / "wattbot_external/stage14_gave/cascade_rcnn_swin-t_fpn_LGF_VCE_PCE_coco_focalsmoothloss"
)
CHARTDETE_CFG = CHARTDETE_DIR / "cascade_rcnn_swin-t_fpn_LGF_VCE_PCE_coco_focalsmoothloss.py"
CHARTDETE_CKPT = CHARTDETE_DIR / "checkpoint.pth"
CHARTDETE_BAR_CFG = CHARTDETE_DIR / "cascade_rcnn_swin-t_fpn_LGF_VCE_PCE_coco_focalsmoothloss_bar.py"
CHARTDETE_BAR_CKPT = CHARTDETE_DIR / "bar_checkpoint.pth"
QWEN_V6_MODEL_DIR = STAGE14_TMP / "models/R1/c202236235762e1c871ad0ccb60c8ee5ba337b9a"
VL_RERANKER_CACHE = ROOT.parent / "wattbot_external/stage14_rafr/hf_cache/hub/models--Qwen--Qwen3-VL-Reranker-2B"
V6_PROMPT_TEMPLATE = (
    ROOT
    / "outputs/research/stage14_raster_visual_understanding/evidence_reasoning_20261126/frozen/pilot_h1_v2/A1_E0_PROMPT.txt"
)

LIVE_V6_REQUIREMENT = (
    "Extract source-grounded visual observations relevant to the question, without a final answer."
)
# Frozen Stage 17 SHA-256 of this module before cache-first lookup ordering fix (A1-E0 extraction logic unchanged).
STAGE17_FROZEN_A1_E0_IMPL_SHA256 = "37e209da8677cc0249895c60123e223d0966c5990abb2322cfd99f96079cdc52"


def _sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _sha256_file_if_exists(path: Path) -> str:
    return _sha256_bytes(path.read_bytes()) if path.is_file() else "missing"


def compute_vl_reranker_cache_key(
    *,
    question: str,
    requirement: str,
    rendered_cands: Sequence[Mapping[str, Any]],
    model_id: str = "Qwen/Qwen3-VL-Reranker-2B",
    revision: str = "",
    dpi: int = 144,
    max_pixels: int = 393216,
    rafr_weight: float = 0.30,
    vl_weight: float = 0.70,
    impl_sha256: str = "",
) -> str:
    """Deterministic cache key covering model, preprocessing, question, candidates, and code."""
    payload = {
        "schema": "vl_reranker_cache_v2",
        "model_id": model_id,
        "revision": revision,
        "dpi": int(dpi),
        "max_pixels": int(max_pixels),
        "rafr_weight": float(rafr_weight),
        "vl_weight": float(vl_weight),
        "impl_sha256": impl_sha256,
        "question": question,
        "requirement": requirement,
        "candidates": [
            {
                "figure_id": c.get("figure_id"),
                "image_sha256": c.get("image_sha256"),
                "caption_sha256": _sha256_text(str(c.get("caption") or "")),
                "source_context_sha256": _sha256_text(str(c.get("source_context") or "")),
            }
            for c in rendered_cands
        ],
    }
    return _sha256_text(json.dumps(payload, sort_keys=True, ensure_ascii=False))[:24]


def compute_a1_e0_receipt_cache_key(
    *,
    image_sha256: str,
    question: str,
    source: Mapping[str, Any],
    model_revision: str,
    prompt_template_sha256: str,
    dpi: int,
    max_pixels: int,
    max_new_tokens: int,
    impl_sha256: str,
) -> str:
    """Deterministic cache key for A1-E0 perception covering image, source, question, model, and preprocessing."""
    payload = {
        "schema": "a1_e0_receipt_cache_v1",
        "arm": "A1-E0",
        "image_sha256": image_sha256,
        "source": {
            k: source.get(k) for k in ("document_id", "page", "figure", "source_sha256", "region")
        },
        "question": question,
        "model_revision": model_revision,
        "prompt_template_sha256": prompt_template_sha256,
        "dpi": int(dpi),
        "max_pixels": int(max_pixels),
        "max_new_tokens": int(max_new_tokens),
        "thinking": False,
        "do_sample": False,
        "impl_sha256": impl_sha256,
    }
    return _sha256_text(json.dumps(payload, sort_keys=True, ensure_ascii=False))[:24]


def compute_v6_receipt_cache_key(
    *,
    image_sha256: str,
    question: str,
    requirement: str,
    source: Mapping[str, Any],
    model_revision: str,
    prompt_template_sha256: str,
    dpi: int,
    max_pixels: int,
    max_new_tokens: int,
    ocr_sha256: str,
    detector_sha256: str,
    bar_detector_sha256: str,
    impl_sha256: str,
) -> str:
    """Deterministic cache key covering image, source region, question, model, preprocessing, OCR/det, and code."""
    payload = {
        "schema": "gave_v6_receipt_cache_v2",
        "image_sha256": image_sha256,
        "source": {
            k: source.get(k) for k in ("document_id", "page", "figure", "source_sha256", "region")
        },
        "question": question,
        "requirement": requirement,
        "model_revision": model_revision,
        "prompt_template_sha256": prompt_template_sha256,
        "dpi": int(dpi),
        "max_pixels": int(max_pixels),
        "max_new_tokens": int(max_new_tokens),
        "thinking": False,
        "do_sample": False,
        "ocr_sha256": ocr_sha256,
        "detector_sha256": detector_sha256,
        "bar_detector_sha256": bar_detector_sha256,
        "impl_sha256": impl_sha256,
    }
    return _sha256_text(json.dumps(payload, sort_keys=True, ensure_ascii=False))[:24]


def compute_a1_e0_receipt_cache_key(
    *,
    image_sha256: str,
    question: str,
    source: Mapping[str, Any],
    model_revision: str,
    prompt_template_sha256: str,
    dpi: int,
    max_pixels: int,
    max_new_tokens: int,
    impl_sha256: str,
) -> str:
    """Deterministic cache key for A1-E0 perception covering image, source, question, model, and preprocessing."""
    payload = {
        "schema": "a1_e0_receipt_cache_v1",
        "arm": "A1-E0",
        "image_sha256": image_sha256,
        "source": {
            k: source.get(k) for k in ("document_id", "page", "figure", "source_sha256", "region")
        },
        "question": question,
        "model_revision": model_revision,
        "prompt_template_sha256": prompt_template_sha256,
        "dpi": int(dpi),
        "max_pixels": int(max_pixels),
        "max_new_tokens": int(max_new_tokens),
        "thinking": False,
        "do_sample": False,
        "impl_sha256": impl_sha256,
    }
    return _sha256_text(json.dumps(payload, sort_keys=True, ensure_ascii=False))[:24]


def select_idle_gpus(count: int = 1, *, wait_seconds: float = 20.0, poll_interval: float = 1.5) -> list[tuple[str, str]]:
    """Return `count` idle `(gpu_index, gpu_uuid)` pairs matching `gpu_guard.check_gpus()`.

    Polls briefly so NVML memory/utilization settle after a preceding GPU subprocess exits.
    """
    deadline = time.monotonic() + max(0.0, wait_seconds)
    last_idle: list[tuple[str, str]] = []
    while True:
        out = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=index,uuid,memory.used,utilization.gpu",
                "--format=csv,noheader,nounits",
            ],
            text=True,
        )
        occupied = set(
            subprocess.check_output(
                ["nvidia-smi", "--query-compute-apps=gpu_uuid", "--format=csv,noheader"],
                text=True,
            ).split()
        )
        idle: list[tuple[str, str]] = []
        for line in out.splitlines():
            parts = [x.strip() for x in line.split(",")]
            if len(parts) != 4:
                continue
            idx, uuid, mem_used, util = parts[0], parts[1], int(parts[2]), int(parts[3])
            if uuid not in occupied and mem_used <= 128 and util <= 5:
                idle.append((idx, uuid))
        last_idle = idle
        if len(idle) >= count:
            return idle[:count]
        if time.monotonic() >= deadline:
            raise RuntimeError(
                f"Need {count} idle GPU(s) (mem<=128MiB, util<=5%), found {len(last_idle)}: {last_idle}"
            )
        time.sleep(poll_interval)


def check_live_visual_assets() -> dict[str, Any]:
    """Inspect availability of all GPU154 live visual perception and VL-reranker assets."""
    checks = {
        "paddle_python": PADDLE_PYTHON.exists(),
        "vlm_python": VLM_PYTHON.exists(),
        "chartdete_python": CHARTDETE_PYTHON.exists(),
        "chartdete_upstream": CHARTDETE_UPSTREAM.is_dir(),
        "chartdete_cfg": CHARTDETE_CFG.is_file(),
        "chartdete_ckpt": CHARTDETE_CKPT.is_file(),
        "chartdete_bar_cfg": CHARTDETE_BAR_CFG.is_file(),
        "chartdete_bar_ckpt": CHARTDETE_BAR_CKPT.is_file(),
        "qwen_v6_weights": QWEN_V6_MODEL_DIR.is_dir(),
        "vl_reranker_weights": VL_RERANKER_CACHE.is_dir(),
    }
    checks["all_live_v6_ready"] = all(
        checks[k]
        for k in (
            "paddle_python",
            "vlm_python",
            "chartdete_python",
            "chartdete_upstream",
            "chartdete_cfg",
            "chartdete_ckpt",
            "chartdete_bar_cfg",
            "chartdete_bar_ckpt",
            "qwen_v6_weights",
        )
    )
    checks["vl_reranker_ready"] = bool(checks["vlm_python"] and checks["vl_reranker_weights"])
    return checks


def run_live_vl_reranker(
    *,
    question: str,
    requirement: str,
    candidates: Sequence[Mapping[str, Any]],
    root: Path = ROOT,
    cache_dir: Path,
    dpi: int = 144,
    min_vl_prob: float = 0.0,
    timeout_s: int = 180,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Run Qwen3-VL-Reranker-2B in `venv-vlm` on bounded RAFR candidates and return reranked list."""
    from repro.stage14_gave.native_integration import figure_bytes
    from repro.stage14_rafr.vl_reranker import apply_vl_scores

    if not candidates:
        return [], {"executed": False, "reason": "no_candidates"}

    vl_dir = cache_dir / "vl_reranker"
    img_dir = vl_dir / "images"
    img_dir.mkdir(parents=True, exist_ok=True)

    rendered_cands: list[dict[str, Any]] = []
    for cand in candidates:
        try:
            png = figure_bytes(dict(cand), root, dpi=dpi)
        except Exception:
            continue
        sha = _sha256_bytes(png)
        img_path = img_dir / f"{sha}.png"
        if not img_path.is_file():
            img_path.write_bytes(png)
        rendered_cands.append({
            "figure_id": cand["figure_id"],
            "document_id": cand["document_id"],
            "page": cand["page"],
            "figure": cand.get("figure") or "",
            "image_path": str(img_path),
            "image_sha256": sha,
            "caption": cand.get("caption") or "",
            "source_context": cand.get("source_context") or "",
        })

    if not rendered_cands:
        return [dict(c) for c in candidates], {"executed": False, "reason": "no_renderable_candidates"}

    snap_dir = VL_RERANKER_CACHE / "snapshots"
    vl_rev = sorted(p.name for p in snap_dir.iterdir() if p.is_dir())[-1] if snap_dir.is_dir() else "unknown"
    vl_impl_sha = _sha256_file_if_exists(root / "repro/stage14_rafr/vl_reranker.py")
    key = compute_vl_reranker_cache_key(
        question=question,
        requirement=requirement,
        rendered_cands=rendered_cands,
        revision=vl_rev,
        dpi=dpi,
        impl_sha256=vl_impl_sha,
    )
    in_json = vl_dir / f"in_{key}.json"
    out_json = vl_dir / f"out_{key}.json"

    t0 = time.monotonic()
    if not out_json.is_file():
        if not VLM_PYTHON.exists() or not VL_RERANKER_CACHE.is_dir():
            return [dict(c) for c in candidates], {"executed": False, "reason": "vl_reranker_assets_missing"}
        in_json.write_text(
            json.dumps(
                {
                    "items": [
                        {
                            "question_id": key,
                            "cohort": "unified_live",
                            "is_figure_dependent": True,
                            "question": question,
                            "requirement": requirement,
                            "candidates": rendered_cands,
                        }
                    ]
                },
                indent=2,
                ensure_ascii=False,
            )
            + "\n",
            encoding="utf-8",
        )
        try:
            gpu_idx, _ = select_idle_gpus(1)[0]
        except Exception as exc:
            return [dict(c) for c in candidates], {"executed": False, "reason": f"gpu_unavailable:{exc}"}
        env = os.environ.copy()
        env["CUDA_VISIBLE_DEVICES"] = gpu_idx
        env["PYTHONPATH"] = str(root)
        env["HF_HUB_OFFLINE"] = "1"
        cmd = [
            str(VLM_PYTHON),
            "-m",
            "repro.stage14_rafr.vl_reranker",
            "--inputs",
            str(in_json),
            "--output",
            str(out_json),
            "--device",
            "cuda:0",
        ]
        proc = subprocess.run(
            cmd, cwd=str(root), env=env, capture_output=True, text=True, timeout=timeout_s
        )
        if proc.returncode != 0 or not out_json.is_file():
            return [dict(c) for c in candidates], {
                "executed": False,
                "reason": f"vl_reranker_failed:rc={proc.returncode}",
                "stderr_tail": (proc.stderr or "")[-400:],
            }
        cache_hit = False
    else:
        cache_hit = True

    data = json.loads(out_json.read_text(encoding="utf-8"))
    scored_items = (data.get("items") or [{}])[0].get("candidates") or []
    by_fid = {c["figure_id"]: c for c in scored_items if "figure_id" in c}
    reranked = apply_vl_scores(candidates, by_fid)
    kept = [
        c for c in reranked
        if (c.get("vl_reranker") or {}).get("vl_prob", 1.0) >= min_vl_prob
    ]
    filtered_out = len(reranked) - len(kept)
    return kept, {
        "executed": True,
        "cache_hit": cache_hit,
        "model_id": (data.get("model_meta") or {}).get("model_id", "Qwen/Qwen3-VL-Reranker-2B"),
        "revision": (data.get("model_meta") or {}).get("revision"),
        "scored_count": len(by_fid),
        "min_vl_prob": min_vl_prob,
        "filtered_low_prob_count": filtered_out,
        "kept_count": len(kept),
        "wall_seconds": round(time.monotonic() - t0, 2),
        "top_before": candidates[0].get("figure_id"),
        "top_after": kept[0].get("figure_id") if kept else None,
        "top_vl_prob": (reranked[0].get("vl_reranker") or {}).get("vl_prob") if reranked else None,
    }


def run_live_gave_v6_for_candidate(
    *,
    cand: Mapping[str, Any],
    question: str,
    root: Path = ROOT,
    cache_dir: Path,
    dpi: int = 144,
    max_pixels: int = 524288,
    max_new_tokens: int = 512,
    timeout_s: int = 420,
) -> tuple[tuple[dict[str, Any], Path, dict[str, Any]] | None, dict[str, Any]]:
    """Run full live Stage 14 GAVE V6 (PP-OCRv5 + ChartDete + Bar + Qwen3.5-9B) on cache miss."""
    from repro.stage14_gave.native_integration import figure_bytes

    t0 = time.monotonic()
    img_dir = cache_dir / "images"
    ocr_dir = cache_dir / "ocr"
    det_dir = cache_dir / "detections"
    bar_dir = cache_dir / "bar_detections"
    rec_dir = cache_dir / "v6_receipts"
    for d in (img_dir, ocr_dir, det_dir, bar_dir, rec_dir):
        d.mkdir(parents=True, exist_ok=True)

    # Step 0: Render authenticated figure image from corpus PDF
    png_bytes = figure_bytes(dict(cand), root, dpi=dpi)
    img_sha = _sha256_bytes(png_bytes)
    img_path = img_dir / f"{img_sha}.png"
    if not img_path.is_file():
        img_path.write_bytes(png_bytes)

    # Verify assets before running GPU subprocesses
    assets = check_live_visual_assets()
    if not assets["all_live_v6_ready"]:
        return None, {"source": "live_v6_failed", "reason": "missing_assets", "assets": assets}

    base_env = os.environ.copy()
    base_env["PYTHONPATH"] = str(root)
    base_env["HF_HUB_OFFLINE"] = "1"
    steps_timing: dict[str, float] = {}

    # Step 1: PP-OCRv5 (cached by img_sha, validated against image_sha256 & model)
    ocr_json = ocr_dir / f"{img_sha}.json"
    if ocr_json.is_file():
        try:
            _o = json.loads(ocr_json.read_text(encoding="utf-8"))
            if _o.get("image_sha256") != img_sha or _o.get("model") != "PP-OCRv5 en":
                ocr_json.unlink()
        except Exception:
            ocr_json.unlink(missing_ok=True)
    if not ocr_json.is_file():
        ts = time.monotonic()
        try:
            gpu0_uuid = select_idle_gpus(1)[0][1]
        except Exception as exc:
            return None, {"source": "live_v6_failed", "stage": "pp_ocrv5", "reason": f"gpu_unavailable:{exc}"}
        env_ocr = dict(base_env, CUDA_VISIBLE_DEVICES=gpu0_uuid)
        proc = subprocess.run(
            [str(PADDLE_PYTHON), "-m", "repro.stage14_gave.ocr", str(img_path), "--output", str(ocr_dir), "--device", "gpu:0"],
            cwd=str(root), env=env_ocr, capture_output=True, text=True, timeout=timeout_s,
        )
        steps_timing["pp_ocrv5_s"] = round(time.monotonic() - ts, 2)
        if proc.returncode != 0 or not ocr_json.is_file():
            return None, {
                "source": "live_v6_failed",
                "stage": "pp_ocrv5",
                "returncode": proc.returncode,
                "stderr_tail": (proc.stderr or proc.stdout or "")[-400:],
            }
    else:
        steps_timing["pp_ocrv5_s"] = 0.0

    # Step 2: ChartDete / CACHED structural detector (cached by img_sha, validated against checkpoint/config hashes)
    det_json = det_dir / f"{img_sha}.json"
    exp_det_ckpt = _sha256_file_if_exists(CHARTDETE_CKPT)
    exp_det_cfg = _sha256_file_if_exists(CHARTDETE_CFG)
    if det_json.is_file():
        try:
            _d = json.loads(det_json.read_text(encoding="utf-8"))
            if _d.get("image_sha256") != img_sha or _d.get("checkpoint_sha256") != exp_det_ckpt or _d.get("config_sha256") != exp_det_cfg:
                det_json.unlink()
        except Exception:
            det_json.unlink(missing_ok=True)
    if not det_json.is_file():
        ts = time.monotonic()
        try:
            gpu0_uuid = select_idle_gpus(1)[0][1]
        except Exception as exc:
            return None, {"source": "live_v6_failed", "stage": "chartdete_structural", "reason": f"gpu_unavailable:{exc}"}
        env_det = dict(base_env, CUDA_VISIBLE_DEVICES=gpu0_uuid, PYTHONPATH=f"{CHARTDETE_UPSTREAM}:{root}")
        proc = subprocess.run(
            [
                str(CHARTDETE_PYTHON), "-m", "repro.stage14_gave.chartdete",
                "--config", str(CHARTDETE_CFG), "--checkpoint", str(CHARTDETE_CKPT),
                "--output", str(det_dir), str(img_path),
            ],
            cwd=str(root), env=env_det, capture_output=True, text=True, timeout=timeout_s,
        )
        steps_timing["chartdete_s"] = round(time.monotonic() - ts, 2)
        if proc.returncode != 0 or not det_json.is_file():
            return None, {
                "source": "live_v6_failed",
                "stage": "chartdete_structural",
                "returncode": proc.returncode,
                "stderr_tail": (proc.stderr or proc.stdout or "")[-400:],
            }
    else:
        steps_timing["chartdete_s"] = 0.0

    # Step 3: ChartDete / CACHED bar detector (cached by img_sha, validated against checkpoint/config hashes)
    bar_json = bar_dir / f"{img_sha}.json"
    exp_bar_ckpt = _sha256_file_if_exists(CHARTDETE_BAR_CKPT)
    exp_bar_cfg = _sha256_file_if_exists(CHARTDETE_BAR_CFG)
    if bar_json.is_file():
        try:
            _b = json.loads(bar_json.read_text(encoding="utf-8"))
            if _b.get("image_sha256") != img_sha or _b.get("checkpoint_sha256") != exp_bar_ckpt or _b.get("config_sha256") != exp_bar_cfg:
                bar_json.unlink()
        except Exception:
            bar_json.unlink(missing_ok=True)
    if not bar_json.is_file():
        ts = time.monotonic()
        try:
            gpu0_uuid = select_idle_gpus(1)[0][1]
        except Exception as exc:
            return None, {"source": "live_v6_failed", "stage": "chartdete_bar", "reason": f"gpu_unavailable:{exc}"}
        env_bar = dict(base_env, CUDA_VISIBLE_DEVICES=gpu0_uuid, PYTHONPATH=f"{CHARTDETE_UPSTREAM}:{root}")
        proc = subprocess.run(
            [
                str(CHARTDETE_PYTHON), "-m", "repro.stage14_gave.chartdete",
                "--config", str(CHARTDETE_BAR_CFG), "--checkpoint", str(CHARTDETE_BAR_CKPT),
                "--output", str(bar_dir), str(img_path),
            ],
            cwd=str(root), env=env_bar, capture_output=True, text=True, timeout=timeout_s,
        )
        steps_timing["chartdete_bar_s"] = round(time.monotonic() - ts, 2)
        if proc.returncode != 0 or not bar_json.is_file():
            return None, {
                "source": "live_v6_failed",
                "stage": "chartdete_bar",
                "returncode": proc.returncode,
                "stderr_tail": (proc.stderr or proc.stdout or "")[-400:],
            }
    else:
        steps_timing["chartdete_bar_s"] = 0.0

    # Full dependency-aware V6 receipt cache key
    ocr_sha = _sha256_bytes(ocr_json.read_bytes())
    det_sha = _sha256_bytes(det_json.read_bytes())
    bar_sha = _sha256_bytes(bar_json.read_bytes())
    prompt_tpl_sha = _sha256_file_if_exists(V6_PROMPT_TEMPLATE)
    qwen_impl_sha = _sha256_file_if_exists(root / "repro/stage14_gave/qwen_evidence.py")
    receipt_key = compute_v6_receipt_cache_key(
        image_sha256=img_sha,
        question=question,
        requirement=LIVE_V6_REQUIREMENT,
        source=cand,
        model_revision=QWEN_V6_MODEL_DIR.name,
        prompt_template_sha256=prompt_tpl_sha,
        dpi=dpi,
        max_pixels=max_pixels,
        max_new_tokens=max_new_tokens,
        ocr_sha256=ocr_sha,
        detector_sha256=det_sha,
        bar_detector_sha256=bar_sha,
        impl_sha256=qwen_impl_sha,
    )
    final_receipt_path = rec_dir / f"{receipt_key}.json"
    if final_receipt_path.is_file():
        rec = json.loads(final_receipt_path.read_text(encoding="utf-8"))
        return (rec, img_path, rec.get("extraction_config") or {}), {
            "source": "live_v6_disk_cache",
            "cache_key": receipt_key,
            "figure_id": cand.get("figure_id"),
            "image_sha256": img_sha,
            "receipt_path": str(final_receipt_path),
            "wall_seconds": round(time.monotonic() - t0, 2),
        }

    # Step 4: Frozen Qwen3.5-9B GAVE V6 extractor (2 idle GPUs)
    raw_json = rec_dir / f"{receipt_key}.raw.json"
    ts = time.monotonic()
    try:
        idle2 = select_idle_gpus(2)
    except Exception as exc:
        return None, {"source": "live_v6_failed", "stage": "qwen3_5_9b", "reason": f"gpu_unavailable:{exc}"}
    gpu0_uuid, gpu1_uuid = idle2[0][1], idle2[1][1]
    env_vlm = dict(base_env, CUDA_VISIBLE_DEVICES=f"{gpu0_uuid},{gpu1_uuid}")
    proc = subprocess.run(
        [
            str(VLM_PYTHON), "-m", "repro.stage14_gave.qwen_evidence",
            "--image", str(img_path),
            "--question", question,
            "--requirement", LIVE_V6_REQUIREMENT,
            "--ocr", str(ocr_json),
            "--detections", str(det_json),
            "--bar-detections", str(bar_json),
            "--max-pixels", str(max_pixels),
            "--max-new-tokens", str(max_new_tokens),
            "--output", str(raw_json),
        ],
        cwd=str(root), env=env_vlm, capture_output=True, text=True, timeout=timeout_s,
    )
    steps_timing["qwen3_5_9b_s"] = round(time.monotonic() - ts, 2)
    if proc.returncode != 0 or not raw_json.is_file():
        return None, {
            "source": "live_v6_failed",
            "stage": "qwen3_5_9b",
            "returncode": proc.returncode,
            "stderr_tail": (proc.stderr or proc.stdout or "")[-400:],
        }

    # Attach exact authenticated source + extraction_config (parity with run_v6_official.py)
    rec = json.loads(raw_json.read_text(encoding="utf-8"))
    rec["source"] = {
        k: cand[k] for k in ("document_id", "page", "figure", "source_sha256", "region")
    }
    extraction_config = {
        "model_revision": rec["model_revision"],
        "prompt_sha256": rec["prompt_sha256"],
        "max_pixels": max_pixels,
        "max_new_tokens": max_new_tokens,
        "thinking": False,
        "do_sample": False,
        "ocr_sha256": _sha256_bytes(ocr_json.read_bytes()),
        "detector_sha256": _sha256_bytes(det_json.read_bytes()),
        "bar_detector_sha256": _sha256_bytes(bar_json.read_bytes()),
    }
    rec["extraction_config"] = extraction_config
    final_receipt_path.write_text(json.dumps(rec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    return (rec, img_path, extraction_config), {
        "source": "live_v6_executed",
        "figure_id": cand.get("figure_id"),
        "image_sha256": img_sha,
        "receipt_path": str(final_receipt_path),
        "gpu_uuids": [gpu0_uuid, gpu1_uuid],
        "steps_timing": steps_timing,
        "wall_seconds": round(time.monotonic() - t0, 2),
        "eos": rec.get("eos"),
        "status": rec.get("status"),
    }


def run_live_a1_e0_for_candidate(
    *,
    cand: Mapping[str, Any],
    question: str,
    root: Path = ROOT,
    cache_dir: Path,
    dpi: int = 144,
    max_pixels: int = 2097152,
    max_new_tokens: int = 1800,
    timeout_s: int = 300,
) -> tuple[tuple[dict[str, Any], Path, dict[str, Any]] | None, dict[str, Any]]:
    """Run selected live Stage 14 A1-E0 perception (frozen Qwen3.5-9B image-only, 2 idle GPUs) on cache miss."""
    from repro.stage14_gave.native_integration import figure_bytes

    t0 = time.monotonic()
    img_dir = cache_dir / "images"
    rec_dir = cache_dir / "a1_e0_receipts"
    for d in (img_dir, rec_dir):
        d.mkdir(parents=True, exist_ok=True)

    png_bytes = figure_bytes(dict(cand), root, dpi=dpi)
    img_sha = _sha256_bytes(png_bytes)
    img_path = img_dir / f"{img_sha}.png"
    if not img_path.is_file():
        img_path.write_bytes(png_bytes)

    prompt_tpl_sha = _sha256_file_if_exists(V6_PROMPT_TEMPLATE)
    impl_sha = _sha256_file_if_exists(Path(__file__))
    receipt_key = compute_a1_e0_receipt_cache_key(
        image_sha256=img_sha,
        question=question,
        source=cand,
        model_revision=QWEN_V6_MODEL_DIR.name,
        prompt_template_sha256=prompt_tpl_sha,
        dpi=dpi,
        max_pixels=max_pixels,
        max_new_tokens=max_new_tokens,
        impl_sha256=impl_sha,
    )
    final_receipt_path = rec_dir / f"{receipt_key}.json"
    legacy_receipt_key = compute_a1_e0_receipt_cache_key(
        image_sha256=img_sha,
        question=question,
        source=cand,
        model_revision=QWEN_V6_MODEL_DIR.name,
        prompt_template_sha256=prompt_tpl_sha,
        dpi=dpi,
        max_pixels=max_pixels,
        max_new_tokens=max_new_tokens,
        impl_sha256=STAGE17_FROZEN_A1_E0_IMPL_SHA256,
    )
    legacy_receipt_path = rec_dir / f"{legacy_receipt_key}.json"
    cached_path = final_receipt_path if final_receipt_path.is_file() else (
        legacy_receipt_path if legacy_receipt_path.is_file() else None
    )
    if cached_path is not None:
        rec = json.loads(cached_path.read_text(encoding="utf-8"))
        return (rec, img_path, rec.get("extraction_config") or {}), {
            "source": "live_a1_e0_disk_cache",
            "cache_key": cached_path.stem,
            "figure_id": cand.get("figure_id"),
            "image_sha256": img_sha,
            "receipt_path": str(cached_path),
            "wall_seconds": round(time.monotonic() - t0, 2),
        }

    if not (VLM_PYTHON.exists() and QWEN_V6_MODEL_DIR.is_dir() and V6_PROMPT_TEMPLATE.is_file()):
        return None, {"source": "live_a1_e0_failed", "reason": "missing_vlm_assets"}

    try:
        idle2 = select_idle_gpus(2)
    except Exception as exc:
        return None, {"source": "live_a1_e0_failed", "reason": f"gpu_unavailable:{exc}"}

    gpu0_uuid, gpu1_uuid = idle2[0][1], idle2[1][1]
    env = os.environ.copy()
    env["CUDA_VISIBLE_DEVICES"] = f"{gpu0_uuid},{gpu1_uuid}"
    env["PYTHONPATH"] = str(root)
    env["HF_HUB_OFFLINE"] = "1"
    src_obj = {k: cand[k] for k in ("document_id", "page", "figure", "source_sha256", "region")}

    code = f"""
import hashlib, json, pathlib, time, torch
from PIL import Image
from transformers import AutoProcessor, Qwen3_5ForConditionalGeneration
from repro.stage14_gave.gpu_guard import check_gpus
idle = check_gpus()
img_path = pathlib.Path({str(img_path)!r})
sha = hashlib.sha256(img_path.read_bytes()).hexdigest()
tpl = pathlib.Path({str(V6_PROMPT_TEMPLATE)!r}).read_text(encoding='utf-8')
prompt = tpl.format(question={question!r})
model_path = {str(QWEN_V6_MODEL_DIR)!r}
with Image.open(img_path) as f: image = f.convert('RGB')
if image.width * image.height > {max_pixels}:
    s = ({max_pixels} / (image.width * image.height)) ** 0.5
    image = image.resize((max(1, int(image.width * s)), max(1, int(image.height * s))), Image.Resampling.BICUBIC)
proc = AutoProcessor.from_pretrained(model_path, local_files_only=True)
placement = {{'model.visual':0,'model.language_model.embed_tokens':0,'model.language_model.rotary_emb':0,'model.language_model.norm':1,'lm_head':1}}
placement.update({{f'model.language_model.layers.{{i}}': int(i>=15) for i in range(32)}})
t0 = time.monotonic()
model = Qwen3_5ForConditionalGeneration.from_pretrained(model_path, dtype=torch.float16, attn_implementation='sdpa', device_map=placement, local_files_only=True).eval()
inputs = proc.apply_chat_template([{{'role':'user','content':[{{'type':'image','image':image}},{{'type':'text','text':prompt}}]}}], tokenize=True, add_generation_prompt=True, return_dict=True, return_tensors='pt', enable_thinking=False).to(model.device)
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
row = {{'status':'ok','eos':bool(ids) and ids[-1]==248044,'image_sha256':sha,'model_revision':mrev,'prompt_sha256':psha,'source':{src_obj!r},'extraction_config':ec,'input_tokens':int(inputs['input_ids'].shape[-1]),'output_text':text,'evidence_json':ev,'seconds':round(time.monotonic()-t0,2),'gpu_start':idle}}
pathlib.Path({str(final_receipt_path)!r}).write_text(json.dumps(row, indent=2, ensure_ascii=False) + '\\n', encoding='utf-8')
"""
    proc = subprocess.run(
        [str(VLM_PYTHON), "-c", code],
        cwd=str(root), env=env, capture_output=True, text=True, timeout=timeout_s,
    )
    if proc.returncode != 0 or not final_receipt_path.is_file():
        return None, {
            "source": "live_a1_e0_failed",
            "returncode": proc.returncode,
            "stderr_tail": (proc.stderr or proc.stdout or "")[-400:],
        }
    rec = json.loads(final_receipt_path.read_text(encoding="utf-8"))
    return (rec, img_path, rec["extraction_config"]), {
        "source": "live_a1_e0_executed",
        "cache_key": receipt_key,
        "figure_id": cand.get("figure_id"),
        "image_sha256": img_sha,
        "receipt_path": str(final_receipt_path),
        "gpu_uuids": [gpu0_uuid, gpu1_uuid],
        "wall_seconds": round(time.monotonic() - t0, 2),
        "eos": rec.get("eos"),
        "status": rec.get("status"),
    }


def make_unified_v6_receipt_provider(
    *,
    cached_provider: Callable[[Mapping[str, Any]], Any] | None,
    question: str,
    enable_live_v6: bool,
    cache_dir: Path,
    root: Path = ROOT,
    perception_method: str = "a1_e0",
    trace_out: list[dict[str, Any]] | None = None,
) -> Callable[[Mapping[str, Any]], Any]:
    """Optional cache lookup -> live A1-E0 (selected) or GAVE V6 perception on cache miss (fail-closed)."""

    def _provider(cand: Mapping[str, Any]):
        if cached_provider is not None:
            hit = cached_provider(cand)
            if hit is not None:
                if trace_out is not None:
                    trace_out.append({
                        "source": "historical_receipt_cache_hit",
                        "figure_id": cand.get("figure_id"),
                    })
                return hit
        if not enable_live_v6:
            if trace_out is not None:
                trace_out.append({
                    "source": "cache_miss_live_perception_disabled",
                    "figure_id": cand.get("figure_id"),
                })
            return None
        if perception_method == "a1_e0":
            result, meta = run_live_a1_e0_for_candidate(
                cand=cand,
                question=question,
                root=root,
                cache_dir=cache_dir,
            )
        else:
            result, meta = run_live_gave_v6_for_candidate(
                cand=cand,
                question=question,
                root=root,
                cache_dir=cache_dir,
            )
        if trace_out is not None:
            trace_out.append(meta)
        return result

    return _provider
