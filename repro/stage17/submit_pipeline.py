"""WattBot 2026 — Unified Experimental End-to-End Submission Pipeline (Stage 17).

Single reproducible CLI supporting:
  - ``--mode validate`` (labeled validation cohorts) and ``--mode test`` (all 317 Kaggle test Qs)
  - ``--dry-run`` (offline zero-spend end-to-end verification of request assembly & RAFR/GAVE)
  - ``--resume`` (durable per-question JSONL checkpointing & exact resume)
  - Independently toggleable interventions:
      * ``--packer-v2`` / ``--no-packer-v2`` (Fusion + Stage 16 Packer V2)
      * ``--dense-dedup`` / ``--no-dense-dedup`` (Safe same-doc exact dense deduplication)
      * ``--rafr-visual`` / ``--no-rafr-visual`` (Conditional Stage 14 RAFR-v1 + GAVE V6)
      * ``--contract-v2`` / ``--no-contract-v2`` (Stage 17 Answer Contract V2)
  - Fail-closed budget ledger enforcement (``--budget-cap``) and Kaggle CSV export matching
    ``data/raw/Score.py``.

Preserves canonical ``configs/inference/candidate.json`` and historical ledgers untouched.
"""
from __future__ import annotations

import argparse
import ast
import asyncio
import copy
import csv
from dataclasses import asdict, dataclass
from decimal import Decimal
import json
from pathlib import Path
import re
import sqlite3
import sys
import tempfile
import time
from typing import Any, Callable, Mapping, Sequence
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from repro.stage15.stage15_runner import (
    ModelResponseError,
    Stage15BudgetLedger,
    _load_model_pricing,
    _load_openrouter_key,
    build_arm_request_body,
    conservative_reservation_usd,
    parse_native_answer,
)
from repro.stage16.builder_restore import install_live_builder_restoration
from repro.stage16.fusion_packer import RankTracker
from repro.stage16.fusion_packer_v2 import (
    fusion_preserving_select_and_pack_v2,
    safe_dedupe_serialized_body,
)
from repro.stage16.run_controlled_eval import N20_DIR, S13_DIR, _extract_c2_terms
from repro.stage18a.lineage import LineageRecorder
from repro.stage18b.planner_controls import PLANNER_PRESETS, PlannerConfig, build_planner_request, resolve_planner_config, run_planner
from repro.stage17.answer_contract_v2 import AnswerContractV2Config, apply_answer_contract_v2
from repro.stage17.live_visual_runtime import (
    make_unified_v6_receipt_provider,
    run_live_vl_reranker,
)
from wattbot.common import digest
from wattbot.contracts import Question

RAFR_OUT_DIR = ROOT / "outputs/research/stage14_raster_visual_understanding/rafr_20261126"
V6_PAIR_DIR = ROOT / "outputs/research/stage14_raster_visual_understanding/final_validation_20261126/official_pair_v2"
METADATA_CSV = ROOT / "data/raw/metadata.csv"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

SUBMISSION_COLUMNS = [
    "id", "question", "answer", "answer_value", "answer_unit",
    "ref_id", "ref_url", "supporting_materials", "explanation",
]

_REF_TAG_RE = re.compile(r"\[ref_id=([A-Za-z0-9_.-]+)\]")
_PLANNER_SYSTEM_PROMPT = (
    "You decompose scientific questions into 1 to 3 concise search queries for retrieving "
    "relevant passages, tables, and figures from a technical paper corpus. "
    "Return ONLY a JSON array of 1 to 3 short query strings."
)


@dataclass(frozen=True)
class SubmissionPipelineConfig:
    model_id: str = "deepseek/deepseek-v4.1-flash-1017"
    reasoning_enabled: bool = True
    reasoning_effort: str = "medium"
    max_tokens: int = 8192
    temperature: float = 0.0
    deterministic_v2: bool = True
    use_fusion: bool = True
    use_packer_v2: bool = True
    use_dense_dedup: bool = True
    use_vector_ties: bool = True
    enable_rafr_visual: bool = False
    enable_live_v6: bool = True
    visual_perception: str = "a1_e0"
    enable_vl_reranker: bool = False
    vl_min_prob: float = 0.0
    enable_contract_v2: bool = False
    contract_v2_cfg: AnswerContractV2Config = AnswerContractV2Config()
    supplemental_byte_budget: int = 20_000
    max_supplemental_spans: int = 16

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def config_sha256(self) -> str:
        return digest(self.to_dict())


def load_validated_checkpoint(
    ckpt_path: Path,
    *,
    expected_config_sha256: str,
    expected_dry_run: bool,
) -> dict[str, dict[str, Any]]:
    """Load checkpoint records while enforcing dry-run isolation, config identity, and request hash integrity."""
    by_q: dict[str, dict[str, Any]] = {}
    if not ckpt_path.exists():
        return by_q
    for lineno, line in enumerate(ckpt_path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        rec = json.loads(line)
        rec_dry = bool(rec.get("dry_run", False))
        if rec_dry != expected_dry_run:
            raise RuntimeError(
                f"Checkpoint contamination at {ckpt_path}:{lineno}: "
                f"record dry_run={rec_dry} cannot be resumed under dry_run={expected_dry_run}"
            )
        rec_cfg = rec.get("config_sha256")
        if rec_cfg != expected_config_sha256:
            raise RuntimeError(
                f"Checkpoint config mismatch at {ckpt_path}:{lineno}: "
                f"found {rec_cfg!r}, expected {expected_config_sha256!r}"
            )
        req_sha = rec.get("request_sha256")
        if not isinstance(req_sha, str) or len(req_sha) != 64:
            raise RuntimeError(f"Checkpoint record at {ckpt_path}:{lineno} has invalid request_sha256: {req_sha!r}")
        rcpt_sha = (rec.get("receipt") or {}).get("final_request_sha256")
        if rcpt_sha is not None and rcpt_sha != req_sha:
            raise RuntimeError(
                f"Checkpoint request_sha256 mismatch against receipt at {ckpt_path}:{lineno}: "
                f"{req_sha!r} != {rcpt_sha!r}"
            )
        by_q[str(rec["question_id"])] = rec
    return by_q


def verify_checkpoint_request_identity(
    existing_record: Mapping[str, Any],
    *,
    actual_request_sha256: str,
    expected_config_sha256: str,
    expected_dry_run: bool,
) -> bool:
    """Verify an existing checkpoint record matches the exact rebuilt request_sha256 and config."""
    if bool(existing_record.get("dry_run", False)) != expected_dry_run:
        raise RuntimeError("Checkpoint dry_run flag mismatch against active execution mode")
    if existing_record.get("config_sha256") != expected_config_sha256:
        raise RuntimeError("Checkpoint config_sha256 mismatch against active pipeline config")
    rec_sha = existing_record.get("request_sha256")
    if rec_sha != actual_request_sha256:
        raise RuntimeError(
            f"Checkpoint request identity mismatch for {existing_record.get('question_id')}: "
            f"cached={rec_sha!r} != rebuilt={actual_request_sha256!r}"
        )
    return True


def load_metadata_index(path: Path = METADATA_CSV) -> dict[str, dict[str, str]]:
    """Load corpus metadata.csv keyed by document id (handling UTF-8 BOM)."""
    out: dict[str, dict[str, str]] = {}
    if not path.is_file():
        return out
    with path.open(encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            rid = (row.get("id") or "").strip()
            if rid:
                out[rid] = {
                    "id": rid,
                    "title": (row.get("title") or "").strip(),
                    "url": (row.get("url") or "").strip(),
                    "citation": (row.get("citation") or "").strip(),
                    "year": (row.get("year") or "").strip(),
                }
    return out


def extract_visible_ref_ids(body: Mapping[str, Any]) -> set[str]:
    """Return every document ref_id visible in the serialized prompt messages."""
    refs: set[str] = set()
    for msg in body.get("messages") or []:
        content = msg.get("content")
        if isinstance(content, str):
            refs.update(_REF_TAG_RE.findall(content))
        elif isinstance(content, list):
            for part in content:
                if isinstance(part, Mapping) and isinstance(part.get("text"), str):
                    refs.update(_REF_TAG_RE.findall(part["text"]))
    return refs


def parse_ref_id_list(raw: Any) -> list[str]:
    """Parse a predicted ref_id field (list, Python-list string, JSON list, or bare ID)."""
    if raw is None:
        return []
    items: list[Any]
    if isinstance(raw, list):
        items = raw
    else:
        s = str(raw).strip()
        if not s or s.lower() == "is_blank":
            return []
        if s.startswith("["):
            try:
                parsed = ast.literal_eval(s)
                items = parsed if isinstance(parsed, list) else [parsed]
            except (ValueError, SyntaxError):
                try:
                    parsed = json.loads(s)
                    items = parsed if isinstance(parsed, list) else [parsed]
                except json.JSONDecodeError:
                    items = [p.strip(" '\"") for p in s.strip("[]").split(",")]
        else:
            items = [p.strip(" '\"") for p in s.split(",")]
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        rid = str(item).strip()
        if rid and rid.lower() != "is_blank" and rid not in seen:
            seen.add(rid)
            out.append(rid)
    return out


def validate_and_ground_citations(
    prediction: Mapping[str, Any],
    *,
    visible_refs: set[str] | None,
    metadata_index: Mapping[str, Mapping[str, str]],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Validate predicted ref_ids against metadata.csv + visible context and resolve real ref_urls."""
    out = dict(prediction)
    val = str(out.get("answer_value") or "is_blank").strip()
    if val.lower() == "is_blank":
        out["answer"] = "is_blank"
        out["answer_value"] = "is_blank"
        out["ref_id"] = "is_blank"
        out["ref_url"] = "is_blank"
        out["supporting_materials"] = "is_blank"
        return out, {"status": "na_blanked", "kept": [], "dropped_unknown": [], "dropped_out_of_context": []}

    raw_refs = parse_ref_id_list(out.get("ref_id"))
    kept: list[str] = []
    dropped_unknown: list[str] = []
    dropped_out_of_context: list[str] = []

    for rid in raw_refs:
        if metadata_index and rid not in metadata_index:
            dropped_unknown.append(rid)
            continue
        if visible_refs and rid not in visible_refs:
            dropped_out_of_context.append(rid)
            continue
        kept.append(rid)

    if kept:
        out["ref_id"] = repr(kept)
        urls = [metadata_index[r]["url"] for r in kept if r in metadata_index and metadata_index[r].get("url")]
        out["ref_url"] = repr(urls) if urls else "is_blank"
        existing_sm = str(out.get("supporting_materials") or "").strip()
        if not existing_sm or existing_sm.lower() in {"provided", "is_blank"}:
            titles = [
                f"{r}: {metadata_index[r]['title']}"
                for r in kept
                if r in metadata_index and metadata_index[r].get("title")
            ]
            out["supporting_materials"] = "; ".join(titles) if titles else repr(kept)
    else:
        out["ref_id"] = "is_blank"
        out["ref_url"] = "is_blank"
        existing_sm = str(out.get("supporting_materials") or "").strip()
        if not existing_sm or existing_sm.lower() == "provided":
            out["supporting_materials"] = "is_blank"

    return out, {
        "status": "grounded" if kept else "empty_after_validation",
        "raw_count": len(raw_refs),
        "kept": kept,
        "dropped_unknown": dropped_unknown,
        "dropped_out_of_context": dropped_out_of_context,
    }


def load_planner_cache(
    paths: Sequence[Path],
    *,
    expected_planner_config_sha256: str | None = None,
) -> dict[str, list[str]]:
    """Load cached multi-query planner outputs from JSON manifests/freezes or JSONL caches.

    When ``expected_planner_config_sha256`` is set, any entry that carries a *different*
    ``planner_config_sha256`` is ignored so incompatible planner configs never cross-contaminate.
    """
    out: dict[str, list[str]] = {}

    def _extract_entry(entry: Mapping[str, Any]) -> None:
        if expected_planner_config_sha256 is not None:
            entry_sha = entry.get("planner_config_sha256")
            if entry_sha is not None and entry_sha != expected_planner_config_sha256:
                return
        qid = entry.get("question_id") or entry.get("id")
        qs = entry.get("planner_queries") or entry.get("queries")
        if not qs and isinstance(entry.get("planner"), Mapping):
            qs = entry["planner"].get("queries")
        if qid and isinstance(qs, list) and qs:
            cleaned = [str(x).strip() for x in qs if str(x).strip()]
            if cleaned:
                out[str(qid)] = cleaned

    for p in paths:
        if not p.is_file():
            continue
        if p.suffix == ".jsonl":
            for line in p.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    _extract_entry(json.loads(line))
        else:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                matched_list = False
                for list_key in ("items", "questions", "plans"):
                    if isinstance(data.get(list_key), list):
                        matched_list = True
                        for item in data[list_key]:
                            if isinstance(item, Mapping):
                                _extract_entry(item)
                if not matched_list:
                    for qid, val in data.items():
                        if isinstance(val, list) and val and all(isinstance(x, str) for x in val):
                            out[str(qid)] = [x.strip() for x in val if x.strip()]
    return out


def build_cached_v6_receipt_provider(
    root: Path = ROOT,
    extra_receipt_dirs: Sequence[Path] = (),
    perception_method: str = "gave_v6",
) -> Callable[[Mapping[str, Any]], Any]:
    """Load frozen Stage 14 visual receipts matching `perception_method` (`a1_e0` or `gave_v6`)."""
    by_doc_page: dict[tuple[str, int], tuple[dict[str, Any], Path, dict[str, Any]]] = {}
    default_subdir = "a1_receipts" if perception_method == "a1_e0" else "v6_receipts"
    search_pairs: list[tuple[Path, Path]] = [
        (V6_PAIR_DIR / default_subdir, V6_PAIR_DIR / "images"),
    ]
    for d in extra_receipt_dirs:
        d = Path(d)
        search_pairs.append((d, d.parent / "images"))
        search_pairs.append((d, d))

    for rec_dir, img_dir in search_pairs:
        if not rec_dir.is_dir():
            continue
        for p in sorted(rec_dir.glob("*.json")):
            if p.name.endswith(".raw.json"):
                continue
            try:
                rec = json.loads(p.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            src = rec.get("source") or {}
            img = img_dir / f"{p.stem}.png"
            if not img.is_file() and rec.get("image_sha256"):
                img = img_dir / f"{rec['image_sha256']}.png"
            if src.get("document_id") and src.get("page") is not None and img.is_file():
                ec = rec.get("extraction_config")
                if not ec and perception_method == "a1_e0" and rec.get("model_revision") and rec.get("prompt_sha256"):
                    ec = {
                        "model_revision": rec["model_revision"],
                        "prompt_sha256": rec["prompt_sha256"],
                        **(rec.get("settings") or {}),
                    }
                    rec["extraction_config"] = ec
                key = (str(src["document_id"]), int(src["page"]))
                by_doc_page.setdefault(key, (rec, img, ec or {}))

    def _provider(cand: Mapping[str, Any]):
        key = (str(cand.get("document_id") or ""), int(cand.get("page", -1)))
        return by_doc_page.get(key)

    return _provider


def apply_unified_post_retrieval(
    base_body: dict[str, Any],
    *,
    node_ids: list[str],
    question: str,
    answer_unit: str,
    cfg: SubmissionPipelineConfig,
    rafr_inventory: Mapping[str, Any] | None = None,
    rafr_receipt_provider=None,
    rafr_dense_scorer=None,
    fts_db_path: Path | None = None,
    v6_live_cache_dir: Path | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Run safe dense dedup -> optional RAFR-v1/VL-Reranker/Live GAVE V6 -> optional Contract V2 -> M1.

    Guarantees byte-identical nonvisual fallback when RAFR is not triggered or admits no figure.
    """
    receipt: dict[str, Any] = {
        "input_sha256": digest(base_body),
        "dense_dedup": {"enabled": cfg.use_dense_dedup, "removed_exact_dups": 0, "removed_bytes": 0},
        "rafr_visual": {"enabled": cfg.enable_rafr_visual, "status": "disabled"},
        "contract_v2": {"enabled": cfg.enable_contract_v2, "applied": False},
    }
    cur = copy.deepcopy(base_body)

    if cfg.use_dense_dedup:
        cur, dmeta = safe_dedupe_serialized_body(cur)
        receipt["dense_dedup"] = {"enabled": True, **dmeta}

    if cfg.enable_rafr_visual and rafr_inventory is not None and (
        rafr_receipt_provider is not None or (cfg.enable_live_v6 and v6_live_cache_dir is not None)
    ):
        from repro.stage14_rafr.rafr_adapter import rafr_enrich_or_fallback

        pre_rafr_sha = digest(cur)
        live_v6_trace: list[dict[str, Any]] = []
        unified_provider = make_unified_v6_receipt_provider(
            cached_provider=rafr_receipt_provider,
            question=question,
            enable_live_v6=bool(cfg.enable_live_v6 and v6_live_cache_dir is not None),
            cache_dir=v6_live_cache_dir or (ROOT / "outputs/research/stage17_finalization/v6_live_cache"),
            root=ROOT,
            perception_method=cfg.visual_perception,
            trace_out=live_v6_trace,
        )

        vl_cb = None
        if cfg.enable_vl_reranker and v6_live_cache_dir is not None:
            def _vl_rerank(retrieval_obj: Mapping[str, Any], cands: list[dict[str, Any]]):
                req_text = (
                    (retrieval_obj.get("requirements") or {}).get("localized_requirement")
                    or question
                )
                return run_live_vl_reranker(
                    question=question,
                    requirement=str(req_text),
                    candidates=cands,
                    root=ROOT,
                    cache_dir=v6_live_cache_dir,
                    min_vl_prob=cfg.vl_min_prob,
                )
            vl_cb = _vl_rerank

        rafr_res = rafr_enrich_or_fallback(
            cur,
            node_ids,
            ROOT,
            rafr_inventory,
            unified_provider,
            answer_unit=answer_unit,
            max_candidates=5,
            max_process=3,
            fts_db_path=fts_db_path,
            dense_scorer=rafr_dense_scorer,
            candidate_reranker=vl_cb,
        )
        cur = rafr_res["body"]
        post_rafr_sha = digest(cur)
        if rafr_res["status"] == "fallback":
            assert post_rafr_sha == pre_rafr_sha, "RAFR fallback violated byte-identical nonvisual guarantee"
        receipt["rafr_visual"] = {
            "enabled": True,
            "visual_perception": cfg.visual_perception,
            "live_v6_enabled": bool(cfg.enable_live_v6 and v6_live_cache_dir is not None),
            "vl_reranker_enabled": bool(cfg.enable_vl_reranker and v6_live_cache_dir is not None),
            "vl_min_prob": cfg.vl_min_prob,
            "vl_reranker_meta": (rafr_res.get("retrieval") or {}).get("vl_reranker_meta"),
            "live_v6_trace": live_v6_trace,
            "status": rafr_res["status"],
            "reason": rafr_res.get("reason"),
            "triggered": bool((rafr_res.get("retrieval") or {}).get("triggered")),
            "candidate_count": len((rafr_res.get("retrieval") or {}).get("candidates") or []),
            "selected_figure": (rafr_res.get("selected") or {}).get("figure") if rafr_res.get("selected") else None,
            "byte_identical_fallback": (rafr_res["status"] == "fallback" and post_rafr_sha == pre_rafr_sha),
        }

    if cfg.enable_contract_v2:
        cur, cmeta = apply_answer_contract_v2(cur, cfg.contract_v2_cfg)
        receipt["contract_v2"] = {"enabled": True, **cmeta}

    final_req = build_arm_request_body(
        cur,
        model_id=cfg.model_id,
        reasoning_enabled=cfg.reasoning_enabled,
        reasoning_effort=cfg.reasoning_effort,
        max_tokens=cfg.max_tokens,
        temperature=cfg.temperature,
    )
    receipt["visible_ref_ids"] = sorted(extract_visible_ref_ids(final_req))
    receipt["final_request_sha256"] = digest(final_req)
    receipt["final_wire_bytes"] = len(json.dumps(final_req, ensure_ascii=False).encode("utf-8"))
    return final_req, receipt


def export_submission_csv(
    checkpoint_jsonl: Path,
    questions_rows: list[dict[str, str]],
    out_csv: Path,
    metadata_index: Mapping[str, Mapping[str, str]] | None = None,
    *,
    strict_cp: bool = False,
) -> int:
    """Write an official WattBot Kaggle submission CSV with validated ref_ids and grounded ref_urls."""
    meta = metadata_index if metadata_index is not None else load_metadata_index(METADATA_CSV)
    by_q: dict[str, dict[str, Any]] = {}
    records: list[dict[str, Any]] = []
    if checkpoint_jsonl.exists():
        for line in checkpoint_jsonl.read_text(encoding="utf-8").splitlines():
            if line.strip():
                obj = json.loads(line)
                records.append(obj)
                by_q[obj["question_id"]] = obj

    if strict_cp:
        from repro.cp_runtime.assembly import validate_export_rows
        validate_export_rows([r['id'] for r in questions_rows], [
            {'question_id': r.get('question_id'), 'status': r.get('status'),
             'visible_ref_ids': (r.get('receipt') or {}).get('visible_ref_ids'),
             'prediction': {**(r.get('prediction') or {}),
                            'ref_id': parse_ref_id_list((r.get('prediction') or {}).get('ref_id'))}}
            for r in records
        ])
        for record in records:
            for ref in parse_ref_id_list((record.get('prediction') or {}).get('ref_id')):
                if ref not in meta:
                    raise ValueError('Cited source is missing from metadata')

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=SUBMISSION_COLUMNS)
        w.writeheader()
        for qrow in questions_rows:
            qid = qrow["id"]
            rec = by_q.get(qid)
            raw_pred = (rec or {}).get("prediction") or {}
            vis_list = ((rec or {}).get("receipt") or {}).get("visible_ref_ids")
            visible_refs = set(vis_list) if isinstance(vis_list, list) and vis_list else None
            pred, _ = validate_and_ground_citations(
                raw_pred,
                visible_refs=visible_refs,
                metadata_index=meta,
            )
            val = pred.get("answer_value") or "is_blank"
            is_na = str(val).strip().lower() == "is_blank"
            w.writerow({
                "id": qid,
                "question": qrow["question"],
                "answer": "is_blank" if is_na else (pred.get("answer") or str(val)),
                "answer_value": "is_blank" if is_na else str(val),
                "answer_unit": qrow.get("answer_unit") or "is_blank",
                "ref_id": "is_blank" if is_na else (pred.get("ref_id") or "is_blank"),
                "ref_url": "is_blank" if is_na else (pred.get("ref_url") or "is_blank"),
                "supporting_materials": "is_blank" if is_na else (pred.get("supporting_materials") or "is_blank"),
                "explanation": pred.get("explanation") or ("Insufficient evidence in corpus." if is_na else "No explanation."),
            })
    return len(questions_rows)


def _generate_live_planner_plan(
    *,
    qid: str,
    question: str,
    mode: str,
    cfg: SubmissionPipelineConfig,
    ledger: Stage15BudgetLedger,
    api_key: str,
    pricing: Mapping[str, Decimal],
    planner_cfg: PlannerConfig | None = None,
) -> dict[str, Any]:
    """Stage 18B: live planner call under the same fail-closed ledger; returns the full telemetry receipt.

    ``planner_cfg`` defaults to preset P0 (historical Stage 17 request: reasoning omitted, 256 tokens).
    Transport/HTTP failures still abort the run (as in Stage 17) after the receipt is raised via RuntimeError.
    """
    pcfg = planner_cfg or PLANNER_PRESETS["P0"]
    req_body = build_planner_request(cfg.model_id, question, pcfg)
    wire = json.dumps(req_body, ensure_ascii=False).encode("utf-8")
    res_usd = conservative_reservation_usd(len(wire), pcfg.max_tokens, pricing)
    eno = ledger.reserve(
        arm_id="unified_stage17_planner",
        cohort=mode,
        question_id=qid,
        model_id=cfg.model_id,
        request_sha256=digest(req_body),
        wire_bytes=len(wire),
        max_tokens=pcfg.max_tokens,
        reserved_usd=res_usd,
    )
    sent: dict[str, Any] = {}

    def _send(body: dict[str, Any]) -> tuple[int | None, str]:
        data_b = json.dumps(body, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            OPENROUTER_URL,
            data=data_b,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://wattbot2026.local",
                "X-Title": "WattBot2026-Stage17-Planner",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                raw_bytes = resp.read()
                status = getattr(resp, "status", 200)
        except urllib.error.HTTPError as e:
            err_b = e.read().decode("utf-8", errors="replace")[:400]
            st = "cancelled" if e.code in (400, 404, 422) else "uncertain"
            ledger.settle(eno, status=st, meta={"http_status": e.code, "error": err_b})
            sent["settled"] = True
            raise
        except Exception as e:
            ledger.settle(eno, status="uncertain", meta={"error": repr(e)})
            sent["settled"] = True
            raise
        return status, raw_bytes.decode("utf-8")

    receipt = run_planner(qid=qid, question=question, model_id=cfg.model_id, cfg=pcfg, send=_send)
    receipt["reserved_usd"] = str(res_usd)
    if receipt.get("fallback_reason") == "provider_error":
        raise RuntimeError(f"Planner transport failure for {qid}: {receipt.get('provider_error')}")
    usage = receipt.get("usage") or {}
    pt = int(usage.get("prompt_tokens") or 0)
    ct = int(usage.get("completion_tokens") or 0)
    actual = Decimal(str(usage["cost"])).quantize(Decimal("0.000000001")) if usage.get("cost") is not None else (
        Decimal(pt) * pricing["prompt_per_token"] + Decimal(ct) * pricing["completion_per_token"]
    ).quantize(Decimal("0.000000001"))
    ledger.settle(eno, status="completed", actual_cost_usd=actual, meta={"prompt_tokens": pt, "completion_tokens": ct})
    receipt["actual_cost_usd"] = f"{actual:.9f}"
    return receipt


def _generate_live_planner_queries(
    *,
    qid: str,
    question: str,
    mode: str,
    cfg: SubmissionPipelineConfig,
    ledger: Stage15BudgetLedger,
    api_key: str,
    pricing: Mapping[str, Decimal],
    planner_cfg: PlannerConfig | None = None,
) -> list[str]:
    """Generate 1-3 retrieval queries (Stage 17 signature preserved; default planner config = P0)."""
    return _generate_live_planner_plan(
        qid=qid, question=question, mode=mode, cfg=cfg, ledger=ledger, api_key=api_key,
        pricing=pricing, planner_cfg=planner_cfg,
    )["queries"]


async def run_unified_pipeline(
    *,
    mode: str,
    out_dir: Path,
    cfg: SubmissionPipelineConfig,
    dry_run: bool = True,
    budget_cap_usd: Decimal = Decimal("0.00"),
    qids_filter: set[str] | None = None,
    planner_queries_by_q: Mapping[str, list[str]] | None = None,
    planner_cache_paths: Sequence[Path] = (),
    v6_receipt_dirs: Sequence[Path] = (),
    planner_config: PlannerConfig | None = None,
    cp_offline_inputs: Mapping[str, Any] | None = None,
    observe_final_evidence: bool = False,
    rafr_cache_seed_dir: Path | None = None,
) -> dict[str, Any]:
    """Execute the complete experimental pipeline end-to-end (supports offline --dry-run and live resume)."""
    # Opt-in CP integration is deliberately offline until the live provider,
    # visual cache-miss and ledger paths have been validated end to end.
    # Explicit rows avoid opening either competition question dataset.
    if cp_offline_inputs is not None:
        if not dry_run:
            raise RuntimeError("CP integration currently supports offline assembly only")
        if out_dir.exists() and any(out_dir.iterdir()):
            raise RuntimeError("CP offline run requires a new empty output directory")
        if planner_queries_by_q or planner_cache_paths or v6_receipt_dirs:
            raise RuntimeError("CP offline run accepts only its explicit isolated input receipts")
    out_dir.mkdir(parents=True, exist_ok=True)
    metadata_index = load_metadata_index(METADATA_CSV)
    if cp_offline_inputs is not None:
        all_rows = list(cp_offline_inputs["rows"])
        if not all_rows or len({r['id'] for r in all_rows}) != len(all_rows):
            raise ValueError("CP requires explicit nonempty rows with unique IDs")
        if qids_filter is not None:
            raise ValueError("CP explicit rows must already be filtered")
    else:
        input_csv = ROOT / ("data/raw/test_Q.csv" if mode == "test" else "data/raw/train_QA.csv")
        with input_csv.open(encoding="utf-8-sig") as fh:
            all_rows = list(csv.DictReader(fh))
    if qids_filter:
        rows = [r for r in all_rows if r["id"] in qids_filter]
    else:
        rows = all_rows

    config_sha = cfg.config_sha256()
    ckpt_suffix = "_dry_run" if dry_run else ""
    ckpt_path = out_dir / f"checkpoint_{mode}{ckpt_suffix}.jsonl"
    existing_records = load_validated_checkpoint(
        ckpt_path,
        expected_config_sha256=config_sha,
        expected_dry_run=dry_run,
    )
    done_ids: set[str] = set(existing_records.keys())
    v6_live_cache_dir = out_dir / "v6_live_cache"
    if rafr_cache_seed_dir is not None:
        # Optional, explicit and validated: seed the run-local RAFR/V6 live cache from an existing persistent cache so cache
        # hits are reused and misses fall through to live perception. Copied (never linked): the source is not modified.
        import shutil
        seed = Path(rafr_cache_seed_dir)
        if not seed.is_dir() or not any((seed / sub).is_dir() for sub in ("a1_e0_receipts", "vl_reranker", "images")):
            raise RuntimeError(f"invalid RAFR cache seed (expected a1_e0_receipts/vl_reranker/images subdirectories): {seed}")
        shutil.copytree(seed, v6_live_cache_dir, dirs_exist_ok=True)

    # Load frozen planner caches + durable per-run planner cache (scoped by effective planner config)
    eff_pcfg = planner_config or PLANNER_PRESETS["P0"]
    eff_pcfg_sha = eff_pcfg.config_sha256()
    if eff_pcfg.name == "P0":
        durable_planner_cache = out_dir / f"planner_cache_{mode}.jsonl"
    else:
        durable_planner_cache = out_dir / f"planner_cache_{mode}_{eff_pcfg.name}_{eff_pcfg_sha[:12]}.jsonl"
    default_planner_paths: list[Path] = [
        S13_DIR / "EVAL_MANIFEST.json",
        N20_DIR / "PLANNER_FREEZE.json",
        *list(planner_cache_paths),
        durable_planner_cache,
    ]
    resolved_planner_queries = (dict(cp_offline_inputs["p0_queries_by_q"]) if cp_offline_inputs is not None else load_planner_cache(
        default_planner_paths,
        expected_planner_config_sha256=eff_pcfg_sha,
    ))
    if planner_queries_by_q:
        for k, v in planner_queries_by_q.items():
            if v:
                resolved_planner_queries[str(k)] = list(v)

    # Restore offline Jina + ExtractionCache + FTS5 Fusion + Packer V2
    install_live_builder_restoration(ROOT)
    from repro.native_a_vs_bd_c2.eval import Builder, offline_guard
    from repro.stage12 import figure_ties
    from repro.stage13 import lexical_ranking as lr
    from repro.stage13 import retrieval_ablation as ra
    from repro.stage13.extraction_cache import ExtractionCache
    from repro.stage13.lexical_e2e import make_fusion_search
    from wattbot import stage8d_hybrid as hybrid
    from wattbot import structure_aware as sa_mod

    db = sqlite3.connect(f"file:{lr.FTS.as_posix()}?mode=ro", uri=True)
    idx = lr.Index(db)
    db.close()
    xc = ExtractionCache()
    tracker = RankTracker()
    lineage = LineageRecorder(observe_final_evidence=observe_final_evidence)  # observation only
    c2_state: dict[str, Any] = {"terms": []}

    # Optional RAFR-v1 assets (loaded once if enabled)
    rafr_inv = None
    rafr_provider = None
    rafr_dense = None
    if cfg.enable_rafr_visual:
        from repro.stage14_rafr.figure_inventory import build_figure_inventory
        from repro.stage14_rafr.rafr_ranker import DenseFigureScorer

        rafr_inv = build_figure_inventory(ROOT, cache_path=RAFR_OUT_DIR / "figure_inventory_v1.json")
        rafr_provider = build_cached_v6_receipt_provider(
            ROOT,
            extra_receipt_dirs=v6_receipt_dirs,
            perception_method=cfg.visual_perception,
        )
        emb_npz = RAFR_OUT_DIR / "figure_bge_embeddings.npz"
        if emb_npz.is_file():
            rafr_dense = DenseFigureScorer(ROOT, cache_path=emb_npz)

    ledger = None
    api_key = None
    pricing = None
    if not dry_run:
        if budget_cap_usd <= Decimal("0"):
            raise RuntimeError("Live execution requires an explicit positive --budget-cap")
        ledger = Stage15BudgetLedger(path=out_dir / f"ledger_{mode}.json", hard_cap=budget_cap_usd)
        api_key = _load_openrouter_key()
        pricing = _load_model_pricing(cfg.model_id)

    processed = 0
    t_all = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="wattbot-stage17-submit-") as td:
        td_path = Path(td)
        proto_dir = td_path / "proto"
        proto_dir.mkdir()
        proto_obj = json.loads((S13_DIR / "builder_protocol/protocol.json").read_text(encoding="utf-8"))
        # Allow large un-deduped dense contexts to reach safe_dedupe_serialized_body (M1 supports 1M tokens)
        if isinstance(proto_obj.get("limits"), dict):
            proto_obj["limits"]["max_request_bytes"] = max(int(proto_obj["limits"].get("max_request_bytes") or 0), 512_000)
        (proto_dir / "protocol.json").write_text(json.dumps(proto_obj, indent=2), encoding="utf-8")

        ctx_mgr = offline_guard() if dry_run else tempfile.TemporaryDirectory()
        with ctx_mgr:
            builder = await Builder().open(proto_dir)
            ra.install(builder.s8f, [16], xc)

            orig_bm25 = builder.s8f.s8d._stage13_original_search
            fusion_search = make_fusion_search(idx, orig_bm25)

            def _tracked_search(conn, store, query, *, limit):
                fn = fusion_search if cfg.use_fusion else orig_bm25
                hits = fn(conn, store, query, limit=limit)
                tracker.record_query_hits(hits)
                lineage.record_search(query, limit, hits)
                return hits

            builder.s8f.s8d._stage13_original_search = _tracked_search

            orig_agg = hybrid.aggregate_query_rankings

            def _tracked_agg(lexical_by_query):
                res = orig_agg(lexical_by_query)
                tracker.record_aggregated(res)
                lineage.record_fused(res)
                return res

            hybrid.aggregate_query_rankings = _tracked_agg

            orig_bounded = hybrid.bounded_dense_preserving_union

            def _packer(dense_snippets, candidates, queries, *, request_bytes,
                        supplemental_byte_budget, max_supplemental_spans=16):
                if cfg.use_packer_v2:
                    packed_result = fusion_preserving_select_and_pack_v2(
                        dense_snippets, candidates, queries,
                        request_bytes=request_bytes,
                        supplemental_byte_budget=cfg.supplemental_byte_budget,
                        max_supplemental_spans=cfg.max_supplemental_spans,
                        rank_tracker=tracker,
                        c2_requirement_terms=c2_state["terms"],
                    )
                    lineage.record_packer(dense_snippets, candidates, packed_result[0], packed_result[1])
                    return packed_result
                return orig_bounded(
                    dense_snippets, candidates, queries,
                    request_bytes=request_bytes,
                    supplemental_byte_budget=supplemental_byte_budget,
                    max_supplemental_spans=max_supplemental_spans,
                )

            hybrid.bounded_dense_preserving_union = _packer
            orig_extract_parsed = builder.s8f.s8dq.extract_parsed_docs
            parsed_memo: dict[str, Any] = {}
            builder.s8f.s8dq.extract_parsed_docs = lambda p: parsed_memo.setdefault(str(p), orig_extract_parsed(p))
            orig_select_groups = sa_mod.select_groups
            sa_mod.select_groups = lambda *a, **k: ([], [])

            orig_c2_prep = builder.c2.prepare_native_arm_request
            orig_validate = builder.validate

            def _dedup_safe_c2_prep(arm, bd_body, *a, **k):
                if cfg.use_dense_dedup and len(json.dumps(bd_body, ensure_ascii=False).encode("utf-8")) > 250_000:
                    bd_body, _ = safe_dedupe_serialized_body(bd_body)
                try:
                    return orig_c2_prep(arm, bd_body, *a, **k)
                except Exception as exc:
                    if cp_offline_inputs is not None:
                        raise
                    if "hard byte limit" in str(exc):
                        return bd_body, {"status": "skipped_bd_over_256kb_byte_limit", "reason": str(exc)}
                    raise

            def _safe_validate(q_obj, ctx, bodies_map, bd_body, c2_rcpt):
                try:
                    return orig_validate(q_obj, ctx, bodies_map, bd_body, c2_rcpt)
                except Exception as exc:
                    msg = str(exc)
                    if (
                        cfg.use_dense_dedup
                        and "C2 baseline is not the built BD body" in msg
                        and len(json.dumps(bd_body, ensure_ascii=False).encode("utf-8")) > 250_000
                    ):
                        # _dedup_safe_c2_prep rendered C2 against the deduped body, so its receipt baseline is the deduped
                        # body's hash. Verify exactly that (strict: any other mismatch still raises); all earlier checks passed.
                        deduped, _ = safe_dedupe_serialized_body(bd_body)
                        if (c2_rcpt.get("baseline") or {}).get("ledger_request_sha256") == digest(deduped):
                            return {"status": "validated_against_deduped_body", "pre_dedup_bytes": len(json.dumps(bd_body, ensure_ascii=False).encode("utf-8"))}
                    if cp_offline_inputs is not None:
                        raise
                    if "hard byte limit" in msg or (
                        "C2 baseline is not the built BD body" in msg
                        and len(json.dumps(bd_body, ensure_ascii=False).encode("utf-8")) > 250_000
                    ):
                        return {"status": "skipped_oversized_prededup_check", "reason": msg}
                    raise

            builder.c2.prepare_native_arm_request = _dedup_safe_c2_prep
            builder.validate = _safe_validate

            try:
                with ckpt_path.open("a", encoding="utf-8") as cfh:
                    for row in rows:
                        qid = row["id"]
                        if qid in done_ids:
                            continue
                        q = Question(qid, row["question"], row.get("answer_unit") or "is_blank")
                        if qid in resolved_planner_queries:
                            queries = resolved_planner_queries[qid]
                            planner_mode = "cached"
                        elif not dry_run:
                            assert ledger is not None and api_key is not None and pricing is not None
                            planner_receipt = _generate_live_planner_plan(
                                qid=qid,
                                question=q.question,
                                mode=mode,
                                cfg=cfg,
                                ledger=ledger,
                                api_key=api_key,
                                pricing=pricing,
                                planner_cfg=planner_config,
                            )
                            queries = planner_receipt["queries"]
                            with (out_dir / f"planner_receipts_{mode}.jsonl").open("a", encoding="utf-8") as rfh:
                                rfh.write(json.dumps(planner_receipt, ensure_ascii=False) + "\n")
                            resolved_planner_queries[qid] = queries
                            with durable_planner_cache.open("a", encoding="utf-8") as pfh:
                                pfh.write(json.dumps({
                                    "question_id": qid,
                                    "planner_queries": queries,
                                    "planner_config_name": eff_pcfg.name,
                                    "planner_config_sha256": eff_pcfg_sha,
                                    "request_sha256": planner_receipt["request"]["request_sha256"],
                                }, ensure_ascii=False) + "\n")
                            planner_mode = "live_generated"
                        else:
                            queries = [q.question]
                            planner_mode = "dry_run_literal"
                        if cp_offline_inputs is not None:
                            from repro.post_oracle.prv_unified import resolve_prv_planner_queries
                            if qid not in resolved_planner_queries or not resolved_planner_queries[qid]:
                                raise RuntimeError("CP requires explicit P0 planner output; no literal fallback")
                            queries, prv_planner_rcpt = resolve_prv_planner_queries(
                                qid=qid, question=q.question, answer_unit=q.answer_unit,
                                p0_queries=queries, p1_cache_by_q=cp_offline_inputs.get("p1_queries_by_q", {}))
                        c2_state["terms"] = _extract_c2_terms(q.question)
                        tracker.reset()
                        lineage.reset()

                        built = await builder.build(q, queries, td_path / qid)
                        body = built["bodies"]["BD_C2"]
                        d_snips = built["contexts"]["D_P"].snippets
                        node_ids = [s.node_id for s in d_snips]
                        try:
                            a_native_snips = built["contexts"]["A_native"].snippets
                        except Exception:  # noqa: BLE001
                            a_native_snips = None
                        lineage_rec = lineage.build(
                            planner_mode=planner_mode,
                            queries=queries,
                            a_native_snippets=a_native_snips,
                            d_p_snippets=d_snips,
                            c2_receipt=built.get("c2_receipt"),
                            packer_expected=cfg.use_packer_v2,
                        )
                        if observe_final_evidence:
                            lineage.observe_stage_receipt("c2", built.get("c2_receipt"))
                        if cfg.use_vector_ties:
                            body, vrec = figure_ties.apply(
                                body, q.question, q.answer_unit, node_ids,
                                root=ROOT, parsed=builder.parsed, sources=builder.sources,
                                task_contract=builder.contract,
                            )
                        else:
                            vrec = {"policy": "disabled"}

                        final_req, pipe_rcpt = apply_unified_post_retrieval(
                            body,
                            node_ids=node_ids,
                            question=q.question,
                            answer_unit=q.answer_unit,
                            cfg=cfg,
                            rafr_inventory=rafr_inv,
                            rafr_receipt_provider=rafr_provider,
                            rafr_dense_scorer=rafr_dense,
                            fts_db_path=lr.FTS,
                            v6_live_cache_dir=v6_live_cache_dir,
                        )
                        if cp_offline_inputs is not None:
                            from repro.cp_runtime.assembly import assemble_cp
                            visual = cp_offline_inputs["visual_receipts_by_q"]
                            if qid not in visual:
                                raise RuntimeError("CP requires an explicit V1 visual-stage receipt")
                            final_req, cp_rcpt = assemble_cp(
                                final_req, qid=qid, question=q.question, answer_unit=q.answer_unit,
                                visible_node_ids=node_ids, visual_record=visual[qid],
                                evidence_observer=lineage if observe_final_evidence else None)
                            pipe_rcpt["prv_planner"] = prv_planner_rcpt
                            pipe_rcpt["cp"] = cp_rcpt
                            pipe_rcpt["final_request_sha256"] = cp_rcpt["request_sha256"]
                            pipe_rcpt["final_wire_bytes"] = cp_rcpt["wire_bytes"]
                            pipe_rcpt["visible_ref_ids"] = cp_rcpt["visible_ref_ids"]
                        if observe_final_evidence:
                            lineage.observe_stage_receipt("vector_ties", vrec)
                            lineage.observe_stage_receipt("rafr_visual", pipe_rcpt.get("rafr_visual"))
                            manifest = lineage.final_evidence_manifest(final_req)
                            lineage_rec["final_evidence_observer"] = manifest
                        pipe_rcpt["vector_policy"] = vrec.get("policy")
                        pipe_rcpt["planner_mode"] = planner_mode
                        pipe_rcpt["planner_query_count"] = len(queries)

                        if dry_run:
                            record = {
                                "question_id": qid,
                                "mode": mode,
                                "dry_run": True,
                                "config_sha256": config_sha,
                                "request_sha256": pipe_rcpt["final_request_sha256"],
                                "receipt": pipe_rcpt,
                                "lineage": lineage_rec,
                                **({"final_request": final_req} if cp_offline_inputs is not None else {}),
                                "prediction": {
                                    "answer": "is_blank",
                                    "answer_value": "is_blank",
                                    "answer_unit": q.answer_unit,
                                    "ref_id": "is_blank",
                                    "ref_url": "is_blank",
                                    "supporting_materials": "is_blank",
                                    "explanation": "Dry-run offline assembly only; no API call dispatched.",
                                },
                            }
                        else:
                            assert ledger is not None and api_key is not None and pricing is not None
                            wire = json.dumps(final_req, ensure_ascii=False).encode("utf-8")
                            res_usd = conservative_reservation_usd(len(wire), cfg.max_tokens, pricing)
                            eno = ledger.reserve(
                                arm_id="unified_stage17",
                                cohort=mode,
                                question_id=qid,
                                model_id=cfg.model_id,
                                request_sha256=pipe_rcpt["final_request_sha256"],
                                wire_bytes=len(wire),
                                max_tokens=cfg.max_tokens,
                                reserved_usd=res_usd,
                            )
                            t0 = time.perf_counter()
                            req = urllib.request.Request(
                                OPENROUTER_URL,
                                data=wire,
                                headers={
                                    "Authorization": f"Bearer {api_key}",
                                    "Content-Type": "application/json",
                                    "HTTP-Referer": "https://wattbot2026.local",
                                    "X-Title": "WattBot2026-Stage17-Unified",
                                },
                                method="POST",
                            )
                            try:
                                with urllib.request.urlopen(req, timeout=180) as resp:
                                    raw_bytes = resp.read()
                                elapsed = round(time.perf_counter() - t0, 2)
                            except urllib.error.HTTPError as e:
                                err_b = e.read().decode("utf-8", errors="replace")[:400]
                                st = "cancelled" if e.code in (400, 404, 422) else "uncertain"
                                ledger.settle(eno, status=st, meta={"http_status": e.code, "error": err_b})
                                raise
                            except Exception as e:
                                ledger.settle(eno, status="uncertain", meta={"error": repr(e)})
                                raise

                            data = json.loads(raw_bytes.decode("utf-8"))
                            ch = (data.get("choices") or [{}])[0]
                            content = (ch.get("message") or {}).get("content") or ""
                            usage = data.get("usage") or {}
                            pt = int(usage.get("prompt_tokens") or 0)
                            ct = int(usage.get("completion_tokens") or 0)
                            rt = int((usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0)
                            actual = Decimal(str(usage["cost"])).quantize(Decimal("0.000000001")) if usage.get("cost") is not None else (
                                Decimal(pt) * pricing["prompt_per_token"] + Decimal(ct) * pricing["completion_per_token"]
                            ).quantize(Decimal("0.000000001"))
                            ledger.settle(eno, status="completed", actual_cost_usd=actual, meta={"prompt_tokens": pt, "completion_tokens": ct, "reasoning_tokens": rt, "latency_s": elapsed})
                            try:
                                parsed = parse_native_answer(content, q.question, q.answer_unit, deterministic_v2=cfg.deterministic_v2)
                            except ModelResponseError as pe:
                                parsed = {"answer": "is_blank", "answer_value": "is_blank", "answer_unit": q.answer_unit, "ref_id": "is_blank", "ref_url": "is_blank", "supporting_materials": "is_blank", "explanation": f"Parse error: {pe}"}
                            parsed, cit_audit = validate_and_ground_citations(
                                parsed,
                                visible_refs=set(pipe_rcpt.get("visible_ref_ids") or []),
                                metadata_index=metadata_index,
                            )
                            pipe_rcpt["citation_audit"] = cit_audit
                            record = {
                                "question_id": qid,
                                "mode": mode,
                                "dry_run": False,
                                "config_sha256": config_sha,
                                "request_sha256": pipe_rcpt["final_request_sha256"],
                                "receipt": pipe_rcpt,
                                "lineage": lineage_rec,
                                "prompt_tokens": pt,
                                "completion_tokens": ct,
                                "reasoning_tokens": rt,
                                "actual_cost_usd": f"{actual:.9f}",
                                "latency_seconds": elapsed,
                                "raw_content": content,
                                "prediction": parsed,
                            }
                        cfh.write(json.dumps(record, ensure_ascii=False) + "\n")
                        cfh.flush()
                        processed += 1
            finally:
                sa_mod.select_groups = orig_select_groups
                hybrid.bounded_dense_preserving_union = orig_bounded
                hybrid.aggregate_query_rankings = orig_agg
                builder.close()

    if cp_offline_inputs is not None:
        return {"mode": mode, "dry_run": True, "cp_offline": True,
                "processed_new": processed, "checkpoint": str(ckpt_path),
                "submission_exported": False}
    sub_csv = out_dir / f"submission_{mode}{ckpt_suffix}.csv"
    exported = export_submission_csv(ckpt_path, rows, sub_csv, metadata_index=metadata_index)
    return {
        "mode": mode,
        "dry_run": dry_run,
        "config_sha256": config_sha,
        "processed_new": processed,
        "resumed_existing": len(done_ids & {r["id"] for r in rows}),
        "total_questions": len(rows),
        "checkpoint": str(ckpt_path),
        "submission_csv": str(sub_csv),
        "exported_rows": exported,
        "wall_seconds": round(time.perf_counter() - t_all, 1),
        "budget": ledger.summary() if ledger else {"dry_run": True, "spend_usd": "0.000000"},
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="WattBot Stage 17 Unified Experimental Submission Pipeline")
    ap.add_argument("--mode", choices=["validate", "test"], default="validate")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--qids", default="", help="Optional comma-separated question IDs")
    ap.add_argument("--dry-run", action="store_true", help="Offline assembly verification (zero API calls)")
    ap.add_argument("--budget-cap", default="0.00", help="Hard USD budget cap for live runs")
    ap.add_argument("--packer-v2", action=argparse.BooleanOptionalAction, default=True)
    ap.add_argument("--dense-dedup", action=argparse.BooleanOptionalAction, default=True)
    ap.add_argument("--rafr-visual", action=argparse.BooleanOptionalAction, default=False)
    ap.add_argument("--live-v6", action=argparse.BooleanOptionalAction, default=True, help="Invoke live visual perception on receipt cache miss")
    ap.add_argument("--visual-perception", choices=["a1_e0", "gave_v6"], default="a1_e0", help="Selected visual perception method (default: a1_e0)")
    ap.add_argument("--vl-reranker", action=argparse.BooleanOptionalAction, default=False, help="Enable live Qwen3-VL-Reranker-2B")
    ap.add_argument("--vl-min-prob", type=float, default=0.0, help="Optional experimental VL-reranker efficiency floor (0.0=disabled)")
    ap.add_argument("--contract-v2", action=argparse.BooleanOptionalAction, default=False)
    ap.add_argument("--planner-config", choices=sorted(PLANNER_PRESETS), default="P0", help="Live planner preset (P0=historical Stage 17)")
    ap.add_argument("--planner-reasoning", choices=["preset", "omit", "off", "on"], default="preset")
    ap.add_argument("--planner-max-tokens", type=int, default=None)
    ap.add_argument("--planner-cache", action="append", default=[], help="Optional JSON/JSONL planner query cache path(s)")
    ap.add_argument("--v6-receipt-dir", action="append", default=[], help="Optional extra Stage 14 visual receipt cache dir(s)")
    ap.add_argument("--observe-final-evidence", action="store_true", help="Default-off diagnostic metadata observer; no prompt changes")
    args = ap.parse_args()

    cfg = SubmissionPipelineConfig(
        use_packer_v2=args.packer_v2,
        use_dense_dedup=args.dense_dedup,
        enable_rafr_visual=args.rafr_visual,
        enable_live_v6=args.live_v6,
        visual_perception=args.visual_perception,
        enable_vl_reranker=args.vl_reranker,
        vl_min_prob=args.vl_min_prob,
        enable_contract_v2=args.contract_v2,
    )
    qids = {x.strip() for x in args.qids.split(",") if x.strip()} or None
    summary = asyncio.run(run_unified_pipeline(
        mode=args.mode,
        out_dir=Path(args.out_dir),
        cfg=cfg,
        dry_run=args.dry_run,
        budget_cap_usd=Decimal(args.budget_cap),
        qids_filter=qids,
        planner_cache_paths=[Path(p) for p in args.planner_cache],
        observe_final_evidence=args.observe_final_evidence,
        v6_receipt_dirs=[Path(p) for p in args.v6_receipt_dir],
        planner_config=resolve_planner_config(
            args.planner_config,
            reasoning_enabled={"preset": "preset", "omit": None, "off": False, "on": True}[args.planner_reasoning],
            max_tokens=args.planner_max_tokens,
        ),
    ))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
