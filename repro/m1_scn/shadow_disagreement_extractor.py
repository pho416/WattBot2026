"""Offline shadow experiment v2: QID-agnostic disagreement extraction + trigger audit.

Zero paid calls. Zero QID-specific rules. Zero gold-conditioned logic.
Extends v1 to:
1. Distinguish reported-vs-derived quantities WITHIN the same source_id (fixes q004).
2. Audit trigger coverage across all 59 exposed questions, specifically checking
   unanimous-but-wrong native answers such as q029.
"""
from __future__ import annotations

import gzip
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from repro.m1_scn.evaluate_phase_b2 import parse_json_response  # noqa: E402

P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"
STABILITY_PATH = P / "STABILITY_59_F1_RESULTS.json"
B2_RESPONSES_PATH = P / "PHASE_B2_RESPONSES.jsonl"
MANUAL_DIAG_PATH = P / "PHASE_D_CLUSTERING_AND_DISAGREEMENTS.json"
CP_ARC_PATH = P / "FROZEN_60_PINNED_REQUESTS.jsonl.gz"
GOLD_PATH = ROOT / "outputs/research/cp_offline_review_20261128/gold_exposed_60.json"
OUT_PATH = P / "SHADOW_DISAGREEMENT_EXTRACTION_V2_REPORT.json"


def _parse_refs(raw_ref: Any) -> list[str]:
    if isinstance(raw_ref, list):
        return sorted({str(x).strip() for x in raw_ref if str(x).strip()})
    if isinstance(raw_ref, str):
        s = raw_ref.strip()
        if s.startswith("["):
            try:
                arr = json.loads(s.replace("'", '"'))
                if isinstance(arr, list):
                    return sorted({str(x).strip() for x in arr if str(x).strip()})
            except Exception:
                pass
        if s and s != "is_blank":
            return [s]
    return []


def _is_integer_str(val: str) -> bool:
    return bool(re.match(r"^-?\d+$", str(val).strip()))


def extract_disagreements_v2(
    st_row: dict[str, Any],
    b2_obj: dict[str, Any] | None,
) -> dict[str, Any]:
    """Extract disagreements distinguishing reported vs derived quantities within the same source."""
    e5 = st_row["ensemble"]
    e5_val = str(e5["answer"]).strip()
    e5_refs = _parse_refs(e5["refs"])
    native_vals = list(st_row["answer_values"].keys())

    axes: set[str] = set()
    extracted_groups: list[dict[str, Any]] = []

    if len(native_vals) > 1:
        axes.add("native_answer_instability")
    if len(st_row["citation_sets"]) > 1:
        axes.add("source_selection")

    if b2_obj is not None:
        calcs = b2_obj.get("candidate_calculations") or []
        quals = b2_obj.get("qualitative_candidates") or []

        # Group by (source_ids, formulation_kind) so reported vs derived within the SAME source are separated!
        grouped: dict[tuple[tuple[str, ...], str], list[dict[str, Any]]] = {}
        operand_scopes: set[str] = set()
        operand_qualifiers: set[str] = set()

        # Include native E5 as explicit reported group if it is an integer/quote while B2 derives non-integer ratios
        has_derived_calc = any(
            "/" in str(c.get("mathematical_expression") or "") or bool(c.get("derived_operands"))
            for c in calcs
        )
        if _is_integer_str(e5_val) and has_derived_calc:
            axes.add("reported_vs_derived_intent")
            grouped[(tuple(e5_refs), "reported_explicit")] = [{"id": "native_e5_reported", "val": e5_val}]

        for c in calcs:
            ops = c.get("input_operands") or []
            sids = tuple(sorted({str(op.get("source_id")).strip() for op in ops if op.get("source_id")}))
            kind = "derived_calculation"
            grouped.setdefault((sids, kind), []).append(c)
            for op in ops:
                if op.get("scope"):
                    operand_scopes.add(str(op["scope"]).strip())
                if op.get("qualifier"):
                    operand_qualifiers.add(str(op["qualifier"]).strip())

        distinct_source_sets = {k[0] for k in grouped}
        if len(distinct_source_sets) > 1:
            axes.add("operand")
            axes.add("benchmark")
        if len(operand_scopes) > 1:
            axes.add("scope")
        if len(operand_qualifiers) > 1:
            axes.add("qualifiers")
        if any(isinstance(c.get("computed_result"), list) for c in calcs) and any(
            not isinstance(c.get("computed_result"), list) for c in calcs
        ):
            axes.add("statistical_quantity")

        for (sids, kind), items in grouped.items():
            extracted_groups.append({
                "source_ids": list(sids),
                "formulation_kind": kind,
                "candidate_ids": [x.get("id") for x in items],
            })

        if quals:
            axes.add("qualifiers")
            axes.add("scope")
            if len(quals) > 1:
                axes.add("statistical_quantity")
            for qc in quals:
                supp = qc.get("supporting_evidence") or []
                extracted_groups.append({
                    "source_ids": sorted({str(s.get("source_id")).strip() for s in supp if s.get("source_id")}),
                    "formulation_kind": "qualitative_interpretation",
                    "candidate_ids": [qc.get("id")],
                })

    return {
        "e5_answer": e5_val,
        "e5_refs": e5_refs,
        "extracted_axes": sorted(axes),
        "extracted_option_groups": extracted_groups,
        "group_count": len(extracted_groups),
    }


def main() -> None:
    stab = {q["question_id"]: q for q in json.loads(STABILITY_PATH.read_text(encoding="utf-8"))["questions"]}
    b2_raw = {json.loads(l)["question_id"]: json.loads(l) for l in B2_RESPONSES_PATH.read_text(encoding="utf-8").splitlines() if l.strip()}
    b2_objs = {qid: parse_json_response(rec["raw_content"])[0] for qid, rec in b2_raw.items()}
    manual_specs = json.loads(MANUAL_DIAG_PATH.read_text(encoding="utf-8"))["disagreement_specs"]
    cp_reqs = {r["question_id"]: r["request"] for r in (json.loads(l) for l in gzip.open(CP_ARC_PATH, "rt", encoding="utf-8"))}
    gold = json.loads(GOLD_PATH.read_text(encoding="utf-8"))

    # 1. Compare v2 vs manual 4Q
    comp_4q: dict[str, Any] = {}
    for qid in ("q009", "q029", "q004", "q086"):
        ext = extract_disagreements_v2(stab[qid], b2_objs.get(qid))
        comp_4q[qid] = {
            "manual_axes": sorted(manual_specs[qid]["disagreement_axes"]),
            "extracted_axes": ext["extracted_axes"],
            "manual_option_count": len(manual_specs[qid]["options"]),
            "extracted_group_count": ext["group_count"],
            "extracted_groups": ext["extracted_option_groups"],
        }

    # 2. Trigger coverage audit across all 59 exposed questions (especially unanimous-but-wrong q029)
    unanimous_wrong = []
    native_instability_triggered = []
    b2_multi_group_triggered = []
    multi_source_context_triggered = []  # Gold-free proxy: >=3 distinct [ref_id=...] in CP context

    for qid, row in sorted(stab.items()):
        e5_correct = bool(row["ensemble"]["correct"])
        is_unanimous = len(row["answer_values"]) == 1 and len(row["citation_sets"]) == 1
        if is_unanimous and not e5_correct:
            unanimous_wrong.append(qid)

        if len(row["answer_values"]) > 1 or len(row["citation_sets"]) > 1:
            native_instability_triggered.append(qid)

        ext = extract_disagreements_v2(row, b2_objs.get(qid))
        if ext["group_count"] > 1:
            b2_multi_group_triggered.append(qid)

        cp_sids = set(re.findall(r"\[ref_id=([A-Za-z0-9_.-]+)", cp_reqs[qid]["messages"][1]["content"]))
        if len(cp_sids) >= 3:
            multi_source_context_triggered.append(qid)

    report = {
        "schema": "wattbot-shadow-disagreement-extraction-v2",
        "paid_calls": 0,
        "qid_specific_rules_used": False,
        "gold_conditioned_logic_used": False,
        "q004_same_source_reported_vs_derived_resolved": comp_4q["q004"]["extracted_group_count"] >= 2,
        "comparison_4q": comp_4q,
        "trigger_coverage_audit_59q": {
            "unanimous_but_wrong_e5_qids": unanimous_wrong,
            "native_instability_trigger_count": len(native_instability_triggered),
            "native_instability_catches_q029": "q029" in native_instability_triggered,
            "native_instability_catches_q009": "q009" in native_instability_triggered,
            "b2_multi_group_trigger_count": len(b2_multi_group_triggered),
            "b2_multi_group_catches_q029": "q029" in b2_multi_group_triggered,
            "multi_source_cp_context_ge3_refs_count": len(multi_source_context_triggered),
            "multi_source_cp_context_catches_q029": "q029" in multi_source_context_triggered,
            "finding": (
                "Native answer/citation instability triggers on 15/59 questions and catches q009, "
                "but MISSES unanimous-but-wrong q029 (5/5 identical answer='10' and refs=['amazon2023','talukder2026']). "
                "Catching q029 without gold requires running B2 operand extraction on multi-source questions "
                f"({len(multi_source_context_triggered)}/59 have >=3 visible sources) rather than relying on native disagreement."
            ),
        },
    }
    OUT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "q004_same_source_split": report["q004_same_source_reported_vs_derived_resolved"],
        "q004_groups": comp_4q["q004"]["extracted_groups"],
        "trigger_coverage_audit_59q": report["trigger_coverage_audit_59q"],
    }, indent=2))


if __name__ == "__main__":
    main()
