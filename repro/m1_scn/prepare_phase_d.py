"""Prepare Phase D: Focused Disagreement-Resolution Experiment (0 paid calls).

Produces (all under outputs/research/cp_full60_stability_prep_20261128/):
1. PHASE_D_CLUSTERING_AND_DISAGREEMENTS.json
   - Numerical clustering stress-test across saved candidates (including q004, q052, q183, q137, q156, q009, q029)
   - Structured disagreement inventory across operands, statistical quantities, benchmarks, scope, qualifiers, and reported-vs-derived intent
2. PHASE_D_RESOLUTION_REQUESTS.jsonl.gz
   - 8 frozen focused resolution requests (q009, q029, q004, q086 x 2 option orderings)
   - Final answer values are strictly hidden from prompts
   - Distinguishes required, excluded, unspecified, and indeterminate conditions
3. PHASE_D_MANIFEST.json
   - Frozen acceptance gates, rubric SHA-256, and SEPARATE budgets for:
     * Track A: 5 remaining B2 controls (q134, q149, q150, q156, q221) — PREPARED_NOT_RUN
     * Track B: Phase D resolution pilot (8 requests) — PREPARED_NOT_AUTHORIZED
"""
from __future__ import annotations

import gzip
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from repro.m1_scn.prepare_phase_b2 import IN_RATE, MODEL_ID, OUT_RATE, RES_B2  # noqa: E402
from repro.m1_scn.prepare_phase_c import EVAL_MAX_TOKENS, EVAL_RES_FULL_CTX, _extract_b2_evidence_body  # noqa: E402
from wattbot.common import digest  # noqa: E402

P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"
STABILITY_PATH = P / "STABILITY_59_F1_RESULTS.json"
POOL_PATH = P / "PHASE_C_CANDIDATE_POOL.json"
PHASE_C_MANIFEST_PATH = P / "PHASE_C_MANIFEST.json"
B2_REQUESTS_PATH = P / "PHASE_B2_REQUESTS.jsonl.gz"
B2_CONTROLS_5Q_PATH = P / "PHASE_B2_CONTROLS_5Q_REQUESTS.jsonl.gz"

PILOT_COHORT = ("q009", "q029", "q004", "q086")
CONDITION_ENUM = ("required", "excluded", "unspecified", "indeterminate")

PHASE_D_SYSTEM_PROMPT = (
    "You are a scientific disagreement-resolution analyst. You will receive a question, "
    "requested answer_unit, source-tagged evidence ([ref_id=...]), and focused resolution questions "
    "about competing methodological conditions (operands, statistical quantities, benchmarks, scope, "
    "qualifiers, or reported-versus-derived intent). Final answer values are intentionally hidden. "
    "For EACH resolution item, classify EACH option strictly into one of: "
    '"required" (the question requires this condition), '
    '"excluded" (the question or context excludes this condition), '
    '"unspecified" (the question leaves this condition open), or '
    '"indeterminate" (the evidence is insufficient to decide). '
    "If the disagreement is purely numerical precision/rounding of the same underlying quantity or "
    "if no option is clearly required over the others, mark it indeterminate or unspecified so the "
    "existing baseline answer is preserved. "
    "Return STRICT JSON only with keys: "
    '"disagreement_type" (string), '
    '"is_material_disagreement" (boolean), '
    '"option_classifications" (object mapping option_id to {"condition": "required|excluded|unspecified|indeterminate", "evidence_refs": [string], "rationale": string}), '
    '"resolved_option_id" (string or null; null unless exactly one option is "required"), '
    '"confidence" (number between 0.0 and 1.0), and '
    '"preservation_recommendation" ("preserve_e5" or "resolve_to_option").'
)


def _parse_numeric_points(val: str) -> list[float]:
    s = str(val).strip()
    if not s or s == "is_blank":
        return []
    nums = re.findall(r"-?\d+(?:\.\d+)?", s)
    return [float(x) for x in nums]


def stress_test_numerical_clustering(
    stab: dict[str, Any],
    pool: dict[str, Any],
) -> dict[str, Any]:
    """Stress-test relative-tolerance numerical clustering on saved candidates."""
    tolerances = (0.005, 0.01, 0.02, 0.05)
    target_qids = ("q004", "q052", "q183", "q137", "q156", "q009", "q029")
    cases: dict[str, Any] = {}

    for qid in target_qids:
        st = stab[qid]
        items: list[dict[str, Any]] = []
        if qid in pool:
            prov_map = {p["content_hash"]: p for p in pool[qid]["hidden_provenance_offline_only"]}
            fwd = pool[qid]["orderings"]["forward"]
            for c in fwd["candidates"]:
                h = fwd["candidate_id_to_content_hash"][c["candidate_id"]]
                p = prov_map[h]
                pts = _parse_numeric_points(c["normalized_answer_value"])
                items.append({
                    "label": f"{p['origin']}:{p.get('source_local_id') or c['candidate_id']}",
                    "raw_value": c["normalized_answer_value"],
                    "numeric_points": pts,
                    "intent": c["reported_vs_derived_intent"],
                    "refs": c["cited_source_ids"],
                })
        else:
            seen = set()
            for s in st["samples"]:
                v = str(s["parsed"]["answer_value"])
                if v in seen:
                    continue
                seen.add(v)
                items.append({
                    "label": f"native_sample:{v}",
                    "raw_value": v,
                    "numeric_points": _parse_numeric_points(v),
                    "intent": "Single-pass native sample",
                    "refs": s["parsed"]["ref_id"],
                    "scorer_correct": bool(s["correct"]),
                })

        # Pairwise relative distance on scalar values
        scalar_items = [x for x in items if len(x["numeric_points"]) == 1]
        pairwise = []
        for i in range(len(scalar_items)):
            for j in range(i + 1, len(scalar_items)):
                a, b = scalar_items[i], scalar_items[j]
                va, vb = a["numeric_points"][0], b["numeric_points"][0]
                rel_diff = abs(va - vb) / max(abs(va), abs(vb), 1e-12)
                pairwise.append({
                    "a": a["raw_value"],
                    "b": b["raw_value"],
                    "rel_diff": round(rel_diff, 6),
                    "merged_at_tols": {str(t): rel_diff <= t for t in tolerances},
                })

        cases[qid] = {
            "e5_answer": st["ensemble"]["answer"],
            "e5_score": st["ensemble"]["score"],
            "distinct_candidates": len(items),
            "items": items,
            "pairwise_scalar_distances": pairwise,
        }

    return {
        "tolerances_tested": list(tolerances),
        "finding": (
            "Numerical proximity does NOT imply semantic or scorer equivalence: "
            "q004 (40 vs 40.1056, rel_diff=0.00263), q052 (2.9 vs 2.907, rel_diff=0.00241), "
            "and q183 (2.907 vs 2.9, rel_diff=0.00241) all collapse under >=0.5% clustering "
            "even though each pair has opposite scorer outcomes (1.0 vs 0.25). "
            "Precision alternatives must never be merged or rewritten."
        ),
        "cases": cases,
    }


def build_disagreement_specs(pool: dict[str, Any]) -> dict[str, Any]:
    """Construct value-hidden focused disagreement-resolution specs from saved candidates."""
    # Map each option_id to candidate_content_hashes (offline only; never sent in prompt)
    def _find_hashes(qid: str, predicate) -> list[str]:
        prov_map = {p["content_hash"]: p for p in pool[qid]["hidden_provenance_offline_only"]}
        fwd = pool[qid]["orderings"]["forward"]
        out = []
        for c in fwd["candidates"]:
            h = fwd["candidate_id_to_content_hash"][c["candidate_id"]]
            p = prov_map[h]
            if predicate(c, p):
                out.append(h)
        return out

    specs: dict[str, Any] = {
        "q009": {
            "disagreement_axes": ["benchmark", "scope", "statistical_quantity", "operand"],
            "resolution_question": (
                "Which U.S. household annual electricity benchmark and GPT-3 training energy "
                "source-scope best align with the question 'Training GPT-3 consumes how many "
                "U.S. household-years of electricity?' (Note: final numerical ratios are hidden.)"
            ),
            "preserve_e5_if_unresolved": True,
            "options": [
                {
                    "option_id": "opt_jegham_residential_direct",
                    "description": (
                        "Denominator: direct annual electricity consumption of a U.S. residential "
                        "household sample (35,000 U.S. households in jegham2025). "
                        "Numerator: reported GPT-3 175B training electricity (patterson2021/abera2026/chen2025grid)."
                    ),
                    "linked_candidate_hashes_offline_only": _find_hashes(
                        "q009", lambda c, p: "jegham2025" in c["cited_source_ids"]
                    ),
                },
                {
                    "option_id": "opt_wpf_single_family_range",
                    "description": (
                        "Denominator: broad typical range for U.S. single-family homes "
                        "(wpf2026 range). Numerator: reported GPT-3 175B training electricity."
                    ),
                    "linked_candidate_hashes_offline_only": _find_hashes(
                        "q009",
                        lambda c, p: "wpf2026" in c["cited_source_ids"] and "anthony2020" not in c["cited_source_ids"],
                    ),
                },
                {
                    "option_id": "opt_shehabi_sector_macro",
                    "description": (
                        "Denominator: implied household equivalent from a U.S. data-center sector "
                        "macro comparison (shehabi2024 aggregate TWh vs millions of homes). "
                        "Numerator: reported GPT-3 175B training electricity."
                    ),
                    "linked_candidate_hashes_offline_only": _find_hashes(
                        "q009", lambda c, p: "shehabi2024" in c["cited_source_ids"]
                    ),
                },
                {
                    "option_id": "opt_anthony_tdp_estimate",
                    "description": (
                        "Numerator: TDP/PUE hardware-power estimation for GPT-3 (anthony2020) "
                        "instead of Microsoft-reported training consumption."
                    ),
                    "linked_candidate_hashes_offline_only": _find_hashes(
                        "q009", lambda c, p: "anthony2020" in c["cited_source_ids"]
                    ),
                },
            ],
        },
        "q029": {
            "disagreement_axes": ["operand", "scope", "qualifiers"],
            "resolution_question": (
                "Which U.S. electricity water-consumption intensity scope aligns with "
                "'the reported per-kWh water consumed generating U.S. electricity' when compared "
                "against Amazon's reported on-site AWS WUE? (Final multiplier values are hidden.)"
            ),
            "preserve_e5_if_unresolved": True,
            "options": [
                {
                    "option_id": "opt_li2025b_us_electricity_gen",
                    "description": (
                        "li2025b reported per-kWh off-site water consumption for U.S. electricity "
                        "generation (direct national electricity-generation water consumption intensity)."
                    ),
                    "linked_candidate_hashes_offline_only": _find_hashes(
                        "q029", lambda c, p: "li2025b" in c["cited_source_ids"]
                    ),
                },
                {
                    "option_id": "opt_talukder2026_excl_hydro",
                    "description": (
                        "talukder2026 U.S. power-plant water consumption intensity excluding "
                        "hydroelectricity."
                    ),
                    "linked_candidate_hashes_offline_only": _find_hashes(
                        "q029", lambda c, p: "talukder2026" in c["cited_source_ids"]
                    ),
                },
                {
                    "option_id": "opt_shehabi2024_source_water",
                    "description": (
                        "shehabi2024 indirect/source electricity water-intensity figure."
                    ),
                    "linked_candidate_hashes_offline_only": _find_hashes(
                        "q029", lambda c, p: "shehabi2024" in c["cited_source_ids"]
                    ),
                },
            ],
        },
        "q004": {
            "disagreement_axes": ["reported_vs_derived_intent", "operand"],
            "resolution_question": (
                "Does the question ask for the explicitly reported multiplier in luccioni2025c, "
                "an unrounded arithmetic recomputation from raw CO2e tonnage, or a ratio against "
                "a different paper's corrected search emissions? (Final values are hidden.)"
            ),
            "preserve_e5_if_unresolved": True,
            "options": [
                {
                    "option_id": "opt_reported_explicit_multiplier",
                    "description": (
                        "Use the multiplier explicitly reported in luccioni2025c comparing Meta's "
                        "reported Llama 3 family emissions against the basis of the 2019 'five cars' estimate."
                    ),
                    "linked_candidate_hashes_offline_only": _find_hashes(
                        "q004", lambda c, p: p["origin"] == "native_ensemble"
                    ),
                },
                {
                    "option_id": "opt_derived_unrounded_tonnage_ratio",
                    "description": (
                        "Recompute an unrounded floating-point ratio from raw CO2e tonnage figures "
                        "instead of using the explicitly reported multiplier."
                    ),
                    "linked_candidate_hashes_offline_only": _find_hashes(
                        "q004",
                        lambda c, p: p["origin"] == "phase_b2_calc" and "patterson2021" not in c["cited_source_ids"],
                    ),
                },
                {
                    "option_id": "opt_patterson_corrected_search_basis",
                    "description": (
                        "Use patterson2021's later corrected NAS search emissions as the denominator "
                        "instead of the 2019 'five cars' basis."
                    ),
                    "linked_candidate_hashes_offline_only": _find_hashes(
                        "q004", lambda c, p: "patterson2021" in c["cited_source_ids"]
                    ),
                },
            ],
        },
        "q086": {
            "disagreement_axes": ["qualifiers", "scope", "statistical_quantity"],
            "resolution_question": (
                "How should the quantifier 'most data centers' and 'roughly comparable amounts of power' "
                "be evaluated against the cited facility capacity and electricity-use evidence? "
                "(Final True/False labels are hidden.)"
            ),
            "preserve_e5_if_unresolved": True,
            "options": [
                {
                    "option_id": "opt_facility_count_wide_span",
                    "description": (
                        "Evaluate across data center facilities by count using reported capacity/power "
                        "spans from small facilities up to hyperscale facilities."
                    ),
                    "linked_candidate_hashes_offline_only": _find_hashes(
                        "q086",
                        lambda c, p: p["origin"].startswith("native") or p.get("source_local_id") == "q1_false_wide_power_range",
                    ),
                },
                {
                    "option_id": "opt_non_hyperscale_subset_only",
                    "description": (
                        "Restrict 'most data centers' to non-hyperscale facilities and treat broad "
                        "order-of-magnitude mean/median similarity as comparable."
                    ),
                    "linked_candidate_hashes_offline_only": _find_hashes(
                        "q086", lambda c, p: p.get("source_local_id") == "q3_partially_true_within_category"
                    ),
                },
                {
                    "option_id": "opt_indeterminate_missing_full_dist",
                    "description": (
                        "Treat the evidence as insufficient because a complete facility-level power "
                        "distribution table is not provided."
                    ),
                    "linked_candidate_hashes_offline_only": _find_hashes(
                        "q086", lambda c, p: p.get("source_local_id") == "q2_indeterminate_distribution_missing"
                    ),
                },
            ],
        },
    }
    return specs


def _assert_no_answer_values_leaked(prompt_text: str, forbidden_values: list[str], qid: str) -> None:
    for val in forbidden_values:
        v = str(val).strip()
        if not v or v in ("0", "1", "is_blank"):
            continue
        assert v not in prompt_text, f"Final answer value '{v}' leaked into Phase D prompt for {qid}"


def main() -> None:
    stab = {q["question_id"]: q for q in json.loads(STABILITY_PATH.read_text(encoding="utf-8"))["questions"]}
    pool = json.loads(POOL_PATH.read_text(encoding="utf-8"))
    b2_reqs = {r["question_id"]: r for r in (json.loads(l) for l in gzip.open(B2_REQUESTS_PATH, "rt", encoding="utf-8"))}
    pc_man = json.loads(PHASE_C_MANIFEST_PATH.read_text(encoding="utf-8"))

    # Empirical prompt-token/wire-byte ratio from Phase B
    pb_resps = [json.loads(l) for l in (P / "PHASE_B_RESPONSES.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    pb_man = {r["question_id"]: r for r in json.loads((P / "PHASE_B_STRUCTURED_M1_MANIFEST.json").read_text(encoding="utf-8"))["requests"]}
    mean_pt_per_wire = sum(
        Decimal(int(r["usage"]["prompt_tokens"])) / Decimal(pb_man[r["question_id"]]["wire_bytes"])
        for r in pb_resps
    ) / Decimal(len(pb_resps))

    # 1. Clustering stress test & disagreement inventory
    clustering = stress_test_numerical_clustering(stab, pool)
    disagreements = build_disagreement_specs(pool)
    diag_out = {
        "schema": "wattbot-phase-d-clustering-and-disagreements-v1",
        "paid_calls": 0,
        "clustering_stress_test": clustering,
        "disagreement_specs": disagreements,
        "precision_only_native_diagnostics": {
            "q052": {"e5": "2.907", "alt": "2.9", "rel_diff": 0.002408, "action": "do_not_cluster_or_rewrite"},
            "q183": {"e5": "2.907", "alt": "2.9", "rel_diff": 0.002408, "action": "do_not_cluster_or_rewrite"},
        },
    }
    diag_path = P / "PHASE_D_CLUSTERING_AND_DISAGREEMENTS.json"
    diag_path.write_text(json.dumps(diag_out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # 2. Prepare 8 Phase D resolution requests (4 pilot Qs x 2 option orderings)
    arc_path = P / "PHASE_D_RESOLUTION_REQUESTS.jsonl.gz"
    req_rows = []
    with gzip.open(arc_path, "wt", encoding="utf-8") as gz:
        for qid in PILOT_COHORT:
            q_text = pool[qid]["question_text"]
            req_unit = pool[qid]["requested_answer_unit"]
            ev_body = _extract_b2_evidence_body(b2_reqs[qid]["request"]["messages"][1]["content"])
            spec = disagreements[qid]
            # Collect forbidden answer values to verify zero leakage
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
                # Ensure resolution prompt header + options do not leak final answer values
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
                est_ct = Decimal("1800")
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
    controls_5q_sha = hashlib.sha256(B2_CONTROLS_5Q_PATH.read_bytes()).hexdigest()
    controls_5q_meta = pc_man["remaining_5q_b2_prepared_not_run"]
    assert controls_5q_meta["request_archive_sha256"] == controls_5q_sha

    phase_d_exp = sum(Decimal(r["estimated_cost_usd"]) for r in req_rows)
    phase_d_plus10 = sum(Decimal(r["estimated_cost_plus_10pct_usd"]) for r in req_rows)
    phase_d_peak = (phase_d_plus10 + EVAL_RES_FULL_CTX).quantize(Decimal("0.000000001"))

    controls_exp = Decimal(controls_5q_meta["expected_cost_usd"])
    controls_plus10 = Decimal(controls_5q_meta["expected_cost_plus_10pct_usd"])
    controls_peak = (Decimal("4") * (controls_plus10 / Decimal("5")) + RES_B2).quantize(Decimal("0.000000001"))

    manifest = {
        "schema": "wattbot-phase-d-manifest-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PREPARED_NOT_AUTHORIZED",
        "paid_calls": 0,
        "rubric": {
            "rubric_sha256": hashlib.sha256(PHASE_D_SYSTEM_PROMPT.encode("utf-8")).hexdigest(),
            "system_prompt": PHASE_D_SYSTEM_PROMPT,
            "condition_enum": list(CONDITION_ENUM),
            "final_answer_values_hidden": True,
            "gold_offline_only": True,
        },
        "frozen_acceptance_gates": {
            "require_both_orderings_agree_on_resolved_option_id": True,
            "min_confidence_both_orderings": 0.75,
            "preserve_e5_on_unspecified_or_indeterminate": True,
            "preserve_e5_on_precision_only_disagreements": ["q004", "q052", "q183"],
            "pilot_gates": {
                "target_recovery_min_k_of_n": "1/2",
                "control_preservation_required_k_of_n": "2/2",
                "net_official_score_delta_gt_zero": True,
            },
        },
        "track_a_5q_b2_controls_separate_budget": {
            "status": "PREPARED_NOT_RUN",
            "questions": controls_5q_meta["questions"],
            "request_archive_path": controls_5q_meta["request_archive_path"],
            "request_archive_sha256": controls_5q_sha,
            "expected_cost_usd": str(controls_exp),
            "expected_cost_plus_10pct_usd": str(controls_plus10),
            "per_request_conservative_reservation_usd": str(RES_B2),
            "estimated_sequential_peak_usd": str(controls_peak),
        },
        "track_b_phase_d_resolution_pilot_separate_budget": {
            "status": "PREPARED_NOT_AUTHORIZED",
            "cohort": {"targets": ["q009", "q029"], "controls": ["q004", "q086"]},
            "request_archive_path": str(arc_path.relative_to(ROOT)),
            "request_archive_sha256": arc_sha,
            "expected_cost_usd": str(phase_d_exp),
            "expected_cost_plus_10pct_usd": str(phase_d_plus10),
            "per_request_conservative_reservation_usd": str(EVAL_RES_FULL_CTX),
            "estimated_sequential_peak_usd": str(phase_d_peak),
            "requests": req_rows,
        },
        "clustering_and_disagreements_path": str(diag_path.relative_to(ROOT)),
        "clustering_and_disagreements_sha256": hashlib.sha256(diag_path.read_bytes()).hexdigest(),
    }

    man_path = P / "PHASE_D_MANIFEST.json"
    man_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": manifest["status"],
        "rubric_sha256": manifest["rubric"]["rubric_sha256"],
        "resolution_archive_sha256": arc_sha,
        "track_a_5q_b2_plus10_usd": str(controls_plus10),
        "track_a_5q_b2_seq_peak_usd": str(controls_peak),
        "track_b_phase_d_plus10_usd": str(phase_d_plus10),
        "track_b_phase_d_seq_peak_usd": str(phase_d_peak),
    }, indent=2))


if __name__ == "__main__":
    main()
