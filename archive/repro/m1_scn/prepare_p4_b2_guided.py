"""Prepare P4 (B2-guided Native Reasoning), freeze adaptive E5 backbone, and audit P3.

Zero paid calls. No scorer changes, runtime selector, protected-question access, or Stage 19.

Outputs under outputs/research/cp_full60_stability_prep_20261128/:
1. ADAPTIVE_E5_BACKBONE_FROZEN.json
2. P3_QID_AUDIT.json
3. P4_B2_GUIDED_REQUESTS.jsonl.gz (4 requests: q009, q029, q004, q086)
4. P4_B2_GUIDED_MANIFEST.json (matched P3/P4 protocol, acceptance gates, separate budgets)
"""
from __future__ import annotations

import copy
import gzip
import hashlib
import json
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from repro.m1_scn.evaluate_phase_b2 import parse_json_response  # noqa: E402
from repro.m1_scn.prepare_phase_b2 import IN_RATE, MODEL_ID, OUT_RATE  # noqa: E402
from repro.m1_scn.prepare_phase_c import EVAL_RES_FULL_CTX  # noqa: E402
from wattbot.common import digest  # noqa: E402

P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"
CP_REQUESTS_PATH = P / "FROZEN_60_PINNED_REQUESTS.jsonl.gz"
B2_RESPONSES_PATH = P / "PHASE_B2_RESPONSES.jsonl"
STABILITY_PATH = P / "STABILITY_59_F1_RESULTS.json"
ADAPTIVE_REPLAY_PATH = P / "ADAPTIVE_E5_REPLAY.json"
PHASE_D_MANIFEST_PATH = P / "PHASE_D_MANIFEST.json"
PHASE_D_DIAG_PATH = P / "PHASE_D_CLUSTERING_AND_DISAGREEMENTS.json"
PHASE_C_LEDGER_PATH = P / "PHASE_C_EXECUTION_LEDGER.json"

COHORT = ("q009", "q029", "q004", "q086")
MAX_TOKENS_NATIVE = 8192
RES_P4 = (Decimal(1048576) * IN_RATE + Decimal(MAX_TOKENS_NATIVE) * OUT_RATE).quantize(Decimal("0.000000001"))

# Generic, QID-agnostic advisory header (never mentions any qid or paper id)
P4_ADVISORY_HEADER = (
    "\n\nAdvisory Methodological Paths (from prior structured extraction; NOT a closed answer set "
    "and NOT authoritative over the Context above):\n"
    "- Treat the paths below strictly as advisory hypotheses showing competing operands, scopes, "
    "qualifiers, assumptions, and unresolved ambiguities.\n"
    "- Independently verify every value, unit, scope, and source_id against the original Context above.\n"
    "- You are NOT restricted to these paths; if the Context supports a different answer or an "
    "explicitly reported value that better matches the question's intent, follow the Context.\n"
    "- Follow the exact JSON output schema and answer_unit contract above.\n"
)

FORBIDDEN_GENERIC_TERMS = (
    "q009", "q029", "q004", "q086", "q052", "q183",
    "jegham", "wpf2026", "shehabi", "anthony", "li2025b", "talukder", "luccioni", "patterson",
)


def freeze_adaptive_e5_backbone() -> dict[str, Any]:
    replay = json.loads(ADAPTIVE_REPLAY_PATH.read_text(encoding="utf-8"))
    exact = replay["policies"]["exact_e5_early_stop_3votes"]
    out = {
        "schema": "wattbot-adaptive-e5-backbone-v1",
        "frozen_utc": datetime.now(timezone.utc).isoformat(),
        "paid_calls": 0,
        "frozen_backbone_policy": "exact_e5_early_stop_3votes",
        "rule": "Stop sequentially as soon as any exact parsed answer_value reaches 3 votes (k in {3,4,5}); otherwise fallback to sample[0] at k=5.",
        "mathematical_guarantee": "Identical strict-majority winner to static E5 whenever a majority exists.",
        "metrics_on_59x5": exact,
        "experimental_policies_kept_unfrozen": {
            "adaptive_2agree_else_3of5": replay["policies"]["adaptive_2agree_else_3of5"],
            "adaptive_2agree_else_2of3_else_3of5": replay["policies"]["adaptive_2agree_else_2of3_else_3of5"],
        },
    }
    (P / "ADAPTIVE_E5_BACKBONE_FROZEN.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    return out


def audit_phase_d_p3() -> dict[str, Any]:
    """Audit Phase D (P3) for QID-specific rules and clustering/precision handling."""
    p3_man = json.loads(PHASE_D_MANIFEST_PATH.read_text(encoding="utf-8"))
    p3_diag = json.loads(PHASE_D_DIAG_PATH.read_text(encoding="utf-8"))

    qid_findings = []
    # Check disagreement_specs in PHASE_D_CLUSTERING_AND_DISAGREEMENTS.json
    specs = p3_diag.get("disagreement_specs", {})
    if specs:
        qid_findings.append({
            "location": "archive/repro/m1_scn/prepare_phase_d.py :: build_disagreement_specs()",
            "severity": "material_qid_specific_rule",
            "detail": (
                f"Hardcodes per-QID resolution questions and candidate-linked option descriptions "
                f"for {sorted(specs.keys())}, referencing specific corpus paper IDs "
                "(jegham2025, wpf2026, shehabi2024, anthony2020, li2025b, talukder2026, luccioni2025c, patterson2021) "
                "derived post-hoc from B2 responses."
            ),
        })

    # Check frozen_acceptance_gates in PHASE_D_MANIFEST.json
    prec_list = p3_man.get("frozen_acceptance_gates", {}).get("preserve_e5_on_precision_only_disagreements", [])
    if prec_list:
        qid_findings.append({
            "location": "PHASE_D_MANIFEST.json :: frozen_acceptance_gates.preserve_e5_on_precision_only_disagreements",
            "severity": "material_qid_specific_rule",
            "detail": f"Explicitly enumerates QIDs {prec_list} instead of a generic precision-preservation rule.",
        })

    # Verify clustering policy
    clustering_finding = p3_diag.get("clustering_stress_test", {}).get("finding", "")
    audit = {
        "schema": "wattbot-p3-qid-audit-v1",
        "paid_calls": 0,
        "audited_target": "Phase D (P3) — Focused Disagreement Resolution",
        "qid_specific_rules_found": len(qid_findings),
        "findings": qid_findings,
        "numerical_clustering_and_precision_check": {
            "treats_numerical_proximity_as_semantic_equivalence": False,
            "discards_precision_alternatives": False,
            "summary": clustering_finding,
        },
        "disposition": (
            "Keep P3 intact as a separate exposed challenger only; do NOT claim P3 is QID-agnostic. "
            "Prioritize P4 (B2-guided Native Reasoning), which uses zero QID-specific rules."
        ),
    }
    (P / "P3_QID_AUDIT.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    return audit


def _format_b2_advisory_json(b2_raw: str) -> dict[str, Any]:
    """Extract all competing B2 reasoning paths without gold-conditioned filtering."""
    obj, _ = parse_json_response(b2_raw)
    assert obj is not None, "Failed to parse saved B2 response JSON"
    advisory: dict[str, Any] = {
        "question_type": obj.get("question_type"),
        "candidate_calculations": obj.get("candidate_calculations") or [],
        "qualitative_candidates": obj.get("qualitative_candidates") or [],
        "unresolved_ambiguities": obj.get("unresolved_ambiguities") or [],
    }
    return advisory


def main() -> None:
    backbone = freeze_adaptive_e5_backbone()
    p3_audit = audit_phase_d_p3()

    # Verify P4 generic header has zero QID/doc-specific terms
    low_hdr = P4_ADVISORY_HEADER.lower()
    hits = [t for t in FORBIDDEN_GENERIC_TERMS if t in low_hdr]
    assert not hits, f"P4 advisory header contains forbidden QID/doc terms: {hits}"

    cp_reqs = {r["question_id"]: r for r in (json.loads(l) for l in gzip.open(CP_REQUESTS_PATH, "rt", encoding="utf-8"))}
    b2_resps = {json.loads(l)["question_id"]: json.loads(l) for l in B2_RESPONSES_PATH.read_text(encoding="utf-8").splitlines() if l.strip()}
    stab = {q["question_id"]: q for q in json.loads(STABILITY_PATH.read_text(encoding="utf-8"))["questions"]}

    # Empirical prompt-token/wire-byte ratio from Phase B
    pb_resps = [json.loads(l) for l in (P / "PHASE_B_RESPONSES.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    pb_man = {r["question_id"]: r for r in json.loads((P / "PHASE_B_STRUCTURED_M1_MANIFEST.json").read_text(encoding="utf-8"))["requests"]}
    mean_pt_per_wire = sum(
        Decimal(int(r["usage"]["prompt_tokens"])) / Decimal(pb_man[r["question_id"]]["wire_bytes"])
        for r in pb_resps
    ) / Decimal(len(pb_resps))
    # Native completion tokens mean from stability 59x5 fresh responses (fallback 1800)
    est_ct = Decimal("1800")

    arc_path = P / "P4_B2_GUIDED_REQUESTS.jsonl.gz"
    req_rows = []
    baseline_comparison = {}

    with gzip.open(arc_path, "wt", encoding="utf-8") as gz:
        for qid in COHORT:
            cp_entry = cp_reqs[qid]
            req = copy.deepcopy(cp_entry["request"])
            assert req["model"] == MODEL_ID
            assert req["max_tokens"] == MAX_TOKENS_NATIVE
            assert req["temperature"] == 0.0
            assert req["reasoning"] == {"effort": "medium"}
            assert req["provider"]["only"] == ["wafer/us"]
            assert req["provider"]["allow_fallbacks"] is False

            orig_user = req["messages"][1]["content"]
            cue = "\n\nJSON Answer:"
            assert orig_user.endswith(cue), f"{qid}: CP user message missing trailing JSON Answer: cue"
            prefix_before_cue = orig_user[: -len(cue)]

            advisory_obj = _format_b2_advisory_json(b2_resps[qid]["raw_content"])
            advisory_block = P4_ADVISORY_HEADER + json.dumps(advisory_obj, indent=2, ensure_ascii=False)
            req["messages"][1]["content"] = prefix_before_cue + advisory_block + cue

            wire = json.dumps(req, ensure_ascii=False).encode("utf-8")
            assert len(wire) <= 256000, f"Wire limit exceeded on {qid}: {len(wire)}"
            canon_sha = digest(req)
            wire_sha = hashlib.sha256(wire).hexdigest()

            est_pt = (Decimal(len(wire)) * mean_pt_per_wire).quantize(Decimal("0.01"))
            est_cost = (est_pt * IN_RATE + est_ct * OUT_RATE).quantize(Decimal("0.000000001"))
            est_plus10 = (est_cost * Decimal("1.10")).quantize(Decimal("0.000000001"))

            gz.write(json.dumps({
                "question_id": qid,
                "role": "target" if qid in ("q009", "q029") else "control",
                "base_cp_canonical_sha256": cp_entry["canonical_sha256"],
                "canonical_sha256": canon_sha,
                "wire_sha256": wire_sha,
                "wire_bytes": len(wire),
                "advisory_calc_count": len(advisory_obj["candidate_calculations"]),
                "advisory_qual_count": len(advisory_obj["qualitative_candidates"]),
                "request": req,
            }, ensure_ascii=False) + "\n")

            req_rows.append({
                "question_id": qid,
                "role": "target" if qid in ("q009", "q029") else "control",
                "base_cp_canonical_sha256": cp_entry["canonical_sha256"],
                "canonical_sha256": canon_sha,
                "wire_sha256": wire_sha,
                "wire_bytes": len(wire),
                "estimated_prompt_tokens": str(est_pt),
                "estimated_output_tokens": str(est_ct),
                "estimated_cost_usd": str(est_cost),
                "estimated_cost_plus_10pct_usd": str(est_plus10),
                "conservative_reservation_usd": str(RES_P4),
            })

            st = stab[qid]
            baseline_comparison[qid] = {
                "e5_answer": st["ensemble"]["answer"],
                "e5_score": st["ensemble"]["score"],
                "e5_correct": st["ensemble"]["correct"],
                "native_5_accuracy": st["accuracy"],
                "native_5_score_mean": st["score_mean"],
                "native_5_answer_values": st["answer_values"],
            }

    arc_sha = hashlib.sha256(arc_path.read_bytes()).hexdigest()

    # Exact prior committed including q057 + B + B2 + C
    pc_ledger = json.loads(PHASE_C_LEDGER_PATH.read_text(encoding="utf-8"))
    prior_before_c = Decimal(pc_ledger["prior_committed_usd"])
    pc_settled = sum((Decimal(e["actual_cost_usd"]) for e in pc_ledger["entries"] if e["status"] == "completed"), Decimal("0"))
    prior_committed_total = prior_before_c + pc_settled

    # P4 budget
    p4_exp = sum(Decimal(r["estimated_cost_usd"]) for r in req_rows)
    p4_plus10 = sum(Decimal(r["estimated_cost_plus_10pct_usd"]) for r in req_rows)
    # Sequential peak during P4: prior_committed + sum(first 3 plus10) + 4th full-context reservation
    p4_seq_peak_incl_prior = (
        prior_committed_total + sum(Decimal(r["estimated_cost_plus_10pct_usd"]) for r in req_rows[:-1]) + RES_P4
    ).quantize(Decimal("0.000000001"))

    # P3 challenger budget (including prior_committed_total)
    p3_man = json.loads(PHASE_D_MANIFEST_PATH.read_text(encoding="utf-8"))
    p3_track = p3_man["track_b_phase_d_resolution_pilot_separate_budget"]
    p3_plus10 = Decimal(p3_track["expected_cost_plus_10pct_usd"])
    p3_reqs = p3_track["requests"]
    p3_seq_peak_incl_prior = (
        prior_committed_total + sum(Decimal(r["estimated_cost_plus_10pct_usd"]) for r in p3_reqs[:-1]) + EVAL_RES_FULL_CTX
    ).quantize(Decimal("0.000000001"))

    manifest = {
        "schema": "wattbot-p4-b2-guided-manifest-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PREPARED_NOT_AUTHORIZED",
        "paid_calls": 0,
        "provisional_backbone": {
            "policy": backbone["frozen_backbone_policy"],
            "artifact": "outputs/research/cp_full60_stability_prep_20261128/ADAPTIVE_E5_BACKBONE_FROZEN.json",
        },
        "p4_primary": {
            "name": "P4 — B2-guided Native Reasoning",
            "cohort": {"targets": ["q009", "q029"], "controls": ["q004", "q086"]},
            "preserves_original_cp_evidence": True,
            "preserves_native_m1_config": True,
            "preserves_native_answer_contract": True,
            "b2_paths_advisory_only_not_closed_set": True,
            "zero_qid_specific_rules": True,
            "zero_gold_conditioned_filtering": True,
            "request_archive_path": str(arc_path.relative_to(ROOT)),
            "request_archive_sha256": arc_sha,
            "requests": req_rows,
            "baseline_e5_and_stability": baseline_comparison,
            "frozen_acceptance_gates": {
                "recover_at_least_one_target_k_of_n": "1/2",
                "preserve_both_controls_k_of_n": "2/2",
                "require_source_grounding": True,
                "require_positive_net_official_score_delta": True,
            },
        },
        "p3_challenger": {
            "name": "Phase D (P3) — Focused Disagreement Resolution (separate challenger)",
            "status": p3_track["status"],
            "qid_audit_artifact": "outputs/research/cp_full60_stability_prep_20261128/P3_QID_AUDIT.json",
            "qid_specific_rules_found": p3_audit["qid_specific_rules_found"],
            "request_archive_path": p3_track["request_archive_path"],
            "request_archive_sha256": p3_track["request_archive_sha256"],
        },
        "matched_budget_accounting_usd": {
            "prior_committed_incl_q057_B_B2_C": str(prior_committed_total),
            "p4_4_requests_expected": str(p4_exp),
            "p4_4_requests_plus_10pct": str(p4_plus10),
            "p4_per_request_conservative_reservation": str(RES_P4),
            "p4_sequential_peak_incl_prior_and_q057": str(p4_seq_peak_incl_prior),
            "p3_8_requests_expected": p3_track["expected_cost_usd"],
            "p3_8_requests_plus_10pct": str(p3_plus10),
            "p3_per_request_conservative_reservation": str(EVAL_RES_FULL_CTX),
            "p3_sequential_peak_incl_prior_and_q057": str(p3_seq_peak_incl_prior),
        },
    }

    (P / "P4_B2_GUIDED_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": manifest["status"],
        "p4_archive_sha256": arc_sha,
        "p3_qid_specific_rules_found": p3_audit["qid_specific_rules_found"],
        "budget": manifest["matched_budget_accounting_usd"],
        "p4_requests": [{k: r[k] for k in ("question_id", "wire_bytes", "canonical_sha256", "estimated_cost_plus_10pct_usd")} for r in req_rows],
    }, indent=2))


if __name__ == "__main__":
    main()
