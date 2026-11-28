"""Stage 18D Workstream B — V1 Visual Evidence Improvements (Independently Switchable, A1-E0 Baseline).

Keeps RAFR-v1 + Qwen3-VL-Reranker-2B + A1-E0 + ``vl_min_prob=0.0`` unchanged.
Does NOT replace A1-E0 with GAVE V6 or another raster digitizer.

Two independently switchable V1 controls:
1. ``A1_E0_PROMPT_V1``: adds comparative/argmax relation instruction and stacked-vs-grouped bar instruction.
2. ``evaluate_v1_layer2_absence_gate``: opt-in Layer 2 ``shows X, not Y`` self-absence check distinguishing:
   - ``demonstrably_absent`` (explicit negative contrast in chart description -> reject, e.g. q515 revenue chart)
   - ``uncertain_or_missed_extraction`` (missing OCR / low confidence -> NEVER treated as proof of absence)
   - ``present_relevant`` (normal Layer 2 admission preserved).
"""
from __future__ import annotations

import re
from typing import Any, Mapping

from repro.stage14_rafr.rafr_adapter import _evidence_text, evaluate_evidence_admission
from repro.stage14_rafr.rafr_ranker import QuestionRequirements

A1_E0_PROMPT_V1 = """You are a careful scientific figure reader. Using only the chart image, inspect the evidence needed to answer the question. Identify the relevant series from the legend, the correct axis, scale, and units, and the x positions involved before reading values.

Additional structural reading rules:
1. Comparative & extrema relations: If the question asks for a peak, maximum, minimum, ranking, or comparison across x-values or series, explicitly inspect ALL visible x-positions/bars from left to right, record EVERY visible x-position and its total value in "observations" (do not omit intermediate bars), and record the verified global maximum, runner-up, and minimum in "relations" (e.g., "Across all visible categories A-F, category C has the highest total bar height, followed by category B").
2. Stacked vs grouped bars: Explicitly state in "chart_type" whether a bar chart is "stacked bar chart" or "grouped bar chart". For stacked bars, when the question asks about total height across many x-positions, record one concise "Total" observation per visible x-position (do not emit separate segment objects for every bar) so every visible bar fits without truncation; include segment values only when specifically asked.
3. Visual absence vs uncertainty: Only state that a requested metric/category is absent if the chart clearly depicts a different metric/category (e.g., "The chart shows quarterly unit counts, not temperature"). If a label or bar is unreadable or unclear, mark it uncertain with "low" confidence rather than claiming it is absent.

Question: {question}

Return exactly one JSON object containing only these evidence fields:
{{"chart_type": string|null, "observations": [{{"series": string, "x": string|number|null, "value": string|number|null, "unit": string|null, "source": "image", "confidence": "high"|"medium"|"low"}}], "relations": [string], "conflicts": []}}
Do not include an answer, answer_unit, answerable, selected entity, winning series, or final conclusion. Record only visible evidence actually needed for the question. If a value or binding is uncertain, say so in the relation and lower confidence; do not guess."""

# Layer 2 V1: explicit "shows X, not Y" / "depicts X rather than Y" / "only shows X" self-absence patterns
SHOWS_X_NOT_Y_RE = re.compile(
    r"(?i)\b(?:shows?|depicts?|plots?|displays?|presents?|reports?)\s+[^.;]{2,80}?"
    r"(?:\s*,\s*not|\s+(?:rather\s+than|instead\s+of|without|and\s+not))\s+[^.;]{2,80}"
    r"|\bno\s+(?:data|values?|series|information)\s+(?:for|on|about)\b"
    r"|\bcannot\s+be\s+determined\s+from\s+this\s+(?:chart|figure|graph)\b"
)

UNCERTAIN_OCR_RE = re.compile(
    r"(?i)\b(?:unclear|unreadable|blurry|low\s+resolution|hard\s+to\s+read|illegible|uncertain)\b"
)


def classify_visual_absence(evidence: Mapping[str, Any]) -> dict[str, Any]:
    """Distinguish demonstrably absent category vs missed/uncertain OCR vs present."""
    ev_text = _evidence_text(evidence)
    obs = evidence.get("observations") or []
    m_abs = SHOWS_X_NOT_Y_RE.search(ev_text)
    if m_abs:
        return {
            "absence_class": "demonstrably_absent",
            "matched_phrase": m_abs.group(0)[:140],
            "should_reject_layer2": True,
        }
    if not obs or UNCERTAIN_OCR_RE.search(ev_text):
        return {
            "absence_class": "uncertain_or_missed_extraction",
            "matched_phrase": None,
            "should_reject_layer2": False,  # missing OCR must NOT be treated as proof of visual absence!
        }
    return {
        "absence_class": "present_or_not_disclaimed",
        "matched_phrase": None,
        "should_reject_layer2": False,
    }


def evaluate_v1_evidence_admission(
    candidate: Mapping[str, Any],
    evidence: Mapping[str, Any],
    requirements: QuestionRequirements,
    *,
    enable_v1_absence_gate: bool = True,
) -> dict[str, Any]:
    """Opt-in V1 wrapper around canonical ``rafr_adapter.evaluate_evidence_admission``."""
    base = evaluate_evidence_admission(candidate, evidence, requirements)
    abs_info = classify_visual_absence(evidence)
    if not enable_v1_absence_gate:
        return {**base, "v1_absence_check": {"enabled": False, **abs_info}}
    admitted = bool(base["admitted"] and not abs_info["should_reject_layer2"])
    reasons = list(base.get("relevance_contradictions") or [])
    if abs_info["should_reject_layer2"]:
        reasons.append(f"v1_shows_x_not_y_self_absence:{abs_info['matched_phrase']}")
    return {
        **base,
        "admitted": admitted,
        "relevance_contradictions": reasons,
        "v1_absence_check": {"enabled": True, **abs_info},
    }
