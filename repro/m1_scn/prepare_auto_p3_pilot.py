"""Prepare Automatic P3 requests (4 existing B2 questions = 8 requests)
and freeze the 9-question pilot protocol (2 targets + 7 controls, unconditional B2)
plus evaluation/regression gates and conservative budgets.

Zero paid calls. Keeps Exact Adaptive E5 frozen and Compact P3 unauthorized.
No runtime promotion, selective routing changes, scorer changes, or Stage 19 access.
"""
from __future__ import annotations

import copy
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

from repro.m1_scn.prepare_phase_b2 import IN_RATE, MAX_TOKENS_B2, MODEL_ID, OUT_RATE, RES_B2  # noqa: E402
from repro.m1_scn.prepare_phase_d import PHASE_D_SYSTEM_PROMPT  # noqa: E402
from wattbot.common import digest  # noqa: E402

P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"
AUTO_OPTS_PATH = P / "AUTO_P3_OPTION_SETS.json"
CP_ARC = P / "FROZEN_60_PINNED_REQUESTS.jsonl.gz"
B2_5Q_ARC = P / "PHASE_B2_CONTROLS_5Q_REQUESTS.jsonl.gz"
STABILITY_PATH = P / "STABILITY_59_F1_RESULTS.json"
GOLD_PATH = ROOT / "outputs/research/cp_offline_review_20261128/gold_exposed_60.json"
Q009_16K_EVAL_PATH = P / "P3_Q009_16K_EVALUATION_RESULTS.json"
E5_BACKBONE_PATH = P / "ADAPTIVE_E5_BACKBONE_FROZEN.json"
COMPACT_MAN_PATH = P / "P3_COMPACT_MANIFEST.json"

OUT_ARC = P / "AUTO_P3_4Q_REQUESTS.jsonl.gz"
OUT_MAN = P / "AUTO_P3_9Q_PILOT_PROTOCOL.json"

EXISTING_4Q = ("q009", "q029", "q004", "q086")
NEW_5_CONTROLS = ("q134", "q149", "q150", "q156", "q221")
TARGETS = ("q009", "q029")
CONTROLS_7 = ("q004", "q086", "q134", "q149", "q150", "q156", "q221")


def _extract_question_and_unit(cp_user_msg: str) -> tuple[str, str, str]:
    q_match = re.search(r"Question:\s*(.+)", cp_user_msg)
    u_match = re.search(r"Answer_unit:\s*(.+)", cp_user_msg)
    ev_start = cp_user_msg.find("Evidence Context:\n")
    if ev_start == -1:
        ev_start = cp_user_msg.find("Evidence:")
    ev_body = cp_user_msg[ev_start:] if ev_start != -1 else cp_user_msg
    return (
        q_match.group(1).strip() if q_match else "",
        u_match.group(1).strip() if u_match else "",
        ev_body,
    )


def _format_auto_option_for_prompt(opt: dict[str, Any]) -> dict[str, Any]:
    """Strip offline-only B2 calc IDs and candidate mappings so only opaque ID,
    provenance_type, and neutral description/provenance enter the prompt."""
    cleaned: dict[str, Any] = {
        "option_id": opt["option_id"],
        "origin": opt["origin"],
        "type": opt["type"],
        "provenance_type": opt["provenance_type"],
        "description": opt["description"],
        "source_ids": opt["source_ids"],
    }
    if "expression_structure" in opt:
        cleaned["expression_structure"] = opt["expression_structure"]
    if "operands" in opt:
        cleaned["operands"] = opt["operands"]
    if "supporting_evidence" in opt:
        cleaned["supporting_evidence"] = opt["supporting_evidence"]
    return cleaned


def main() -> None:
    # 1. Verify frozen prerequisites
    e5_bb = json.loads(E5_BACKBONE_PATH.read_text(encoding="utf-8"))
    assert e5_bb["frozen_backbone_policy"] == "exact_e5_early_stop_3votes"
    compact_man = json.loads(COMPACT_MAN_PATH.read_text(encoding="utf-8"))
    assert compact_man["status"] == "PREPARED_NOT_AUTHORIZED"

    q009_16k_eval = json.loads(Q009_16K_EVAL_PATH.read_text(encoding="utf-8"))
    current_committed = Decimal(q009_16k_eval["total_committed_usd"])
    assert current_committed == Decimal("0.110991636"), f"Unexpected committed: {current_committed}"

    stab = {q["question_id"]: q for q in json.loads(STABILITY_PATH.read_text(encoding="utf-8"))["questions"]}
    gold = json.loads(GOLD_PATH.read_text(encoding="utf-8"))
    auto_opts = json.loads(AUTO_OPTS_PATH.read_text(encoding="utf-8"))
    assert auto_opts["gold_conditioned_logic_used"] is False
    assert auto_opts["qid_specific_rules_used"] is False
    assert auto_opts["integer_decimal_heuristic_used"] is False

    cp_reqs = {r["question_id"]: r["request"] for r in (json.loads(l) for l in gzip.open(CP_ARC, "rt", encoding="utf-8"))}

    # 2. Verify the 5 prepared B2 controls (q134, q149, q150, q156, q221)
    b2_5q_rows = [json.loads(l) for l in gzip.open(B2_5Q_ARC, "rt", encoding="utf-8")]
    assert tuple(r["question_id"] for r in b2_5q_rows) == NEW_5_CONTROLS
    b2_5q_audit: list[dict[str, Any]] = []

    pb_resps = [json.loads(l) for l in (P / "PHASE_B_RESPONSES.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    pb_man = {r["question_id"]: r for r in json.loads((P / "PHASE_B_STRUCTURED_M1_MANIFEST.json").read_text(encoding="utf-8"))["requests"]}
    mean_pt_per_wire = sum(
        Decimal(int(r["usage"]["prompt_tokens"])) / Decimal(pb_man[r["question_id"]]["wire_bytes"])
        for r in pb_resps
    ) / Decimal(len(pb_resps))
    est_ct_b2 = Decimal("2500")
    est_ct_p3 = Decimal("4000")

    for r in b2_5q_rows:
        qid = r["question_id"]
        b = r["request"]
        w = json.dumps(b, ensure_ascii=False).encode("utf-8")
        assert digest(b) == r["canonical_sha256"]
        assert hashlib.sha256(w).hexdigest() == r["wire_sha256"]
        assert b["model"] == MODEL_ID
        assert b["max_tokens"] == MAX_TOKENS_B2
        u = b["messages"][1]["content"]
        for bad in ("gold_answer", "gold_label", "correct_answer", "ground_truth"):
            assert bad not in u.lower()
        e5 = stab[qid]["ensemble"]
        assert e5["correct"] is True, f"Control {qid} not correct under E5!"

        est_pt = (Decimal(len(w)) * mean_pt_per_wire).quantize(Decimal("0.01"))
        est_cost = (est_pt * IN_RATE + est_ct_b2 * OUT_RATE).quantize(Decimal("0.000000001"))
        b2_5q_audit.append({
            "question_id": qid,
            "role": r["role"],
            "e5_answer": e5["answer"],
            "e5_score": e5["score"],
            "e5_correct": e5["correct"],
            "e5_refs": e5["refs"],
            "gold_answer_value": gold[qid]["answer_value"],
            "canonical_sha256": r["canonical_sha256"],
            "wire_sha256": r["wire_sha256"],
            "wire_bytes": len(w),
            "estimated_cost_usd": str(est_cost),
            "estimated_cost_plus_10pct_usd": str((est_cost * Decimal("1.10")).quantize(Decimal("0.000000001"))),
            "conservative_reservation_usd": str(RES_B2),
        })

    # 3. Prepare Automatic P3 requests for the 4 existing B2 questions (forward + reverse = 8 requests)
    auto_req_meta: list[dict[str, Any]] = []
    with gzip.open(OUT_ARC, "wt", encoding="utf-8") as gz:
        for qid in EXISTING_4Q:
            base_req = cp_reqs[qid]
            q_text, unit_text, ev_body = _extract_question_and_unit(base_req["messages"][1]["content"])
            opt_set = auto_opts["option_sets"][qid]
            cleaned_opts = [_format_auto_option_for_prompt(o) for o in opt_set["options"]]
            gold_val = str(gold[qid]["answer_value"]).strip()

            for ord_name in ("forward", "reverse"):
                ordered_opts = cleaned_opts if ord_name == "forward" else list(reversed(cleaned_opts))
                user_msg = (
                    f"Question: {q_text}\n"
                    f"Answer_unit: {unit_text}\n"
                    f"Disagreement Axes: {', '.join(opt_set['disagreement_axes_from_b2_and_e5'])}\n"
                    f"Resolution Question: {opt_set['resolution_question']}\n\n"
                    f"Competing Methodological Options (final answer values hidden):\n"
                    f"{json.dumps(ordered_opts, indent=2, ensure_ascii=False)}\n\n"
                    f"{ev_body}\n\n\n\nResolution JSON:"
                )
                for bad in ("gold_answer", "gold_label", "correct_answer", "ground_truth"):
                    assert bad not in user_msg.lower()
                # Verify no computed gold value leaked into the option JSON
                opts_json_str = json.dumps(ordered_opts, ensure_ascii=False)
                if len(gold_val) >= 3:
                    assert gold_val not in opts_json_str, f"Gold leaked in {qid} options"

                req = {
                    "model": MODEL_ID,
                    "messages": [
                        {"role": "system", "content": PHASE_D_SYSTEM_PROMPT},
                        {"role": "user", "content": user_msg},
                    ],
                    "temperature": 0.0,
                    "max_tokens": MAX_TOKENS_B2,
                    "reasoning": {"effort": "medium"},
                    "provider": {"only": ["wafer/us"], "allow_fallbacks": False},
                }
                wire = json.dumps(req, ensure_ascii=False).encode("utf-8")
                assert len(wire) <= 256000
                canon_sha = digest(req)
                wire_sha = hashlib.sha256(wire).hexdigest()

                est_pt = (Decimal(len(wire)) * mean_pt_per_wire).quantize(Decimal("0.01"))
                est_cost = (est_pt * IN_RATE + est_ct_p3 * OUT_RATE).quantize(Decimal("0.000000001"))
                est_plus10 = (est_cost * Decimal("1.10")).quantize(Decimal("0.000000001"))

                row = {
                    "question_id": qid,
                    "ordering": ord_name,
                    "role": "target" if qid in TARGETS else "control",
                    "option_ids": [o["option_id"] for o in ordered_opts],
                    "option_set_sha256": opt_set["option_set_sha256"],
                    "canonical_sha256": canon_sha,
                    "wire_sha256": wire_sha,
                    "wire_bytes": len(wire),
                    "request": req,
                }
                gz.write(json.dumps(row, ensure_ascii=False) + "\n")
                auto_req_meta.append({
                    "question_id": qid,
                    "ordering": ord_name,
                    "role": row["role"],
                    "option_ids": row["option_ids"],
                    "canonical_sha256": canon_sha,
                    "wire_sha256": wire_sha,
                    "wire_bytes": len(wire),
                    "max_tokens": MAX_TOKENS_B2,
                    "estimated_cost_usd": str(est_cost),
                    "estimated_cost_plus_10pct_usd": str(est_plus10),
                    "conservative_reservation_usd": str(RES_B2),
                })

    auto_arc_sha = hashlib.sha256(OUT_ARC.read_bytes()).hexdigest()
    b2_5q_sha = hashlib.sha256(B2_5Q_ARC.read_bytes()).hexdigest()

    # 4. Compute budgets
    b2_5q_exp = sum(Decimal(r["estimated_cost_usd"]) for r in b2_5q_audit)
    b2_5q_plus10 = sum(Decimal(r["estimated_cost_plus_10pct_usd"]) for r in b2_5q_audit)
    auto_8_exp = sum(Decimal(r["estimated_cost_usd"]) for r in auto_req_meta)
    auto_8_plus10 = sum(Decimal(r["estimated_cost_plus_10pct_usd"]) for r in auto_req_meta)

    # Sequential peaks (incl. current_committed = $0.110991636)
    peak_auto_8 = (
        current_committed
        + sum(Decimal(r["estimated_cost_plus_10pct_usd"]) for r in auto_req_meta[:-1])
        + RES_B2
    ).quantize(Decimal("0.000000001"))

    all_13_plus10 = [Decimal(r["estimated_cost_plus_10pct_usd"]) for r in b2_5q_audit] + [
        Decimal(r["estimated_cost_plus_10pct_usd"]) for r in auto_req_meta
    ]
    peak_13_ready = (current_committed + sum(all_13_plus10[:-1]) + RES_B2).quantize(Decimal("0.000000001"))

    # Full 9-question pilot incl. estimated 10 Auto P3 calls for the 5 new controls (assume ~0.0033 each)
    est_10_new_auto_exp = Decimal("0.033000000")
    est_10_new_auto_plus10 = Decimal("0.036300000")
    peak_b2_5_only = (
        current_committed
        + sum(Decimal(r["estimated_cost_plus_10pct_usd"]) for r in b2_5q_audit[:-1])
        + RES_B2
    ).quantize(Decimal("0.000000001"))
    peak_full_9q_23calls = (
        current_committed + b2_5q_plus10 + auto_8_plus10 + est_10_new_auto_plus10 + RES_B2
    ).quantize(Decimal("0.000000001"))

    # Optional stability extension (3x stability = 36 additional calls on 9Q pilot)
    stab_36_exp = (Decimal("36") * Decimal("0.0033")).quantize(Decimal("0.000000001"))
    stab_36_plus10 = (stab_36_exp * Decimal("1.10")).quantize(Decimal("0.000000001"))
    peak_stability_36_incl_pilot = (
        current_committed + b2_5q_plus10 + auto_8_plus10 + est_10_new_auto_plus10 + stab_36_plus10 + RES_B2
    ).quantize(Decimal("0.000000001"))

    # Projected 59-question execution (unconditional B2 on remaining 50 exposed Qs + projected ~1.5x2=3 Auto P3 on ~15 multi-option Qs -> ~45 Auto P3 calls)
    proj_50_b2_exp = (Decimal("50") * Decimal("0.0025")).quantize(Decimal("0.000000001"))
    proj_45_p3_exp = (Decimal("45") * Decimal("0.0033")).quantize(Decimal("0.000000001"))
    proj_59q_total_exp = (proj_50_b2_exp + proj_45_p3_exp).quantize(Decimal("0.000000001"))
    proj_59q_plus10 = (proj_59q_total_exp * Decimal("1.10")).quantize(Decimal("0.000000001"))
    peak_59q_incl_prior = (current_committed + proj_59q_plus10 + RES_B2).quantize(Decimal("0.000000001"))

    # 5. Freeze 9-question pilot protocol & regression gates
    protocol = {
        "schema": "wattbot-auto-p3-9q-pilot-protocol-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PREPARED_NOT_AUTHORIZED",
        "paid_calls": 0,
        "backbone_policy": e5_bb["frozen_backbone_policy"],
        "compact_p3_status": compact_man["status"],
        "routing_policy_within_pilot": "unconditional_b2_on_all_9_questions",
        "cohort": {
            "targets_2": list(TARGETS),
            "targets_epistemic_label": "exposed_development_cases",
            "existing_b2_controls_2": ["q004", "q086"],
            "prepared_b2_controls_5": list(NEW_5_CONTROLS),
            "all_controls_7": list(CONTROLS_7),
            "total_questions": 9,
        },
        "prepared_5_b2_controls_verification": {
            "archive_path": str(B2_5Q_ARC.relative_to(ROOT)),
            "archive_sha256": b2_5q_sha,
            "all_5_correct_under_e5": all(x["e5_correct"] for x in b2_5q_audit),
            "requests": b2_5q_audit,
        },
        "prepared_auto_p3_4q_requests": {
            "archive_path": str(OUT_ARC.relative_to(ROOT)),
            "archive_sha256": auto_arc_sha,
            "request_count": len(auto_req_meta),
            "requests": auto_req_meta,
        },
        "frozen_acceptance_and_regression_gates": {
            "target_recovery": {
                "scope": "targets (q009, q029)",
                "rule": "ordering-consistent resolve_to_option with confidence >= 0.75, zero unsupported refs, positive scope-alignment evidence, mapping to scorer-correct B2 candidate",
                "minimum_pass": ">= 1/2 recovered",
                "ideal_target": "2/2 recovered",
            },
            "control_preservation": {
                "scope": "7 controls (q004, q086, q134, q149, q150, q156, q221)",
                "rule": "preserve_e5 OR resolve_to_option mapping to same official score / correct answer without degradation",
                "required_pass": "7/7 (100%)",
            },
            "unnecessary_intervention": {
                "scope": "7 controls",
                "rule": "fraction of controls where Auto P3 outputs resolve_to_option instead of preserve_e5",
                "target": "0/7 (0%)",
                "hard_ceiling": "<= 1/7 only if score-neutral and citation-neutral",
            },
            "harmful_replacement": {
                "scope": "7 controls",
                "rule": "controls where Auto P3 replacement degrades official score OR flips correct=True to False",
                "hard_ceiling": "0/7 strictly (zero tolerance)",
            },
            "citation_changes": {
                "scope": "all 9 questions",
                "rule": "track citation F1 delta and ref_id drift; zero F1 degradation on controls; zero non-visible or ungrounded refs",
                "hard_ceiling": "mean control citation F1 delta >= 0.0",
            },
            "official_score": {
                "scope": "9-question pilot and projected 59-question exposed set",
                "rule": "net 9-question official score delta strictly positive (> 0.0) with zero per-control score regression",
            },
        },
        "budget_usd": {
            "current_committed_incl_q057_and_q009_16k_usd": str(current_committed),
            "five_b2_controls": {
                "request_count": 5,
                "expected_usd": str(b2_5q_exp),
                "expected_plus_10pct_usd": str(b2_5q_plus10),
                "conservative_seq_peak_incl_prior_usd": str(peak_b2_5_only),
            },
            "automatic_p3_pilot": {
                "ready_4q_8_requests_expected_usd": str(auto_8_exp),
                "ready_4q_8_requests_plus_10pct_usd": str(auto_8_plus10),
                "ready_4q_8_requests_seq_peak_incl_prior_usd": str(peak_auto_8),
                "ready_13_requests_seq_peak_incl_prior_usd": str(peak_13_ready),
                "full_9q_pilot_est_23_requests_expected_usd": str((b2_5q_exp + auto_8_exp + est_10_new_auto_exp).quantize(Decimal("0.000000001"))),
                "full_9q_pilot_est_23_requests_seq_peak_incl_prior_usd": str(peak_full_9q_23calls),
            },
            "optional_stability_extension": {
                "projected_additional_requests": 36,
                "expected_usd": str(stab_36_exp),
                "expected_plus_10pct_usd": str(stab_36_plus10),
                "conservative_seq_peak_incl_prior_and_pilot_usd": str(peak_stability_36_incl_pilot),
            },
            "projected_59_question_execution": {
                "projected_b2_requests": 50,
                "projected_auto_p3_requests": 45,
                "expected_usd": str(proj_59q_total_exp),
                "expected_plus_10pct_usd": str(proj_59q_plus10),
                "conservative_seq_peak_incl_prior_usd": str(peak_59q_incl_prior),
            },
            "per_request_conservative_reservation_usd": str(RES_B2),
        },
    }
    OUT_MAN.write_text(json.dumps(protocol, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": protocol["status"],
        "all_5_controls_e5_correct": protocol["prepared_5_b2_controls_verification"]["all_5_correct_under_e5"],
        "auto_p3_8_requests_sha256": auto_arc_sha,
        "budget_usd": protocol["budget_usd"],
    }, indent=2))


if __name__ == "__main__":
    main()
