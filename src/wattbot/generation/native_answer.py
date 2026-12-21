"""Stage 15 Native Scientific Reasoning & Model Selection Runner.

Features:
- Strict $2.00 incremental Stage 15 budget ledger with conservative pre-dispatch reservations.
- Zero automatic retries on timeout; uncertain calls retain full reservation.
- Exact frozen evidence contexts across all model arms (reusing historical M0 responses where identical).
- Live inference validity checks (served model, provider, reasoning tokens, finish_reason, JSON validity).
- Official Score.py evaluation with per-question attribution and paired W/L/T comparison.
"""
from __future__ import annotations

import argparse
import copy
import csv
import gzip
import hashlib
import importlib.util
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Mapping, Sequence

import pandas as pd
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wattbot.generation.llm_io import ModelResponseError, TransportError, json_object, openrouter_headers, request_json

OUT_DIR = ROOT / "outputs/research/stage15_native_reasoning/stage15_20261126"
ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"
HARD_CAP_USD = Decimal("2.00")

# Historical frozen dev cohort (n=24): 16 representative native20c BD_C2_V + 8 diagnostic (1 native20c BD_C2_V + 7 a_vs_bd_c2 BD_C2)
DEV_NATIVE20C_IDS = [
    "q053", "q063", "q088", "q387", "q436", "q438", "q439", "q445",
    "q452", "q454", "q510", "q522", "q546", "q566", "q571", "q573",
    "q565",  # BD_C2_V vector-figure evidence control
]
DEV_AVB_IDS = [
    "q519",  # reasoning error with sufficient evidence
    "q578",  # false abstention with sufficient evidence
    "q482",  # arithmetic precision mismatch (13.02 vs 13)
    "q216",  # boolean consistency control
    "q214",  # cross-document multiplier control
    "q222",  # missing-table evidence control
    "q220",  # missing-operand + distractor control
]
DEV_MISSING_EVIDENCE_IDS = frozenset({"q220", "q222", "q566"})

# Genuinely unexposed independent validation cohort (n=15 from stage13 R0, never in any paid ledger)
IND_VAL_IDS = [
    "q016", "q031", "q066", "q096", "q102", "q107", "q162",
    "q407", "q421", "q423", "q440", "q460", "q467", "q506", "q536",
]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _load_score_module():
    spec = importlib.util.spec_from_file_location("wattbot_official_score", str(ROOT / "data/raw/Score.py"))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def _load_openrouter_key() -> str:
    env_path = ROOT / ".env.openrouter"
    key = dotenv_values(env_path).get("OPENROUTER_API_KEY") or os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise RuntimeError("Missing OPENROUTER_API_KEY in .env.openrouter")
    return key


def _load_model_pricing(model_id: str) -> dict[str, Any]:
    snap_path = OUT_DIR / "openrouter_models_snapshot.json"
    snap = json.loads(snap_path.read_text(encoding="utf-8"))
    for m in snap["models"]:
        if m["id"] == model_id:
            p = m.get("pricing") or {}
            return {
                "model_id": model_id,
                "prompt_per_token": Decimal(str(p.get("prompt") or "0")),
                "completion_per_token": Decimal(str(p.get("completion") or "0")),
                "context_length": int(m.get("context_length") or 0),
                "max_completion_tokens": int((m.get("top_provider") or {}).get("max_completion_tokens") or 16384),
                "supported_parameters": m.get("supported_parameters") or [],
            }
    raise KeyError(f"Model not found in live OpenRouter snapshot: {model_id}")


class Stage15BudgetLedger:
    """Durable, fail-closed $2.00 incremental Stage 15 ledger."""

    def __init__(self, path: Path = OUT_DIR / "STAGE15_BUDGET_LEDGER.json", hard_cap: Decimal = HARD_CAP_USD):
        self.path = path
        self.hard_cap = hard_cap
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._save({
                "schema": "wattbot-stage15-budget-ledger-v1",
                "authorized_cap_usd": str(self.hard_cap),
                "created_utc": _now(),
                "entries": [],
            })

    def _read(self) -> dict[str, Any]:
        return json.loads(self.path.read_text(encoding="utf-8"))

    def _save(self, data: dict[str, Any]) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp.replace(self.path)

    def summary(self) -> dict[str, Any]:
        data = self._read()
        entries = data["entries"]
        confirmed = sum((Decimal(str(e["actual_cost_usd"])) for e in entries if e["status"] == "completed"), Decimal(0))
        unresolved = sum((Decimal(str(e["reserved_usd"])) for e in entries if e["status"] not in ("completed", "cancelled")), Decimal(0))
        committed = confirmed + unresolved
        remaining = self.hard_cap - committed
        return {
            "authorized_cap_usd": str(self.hard_cap),
            "confirmed_spend_usd": f"{confirmed:.6f}",
            "unresolved_reservations_usd": f"{unresolved:.6f}",
            "total_committed_usd": f"{committed:.6f}",
            "remaining_available_usd": f"{remaining:.6f}",
            "total_entries": len(entries),
            "completed_entries": sum(1 for e in entries if e["status"] == "completed"),
            "unresolved_entries": sum(1 for e in entries if e["status"] not in ("completed", "cancelled")),
        }

    def reserve(
        self,
        *,
        arm_id: str,
        cohort: str,
        question_id: str,
        model_id: str,
        request_sha256: str,
        wire_bytes: int,
        max_tokens: int,
        reserved_usd: Decimal,
        reserve_floor_usd: Decimal = Decimal("0"),
    ) -> int:
        data = self._read()
        s = self.summary()
        committed = Decimal(s["total_committed_usd"])
        if committed + reserved_usd > self.hard_cap - reserve_floor_usd:
            raise RuntimeError(
                f"Stage 15 budget cap exceeded: committed={committed} + reserve={reserved_usd} > cap={self.hard_cap} - floor={reserve_floor_usd}"
            )
        num = len(data["entries"]) + 1
        data["entries"].append({
            "number": num,
            "created_utc": _now(),
            "arm_id": arm_id,
            "cohort": cohort,
            "question_id": question_id,
            "model_id": model_id,
            "request_sha256": request_sha256,
            "wire_bytes": wire_bytes,
            "max_tokens": max_tokens,
            "reserved_usd": f"{reserved_usd:.9f}",
            "status": "reserved",
        })
        self._save(data)
        return num

    def settle(self, number: int, *, status: str, actual_cost_usd: Decimal | None = None, meta: dict[str, Any] | None = None) -> None:
        data = self._read()
        entry = data["entries"][number - 1]
        assert entry["number"] == number
        entry["status"] = status
        entry["settled_utc"] = _now()
        if actual_cost_usd is not None:
            entry["actual_cost_usd"] = f"{actual_cost_usd:.9f}"
        if meta:
            entry.update(meta)
        self._save(data)


def conservative_reservation_usd(wire_bytes: int, max_tokens: int, pricing: Mapping[str, Any]) -> Decimal:
    # Conservative 2.8 bytes/token upper bound + 2,048 framing tokens + full max_tokens output/reasoning
    est_in_tokens = Decimal(int(wire_bytes / 2.8) + 2048)
    est_out_tokens = Decimal(max_tokens)
    return (est_in_tokens * pricing["prompt_per_token"] + est_out_tokens * pricing["completion_per_token"]).quantize(Decimal("0.000000001"))


def _recover_json_fields_tolerant(text: str) -> dict[str, Any]:
    """Recover top-level JSON fields when a model leaves unescaped quotes inside prose strings.

    Strictly fails closed (raises ModelResponseError) if ``answer_value`` cannot be cleanly parsed.
    """
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", (text or "").strip(), flags=re.I)
    m_val = re.search(
        r'"answer_value"\s*:\s*(\[[^\]\n]*\]|"(?:\\.|[^"\\\n])*"|true|false|null|[+-]?\d+(?:\.\d+)?)',
        cleaned,
        re.I,
    )
    if not m_val:
        raise ModelResponseError("Invalid model JSON; raw response must be retained")
    raw_val_tok = m_val.group(1)
    try:
        answer_value = json.loads(raw_val_tok)
    except Exception:
        answer_value = raw_val_tok.strip('"')

    m_ref = re.search(
        r'"ref_id"\s*:\s*(\[[^\]\n]*\]|"(?:\\.|[^"\\\n])*"|null)',
        cleaned,
        re.I,
    )
    ref_id: Any = "is_blank"
    if m_ref:
        try:
            ref_id = json.loads(m_ref.group(1))
        except Exception:
            ref_id = m_ref.group(1).strip('"')

    m_ans = re.search(r'"answer"\s*:\s*"((?:\\.|[^"\\\n])*)"', cleaned)
    ans = m_ans.group(1) if m_ans else ""

    m_expl = re.search(r'"explanation"\s*:\s*"(.*?)"\s*,\s*"(?:answer|answer_value|ref_id)"', cleaned, re.S)
    expl = m_expl.group(1).strip() if m_expl else "Recovered from malformed JSON."
    return {
        "explanation": expl,
        "answer": ans,
        "answer_value": answer_value,
        "ref_id": ref_id,
    }


def _extract_json_from_content(text: str, *, tolerant: bool = False) -> dict[str, Any]:
    text = (text or "").strip()
    try:
        return json_object(text, allow_fence=True)
    except ModelResponseError:
        # Try extracting the last balanced JSON object if model wrapped prose around JSON
        m = re.search(r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", text, re.S)
        if m:
            try:
                return json_object(m.group(0), allow_fence=False)
            except ModelResponseError:
                pass
        if tolerant:
            return _recover_json_fields_tolerant(text)
        raise


_NUM_TOKEN = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
# Strict thousands *shape*: first group 1-3 digits without leading zero, then >=1 groups of exactly 3 digits.
_THOUSANDS_RE = re.compile(r"[+-]?[1-9]\d{0,2}(?:,\d{3})+(?:\.\d+)?")
_BARE_NUM_LIST_RE = re.compile(rf"{_NUM_TOKEN}(?:\s*,\s*{_NUM_TOKEN})+")
_DECIMAL_COMMA_PAIR_RE = re.compile(r"[+-]?\d+,\d{1,2}")


def normalize_numeric_answer_value(val: str, question_text: str = "") -> str:
    """Deterministic, idempotent numeric ``answer_value`` serialization (official Score.py contract).

    Only shape-evident cases are rewritten; genuinely ambiguous values are returned unchanged. The question
    text is deliberately NOT used to decide scalar-vs-list (``question_text`` is accepted for API stability only).

    * Thousands grouping is stripped only when a later group has a leading zero (``100,000``, ``1,050``,
      ``1,000,000``): a list reading would need a non-canonical element such as ``000``.
    * Other thousands-shaped values (``15,100``, ``1,234``, ``12,345,678``, ``1,234.56``) are ambiguous
      (scalar with separator vs. list) and preserved verbatim.
    * A bare numeric list whose shape cannot be thousands grouping (``15,14.6``) becomes the parenthesised
      Score.py LIST form ``(15,14.6)``. Two integers whose second token has 1-2 digits (``14,6``) could be a
      decimal comma and are preserved.
    * Prose, identifiers, booleans, scientific notation, plain decimals, already-bracketed values: unchanged.
    """
    s = (val or "").strip()
    if _THOUSANDS_RE.fullmatch(s):
        later_groups = s.split(",")[1:]
        if any(g.startswith("0") for g in later_groups):
            return s.replace(",", "")
        return val
    if _BARE_NUM_LIST_RE.fullmatch(s):
        if _DECIMAL_COMMA_PAIR_RE.fullmatch(s):
            return val
        return "(" + ",".join(p.strip() for p in s.split(",")) + ")"
    return val


def parse_native_answer(
    content: str,
    question_text: str,
    answer_unit: str,
    *,
    deterministic_v2: bool = False,
) -> dict[str, Any]:
    """Parse native JSON response into official Score.py submission fields."""
    parsed = _extract_json_from_content(content, tolerant=deterministic_v2)
    expl = str(parsed.get("explanation") or "").strip() or "No explanation provided."
    ans = str(parsed.get("answer") or "").strip()
    raw_val = parsed.get("answer_value")
    if isinstance(raw_val, list):
        val = json.dumps(raw_val)
    elif raw_val is None:
        val = "is_blank"
    else:
        val = str(raw_val).strip()
    if not val:
        val = "is_blank"
    raw_answer_value = val  # preserved verbatim (post-str, pre-normalization) for debugging

    raw_ref = parsed.get("ref_id")
    if isinstance(raw_ref, list):
        refs = [str(r).strip() for r in raw_ref if str(r).strip() and str(r).strip().lower() != "is_blank"]
        ref_str = str(refs) if refs else "is_blank"
    elif raw_ref is None:
        ref_str = "is_blank"
    else:
        s = str(raw_ref).strip()
        if not s or s.lower() == "is_blank":
            ref_str = "is_blank"
        elif s.startswith("["):
            ref_str = s
        else:
            ref_str = str([s])

    # Standard Stage 9 boolean serialization ("True or False" -> 1/0)
    is_tf = bool(re.match(r"^\s*true\s+or\s+false\b", question_text, re.I))
    if is_tf and val.casefold() in {"true", "false"}:
        val = "1" if val.casefold() == "true" else "0"

    # Optional Stage 15 deterministic serialization repair (ablated cleanly on Dev before freezing!)
    if deterministic_v2:
        # 1. Universal unitless boolean normalization: train_QA.csv uses 1/0 (never true/false/yes/no)
        #    whenever answer_unit is is_blank.
        if not answer_unit or answer_unit.strip().lower() == "is_blank":
            if val.casefold() in {"yes", "true"}:
                val = "1"
            elif val.casefold() in {"no", "false"}:
                val = "0"
        # 2. Strip accidental trailing unit symbols on numeric scalars (e.g., "2.9x" -> "2.9", "53%" -> "53")
        if answer_unit and answer_unit.strip().lower() != "is_blank":
            u_low = answer_unit.strip().lower()
            if u_low == "percent" and re.fullmatch(r"[+-]?\d+(?:\.\d+)?%", val):
                val = val[:-1]
            elif u_low == "multiplier" and re.fullmatch(r"[+-]?\d+(?:\.\d+)?[x×]", val, re.I):
                val = val[:-1]
        # 3. Stage 18A: official-contract numeric serialization (thousands separators, bare numeric lists).
        val = normalize_numeric_answer_value(val, question_text)

    # Clean abstention consistency
    if val.lower() in {"is_blank", "na", "n/a", ""}:
        val = "is_blank"
        ref_str = "is_blank"
    elif ref_str == "is_blank":
        # Nonblank answer without ref_id kept as-is for honest diagnostic scoring
        pass

    out = {
        "answer": ans,
        "answer_value": val,
        "answer_unit": answer_unit or "is_blank",
        "ref_id": ref_str,
        "ref_url": "is_blank" if val == "is_blank" else "provided",
        "supporting_materials": "is_blank" if val == "is_blank" else "provided",
        "explanation": expl,
    }
    if deterministic_v2:
        out["raw_answer_value"] = raw_answer_value
    return out


def freeze_cohorts() -> dict[str, Any]:
    """Freeze Dev (n=24), Independent Validation (n=15), and Multimodal Compatibility (n=6) cohorts."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(ROOT / "data/raw/train_QA.csv", encoding="utf-8-sig") as fh:
        train = {r["id"]: r for r in csv.DictReader(fh)}

    # Load native20c BD_C2_V bodies & historical M0 predictions
    n20 = ROOT / "outputs/research/native20_eval/native20c_9a3eef17_3f534b73"
    n20_bodies = {}
    with gzip.open(n20 / "REQUEST_BODIES.jsonl.gz", "rt", encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            if r.get("config") == "BD_C2_V":
                n20_bodies[r["question_id"]] = r["body"]
    n20_preds = {}
    with open(n20 / "NATIVE_PREDICTIONS.jsonl", encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            if r.get("config") == "BD_C2_V":
                n20_preds[r["question_id"]] = r

    # Load a_vs_bd_c2 BD_C2 bodies & historical M0 predictions
    avb = ROOT / "outputs/research/native_a_vs_bd_c2_failure_eval/a_vs_bd_c2_2aeaacdc_916e0bcb"
    avb_bodies = {}
    with gzip.open(avb / "REQUEST_BODIES.jsonl.gz", "rt", encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            if r.get("arm") == "BD_C2":
                avb_bodies[r["question_id"]] = r["body"]
    avb_preds = {}
    with open(avb / "NATIVE_PREDICTIONS.jsonl", encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            if r.get("arm") == "BD_C2":
                avb_preds[r["question_id"]] = r

    dev_items = []
    dev_m0_reused = []
    for qid in DEV_NATIVE20C_IDS:
        body = n20_bodies[qid]
        wire = json.dumps(body).encode("utf-8")
        dev_items.append({
            "question_id": qid,
            "source_artifact": "native20c:BD_C2_V",
            "question": train[qid]["question"],
            "answer_unit": train[qid]["answer_unit"],
            "evidence_bucket": "missing_evidence" if qid in DEV_MISSING_EVIDENCE_IDS else "sufficient_or_representative",
            "baseline_request_sha256": _sha_bytes(wire),
            "wire_bytes": len(wire),
            "body": body,
        })
        dev_m0_reused.append({"question_id": qid, "source": "native20c:BD_C2_V", "record": n20_preds[qid]})

    for qid in DEV_AVB_IDS:
        body = avb_bodies[qid]
        wire = json.dumps(body).encode("utf-8")
        dev_items.append({
            "question_id": qid,
            "source_artifact": "a_vs_bd_c2:BD_C2",
            "question": train[qid]["question"],
            "answer_unit": train[qid]["answer_unit"],
            "evidence_bucket": "missing_evidence" if qid in DEV_MISSING_EVIDENCE_IDS else "sufficient_or_representative",
            "baseline_request_sha256": _sha_bytes(wire),
            "wire_bytes": len(wire),
            "body": body,
        })
        dev_m0_reused.append({"question_id": qid, "source": "a_vs_bd_c2:BD_C2", "record": avb_preds[qid]})

    # Load stage13 R0 bodies for genuinely untouched independent validation (n=15)
    s13 = ROOT / "outputs/research/stage13_table_raster_research/stage13_20261124"
    r0_bodies = {}
    with gzip.open(s13 / "R_BODIES.jsonl.gz", "rt", encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            if r.get("config") == "R0" and r["question_id"] in set(IND_VAL_IDS):
                r0_bodies[r["question_id"]] = r["body"]

    ind_items = []
    for qid in IND_VAL_IDS:
        body = r0_bodies[qid]
        wire = json.dumps(body).encode("utf-8")
        ind_items.append({
            "question_id": qid,
            "source_artifact": "stage13_R0:BD_C2",
            "question": train[qid]["question"],
            "answer_unit": train[qid]["answer_unit"],
            "baseline_request_sha256": _sha_bytes(wire),
            "wire_bytes": len(wire),
            "body": body,
        })

    # Load official_pair_v2 RAFR-v1 Arm A & Arm D for multimodal compatibility check
    rafr_dir = ROOT / "outputs/research/stage14_raster_visual_understanding/rafr_20261126/official_pair_v2_rafr"
    p2_dir = ROOT / "outputs/research/stage14_raster_visual_understanding/final_validation_20261126/official_pair_v2"
    mm_items = []
    for qid in ("q504", "q001", "q003", "q007", "q014", "q021"):
        arm_d = json.loads((rafr_dir / f"{qid}_arm_D.json").read_text(encoding="utf-8"))
        body = arm_d["body"]
        wire = json.dumps(body).encode("utf-8")
        mm_items.append({
            "question_id": qid,
            "source_artifact": f"stage14_rafr_v1:arm_D({arm_d['status']})",
            "rafr_status": arm_d["status"],
            "question": train[qid]["question"],
            "answer_unit": train[qid]["answer_unit"],
            "baseline_request_sha256": _sha_bytes(wire),
            "wire_bytes": len(wire),
            "body": body,
        })

    (OUT_DIR / "DEV_COHORT_FROZEN.json").write_text(
        json.dumps({"cohort": "dev", "n": len(dev_items), "created_utc": _now(), "items": dev_items}, indent=2) + "\n",
        encoding="utf-8",
    )
    (OUT_DIR / "DEV_M0_REUSED_BASELINE.json").write_text(
        json.dumps({"cohort": "dev", "arm": "M0_deepseek_v41_flash_off_reused", "n": len(dev_m0_reused), "items": dev_m0_reused}, indent=2) + "\n",
        encoding="utf-8",
    )
    (OUT_DIR / "IND_VAL_COHORT_FROZEN.json").write_text(
        json.dumps({"cohort": "independent_validation", "n": len(ind_items), "created_utc": _now(), "note": "Unexposed questions never present in any historical paid ledger; frozen before any Stage 15 inference.", "items": ind_items}, indent=2) + "\n",
        encoding="utf-8",
    )
    (OUT_DIR / "MULTIMODAL_COMPAT_FROZEN.json").write_text(
        json.dumps({"cohort": "multimodal_compat_rafr_d", "n": len(mm_items), "created_utc": _now(), "items": mm_items}, indent=2) + "\n",
        encoding="utf-8",
    )
    return {"dev_n": len(dev_items), "ind_n": len(ind_items), "mm_n": len(mm_items)}


def build_arm_request_body(
    base_body: Mapping[str, Any],
    *,
    model_id: str,
    reasoning_enabled: bool,
    reasoning_effort: str | None = "medium",
    max_tokens: int = 8192,
    temperature: float | None = 0.0,
    provider_only: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Adapt a frozen BD_C2_V / BD_C2 request body to a target model & reasoning setting.

    Preserves system and user messages byte-for-byte identically!
    """
    body: dict[str, Any] = {
        "model": model_id,
        "messages": copy.deepcopy(base_body["messages"]),
        "max_tokens": int(max_tokens),
        "stream": False,
        "usage": {"include": True},
    }
    if temperature is not None:
        body["temperature"] = temperature
    if reasoning_enabled:
        if reasoning_effort:
            body["reasoning"] = {"effort": reasoning_effort}
        else:
            body["reasoning"] = {"enabled": True}
    else:
        body["reasoning"] = {"enabled": False}
    if provider_only:
        body["provider"] = {"only": list(provider_only), "allow_fallbacks": False}
    else:
        body["provider"] = {"allow_fallbacks": False}
    return body


def run_arm(
    *,
    cohort_file: Path,
    arm_id: str,
    model_id: str,
    reasoning_enabled: bool,
    reasoning_effort: str | None = "medium",
    max_tokens: int = 8192,
    temperature: float | None = 0.0,
    provider_only: Sequence[str] | None = None,
    timeout: int = 180,
    reserve_floor_usd: Decimal = Decimal("0.50"),
    question_ids: Sequence[str] | None = None,
    deterministic_v2: bool = False,
) -> Path:
    """Execute one model arm on a frozen cohort, resuming safely without re-billing completed items."""
    cohort_data = json.loads(cohort_file.read_text(encoding="utf-8"))
    cohort_name = cohort_data["cohort"]
    pricing = _load_model_pricing(model_id)
    key = _load_openrouter_key()
    ledger = Stage15BudgetLedger()

    out_path = OUT_DIR / "runs" / f"{cohort_name}__{arm_id}.jsonl"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    done_ids: set[str] = set()
    if out_path.is_file():
        for line in out_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                done_ids.add(json.loads(line)["question_id"])

    items = cohort_data["items"]
    if question_ids is not None:
        qset = set(question_ids)
        items = [x for x in items if x["question_id"] in qset]

    for item in items:
        qid = item["question_id"]
        if qid in done_ids:
            continue
        req_body = build_arm_request_body(
            item["body"],
            model_id=model_id,
            reasoning_enabled=reasoning_enabled,
            reasoning_effort=reasoning_effort,
            max_tokens=max_tokens,
            temperature=temperature,
            provider_only=provider_only,
        )
        wire = json.dumps(req_body).encode("utf-8")
        req_sha = _sha_bytes(wire)
        res_usd = conservative_reservation_usd(len(wire), max_tokens, pricing)

        entry_no = ledger.reserve(
            arm_id=arm_id,
            cohort=cohort_name,
            question_id=qid,
            model_id=model_id,
            request_sha256=req_sha,
            wire_bytes=len(wire),
            max_tokens=max_tokens,
            reserved_usd=res_usd,
            reserve_floor_usd=reserve_floor_usd,
        )
        t0 = time.monotonic()
        try:
            resp = request_json(ENDPOINT, req_body, key, timeout=timeout, headers=openrouter_headers())
        except TransportError as exc:
            elapsed = round(time.monotonic() - t0, 2)
            # HTTP 400/404/422 errors are rejected before billing; timeouts/5xx remain uncertain with full reservation held!
            if exc.http_status in (400, 404, 422):
                ledger.settle(entry_no, status="cancelled", actual_cost_usd=Decimal("0"), meta={"http_status": exc.http_status, "error": str(exc)[:400], "seconds": elapsed})
            else:
                ledger.settle(entry_no, status="uncertain", meta={"http_status": exc.http_status, "error": str(exc)[:400], "seconds": elapsed})
            raise

        elapsed = round(time.monotonic() - t0, 2)
        usage = resp.get("usage") or {}
        prompt_toks = int(usage.get("prompt_tokens") or 0)
        comp_toks = int(usage.get("completion_tokens") or 0)
        comp_details = usage.get("completion_tokens_details") or {}
        reas_toks = int(comp_details.get("reasoning_tokens") or 0)
        if usage.get("cost") is not None:
            actual_usd = Decimal(str(usage["cost"]))
        else:
            actual_usd = (
                Decimal(prompt_toks) * pricing["prompt_per_token"]
                + Decimal(comp_toks) * pricing["completion_per_token"]
            )

        choice = (resp.get("choices") or [{}])[0]
        msg = choice.get("message") or {}
        content = msg.get("content") or ""
        reasoning_text = msg.get("reasoning") or msg.get("reasoning_content") or ""
        finish_reason = choice.get("finish_reason")
        served_model = resp.get("model")
        provider = resp.get("provider")
        raw_sha = _sha_bytes(json.dumps(resp, sort_keys=True, ensure_ascii=False).encode("utf-8"))

        parse_error = None
        try:
            parsed = parse_native_answer(content, item["question"], item["answer_unit"], deterministic_v2=deterministic_v2)
        except Exception as exc:
            parse_error = str(exc)
            parsed = {
                "answer": "",
                "answer_value": "is_blank",
                "answer_unit": item["answer_unit"] or "is_blank",
                "ref_id": "is_blank",
                "ref_url": "is_blank",
                "supporting_materials": "is_blank",
                "explanation": f"PARSE_ERROR: {parse_error}",
            }

        ledger.settle(
            entry_no,
            status="completed",
            actual_cost_usd=actual_usd,
            meta={
                "served_model": served_model,
                "provider": provider,
                "finish_reason": finish_reason,
                "prompt_tokens": prompt_toks,
                "completion_tokens": comp_toks,
                "reasoning_tokens": reas_toks,
                "seconds": elapsed,
                "raw_response_sha256": raw_sha,
            },
        )

        record = {
            "question_id": qid,
            "cohort": cohort_name,
            "arm_id": arm_id,
            "requested_model": model_id,
            "served_model": served_model,
            "provider": provider,
            "reasoning_enabled": reasoning_enabled,
            "reasoning_effort": reasoning_effort,
            "max_tokens": max_tokens,
            "request_sha256": req_sha,
            "wire_bytes": len(wire),
            "ledger_entry": entry_no,
            "finish_reason": finish_reason,
            "prompt_tokens": prompt_toks,
            "completion_tokens": comp_toks,
            "reasoning_tokens": reas_toks,
            "actual_cost_usd": f"{actual_usd:.9f}",
            "latency_seconds": elapsed,
            "parse_error": parse_error,
            "raw_content": content,
            "reasoning_chars": len(reasoning_text) if isinstance(reasoning_text, str) else 0,
            "raw_response_sha256": raw_sha,
            "prediction": parsed,
        }
        with out_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        print(
            f"[{arm_id}] {qid}: val={parsed['answer_value'][:30]!r} ref={parsed['ref_id']} "
            f"fin={finish_reason} tok={prompt_toks}/{comp_toks}(r={reas_toks}) "
            f"cost=${actual_usd:.5f} {elapsed:.1f}s err={parse_error}",
            flush=True,
        )
    return out_path


def score_run(
    run_path: Path,
    *,
    cohort_file: Path,
    reused_m0: bool = False,
    deterministic_v2: bool = False,
) -> dict[str, Any]:
    """Score a completed run against data/raw/train_QA.csv using official Score.py."""
    score_mod = _load_score_module()
    cohort_data = json.loads(cohort_file.read_text(encoding="utf-8"))
    qids = [x["question_id"] for x in cohort_data["items"]]
    q_meta = {x["question_id"]: x for x in cohort_data["items"]}

    sol_df = pd.read_csv(ROOT / "data/raw/train_QA.csv")
    sol_sub = sol_df[sol_df["id"].isin(qids)].copy()

    sub_rows = []
    recs_by_q: dict[str, dict[str, Any]] = {}
    if reused_m0:
        reused = json.loads(run_path.read_text(encoding="utf-8"))
        for item in reused["items"]:
            qid = item["question_id"]
            rec = item["record"]
            raw_pred = rec["prediction"]
            pred = copy.deepcopy(raw_pred.get("submission") or raw_pred)
            if deterministic_v2:
                raw_text = raw_pred.get("raw_response") if isinstance(raw_pred.get("raw_response"), str) else ""
                if not raw_text and isinstance(rec.get("raw_response"), dict):
                    raw_text = (rec["raw_response"].get("choices") or [{}])[0].get("message", {}).get("content", "")
                if raw_text:
                    pred = parse_native_answer(raw_text, q_meta[qid]["question"], q_meta[qid]["answer_unit"], deterministic_v2=True)
            recs_by_q[qid] = {
                "question_id": qid,
                "actual_cost_usd": "0.000000000",
                "original_cost_usd": str(rec.get("actual_cost_usd") or rec.get("original_cost_usd") or 0),
                "latency_seconds": float(rec.get("latency_seconds") or 0),
                "reasoning_tokens": 0,
                "finish_reason": rec.get("finish_reason"),
                "parse_error": None,
                "served_model": rec.get("serving_model"),
                "prediction": pred,
            }
    else:
        for line in run_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            qid = r["question_id"]
            if deterministic_v2 and r.get("raw_content"):
                try:
                    r = copy.deepcopy(r)
                    r["prediction"] = parse_native_answer(
                        r["raw_content"], q_meta[qid]["question"], q_meta[qid]["answer_unit"], deterministic_v2=True
                    )
                except Exception:
                    pass
            recs_by_q[qid] = r

    for qid in qids:
        r = recs_by_q[qid]
        p = r["prediction"]
        sub_rows.append({
            "id": qid,
            "answer_value": p.get("answer_value", "is_blank"),
            "answer_unit": p.get("answer_unit", q_meta[qid]["answer_unit"] or "is_blank"),
            "ref_id": p.get("ref_id", "is_blank"),
            "ref_url": p.get("ref_url", "is_blank" if p.get("answer_value") == "is_blank" else "provided"),
            "supporting_materials": p.get("supporting_materials", "is_blank" if p.get("answer_value") == "is_blank" else "provided"),
            "explanation": p.get("explanation") or "No explanation",
        })
    sub_df = pd.DataFrame(sub_rows)
    overall = score_mod.score(sol_sub.copy(), sub_df.copy(), "id", verbose=False)
    bd = copy.deepcopy(score_mod.LAST_BREAKDOWN)

    # Per-row breakdown
    sol_idx = sol_sub.set_index("id")
    sub_idx = sub_df.set_index("id")
    per_row = {}
    false_abs = 0
    incorrect_nonblank = 0
    correct_na = 0
    for qid in qids:
        s = sol_idx.loc[qid].to_dict()
        u = sub_idx.loc[qid].to_dict()
        bits = score_mod.row_bits(s, u)
        p_c, r_c, f1_c = score_mod.ref_prf(s["ref_id"], u["ref_id"])
        row_score = 0.75 * float(bits["val"]) + 0.20 * float(f1_c) + 0.05 * float(bits["na"])
        sol_blank = score_mod.is_blank(s["answer_value"])
        sub_blank = score_mod.is_blank(u["answer_value"])
        if not sol_blank and sub_blank:
            false_abs += 1
        elif not sol_blank and not bits["val"]:
            incorrect_nonblank += 1
        elif sol_blank and sub_blank:
            correct_na += 1
        per_row[qid] = {
            "val_ok": bool(bits["val"]),
            "ref_f1": round(float(f1_c), 4),
            "na_ok": bool(bits["na"]),
            "row_score": round(row_score, 4),
            "gold_val": str(s["answer_value"]),
            "pred_val": str(u["answer_value"]),
            "gold_ref": str(s["ref_id"]),
            "pred_ref": str(u["ref_id"]),
            "evidence_bucket": q_meta[qid].get("evidence_bucket", "all"),
        }

    # Sufficient-evidence subset score if annotated
    suff_rows = [v for v in per_row.values() if v["evidence_bucket"] == "sufficient_or_representative"]
    suff_score = round(sum(v["row_score"] for v in suff_rows) / len(suff_rows), 4) if suff_rows else None
    suff_acc = round(sum(1 for v in suff_rows if v["val_ok"]) / len(suff_rows), 4) if suff_rows else None

    total_cost = sum((Decimal(str(recs_by_q[q]["actual_cost_usd"])) for q in qids), Decimal(0))
    mean_lat = round(sum(float(recs_by_q[q]["latency_seconds"]) for q in qids) / len(qids), 2)
    total_reas = sum(int(recs_by_q[q].get("reasoning_tokens") or 0) for q in qids)
    parse_ok = sum(1 for q in qids if not recs_by_q[q].get("parse_error"))
    truncated = sum(1 for q in qids if recs_by_q[q].get("finish_reason") == "length")

    return {
        "n": len(qids),
        "official_score": round(float(overall), 4),
        "answer_accuracy": round(sum(1 for v in per_row.values() if v["val_ok"]) / len(qids), 4),
        "correct_count": sum(1 for v in per_row.values() if v["val_ok"]),
        "citation_precision": round(float(bd["ref_precision"]), 4),
        "citation_recall": round(float(bd["ref_recall"]), 4),
        "citation_f1": round(float(bd["ref_f1"]), 4),
        "na_accuracy": round(sum(1 for v in per_row.values() if v["na_ok"]) / len(qids), 4),
        "false_abstentions": false_abs,
        "incorrect_nonblank": incorrect_nonblank,
        "correct_abstentions": correct_na,
        "sufficient_subset_n": len(suff_rows),
        "sufficient_subset_score": suff_score,
        "sufficient_subset_accuracy": suff_acc,
        "completion_rate": round(parse_ok / len(qids), 4),
        "truncated_count": truncated,
        "actual_cost_usd": f"{total_cost:.6f}",
        "total_reasoning_tokens": total_reas,
        "mean_latency_s": mean_lat,
        "per_row": per_row,
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("freeze")
    sub.add_parser("budget")

    p_run = sub.add_parser("run")
    p_run.add_argument("--cohort", required=True)
    p_run.add_argument("--arm-id", required=True)
    p_run.add_argument("--model", required=True)
    p_run.add_argument("--reasoning", action="store_true")
    p_run.add_argument("--effort", default="medium")
    p_run.add_argument("--max-tokens", type=int, default=8192)
    p_run.add_argument("--temperature", type=float, default=0.0)
    p_run.add_argument("--no-temp", action="store_true")
    p_run.add_argument("--provider-only", default="")
    p_run.add_argument("--reserve-floor", default="0.50")
    p_run.add_argument("--qids", default="")
    p_run.add_argument("--det-v2", action="store_true")

    p_sc = sub.add_parser("score")
    p_sc.add_argument("--cohort", required=True)
    p_sc.add_argument("--run-file", required=True)
    p_sc.add_argument("--reused-m0", action="store_true")
    p_sc.add_argument("--det-v2", action="store_true")

    args = ap.parse_args()
    if args.cmd == "freeze":
        print(json.dumps(freeze_cohorts(), indent=2))
    elif args.cmd == "budget":
        print(json.dumps(Stage15BudgetLedger().summary(), indent=2))
    elif args.cmd == "run":
        qids = [x.strip() for x in args.qids.split(",") if x.strip()] or None
        prov = [x.strip() for x in args.provider_only.split(",") if x.strip()] or None
        out = run_arm(
            cohort_file=Path(args.cohort),
            arm_id=args.arm_id,
            model_id=args.model,
            reasoning_enabled=args.reasoning,
            reasoning_effort=args.effort if args.effort != "none" else None,
            max_tokens=args.max_tokens,
            temperature=None if args.no_temp else args.temperature,
            provider_only=prov,
            reserve_floor_usd=Decimal(args.reserve_floor),
            question_ids=qids,
            deterministic_v2=args.det_v2,
        )
        print("SAVED:", out)
        print("BUDGET:", json.dumps(Stage15BudgetLedger().summary()))
    elif args.cmd == "score":
        res = score_run(
            Path(args.run_file),
            cohort_file=Path(args.cohort),
            reused_m0=args.reused_m0,
            deterministic_v2=args.det_v2,
        )
        summary = {k: v for k, v in res.items() if k != "per_row"}
        print(json.dumps(summary, indent=2))
