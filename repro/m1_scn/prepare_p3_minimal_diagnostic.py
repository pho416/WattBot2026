"""Close P4 as failed (preserving all artifacts) and prepare minimal P3 mechanism diagnostic for q009 & q029.

Zero paid calls. No architecture changes.
Explicitly separates manually constructed diagnostic questions from deployable, generalizable logic.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from repro.m1_scn.prepare_phase_b2 import IN_RATE, MODEL_ID, OUT_RATE  # noqa: E402
from repro.m1_scn.prepare_phase_c import EVAL_MAX_TOKENS, EVAL_RES_FULL_CTX, _extract_b2_evidence_body  # noqa: E402
from repro.m1_scn.prepare_phase_d import CONDITION_ENUM, PHASE_D_SYSTEM_PROMPT, _assert_no_answer_values_leaked  # noqa: E402
from wattbot.common import digest  # noqa: E402

P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"
POOL_PATH = P / "PHASE_C_CANDIDATE_POOL.json"
B2_REQUESTS_PATH = P / "PHASE_B2_REQUESTS.jsonl.gz"
DIAG_PATH = P / "PHASE_D_CLUSTERING_AND_DISAGREEMENTS.json"
P4_EVAL_PATH = P / "P4_EVALUATION_RESULTS.json"
P4_MANIFEST_PATH = P / "P4_B2_GUIDED_MANIFEST.json"
E5_BACKBONE_PATH = P / "ADAPTIVE_E5_BACKBONE_FROZEN.json"

TARGET_COHORT = ("q009", "q029")


def record_p4_closure() -> dict[str, Any]:
    p4_eval = json.loads(P4_EVAL_PATH.read_text(encoding="utf-8"))
    assert p4_eval["frozen_acceptance_gates"]["ALL_FROZEN_GATES_PASSED"] is False
    closure = {
        "schema": "wattbot-p4-closure-v1",
        "closed_utc": datetime.now(timezone.utc).isoformat(),
        "paid_calls": 0,
        "status": "CLOSED_FAILED",
        "reason": (
            "Failed frozen acceptance gates: target recovery 0/2 (req >= 1/2), "
            "control preservation 1/2 (q004 regressed 1.00 -> 0.25), "
            "net official score delta -0.67 (mean -0.1675)."
        ),
        "all_artifacts_preserved_unmodified": [
            "outputs/research/cp_full60_stability_prep_20261128/P4_B2_GUIDED_MANIFEST.json",
            "outputs/research/cp_full60_stability_prep_20261128/P4_B2_GUIDED_REQUESTS.jsonl.gz",
            "outputs/research/cp_full60_stability_prep_20261128/P4_EXECUTION_LEDGER.json",
            "outputs/research/cp_full60_stability_prep_20261128/P4_RESPONSES.jsonl",
            "outputs/research/cp_full60_stability_prep_20261128/P4_EVALUATION_RESULTS.json",
        ],
        "p4_settled_cost_usd": p4_eval["p4_cost_usd"],
        "total_committed_usd": p4_eval["total_committed_usd"],
    }
    (P / "P4_CLOSURE_RECORD.json").write_text(json.dumps(closure, indent=2) + "\n", encoding="utf-8")
    return closure


def main() -> None:
    closure = record_p4_closure()
    e5_backbone = json.loads(E5_BACKBONE_PATH.read_text(encoding="utf-8"))
    assert e5_backbone["frozen_backbone_policy"] == "exact_e5_early_stop_3votes"

    pool = json.loads(POOL_PATH.read_text(encoding="utf-8"))
    b2_reqs = {r["question_id"]: r for r in (json.loads(l) for l in gzip.open(B2_REQUESTS_PATH, "rt", encoding="utf-8"))}
    diag = json.loads(DIAG_PATH.read_text(encoding="utf-8"))
    disagreement_specs = diag["disagreement_specs"]

    # Empirical prompt-token/wire-byte ratio from Phase B
    pb_resps = [json.loads(l) for l in (P / "PHASE_B_RESPONSES.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    pb_man = {r["question_id"]: r for r in json.loads((P / "PHASE_B_STRUCTURED_M1_MANIFEST.json").read_text(encoding="utf-8"))["requests"]}
    mean_pt_per_wire = sum(
        Decimal(int(r["usage"]["prompt_tokens"])) / Decimal(pb_man[r["question_id"]]["wire_bytes"])
        for r in pb_resps
    ) / Decimal(len(pb_resps))
    est_ct = Decimal("1800")

    arc_path = P / "P3_MINIMAL_DIAGNOSTIC_REQUESTS.jsonl.gz"
    req_rows = []
    with gzip.open(arc_path, "wt", encoding="utf-8") as gz:
        for qid in TARGET_COHORT:
            q_text = pool[qid]["question_text"]
            req_unit = pool[qid]["requested_answer_unit"]
            ev_body = _extract_b2_evidence_body(b2_reqs[qid]["request"]["messages"][1]["content"])
            spec = disagreement_specs[qid]
            forbidden_vals = [pool[qid]["native_fallback_answer"]] + [
                c["normalized_answer_value"] for c in pool[qid]["orderings"]["forward"]["candidates"]
            ]

            fwd_opts = [{"option_id": o["option_id"], "description": o["description"]} for o in spec["options"]]
            rev_opts = list(reversed(fwd_opts))

            for ord_name, opts in (("forward", fwd_opts), ("reverse", rev_opts)):
                user_msg = (
                    f"Question: {q_text}\n"
                    f"Answer_unit: {req_unit}\n"
                    f"Disagreement Axes: {', '.join(spec['disagreement_axes'])}\n"
                    f"Resolution Question: {spec['resolution_question']}\n\n"
                    f"Competing Methodological Options (final answer values hidden):\n"
                    f"{json.dumps(opts, indent=2, ensure_ascii=False)}\n\n"
                    f"Evidence Context:\n{ev_body}\n\n\n\nResolution JSON:"
                )
                header_plus_opts = user_msg.split("Evidence Context:\n")[0]
                _assert_no_answer_values_leaked(header_plus_opts, forbidden_vals, qid)

                req_body = {
                    "model": MODEL_ID,
                    "max_tokens": EVAL_MAX_TOKENS,
                    "stream": False,
                    "usage": {"include": True},
                    "temperature": 0.0,
                    "reasoning": {"effort": "medium"},
                    "provider": b2_reqs[qid]["request"]["provider"],
                    "messages": [
                        {"role": "system", "content": PHASE_D_SYSTEM_PROMPT},
                        {"role": "user", "content": user_msg},
                    ],
                }
                wire = json.dumps(req_body, ensure_ascii=False).encode("utf-8")
                assert len(wire) <= 256000, f"Wire limit exceeded on {qid} {ord_name}: {len(wire)}"
                canon_sha = digest(req_body)
                wire_sha = hashlib.sha256(wire).hexdigest()

                est_pt = (Decimal(len(wire)) * mean_pt_per_wire).quantize(Decimal("0.01"))
                est_cost = (est_pt * IN_RATE + est_ct * OUT_RATE).quantize(Decimal("0.000000001"))
                est_plus10 = (est_cost * Decimal("1.10")).quantize(Decimal("0.000000001"))

                gz.write(json.dumps({
                    "question_id": qid,
                    "ordering": ord_name,
                    "canonical_sha256": canon_sha,
                    "wire_sha256": wire_sha,
                    "wire_bytes": len(wire),
                    "option_ids": [o["option_id"] for o in opts],
                    "request": req_body,
                }, ensure_ascii=False) + "\n")

                req_rows.append({
                    "question_id": qid,
                    "ordering": ord_name,
                    "canonical_sha256": canon_sha,
                    "wire_sha256": wire_sha,
                    "wire_bytes": len(wire),
                    "estimated_cost_usd": str(est_cost),
                    "estimated_cost_plus_10pct_usd": str(est_plus10),
                    "conservative_reservation_usd": str(EVAL_RES_FULL_CTX),
                })

    arc_sha = hashlib.sha256(arc_path.read_bytes()).hexdigest()
    prior_committed = Decimal(closure["total_committed_usd"])
    p3_exp = sum(Decimal(r["estimated_cost_usd"]) for r in req_rows)
    p3_plus10 = sum(Decimal(r["estimated_cost_plus_10pct_usd"]) for r in req_rows)
    p3_seq_peak_incl_prior = (
        prior_committed + sum(Decimal(r["estimated_cost_plus_10pct_usd"]) for r in req_rows[:-1]) + EVAL_RES_FULL_CTX
    ).quantize(Decimal("0.000000001"))

    manifest = {
        "schema": "wattbot-p3-minimal-diagnostic-manifest-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PREPARED_NOT_AUTHORIZED",
        "paid_calls": 0,
        "study_classification": "manual_mechanism_diagnostic_not_deployable_logic",
        "epistemic_boundary": {
            "uses_manually_constructed_qid_specific_questions": True,
            "deployable_generalizable_runtime_logic": False,
            "runtime_correctness_claim_permitted": False,
            "note": (
                "This minimal 2-question diagnostic tests ONLY whether value-hidden methodological "
                "disambiguation can resolve material operand/scope disagreements on q009 and q029 "
                "using existing B2 candidates. QID-specific rules cannot be used to claim runtime correctness."
            ),
        },
        "p4_closure_reference": "outputs/research/cp_full60_stability_prep_20261128/P4_CLOSURE_RECORD.json",
        "frozen_backbone_reference": {
            "policy": e5_backbone["frozen_backbone_policy"],
            "artifact": "outputs/research/cp_full60_stability_prep_20261128/ADAPTIVE_E5_BACKBONE_FROZEN.json",
        },
        "cohort": {"targets_only": list(TARGET_COHORT), "n_requests": len(req_rows)},
        "rubric": {
            "rubric_sha256": hashlib.sha256(PHASE_D_SYSTEM_PROMPT.encode("utf-8")).hexdigest(),
            "condition_enum": list(CONDITION_ENUM),
            "final_answer_values_hidden": True,
            "gold_offline_only": True,
        },
        "frozen_acceptance_gates": {
            "require_both_orderings_agree_on_resolved_option_id": True,
            "min_confidence_both_orderings": 0.75,
            "preserve_e5_on_unspecified_or_indeterminate": True,
            "mechanism_success_target_recovery_ge_1_of_2": True,
            "require_resolved_option_maps_to_source_supported_b2_candidate": True,
            "runtime_promotion_allowed_from_this_diagnostic": False,
        },
        "request_archive_path": str(arc_path.relative_to(ROOT)),
        "request_archive_sha256": arc_sha,
        "requests": req_rows,
        "budget": {
            "prior_committed_incl_q057_B_B2_C_P4_usd": str(prior_committed),
            "p3_4_requests_expected_usd": str(p3_exp),
            "p3_4_requests_plus_10pct_usd": str(p3_plus10),
            "p3_per_request_conservative_reservation_usd": str(EVAL_RES_FULL_CTX),
            "conservative_sequential_peak_incl_prior_and_q057_usd": str(p3_seq_peak_incl_prior),
            "exceeds_0_12_cap_at_conservative_peak": p3_seq_peak_incl_prior > Decimal("0.12"),
        },
    }

    (P / "P3_MINIMAL_DIAGNOSTIC_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "p4_closure_status": closure["status"],
        "e5_backbone": e5_backbone["frozen_backbone_policy"],
        "p3_diag_status": manifest["status"],
        "archive_sha256": arc_sha,
        "budget": manifest["budget"],
        "requests": [{k: r[k] for k in ("question_id", "ordering", "wire_bytes", "canonical_sha256", "estimated_cost_plus_10pct_usd")} for r in req_rows],
    }, indent=2))


if __name__ == "__main__":
    main()
