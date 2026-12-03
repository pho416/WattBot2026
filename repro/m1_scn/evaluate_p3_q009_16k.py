"""Offline evaluation of the two q009 16K diagnostic requests.

Applies the same frozen acceptance gates as the P3 expanded pilot evaluator.
q009 semantic accuracy:
  - resolve_to_option + opt_jegham_residential_direct => sem_ok=True, scorer_recovered=True
  - preserve_e5 with justified indeterminate/excluded reasoning => sem_ok=True, scorer_recovered=False
  - anything else => sem_ok=False, scorer_recovered=False

Does NOT equate gold agreement with semantic correctness.
Justified ambiguity is semantically acceptable but not scorer recovery.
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
ARCHIVE_PATH = P / "P3_Q009_16K_REQUESTS.jsonl.gz"
LEDGER_PATH = P / "P3_Q009_16K_EXECUTION_LEDGER.json"
RESPONSES_PATH = P / "P3_Q009_16K_RESPONSES.jsonl"
PILOT_EVAL_PATH = P / "P3_PILOT_12_EVALUATION_RESULTS.json"
OUT_PATH = P / "P3_Q009_16K_EVALUATION_RESULTS.json"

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
    stab = {q["question_id"]: q for q in json.loads(STABILITY_PATH.read_text(encoding="utf-8"))["questions"]}
    reqs = {(r["question_id"], r["ordering"]): r for r in (json.loads(l) for l in gzip.open(ARCHIVE_PATH, "rt", encoding="utf-8"))}
    ledger = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
    pilot_eval = json.loads(PILOT_EVAL_PATH.read_text(encoding="utf-8"))

    resps: dict[tuple[str, str], dict[str, Any]] = {}
    for line in RESPONSES_PATH.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            resps[(r["question_id"], r["ordering"])] = r

    q009_cost = sum(
        (Decimal(e["actual_cost_usd"]) for e in ledger["entries"] if e["status"] == "completed"),
        Decimal("0"),
    )
    prior_committed = Decimal(pilot_eval["total_committed_usd"])

    e5_q009 = stab["q009"]["ensemble"]
    by_ord: dict[str, Any] = {}
    truncations: list[str] = []
    unsupported_conclusions: list[dict[str, Any]] = []

    for ord_name in ("forward", "reverse"):
        resp = resps.get(("q009", ord_name))
        req_obj = reqs[("q009", ord_name)]["request"]
        visible_refs = set(re.findall(r"\[ref_id=([A-Za-z0-9_.-]+)", req_obj["messages"][1]["content"]))

        if resp is None:
            by_ord[ord_name] = {"status": "missing"}
            continue

        is_trunc = resp.get("finish_reason") == "length" or resp.get("truncated", False)
        if is_trunc:
            truncations.append(f"q009_{ord_name}")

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
            unsupported_conclusions.append({"qid": "q009", "ordering": ord_name, "issues": unsup})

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
            "elapsed_seconds": resp.get("elapsed_seconds"),
        }

    fwd = by_ord.get("forward", {})
    rev = by_ord.get("reverse", {})
    both_ok = fwd.get("status") == "ok" and rev.get("status") == "ok"

    same_rec = both_ok and fwd["preservation_recommendation"] == rev["preservation_recommendation"]
    same_resolved = both_ok and fwd["resolved_option_id"] == rev["resolved_option_id"]
    same_conds = both_ok and fwd["conditions"] == rev["conditions"]
    ordering_consistent = bool(same_rec and same_resolved)

    confident_both = both_ok and fwd["confidence"] >= MIN_CONFIDENCE and rev["confidence"] >= MIN_CONFIDENCE
    no_unsup_both = both_ok and not fwd["unsupported_issues"] and not rev["unsupported_issues"]

    if (ordering_consistent and confident_both and no_unsup_both
            and fwd["preservation_recommendation"] == "resolve_to_option"
            and fwd["resolved_option_id"]):
        final_rec = "resolve_to_option"
        final_opt = fwd["resolved_option_id"]
    else:
        final_rec = "preserve_e5"
        final_opt = None

    # q009 semantic accuracy and scorer recovery (frozen gates)
    sem_ok = False
    scorer_recovered: bool | None = None

    if final_rec == "resolve_to_option" and final_opt == "opt_jegham_residential_direct":
        sem_ok = True
        scorer_recovered = True
    elif final_rec == "preserve_e5" and both_ok:
        # Justified indeterminate/excluded across competing household benchmarks = semantically acceptable, NOT scorer recovery
        c_f = fwd["conditions"]
        if c_f.get("opt_anthony_tdp_estimate") == "excluded" or any(
            v in ("indeterminate", "unspecified") for v in c_f.values()
        ):
            sem_ok = True
        scorer_recovered = False
    else:
        scorer_recovered = False

    out = {
        "schema": "wattbot-p3-q009-16k-evaluation-v1",
        "study_classification": "manual_mechanism_diagnostic_not_deployable_logic",
        "ledger_status": ledger["status"],
        "q009_16k_cost_usd": str(q009_cost),
        "prior_committed_usd": str(prior_committed),
        "total_committed_usd": str(prior_committed + q009_cost),
        "cap_usd": str(Decimal("0.16")),
        "q009": {
            "e5_answer": e5_q009["answer"],
            "e5_score": e5_q009["score"],
            "orderings": by_ord,
            "ordering_consistent_decision_and_option": ordering_consistent,
            "ordering_consistent_all_conditions": same_conds,
            "conservative_decision": final_rec,
            "conservative_resolved_option_id": final_opt,
            "semantic_accurate": sem_ok,
            "scorer_recovered": scorer_recovered,
        },
        "truncations": truncations,
        "unsupported_conclusions": unsupported_conclusions,
        "not_equating_gold_agreement_with_semantic_correctness": True,
        "justified_ambiguity_is_acceptable_not_recovery": True,
    }
    OUT_PATH.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "ledger_status": out["ledger_status"],
        "q009_16k_cost_usd": out["q009_16k_cost_usd"],
        "total_committed_usd": out["total_committed_usd"],
        "q009": {
            "e5_answer": e5_q009["answer"],
            "fwd": (fwd.get("resolved_option_id"), fwd.get("confidence")),
            "rev": (rev.get("resolved_option_id"), rev.get("confidence")),
            "final": (final_rec, final_opt),
            "sem_ok": sem_ok,
            "scorer_recovered": scorer_recovered,
            "ordering_consistent": ordering_consistent,
        },
        "truncations": truncations,
        "unsupported_conclusions": unsupported_conclusions,
    }, indent=2))


if __name__ == "__main__":
    main()
