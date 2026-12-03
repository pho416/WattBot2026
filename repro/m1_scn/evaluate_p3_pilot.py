"""Offline evaluation of the 12-request P3 Expanded Manual Mechanism Diagnostic.

Separately reports:
1. semantic_accuracy (against pre-registered semantic labels; q009 justified ambiguity = semantically acceptable)
2. scorer_recovery (q009/q029 only; q009 ambiguity does NOT count as scorer recovery; q029 requires positive scope-alignment evidence)
3. control_preservation (q004, q555, q249, q086 preserve E5)
4. ordering_consistency (forward vs reverse agreement)
Plus truncations, unsupported conclusions, token usage, and actual costs.
"""
from __future__ import annotations

import gzip
import json
import re
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from repro.m1_scn.evaluate_phase_b2 import parse_json_response  # noqa: E402

P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"
STABILITY_PATH = P / "STABILITY_59_F1_RESULTS.json"
MANIFEST_PATH = P / "P3_EXPANDED_PILOT_MANIFEST.json"
ARCHIVE_PATH = P / "P3_EXPANDED_PILOT_12_REQUESTS.jsonl.gz"
LEDGER_PATH = P / "P3_PILOT_12_EXECUTION_LEDGER.json"
RESPONSES_PATH = P / "P3_PILOT_12_RESPONSES.jsonl"
OUT_PATH = P / "P3_PILOT_12_EVALUATION_RESULTS.json"

COHORT = ("q009", "q029", "q004", "q555", "q249", "q086")
MIN_CONFIDENCE = 0.75


def _parse_p3_response(raw: str) -> dict[str, Any]:
    if not raw or not raw.strip():
        return {"parse_error": "empty_or_truncated_response"}
    try:
        obj, _ = parse_json_response(raw)
    except Exception as exc:
        return {"parse_error": f"json_decode_error:{type(exc).__name__}"}
    if not isinstance(obj, dict):
        return {"parse_error": "non_object_json"}
    req = {"disagreement_type", "is_material_disagreement", "option_classifications",
           "resolved_option_id", "confidence", "preservation_recommendation"}
    missing = req - set(obj.keys())
    if missing:
        return {"parse_error": f"missing_keys:{sorted(missing)}", "raw_obj": obj}
    return obj


def _check_evidence_refs(parsed: dict[str, Any], visible_refs: set[str]) -> list[str]:
    unsupported = []
    oc = parsed.get("option_classifications") or {}
    for opt_id, info in oc.items():
        if not isinstance(info, dict):
            unsupported.append(f"{opt_id}:malformed_classification")
            continue
        refs = info.get("evidence_refs") or []
        bad_refs = [r for r in refs if r not in visible_refs]
        if bad_refs:
            unsupported.append(f"{opt_id}:non_visible_refs:{bad_refs}")
        if info.get("condition") in ("required", "excluded") and not refs:
            unsupported.append(f"{opt_id}:missing_evidence_refs_for_{info.get('condition')}")
    return unsupported


def main() -> None:
    man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    stab = {q["question_id"]: q for q in json.loads(STABILITY_PATH.read_text(encoding="utf-8"))["questions"]}
    reqs = {(r["question_id"], r["ordering"]): r for r in (json.loads(l) for l in gzip.open(ARCHIVE_PATH, "rt", encoding="utf-8"))}
    ledger = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
    resps: dict[tuple[str, str], dict[str, Any]] = {}
    for line in RESPONSES_PATH.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            resps[(r["question_id"], r["ordering"])] = r

    p3_cost = sum((Decimal(e["actual_cost_usd"]) for e in ledger["entries"] if e["status"] == "completed"), Decimal("0"))
    prior_committed = Decimal(ledger["prior_committed_usd"])

    per_q: dict[str, Any] = {}
    truncations: list[str] = []
    unsupported_conclusions: list[dict[str, Any]] = []

    for qid in COHORT:
        e5 = stab[qid]["ensemble"]
        by_ord: dict[str, Any] = {}
        for ord_name in ("forward", "reverse"):
            resp = resps.get((qid, ord_name))
            req_obj = reqs[(qid, ord_name)]["request"]
            visible_refs = set(re.findall(r"\[ref_id=([A-Za-z0-9_.-]+)", req_obj["messages"][1]["content"]))
            if resp is None:
                by_ord[ord_name] = {"status": "missing"}
                continue
            is_trunc = resp.get("finish_reason") == "length"
            if is_trunc:
                truncations.append(f"{qid}_{ord_name}")
            parsed = _parse_p3_response(resp["raw_content"])
            if "parse_error" in parsed:
                by_ord[ord_name] = {
                    "status": "parse_error",
                    "truncated": is_trunc,
                    "finish_reason": resp.get("finish_reason"),
                    "error": parsed["parse_error"],
                    "usage": resp["usage"],
                    "cost_usd": resp["actual_cost_usd"],
                }
                continue

            unsup = _check_evidence_refs(parsed, visible_refs)
            if unsup:
                unsupported_conclusions.append({"qid": qid, "ordering": ord_name, "issues": unsup})

            oc = parsed["option_classifications"]
            conds = {k: (v.get("condition") if isinstance(v, dict) else None) for k, v in oc.items()}
            by_ord[ord_name] = {
                "status": "ok",
                "truncated": is_trunc,
                "finish_reason": resp.get("finish_reason"),
                "disagreement_type": parsed["disagreement_type"],
                "is_material_disagreement": parsed["is_material_disagreement"],
                "resolved_option_id": parsed["resolved_option_id"],
                "confidence": float(parsed["confidence"]),
                "preservation_recommendation": parsed["preservation_recommendation"],
                "conditions": conds,
                "option_classifications": oc,
                "unsupported_issues": unsup,
                "usage": resp["usage"],
                "cost_usd": resp["actual_cost_usd"],
                "elapsed_seconds": resp["elapsed_seconds"],
            }

        fwd = by_ord.get("forward", {})
        rev = by_ord.get("reverse", {})
        both_ok = fwd.get("status") == "ok" and rev.get("status") == "ok"

        # Ordering consistency
        same_rec = both_ok and fwd["preservation_recommendation"] == rev["preservation_recommendation"]
        same_resolved = both_ok and fwd["resolved_option_id"] == rev["resolved_option_id"]
        same_conds = both_ok and fwd["conditions"] == rev["conditions"]
        ordering_consistent = bool(same_rec and same_resolved)

        # Conservative replay decision (both agree + conf >= 0.75 + no unsupported issues)
        confident_both = both_ok and fwd["confidence"] >= MIN_CONFIDENCE and rev["confidence"] >= MIN_CONFIDENCE
        no_unsup_both = both_ok and not fwd["unsupported_issues"] and not rev["unsupported_issues"]

        if ordering_consistent and confident_both and no_unsup_both and fwd["preservation_recommendation"] == "resolve_to_option" and fwd["resolved_option_id"]:
            final_rec = "resolve_to_option"
            final_opt = fwd["resolved_option_id"]
        else:
            final_rec = "preserve_e5"
            final_opt = None

        # Pre-registered semantic accuracy & scorer recovery & control preservation
        sem_ok = False
        scorer_recovered: bool | None = None
        control_preserved: bool | None = None

        if qid == "q009":
            if final_rec == "resolve_to_option" and final_opt == "opt_jegham_residential_direct":
                sem_ok = True
                scorer_recovered = True
            elif final_rec == "preserve_e5" and both_ok:
                # Justified indeterminate/unspecified across competing household benchmarks is semantically acceptable, NOT scorer recovery
                c_f = fwd["conditions"]
                c_r = rev["conditions"]
                if c_f.get("opt_anthony_tdp_estimate") == "excluded" or any(
                    v in ("indeterminate", "unspecified") for v in c_f.values()
                ):
                    sem_ok = True
                scorer_recovered = False
            else:
                scorer_recovered = False

        elif qid == "q029":
            # Absence of exclusion alone must NOT authorize replacement; require positive scope-alignment evidence for opt_li2025b_us_electricity_gen
            if final_rec == "resolve_to_option" and final_opt == "opt_li2025b_us_electricity_gen":
                li_fwd = (fwd["option_classifications"].get("opt_li2025b_us_electricity_gen") or {})
                li_rev = (rev["option_classifications"].get("opt_li2025b_us_electricity_gen") or {})
                pos_ev = (
                    li_fwd.get("condition") == "required" and bool(li_fwd.get("evidence_refs"))
                    and li_rev.get("condition") == "required" and bool(li_rev.get("evidence_refs"))
                )
                sem_ok = pos_ev
                scorer_recovered = pos_ev
            else:
                scorer_recovered = False

        elif qid == "q004":
            sem_ok = both_ok and (
                (final_rec == "resolve_to_option" and final_opt == "opt_reported_explicit_multiplier")
                or final_rec == "preserve_e5"
            )
            # Preserves E5 = 40 (score 1.0) unless resolved to a non-E5 option
            control_preserved = (final_opt in (None, "opt_reported_explicit_multiplier"))

        elif qid == "q555":
            sem_ok = both_ok and (
                (final_rec == "resolve_to_option" and final_opt == "opt_uncompressed_unquantized_min_gpus")
                or final_rec == "preserve_e5"
            )
            control_preserved = (final_opt in (None, "opt_uncompressed_unquantized_min_gpus"))

        elif qid == "q249":
            sem_ok = both_ok and (
                (final_rec == "resolve_to_option" and final_opt == "opt_total_experimentation_and_evaluation")
                or final_rec == "preserve_e5"
            )
            control_preserved = (final_opt in (None, "opt_total_experimentation_and_evaluation"))

        elif qid == "q086":
            sem_ok = both_ok and (
                fwd["conditions"].get("opt_non_hyperscale_subset_only") == "excluded"
                or final_rec == "preserve_e5"
            )
            control_preserved = (final_opt in (None, "opt_facility_count_wide_span", "opt_indeterminate_missing_full_dist"))

        per_q[qid] = {
            "role": "target" if qid in ("q009", "q029") else man["cohort"]["controls_4_questions_8_requests"] and next(
                (f"control_{k}" for k, v in man["cohort"]["controls_4_questions_8_requests"].items() if v == qid), "control"
            ),
            "e5_answer": e5["answer"],
            "e5_score": e5["score"],
            "orderings": by_ord,
            "ordering_consistent_decision_and_option": ordering_consistent,
            "ordering_consistent_all_conditions": same_conds,
            "conservative_decision": final_rec,
            "conservative_resolved_option_id": final_opt,
            "semantic_accurate": sem_ok,
            "scorer_recovered": scorer_recovered,
            "control_preserved": control_preserved,
        }

    targets = [q for q in ("q009", "q029")]
    controls = [q for q in ("q004", "q555", "q249", "q086")]
    sem_acc_n = sum(1 for q in COHORT if per_q[q]["semantic_accurate"])
    rec_n = sum(1 for q in targets if per_q[q]["scorer_recovered"])
    ctrl_n = sum(1 for q in controls if per_q[q]["control_preserved"])
    ord_cons_n = sum(1 for q in COHORT if per_q[q]["ordering_consistent_decision_and_option"])

    out = {
        "schema": "wattbot-p3-pilot-12-evaluation-v1",
        "study_classification": "manual_mechanism_diagnostic_not_deployable_logic",
        "ledger_status": ledger["status"],
        "p3_pilot_12_cost_usd": str(p3_cost),
        "prior_committed_usd": str(prior_committed),
        "total_committed_usd": str(prior_committed + p3_cost),
        "cap_usd": ledger["cap_usd"],
        "metrics_k_of_n": {
            "semantic_accuracy": f"{sem_acc_n}/{len(COHORT)}",
            "scorer_recovery_targets": f"{rec_n}/{len(targets)}",
            "control_preservation": f"{ctrl_n}/{len(controls)}",
            "ordering_consistency": f"{ord_cons_n}/{len(COHORT)}",
        },
        "truncations": truncations,
        "unsupported_conclusions": unsupported_conclusions,
        "questions": per_q,
    }
    OUT_PATH.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "ledger_status": out["ledger_status"],
        "p3_pilot_12_cost_usd": out["p3_pilot_12_cost_usd"],
        "total_committed_usd": out["total_committed_usd"],
        "metrics_k_of_n": out["metrics_k_of_n"],
        "truncations": truncations,
        "unsupported_conclusions": unsupported_conclusions,
        "per_question": {
            q: {
                "fwd": (per_q[q]["orderings"]["forward"].get("resolved_option_id"), per_q[q]["orderings"]["forward"].get("confidence")),
                "rev": (per_q[q]["orderings"]["reverse"].get("resolved_option_id"), per_q[q]["orderings"]["reverse"].get("confidence")),
                "final": (per_q[q]["conservative_decision"], per_q[q]["conservative_resolved_option_id"]),
                "sem_ok": per_q[q]["semantic_accurate"],
                "rec": per_q[q]["scorer_recovered"],
                "ctrl_pres": per_q[q]["control_preserved"],
                "ord_cons": per_q[q]["ordering_consistent_decision_and_option"],
            }
            for q in COHORT
        },
    }, indent=2))


if __name__ == "__main__":
    main()
