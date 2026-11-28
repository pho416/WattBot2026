"""Offline-only BD_C2_V body composer for a source-tagged A1-E0 snippet.

This helper does not retrieve, call a provider, edit canonical behavior, or
change the native system message / Answer Contract. The caller supplies the
already-built BD_C2_V request body and the canonical document ref_id that the
native corpus uses for the source figure.
"""
from __future__ import annotations

import copy
import hashlib
import json
from typing import Any


ANSWER_KEYS = {"answer", "answerable", "answer_unit", "selected_answer", "final_answer"}


def render_raster_evidence(
    *,
    ref_id: str,
    page: int | str,
    figure: str,
    image_sha256: str,
    perception_model: str,
    prompt_sha256: str,
    evidence: dict[str, Any],
) -> str:
    """Render machine evidence plus auditable provenance as a context snippet."""
    if not ref_id.strip():
        raise ValueError("ref_id must be the corpus's existing canonical source id")
    if len(image_sha256) != 64 or any(c not in "0123456789abcdef" for c in image_sha256.lower()):
        raise ValueError("image_sha256 must be a 64-character hexadecimal digest")
    if ANSWER_KEYS.intersection(evidence):
        raise ValueError("perception evidence must not contain a final-answer field")
    for required in ("chart_type", "observations", "relations", "conflicts"):
        if required not in evidence:
            raise ValueError(f"A1-E0 evidence is missing {required!r}")

    payload = {
        "chart_type": evidence["chart_type"],
        "observations": evidence["observations"],
        "relations": evidence["relations"],
        "conflicts": evidence["conflicts"],
    }
    digest = hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True,
                                       separators=(",", ":")).encode()).hexdigest()
    return (
        f"[ref_id={ref_id}; source_type=raster_figure; page={page}; figure={figure}; "
        f"image_sha256={image_sha256}; perception_model={perception_model}; "
        f"prompt_sha256={prompt_sha256}; evidence_sha256={digest}]\n"
        "Machine-generated visual evidence; it may be incomplete or wrong. "
        "Use it as a source claim and reconcile it with the other supplied context.\n"
        f"{json.dumps(payload, ensure_ascii=False, separators=(',', ':'))}\n"
        f"[/ref_id={ref_id}]"
    )


def append_raster_evidence(body: dict[str, Any], snippet: str) -> dict[str, Any]:
    """Return an enriched body while preserving all baseline fields verbatim."""
    result = copy.deepcopy(body)
    messages = result.get("messages")
    if not isinstance(messages, list) or not messages:
        raise ValueError("request body must contain a non-empty messages list")
    users = [m for m in messages if isinstance(m, dict) and m.get("role") == "user"]
    if not users or not isinstance(users[-1].get("content"), str):
        raise ValueError("request body must have a final text-only user message")
    if "Machine-generated visual evidence;" in users[-1]["content"]:
        raise ValueError("request body already contains a raster evidence snippet")
    users[-1]["content"] = users[-1]["content"].rstrip() + "\n\n" + snippet
    return result


def body_diff_summary(baseline: dict[str, Any], enriched: dict[str, Any]) -> dict[str, Any]:
    """Describe the intended body delta without hiding changes to other fields."""
    left, right = copy.deepcopy(baseline), copy.deepcopy(enriched)
    lm, rm = left.get("messages", []), right.get("messages", [])
    user_left = [m for m in lm if isinstance(m, dict) and m.get("role") == "user"]
    user_right = [m for m in rm if isinstance(m, dict) and m.get("role") == "user"]
    if not user_left or not user_right:
        raise ValueError("both bodies must contain a user message")
    baseline_user = user_left[-1].get("content")
    enriched_user = user_right[-1].get("content")
    if not isinstance(baseline_user, str) or not isinstance(enriched_user, str):
        raise ValueError("user message content must be text")
    user_right[-1]["content"] = baseline_user
    same_except_user_content = left == right
    addition = enriched_user[len(baseline_user):] if enriched_user.startswith(baseline_user) else None
    return {
        "only_user_content_changed": same_except_user_content,
        "baseline_user_content_sha256": hashlib.sha256(baseline_user.encode()).hexdigest(),
        "enriched_user_content_sha256": hashlib.sha256(enriched_user.encode()).hexdigest(),
        "appended_text": addition,
        "system_and_all_non_user_fields_unchanged": same_except_user_content,
    }
