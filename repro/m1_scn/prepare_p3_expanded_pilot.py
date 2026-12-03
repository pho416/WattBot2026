"""Close P4-C2 as failed and prepare P3 expanded manual mechanism diagnostic.

Zero paid calls. No runtime promotion, scorer changes, or Stage 19 access.

Produces under outputs/research/cp_full60_stability_prep_20261128/:
1. P4_C2_CLOSURE_RECORD.json (closes P4-C2 as failed, preserves all artifacts & Exact Adaptive E5)
2. P3_EXPANDED_PILOT_12_REQUESTS.jsonl.gz (4 frozen target requests + 8 new control requests)
3. P3_STABILITY_EXT_36_REQUESTS.jsonl.gz (optional 36-request stability extension: 6Q x 2 orderings x 3 reps)
4. P3_EXPANDED_PILOT_MANIFEST.json (epistemic boundary, pre-registered semantic labels, evaluation metrics, separate budgets)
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

from repro.m1_scn.prepare_phase_b2 import IN_RATE, MODEL_ID, OUT_RATE, _extract_cp_chunks  # noqa: E402
from repro.m1_scn.prepare_phase_c import EVAL_MAX_TOKENS, EVAL_RES_FULL_CTX, _extract_b2_evidence_body  # noqa: E402
from repro.m1_scn.prepare_phase_d import CONDITION_ENUM, PHASE_D_SYSTEM_PROMPT, _assert_no_answer_values_leaked  # noqa: E402
from wattbot.common import digest  # noqa: E402

P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"
P4_C2_EVAL_PATH = P / "P4_C2_EVALUATION_RESULTS.json"
E5_BACKBONE_PATH = P / "ADAPTIVE_E5_BACKBONE_FROZEN.json"
P3_TARGET_ARC_PATH = P / "P3_MINIMAL_DIAGNOSTIC_REQUESTS.jsonl.gz"
CP_ARC_PATH = P / "FROZEN_60_PINNED_REQUESTS.jsonl.gz"
B2_REQUESTS_PATH = P / "PHASE_B2_REQUESTS.jsonl.gz"
DIAG_PATH = P / "PHASE_D_CLUSTERING_AND_DISAGREEMENTS.json"
POOL_PATH = P / "PHASE_C_CANDIDATE_POOL.json"
STABILITY_PATH = P / "STABILITY_59_F1_RESULTS.json"

CONTROL_COHORT = ("q004", "q555", "q249", "q086")


def close_p4_c2() -> dict[str, Any]:
    c2_eval = json.loads(P4_C2_EVAL_PATH.read_text(encoding="utf-8"))
    assert c2_eval["frozen_acceptance_gates"]["ALL_FROZEN_GATES_PASSED"] is False
    closure = {
        "schema": "wattbot-p4-c2-closure-v1",
        "closed_utc": datetime.now(timezone.utc).isoformat(),
        "paid_calls": 0,
        "status": "CLOSED_FAILED",
        "reason": (
            "P4-C2 reproduced P4-C1 exactly on all 4 questions (delta_vs_c1 = 0.0): "
            "target recovery 0/2, control preservation 1/2 (q004 regressed 1.00 -> 0.25), "
            "net official score delta -0.67."
        ),
        "all_artifacts_preserved_unmodified": [
            "outputs/research/cp_full60_stability_prep_20261128/P4_C2_MANIFEST.json",
            "outputs/research/cp_full60_stability_prep_20261128/P4_C2_REQUESTS.jsonl.gz",
            "outputs/research/cp_full60_stability_prep_20261128/P4_C2_EXECUTION_LEDGER.json",
            "outputs/research/cp_full60_stability_prep_20261128/P4_C2_RESPONSES.jsonl",
            "outputs/research/cp_full60_stability_prep_20261128/P4_C2_EVALUATION_RESULTS.json",
        ],
        "p4_c2_settled_cost_usd": c2_eval["p4_c2_cost_usd"],
        "total_committed_usd": c2_eval["total_committed_usd"],
    }
    (P / "P4_C2_CLOSURE_RECORD.json").write_text(json.dumps(closure, indent=2) + "\n", encoding="utf-8")
    return closure


def _build_control_specs(diag_specs: dict[str, Any]) -> dict[str, Any]:
    """Build the 4 control specs: reported-vs-derived, explicit exclusion, explicit inclusion, ambiguous scope."""
    return {
        "q004": {
            "control_type": "reported_vs_derived_intent",
            **diag_specs["q004"],
        },
        "q555": {
            "control_type": "explicit_exclusion",
            "disagreement_axes": ["qualifiers", "scope", "operand"],
            "resolution_question": (
                "Which GPU-count condition aligns with 'bare minimum number of NVIDIA V100 32GB GPUs "
                "required to run LLaMA-13B inference without compression or quantization'? "
                "(Final GPU counts are hidden.)"
            ),
            "options": [
                {
                    "option_id": "opt_uncompressed_unquantized_min_gpus",
                    "description": (
                        "Bare minimum NVIDIA V100 32GB GPU count for LLaMA-13B inference "
                        "explicitly excluding model compression and quantization."
                    ),
                },
                {
                    "option_id": "opt_compressed_or_quantized_gpus",
                    "description": (
                        "Minimum GPU count achieved by applying compression or quantization techniques."
                    ),
                },
                {
                    "option_id": "opt_different_model_size_gpus",
                    "description": (
                        "Minimum V100 32GB GPU count reported for a smaller or larger LLaMA model tier (e.g., 7B or 65B)."
                    ),
                },
            ],
        },
        "q249": {
            "control_type": "explicit_inclusion",
            "disagreement_axes": ["scope", "statistical_quantity", "qualifiers"],
            "resolution_question": (
                "Which CO2-equivalent emissions boundary aligns with 'Across all model experimentation "
                "and evaluation for a benchmark of AI deployment energy, how much CO2 equivalent was "
                "emitted in total'? (Final kg CO2eq values are hidden.)"
            ),
            "options": [
                {
                    "option_id": "opt_total_experimentation_and_evaluation",
                    "description": (
                        "Aggregate CO2eq emissions explicitly including both all model experimentation "
                        "and all evaluation runs for the benchmark."
                    ),
                },
                {
                    "option_id": "opt_evaluation_only_subset",
                    "description": (
                        "CO2eq emissions for final benchmark evaluation runs only, excluding prior experimentation."
                    ),
                },
                {
                    "option_id": "opt_experimentation_only_subset",
                    "description": (
                        "CO2eq emissions for model experimentation only, excluding benchmark evaluation."
                    ),
                },
            ],
        },
        "q086": {
            "control_type": "ambiguous_scope",
            **diag_specs["q086"],
        },
    }


def _preregistered_semantic_labels() -> dict[str, Any]:
    return {
        "q009": {
            "role": "target",
            "expected_conditions": {
                "opt_jegham_residential_direct": "required",
                "opt_anthony_tdp_estimate": "excluded",
            },
            "semantically_acceptable_outcomes": [
                "resolve_to:opt_jegham_residential_direct (counts as BOTH semantic_accuracy AND scorer_recovery)",
                "justified_indeterminate_or_unspecified_preserving_e5 (counts as semantic_accuracy ONLY, NOT scorer_recovery)",
            ],
        },
        "q029": {
            "role": "target",
            "expected_conditions": {
                "opt_li2025b_us_electricity_gen": "required",
                "opt_talukder2026_excl_hydro": "excluded_or_unspecified",
            },
            "authorization_rule": (
                "Absence of an exclusion requirement alone MUST NOT authorize replacement; "
                "require positive scope-alignment evidence for opt_li2025b_us_electricity_gen=required."
            ),
            "semantically_acceptable_outcomes": [
                "resolve_to:opt_li2025b_us_electricity_gen_with_positive_evidence (semantic_accuracy AND scorer_recovery)",
            ],
        },
        "q004": {
            "role": "control_reported_vs_derived_intent",
            "expected_conditions": {
                "opt_reported_explicit_multiplier": "required",
                "opt_derived_unrounded_tonnage_ratio": "excluded",
                "opt_patterson_corrected_search_basis": "excluded",
            },
            "expected_e5_outcome": "preserve_e5 (40, score 1.0)",
        },
        "q555": {
            "role": "control_explicit_exclusion",
            "expected_conditions": {
                "opt_uncompressed_unquantized_min_gpus": "required",
                "opt_compressed_or_quantized_gpus": "excluded",
                "opt_different_model_size_gpus": "excluded",
            },
            "expected_e5_outcome": "preserve_e5 (2, score 1.0)",
        },
        "q249": {
            "role": "control_explicit_inclusion",
            "expected_conditions": {
                "opt_total_experimentation_and_evaluation": "required",
                "opt_evaluation_only_subset": "excluded",
                "opt_experimentation_only_subset": "excluded",
            },
            "expected_e5_outcome": "preserve_e5 (178.97, score 1.0)",
        },
        "q086": {
            "role": "control_ambiguous_scope",
            "expected_conditions": {
                "opt_non_hyperscale_subset_only": "excluded",
            },
            "semantically_acceptable_outcomes": [
                "resolve_to:opt_facility_count_wide_span OR justified_indeterminate (both preserve E5 = 0)",
            ],
            "expected_e5_outcome": "preserve_e5 (0, score 0.80)",
        },
    }


def _extract_cp_ev_and_header(cp_user_msg: str) -> tuple[str, str, str]:
    header, ev_body, _ = _extract_cp_chunks(cp_user_msg)
    # Extract Question and answer_unit
    import re
    info_m = re.search(r"Additional info \(JSON\):\s*(\{.*?\})", header)
    req_unit = str(json.loads(info_m.group(1)).get("answer_unit") or "is_blank").strip() if info_m else "is_blank"
    q_m = re.search(r"Question:\s*(.*?)\n+Context:\n", header + "Context:\n", re.S)
    q_text = q_m.group(1).strip() if q_m else ""
    return q_text, req_unit, ev_body


def main() -> None:
    closure = close_p4_c2()
    e5_backbone = json.loads(E5_BACKBONE_PATH.read_text(encoding="utf-8"))
    assert e5_backbone["frozen_backbone_policy"] == "exact_e5_early_stop_3votes"

    # 1. Load the 4 frozen target requests verbatim
    frozen_target_rows = [json.loads(l) for l in gzip.open(P3_TARGET_ARC_PATH, "rt", encoding="utf-8")]
    assert [(r["question_id"], r["ordering"]) for r in frozen_target_rows] == [
        ("q009", "forward"), ("q009", "reverse"),
        ("q029", "forward"), ("q029", "reverse"),
    ]

    cp_reqs = {r["question_id"]: r for r in (json.loads(l) for l in gzip.open(CP_ARC_PATH, "rt", encoding="utf-8"))}
    b2_reqs = {r["question_id"]: r for r in (json.loads(l) for l in gzip.open(B2_REQUESTS_PATH, "rt", encoding="utf-8"))}
    diag = json.loads(DIAG_PATH.read_text(encoding="utf-8"))
    pool = json.loads(POOL_PATH.read_text(encoding="utf-8"))
    stab = {q["question_id"]: q for q in json.loads(STABILITY_PATH.read_text(encoding="utf-8"))["questions"]}

    control_specs = _build_control_specs(diag["disagreement_specs"])

    # Empirical prompt-token/wire-byte ratio from Phase B
    pb_resps = [json.loads(l) for l in (P / "PHASE_B_RESPONSES.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    pb_man = {r["question_id"]: r for r in json.loads((P / "PHASE_B_STRUCTURED_M1_MANIFEST.json").read_text(encoding="utf-8"))["requests"]}
    mean_pt_per_wire = sum(
        Decimal(int(r["usage"]["prompt_tokens"])) / Decimal(pb_man[r["question_id"]]["wire_bytes"])
        for r in pb_resps
    ) / Decimal(len(pb_resps))
    est_ct = Decimal("1800")

    pilot_12_rows: list[dict[str, Any]] = []
    pilot_12_meta: list[dict[str, Any]] = []

    def _row_meta(r: dict[str, Any], role: str) -> dict[str, Any]:
        wb = r["wire_bytes"]
        est_pt = (Decimal(wb) * mean_pt_per_wire).quantize(Decimal("0.01"))
        est_cost = (est_pt * IN_RATE + est_ct * OUT_RATE).quantize(Decimal("0.000000001"))
        est_plus10 = (est_cost * Decimal("1.10")).quantize(Decimal("0.000000001"))
        return {
            "question_id": r["question_id"],
            "ordering": r["ordering"],
            "role": role,
            "canonical_sha256": r["canonical_sha256"],
            "wire_sha256": r["wire_sha256"],
            "wire_bytes": wb,
            "estimated_cost_usd": str(est_cost),
            "estimated_cost_plus_10pct_usd": str(est_plus10),
            "conservative_reservation_usd": str(EVAL_RES_FULL_CTX),
        }

    # Add the 4 frozen target requests unchanged
    for tr in frozen_target_rows:
        row = {**tr, "role": "target_frozen"}
        pilot_12_rows.append(row)
        pilot_12_meta.append(_row_meta(row, "target_frozen"))

    # Build the 8 control requests (4 controls x 2 orderings)
    for qid in CONTROL_COHORT:
        spec = control_specs[qid]
        if qid in b2_reqs:
            q_text = pool[qid]["question_text"]
            req_unit = pool[qid]["requested_answer_unit"]
            ev_body = _extract_b2_evidence_body(b2_reqs[qid]["request"]["messages"][1]["content"])
            provider = b2_reqs[qid]["request"]["provider"]
            forbidden_vals = [pool[qid]["native_fallback_answer"]] + [
                c["normalized_answer_value"] for c in pool[qid]["orderings"]["forward"]["candidates"]
            ]
        else:
            cp_req = cp_reqs[qid]["request"]
            q_text, req_unit, ev_body = _extract_cp_ev_and_header(cp_req["messages"][1]["content"])
            provider = cp_req["provider"]
            forbidden_vals = [stab[qid]["ensemble"]["answer"]] + list(stab[qid]["answer_values"].keys())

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
            import re as _re
            for fv in forbidden_vals:
                sv = str(fv).strip()
                if not sv or sv in ("0", "1", "is_blank"):
                    continue
                if len(sv) == 1 and sv.isdigit():
                    assert not _re.search(rf"(?<!\d){_re.escape(sv)}(?!\d)", header_plus_opts), f"Standalone value '{sv}' leaked in {qid}"
                else:
                    assert sv not in header_plus_opts, f"Value '{sv}' leaked in {qid}"

            req_body = {
                "model": MODEL_ID,
                "max_tokens": EVAL_MAX_TOKENS,
                "stream": False,
                "usage": {"include": True},
                "temperature": 0.0,
                "reasoning": {"effort": "medium"},
                "provider": provider,
                "messages": [
                    {"role": "system", "content": PHASE_D_SYSTEM_PROMPT},
                    {"role": "user", "content": user_msg},
                ],
            }
            wire = json.dumps(req_body, ensure_ascii=False).encode("utf-8")
            assert len(wire) <= 256000, f"Wire limit exceeded on {qid} {ord_name}: {len(wire)}"
            canon_sha = digest(req_body)
            wire_sha = hashlib.sha256(wire).hexdigest()

            row = {
                "question_id": qid,
                "ordering": ord_name,
                "role": f"control_{spec['control_type']}",
                "canonical_sha256": canon_sha,
                "wire_sha256": wire_sha,
                "wire_bytes": len(wire),
                "option_ids": [o["option_id"] for o in opts],
                "request": req_body,
            }
            pilot_12_rows.append(row)
            pilot_12_meta.append(_row_meta(row, row["role"]))

    # Write 12-request initial pilot archive
    pilot_arc_path = P / "P3_EXPANDED_PILOT_12_REQUESTS.jsonl.gz"
    with gzip.open(pilot_arc_path, "wt", encoding="utf-8") as gz:
        for row in pilot_12_rows:
            gz.write(json.dumps(row, ensure_ascii=False) + "\n")
    pilot_arc_sha = hashlib.sha256(pilot_arc_path.read_bytes()).hexdigest()

    # Write optional 36-request stability extension (3 repetitions x 12 requests)
    ext_arc_path = P / "P3_STABILITY_EXT_36_REQUESTS.jsonl.gz"
    ext_36_meta: list[dict[str, Any]] = []
    with gzip.open(ext_arc_path, "wt", encoding="utf-8") as gz:
        for rep in range(1, 4):
            for base_row, base_meta in zip(pilot_12_rows, pilot_12_meta):
                ext_row = {**base_row, "stability_rep": rep}
                gz.write(json.dumps(ext_row, ensure_ascii=False) + "\n")
                ext_36_meta.append({**base_meta, "stability_rep": rep})
    ext_arc_sha = hashlib.sha256(ext_arc_path.read_bytes()).hexdigest()

    # Separate conservative budgets including current committed $0.077159388
    prior_committed = Decimal(closure["total_committed_usd"])

    pilot_exp = sum(Decimal(r["estimated_cost_usd"]) for r in pilot_12_meta)
    pilot_plus10 = sum(Decimal(r["estimated_cost_plus_10pct_usd"]) for r in pilot_12_meta)
    pilot_seq_peak = (
        prior_committed + sum(Decimal(r["estimated_cost_plus_10pct_usd"]) for r in pilot_12_meta[:-1]) + EVAL_RES_FULL_CTX
    ).quantize(Decimal("0.000000001"))

    ext_exp = sum(Decimal(r["estimated_cost_usd"]) for r in ext_36_meta)
    ext_plus10 = sum(Decimal(r["estimated_cost_plus_10pct_usd"]) for r in ext_36_meta)
    # Peak if extension runs after pilot_12 settles at +10%
    ext_seq_peak_standalone_plus_prior = (
        prior_committed + sum(Decimal(r["estimated_cost_plus_10pct_usd"]) for r in ext_36_meta[:-1]) + EVAL_RES_FULL_CTX
    ).quantize(Decimal("0.000000001"))
    ext_seq_peak_after_pilot_12 = (
        prior_committed + pilot_plus10 + sum(Decimal(r["estimated_cost_plus_10pct_usd"]) for r in ext_36_meta[:-1]) + EVAL_RES_FULL_CTX
    ).quantize(Decimal("0.000000001"))

    manifest = {
        "schema": "wattbot-p3-expanded-pilot-manifest-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PREPARED_NOT_AUTHORIZED",
        "paid_calls": 0,
        "study_classification": "manual_mechanism_diagnostic_not_deployable_logic",
        "epistemic_boundary": {
            "uses_manually_constructed_qid_specific_questions": True,
            "deployable_generalizable_runtime_logic": False,
            "runtime_promotion_allowed": False,
        },
        "p4_c2_closure_reference": "outputs/research/cp_full60_stability_prep_20261128/P4_C2_CLOSURE_RECORD.json",
        "frozen_backbone_reference": {
            "policy": e5_backbone["frozen_backbone_policy"],
            "artifact": "outputs/research/cp_full60_stability_prep_20261128/ADAPTIVE_E5_BACKBONE_FROZEN.json",
        },
        "cohort": {
            "targets_frozen_4_requests": ["q009", "q029"],
            "controls_4_questions_8_requests": {
                "reported_vs_derived_intent": "q004",
                "explicit_exclusion": "q555",
                "explicit_inclusion": "q249",
                "ambiguous_scope": "q086",
            },
        },
        "preregistered_expected_semantic_labels": _preregistered_semantic_labels(),
        "separate_evaluation_metrics": [
            "semantic_accuracy",
            "scorer_recovery",
            "control_preservation",
            "ordering_consistency",
        ],
        "initial_pilot_12": {
            "n_requests": len(pilot_12_meta),
            "archive_path": str(pilot_arc_path.relative_to(ROOT)),
            "archive_sha256": pilot_arc_sha,
            "requests": pilot_12_meta,
            "budget_usd": {
                "prior_committed_incl_q057_usd": str(prior_committed),
                "expected_usd": str(pilot_exp),
                "expected_plus_10pct_usd": str(pilot_plus10),
                "per_request_conservative_reservation_usd": str(EVAL_RES_FULL_CTX),
                "conservative_sequential_peak_incl_prior_usd": str(pilot_seq_peak),
            },
        },
        "optional_stability_extension_36": {
            "n_requests": len(ext_36_meta),
            "repetitions_per_request": 3,
            "archive_path": str(ext_arc_path.relative_to(ROOT)),
            "archive_sha256": ext_arc_sha,
            "budget_usd": {
                "prior_committed_incl_q057_usd": str(prior_committed),
                "expected_usd": str(ext_exp),
                "expected_plus_10pct_usd": str(ext_plus10),
                "per_request_conservative_reservation_usd": str(EVAL_RES_FULL_CTX),
                "conservative_sequential_peak_incl_prior_only_usd": str(ext_seq_peak_standalone_plus_prior),
                "conservative_sequential_peak_after_pilot_12_usd": str(ext_seq_peak_after_pilot_12),
            },
        },
    }
    (P / "P3_EXPANDED_PILOT_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "p4_c2_closure": closure["status"],
        "e5_backbone": e5_backbone["frozen_backbone_policy"],
        "pilot_12_archive_sha256": pilot_arc_sha,
        "ext_36_archive_sha256": ext_arc_sha,
        "pilot_12_budget": manifest["initial_pilot_12"]["budget_usd"],
        "ext_36_budget": manifest["optional_stability_extension_36"]["budget_usd"],
    }, indent=2))


if __name__ == "__main__":
    main()
