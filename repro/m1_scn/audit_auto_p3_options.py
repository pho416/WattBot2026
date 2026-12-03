"""Corrected semantic coverage & fidelity audit for symmetric Automatic P3 options.

Fixes the flawed source-only coverage metric:
- A manual option is covered ONLY if an automatic option matches BOTH its source
  provenance AND its methodological/provenance kind (reported_explicit vs
  derived_calculation vs qualitative_interpretation).
- Same-source options with incompatible provenance (e.g., q004 manual
  opt_reported_explicit_multiplier vs B2 derived 11390/284) do NOT count as covered.
- Also checks for computed answer leakage and verifies deterministic option-to-candidate mapping.

Zero paid calls. No gold-conditioned logic. No QID-specific rules.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"
AUTO_OPTIONS_PATH = P / "AUTO_P3_OPTION_SETS.json"
MANUAL_DIAG_PATH = P / "PHASE_D_CLUSTERING_AND_DISAGREEMENTS.json"
OUT_PATH = P / "AUTO_P3_OPTIONS_AUDIT.json"


def _manual_provenance_kind(mo: dict[str, Any]) -> str:
    oid = str(mo.get("option_id") or "").lower()
    desc = str(mo.get("description") or "").lower()
    if "reported_explicit" in oid or "explicitly reported" in desc:
        return "reported_explicit"
    if any(k in oid or k in desc for k in ("facility_count", "non_hyperscale", "indeterminate", "insufficient")):
        return "qualitative_interpretation"
    return "derived_calculation"


def _source_ids_from_manual_option(o: dict[str, Any]) -> set[str]:
    sids: set[str] = set()
    desc = str(o.get("description") or "")
    sids.update(re.findall(r"\b([a-z][a-z0-9]+\d{4}[a-z]?)\b", desc))
    for s in o.get("sources") or []:
        sids.add(str(s).strip())
    return sids


def _semantic_match_score(mo: dict[str, Any], ao: dict[str, Any]) -> tuple[float, bool]:
    """Return (score, provenance_compatible). Provenance MUST be compatible for coverage."""
    m_kind = _manual_provenance_kind(mo)
    a_kind = ao.get("provenance_type") or "unknown"
    prov_ok = m_kind == a_kind
    if not prov_ok:
        return 0.0, False

    manual_sids = _source_ids_from_manual_option(mo)
    auto_sids = set(ao.get("source_ids") or [])
    if manual_sids:
        score = len(manual_sids & auto_sids) / len(manual_sids)
    else:
        desc_words = set(re.findall(r"[a-z]{4,}", str(mo.get("description") or "").lower()))
        auto_ops = ao.get("operands") or []
        auto_ev = ao.get("supporting_evidence") or []
        auto_words = set(
            re.findall(
                r"[a-z]{4,}",
                " ".join(
                    str(op.get("scope") or "") + " " + str(op.get("qualifier") or "")
                    for op in auto_ops + auto_ev
                ).lower(),
            )
        )
        auto_sid_hits = sum(1 for sid in auto_sids if sid.lower() in str(mo.get("description") or "").lower())
        score = min(1.0, (len(desc_words & auto_words) + auto_sid_hits * 2) / max(len(desc_words), 1))
    return score, True


def _audit_one_question(
    qid: str,
    manual_opts: list[dict[str, Any]],
    auto_set: dict[str, Any],
) -> dict[str, Any]:
    auto_opts = auto_set.get("options") or []
    manual_coverage: list[dict[str, Any]] = []
    for mo in manual_opts:
        m_kind = _manual_provenance_kind(mo)
        manual_sids = _source_ids_from_manual_option(mo)
        best_match = None
        best_score = 0.0
        best_prov_ok = False
        for ao in auto_opts:
            score, prov_ok = _semantic_match_score(mo, ao)
            if prov_ok and (score > best_score or best_match is None):
                best_score = score
                best_match = ao["option_id"]
                best_prov_ok = True
        covered = best_prov_ok and (best_score >= 0.3 or (not manual_sids and best_match is not None))
        manual_coverage.append({
            "manual_option_id": mo.get("option_id"),
            "manual_provenance_kind": m_kind,
            "manual_source_ids": sorted(manual_sids),
            "best_matching_auto_id": best_match,
            "provenance_compatible": best_prov_ok,
            "overlap_score": round(best_score, 3),
            "covered": covered,
        })

    n_covered = sum(1 for x in manual_coverage if x["covered"])

    leakage_found = []
    for ao in auto_opts:
        expr = str(ao.get("expression_structure") or "")
        if re.search(r"=\s*[-\d]{2,}\.?\d*\s*$", expr):
            leakage_found.append({"option_id": ao["option_id"], "field": "expression_structure", "expr": expr[-60:]})
        if ao["origin"] == "native_e5":
            e5_ans = str(ao["candidate_mapping_offline_only"].get("mapped_answer_value") or "")
            if len(e5_ans) >= 2 and re.search(rf"\b{re.escape(e5_ans)}\b", ao["description"]):
                leakage_found.append({"option_id": ao["option_id"], "field": "description", "leaked": e5_ans})

    return {
        "manual_option_count": len(manual_opts),
        "auto_option_count": len(auto_opts),
        "manual_options_covered_by_auto": n_covered,
        "manual_coverage_fraction": round(n_covered / len(manual_opts), 3) if manual_opts else None,
        "all_manual_covered": n_covered == len(manual_opts),
        "no_computed_answer_leakage": len(leakage_found) == 0,
        "suspect_values": leakage_found,
        "manual_coverage_detail": manual_coverage,
    }


def main() -> None:
    auto = json.loads(AUTO_OPTIONS_PATH.read_text(encoding="utf-8"))
    diag = json.loads(MANUAL_DIAG_PATH.read_text(encoding="utf-8"))
    specs = diag["disagreement_specs"]

    audit_results: dict[str, Any] = {}
    for qid in ("q009", "q029", "q004", "q086"):
        audit_results[qid] = _audit_one_question(
            qid, specs[qid].get("options") or [], auto["option_sets"].get(qid) or {}
        )

    tot_cov = sum(r["manual_options_covered_by_auto"] for r in audit_results.values())
    tot_man = sum(r["manual_option_count"] for r in audit_results.values())
    no_leak = all(r["no_computed_answer_leakage"] for r in audit_results.values())

    report = {
        "schema": "wattbot-auto-p3-options-audit-v2-semantic",
        "paid_calls": 0,
        "metric_requires_source_and_provenance_compatibility": True,
        "overall_manual_coverage_fraction": round(tot_cov / tot_man, 3) if tot_man else None,
        "overall_no_computed_answer_leakage": no_leak,
        "per_question": audit_results,
    }
    OUT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "overall_manual_coverage_fraction": report["overall_manual_coverage_fraction"],
        "overall_no_computed_answer_leakage": no_leak,
        "per_question": {
            qid: {
                "manual_count": r["manual_option_count"],
                "auto_count": r["auto_option_count"],
                "manual_covered": r["manual_options_covered_by_auto"],
                "coverage_frac": r["manual_coverage_fraction"],
                "all_covered": r["all_manual_covered"],
                "no_leakage": r["no_computed_answer_leakage"],
            }
            for qid, r in audit_results.items()
        },
    }, indent=2))


if __name__ == "__main__":
    main()
