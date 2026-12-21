from __future__ import annotations

import ast
import json
import math
import numbers
import re
from collections.abc import Callable, Mapping, Sequence
from typing import Any

DEFAULT_NUMERIC_TOL: float = 0.002  # 0.2%: merges 119.5/119.3 (0.167%), separates 2.9/2.907 (0.241%)
_SCALAR_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$")


def parse_scalar(value: Any) -> float | None:
    """Parse strict single scalar numbers only; reject bools, ranges, lists, and non-finite values."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        num = float(value)
        return num if math.isfinite(num) else None
    if isinstance(value, str):
        text = value.strip()
        if not text or not _SCALAR_RE.match(text):
            return None
        num = float(text)
        return num if math.isfinite(num) else None
    return None


def normalize_exact_value(value: Any) -> str:
    """Normalize non-scalar parser outputs for exact-string matching (E5 A0 contract)."""
    if value is None:
        return "is_blank"
    text = str(value).strip()
    if not text or text.lower() == "is_blank":
        return "is_blank"
    return text


def _validate_tol(tol):
    if isinstance(tol, bool) or not isinstance(tol, numbers.Number):
        raise ValueError("tol must be a finite non-negative number")
    try:
        if not math.isfinite(tol) or tol < 0:
            raise ValueError("tol must be a finite non-negative number")
    except (TypeError, OverflowError) as exc:
        raise ValueError("tol must be a finite non-negative number") from exc


def answers_match(a: Any, b: Any, tol: float = DEFAULT_NUMERIC_TOL) -> bool:
    """Return True if two answer_values match under tolerance-aware scalar or exact-string rules."""
    _validate_tol(tol)
    num_a = parse_scalar(a)
    num_b = parse_scalar(b)
    if num_a is not None and num_b is not None:
        if num_a == 0.0 or num_b == 0.0:
            return num_a == num_b
        return abs(num_a - num_b) / max(abs(num_a), abs(num_b)) <= tol
    if num_a is not None or num_b is not None:
        return False
    return normalize_exact_value(a) == normalize_exact_value(b)


def _extract_answer_value(sample: Any) -> Any:
    if isinstance(sample, Mapping):
        if "answer_value" in sample:
            return sample["answer_value"]
        for nested_key in ("parsed", "grounded"):
            nested = sample.get(nested_key)
            if isinstance(nested, Mapping) and "answer_value" in nested:
                return nested["answer_value"]
    return sample


def cluster_votes(
    samples: Sequence[Any],
    tol: float = DEFAULT_NUMERIC_TOL,
    value_getter: Callable[[Any], Any] | None = None,
) -> list[dict[str, Any]]:
    """Greedy complete-link clustering preserving sample order."""
    _validate_tol(tol)
    getter = value_getter or _extract_answer_value
    clusters: list[dict[str, Any]] = []

    for idx, sample in enumerate(samples):
        val = getter(sample)
        placed = False
        for cluster in clusters:
            if all(answers_match(val, member_val, tol=tol) for member_val in cluster["values"]):
                cluster["indices"].append(idx)
                cluster["values"].append(val)
                placed = True
                break
        if not placed:
            clusters.append({"indices": [idx], "values": [val]})

    return clusters


def select_e5_vote(
    samples: Sequence[Any],
    tol: float = DEFAULT_NUMERIC_TOL,
    quorum: int = 3,
    max_samples: int = 5,
    value_getter: Callable[[Any], Any] | None = None,
) -> dict[str, Any]:
    """
    Tolerance-Aware Adaptive E5 selection (complete-link + earliest-member tie-break).

    Processes samples sequentially up to `max_samples`:
    - Stops immediately when any cluster reaches `quorum` votes; picks earliest member.
    - If fewer than `max_samples` provided and no quorum yet -> decision='CONTINUE'.
    - If `max_samples` reached without quorum -> decision='FALLBACK_SAMPLE_1', selected_index=0.
    """
    _validate_tol(tol)
    if quorum < 1 or max_samples < quorum:
        raise ValueError("Require 1 <= quorum <= max_samples")
    if not samples:
        return {
            "decision": "CONTINUE",
            "selected_index": None,
            "stopped_at": 0,
            "winning_cluster_indices": [],
            "clusters": [],
        }

    _validate_tol(tol)
    getter = value_getter or _extract_answer_value
    clusters: list[dict[str, Any]] = []
    limit = min(len(samples), max_samples)

    for idx in range(limit):
        val = getter(samples[idx])
        target_cluster: dict[str, Any] | None = None
        for cluster in clusters:
            if all(answers_match(val, member_val, tol=tol) for member_val in cluster["values"]):
                cluster["indices"].append(idx)
                cluster["values"].append(val)
                target_cluster = cluster
                break
        if target_cluster is None:
            target_cluster = {"indices": [idx], "values": [val]}
            clusters.append(target_cluster)

        if len(target_cluster["indices"]) >= quorum:
            return {
                "decision": "STOP_QUORUM",
                "selected_index": target_cluster["indices"][0],
                "stopped_at": idx + 1,
                "winning_cluster_indices": list(target_cluster["indices"]),
                "clusters": clusters,
            }

    if len(samples) >= max_samples:
        return {
            "decision": "FALLBACK_SAMPLE_1",
            "selected_index": 0,
            "stopped_at": max_samples,
            "winning_cluster_indices": list(clusters[0]["indices"]),
            "clusters": clusters,
        }

    return {
        "decision": "CONTINUE",
        "selected_index": None,
        "stopped_at": limit,
        "winning_cluster_indices": [],
        "clusters": clusters,
    }


def _parse_ref_list(raw_refs: Any) -> list[str]:
    """Parse ref_id / citations from list, tuple, set, JSON array string, or Python literal string."""
    if raw_refs is None:
        return []

    items: Any = raw_refs
    if isinstance(raw_refs, str):
        text = raw_refs.strip()
        if not text or text.lower() == "is_blank":
            return []
        if text.startswith("[") and text.endswith("]"):
            parsed = None
            try:
                parsed = json.loads(text)
            except json.JSONDecodeError:
                try:
                    parsed = ast.literal_eval(text)
                except (ValueError, SyntaxError):
                    parsed = None
            items = parsed if isinstance(parsed, (list, tuple, set)) else [text]
        else:
            items = [text]

    if not isinstance(items, (list, tuple, set)):
        return []

    seen: set[str] = set()
    cleaned: list[str] = []
    for item in items:
        if item is None:
            continue
        ref = str(item).strip()
        if not ref or ref.lower() == "is_blank" or ref in seen:
            continue
        seen.add(ref)
        cleaned.append(ref)
    return cleaned


def _resolve_grounding(response, grounding):
    if grounding is not None:
        return grounding
    for item in (response, response.get("grounded"), response.get("parsed")):
        if isinstance(item, Mapping) and "grounding" in item:
            return item["grounding"]
    return None


def extract_grounded_citations(response: Mapping[str, Any], grounding: Mapping[str, Any] | None = None) -> list[str]:
    g = _resolve_grounding(response, grounding)
    if g is not None:
        if not isinstance(g, Mapping):
            return []
        if str(g.get("status", "")).strip().lower() in {"na_blanked", "is_blank", "blank", "abstain", "abstained"}:
            return []
        kept = g.get("kept")
        if not isinstance(kept, (list, tuple)):
            return []
        return _parse_ref_list(kept)
    for item in (response, response.get("grounded"), response.get("parsed")):
        if isinstance(item, Mapping):
            for key in ("ref_id", "citations"):
                if key in item:
                    return _parse_ref_list(item[key])
    return []


def should_run_layer2_citation_lock(response, grounding=None):
    if not isinstance(response, Mapping):
        return False
    value = _extract_answer_value(response)
    if value is None or normalize_exact_value(value) == "is_blank":
        return False
    return len(extract_grounded_citations(response, grounding)) >= 2


def evaluate_pro_flash_gate(pro_sample, flash_sample, tol=DEFAULT_NUMERIC_TOL):
    _validate_tol(tol)
    if answers_match(_extract_answer_value(pro_sample), _extract_answer_value(flash_sample), tol):
        return {'decision': 'STOP_AGREED', 'selected': pro_sample}
    return {'decision': 'ESCALATE_PRO_MAJORITY', 'selected': None}
