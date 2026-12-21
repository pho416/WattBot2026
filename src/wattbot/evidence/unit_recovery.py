"""Stage 18C R1-C — Targeted C2 PUE/WUE unit recovery verification (opt-in, does not mutate stage10a).

Preserves strict separation between PUE, WUE, GPU-hours, energy, water consumption, and units/conditions.
Does not generalize the regex beyond verified PUE/WUE cases.
"""
from __future__ import annotations

import re
from typing import Any

from wattbot.evidence.same_document_recovery import UNIT_RE as BASELINE_UNIT_RE

# Targeted Stage 18C addition: ONLY PUE / WUE efficiency ratios (not arbitrary dimensionless numbers)
PUE_WUE_UNIT_RE = re.compile(
    r"(?i)\b(?:pue|wue|power\s+usage\s+effectiveness|water\s+usage\s+effectiveness|"
    r"water[- ]use\s+effectiveness)\b|"
    r"\b(?:l|liters?|litres?)\s*/\s*kwh\b"
)

# Strict measure-class patterns so PUE, WUE, GPU-hours, energy, and water consumption never conflate
MEASURE_CLASSES: dict[str, re.Pattern[str]] = {
    "pue": re.compile(r"(?i)\b(?:pue|power\s+usage\s+effectiveness|overhead\s+multiplier)\b"),
    "wue": re.compile(r"(?i)\b(?:wue|water\s+usage\s+effectiveness|water[- ]use\s+effectiveness|(?:l|liters?|litres?)\s*/\s*kwh)\b"),
    "gpu_hours": re.compile(r"(?i)\bgpu[- ]?hours?\b"),
    "energy": re.compile(r"(?i)\b(?:wh|kwh|mwh|gwh|twh|joules?|energy\s+consumption|pre-?training\s+energy)\b"),
    "water_consumption": re.compile(r"(?i)\b(?:water\s+(?:consumption|usage|consumed|footprint|withdrawal)|gallons?|liters?|litres?)\b"),
}


def detect_measure_classes(text: str) -> list[str]:
    return [name for name, rx in MEASURE_CLASSES.items() if rx.search(text or "")]


def unit_re_stage18c_matches(text: str) -> bool:
    """Baseline Stage 10A UNIT_RE plus verified PUE/WUE unit cues."""
    return bool(BASELINE_UNIT_RE.search(text or "") or PUE_WUE_UNIT_RE.search(text or ""))


def evaluate_c2_unit_gate(question: str, span_text: str) -> dict[str, Any]:
    """Compare baseline C2 UNIT_RE vs Stage 18C PUE/WUE-aware gate with strict measure-class separation."""
    q_measures = detect_measure_classes(question)
    s_measures = detect_measure_classes(span_text)
    base_hit = bool(BASELINE_UNIT_RE.search(span_text or ""))
    s18c_hit = unit_re_stage18c_matches(span_text)
    # Require measure-class compatibility when the question specifically asks for PUE or WUE
    if "pue" in q_measures and "pue" not in s_measures:
        measure_compatible = False
    elif "wue" in q_measures and "wue" not in s_measures:
        measure_compatible = False
    else:
        measure_compatible = True
    return {
        "question_measures": q_measures,
        "span_measures": s_measures,
        "baseline_unit_re_match": base_hit,
        "stage18c_unit_re_match": s18c_hit,
        "measure_compatible": measure_compatible,
        "stage18c_admitted": s18c_hit and measure_compatible,
        "recovered_by_18c": (not base_hit) and s18c_hit and measure_compatible,
    }
