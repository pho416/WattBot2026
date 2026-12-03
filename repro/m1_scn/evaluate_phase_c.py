"""Offline evaluation of Phase C Cooperative Candidate Evaluation responses.

Produces:
- PHASE_C_EVALUATION_RESULTS.json
  * raw evaluator decisions per ordering
  * conservative replay (retain E5 when fwd/rev disagree or threshold not met)
  * target recovery, native fallback preservation, net official score estimate
  * semantic source support and unit compatibility flags
  * candidate origin breakdown (kept hidden from evaluator, revealed here)

Gold strictly offline. No new paid calls. No CP changes. No Stage 19.
"""
from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import Score as sc  # noqa: E402
from repro.m1_scn.evaluate_phase_b2 import parse_json_response  # noqa: E402

P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"
STABILITY_PATH = P / "STABILITY_59_F1_RESULTS.json"
# gold_exposed_60.json: flat dict keyed by question_id
GOLD_PATH = ROOT / "outputs/research/cp_offline_review_20261128/gold_exposed_60.json"

PILOT_COHORT = ("q009", "q029", "q004", "q086")
# Frozen threshold from PHASE_C_MANIFEST
MIN_CONFIDENCE = 0.75
ALLOWED_ARITH_STATUSES = {"valid", "not_applicable"}


def _official_score(predicted_val: str, cited_refs_json: str, gold_row: dict) -> float:
    """Per-row official score using sc.row_bits + sc.ref_prf. Gold strictly inside here."""
    bits = sc.row_bits(gold_row, {
        "answer_value": predicted_val,
        "answer_unit": gold_row.get("answer_unit") or "",
        "ref_id": cited_refs_json,
    })
    _, _, f1 = sc.ref_prf(gold_row["ref_id"], cited_refs_json)
    na_bit = bits.get("na", 0)
    return round(0.75 * float(bits["val"]) + 0.20 * float(f1) + 0.05 * float(na_bit), 4)


def _parse_evaluator_response(raw: str) -> dict[str, Any] | None:
    if not raw or not raw.strip():
        return {"parse_error": "empty_or_truncated_response", "raw_obj": None}
    obj, _ = parse_json_response(raw)
    if obj is None:
        return {"parse_error": "json_parse_failed", "raw_obj": None}
    required = {"decision", "selected_candidate_id", "confidence",
                "comparison_rationale", "rejected_candidate_reasons"}
    missing = required - set(obj.keys())
    if missing:
        return {"parse_error": f"Missing keys: {missing}", "raw_obj": obj}
    if obj["decision"] not in ("select_candidate", "insufficient_basis_keep_native"):
        return {"parse_error": f"Unknown decision: {obj['decision']}", "raw_obj": obj}
    return obj


def _candidate_origin(qid: str, cand_id: str | None, ordering: str, pool: dict) -> str:
    """Look up hidden provenance for a candidate_id using the specific ordering it came from."""
    if not cand_id:
        return "none"
    h = pool[qid]["orderings"][ordering]["candidate_id_to_content_hash"].get(cand_id)
    if h:
        for prov in pool[qid]["hidden_provenance_offline_only"]:
            if prov["content_hash"] == h:
                return prov["origin"]
    return "unknown"


def _normalized_answer_for_candidate(qid: str, cand_id: str | None, ordering: str, pool: dict) -> str | None:
    if not cand_id:
        return None
    for c in pool[qid]["orderings"][ordering]["candidates"]:
        if c["candidate_id"] == cand_id:
            return c.get("normalized_answer_value")
    return None


def _cited_refs_for_candidate(qid: str, cand_id: str | None, ordering: str, pool: dict) -> list[str]:
    if not cand_id:
        return []
    for c in pool[qid]["orderings"][ordering]["candidates"]:
        if c["candidate_id"] == cand_id:
            return c.get("cited_source_ids") or []
    return []


def _deterministic_checks_for_candidate(qid: str, cand_id: str | None, ordering: str, pool: dict) -> dict:
    if not cand_id:
        return {}
    for c in pool[qid]["orderings"][ordering]["candidates"]:
        if c["candidate_id"] == cand_id:
            return c.get("deterministic_checks", {})
    return {}


def _native_fallback_cand_id(qid: str, ordering: str, pool: dict) -> str | None:
    fallback_hash = pool[qid]["native_fallback_content_hash"]
    for cid, h in pool[qid]["orderings"][ordering]["candidate_id_to_content_hash"].items():
        if h == fallback_hash:
            return cid
    return None


def _resolve_hash(qid: str, cid: str | None, ordering: str, pool: dict) -> str | None:
    if not cid:
        return None
    return pool[qid]["orderings"][ordering]["candidate_id_to_content_hash"].get(cid)


def evaluate(responses_path: Path, ledger_path: Path) -> None:
    pool = json.loads((P / "PHASE_C_CANDIDATE_POOL.json").read_text(encoding="utf-8"))
    man = json.loads((P / "PHASE_C_MANIFEST.json").read_text(encoding="utf-8"))
    stab = {q["question_id"]: q for q in json.loads(STABILITY_PATH.read_text(encoding="utf-8"))["questions"]}
    # Flat dict keyed by question_id
    gold_map: dict[str, Any] = json.loads(GOLD_PATH.read_text(encoding="utf-8"))

    responses: dict[str, dict[str, Any]] = {}
    for line in responses_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        responses.setdefault(item["question_id"], {})[item["ordering"]] = item

    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    total_cost = sum(
        Decimal(e["actual_cost_usd"]) for e in ledger["entries"] if e.get("status") == "completed"
    )

    results: dict[str, Any] = {
        "schema": "wattbot-phase-c-evaluation-v1",
        "ledger_status": ledger["status"],
        "total_cost_usd": str(total_cost),
        "cap_usd": "0.12",
        "prior_committed_usd": "0.049915532",
        "total_including_prior_usd": str(Decimal("0.049915532") + total_cost),
        "override_threshold": man["frozen_override_threshold"],
        "questions": {},
    }

    for qid in PILOT_COHORT:
        gold_row: dict | None = gold_map.get(qid)
        q_text = pool[qid]["question_text"]
        req_unit = pool[qid]["requested_answer_unit"]
        native_fallback_answer = pool[qid]["native_fallback_answer"]
        stab_q = stab.get(qid, {})
        # Native E5 score from stability study
        native_e5_score = float(stab_q.get("score_mean") or stab_q.get("ensemble", {}).get("score") or 0.0)
        native_e5_refs = pool[qid]["native_fallback_refs"]

        qr: dict[str, Any] = {
            "question_id": qid,
            "question_text": q_text,
            "requested_answer_unit": req_unit,
            "pool_size": pool[qid]["pool_size"],
            "native_e5_answer": native_fallback_answer,
            "native_e5_official_score": native_e5_score,
            "raw_decisions": {},
            "raw_decision_origins": {},
            "per_ordering_deterministic_ok": {},
        }

        ordering_decisions: dict[str, dict] = {}
        for ordering in ("forward", "reverse"):
            resp = (responses.get(qid) or {}).get(ordering)
            if resp is None:
                ordering_decisions[ordering] = {"status": "missing"}
                continue
            parsed = _parse_evaluator_response(resp["raw_content"])
            if parsed is None or "parse_error" in parsed:
                ordering_decisions[ordering] = {
                    "status": "parse_error",
                    "detail": str(parsed),
                    "finish_reason": resp.get("finish_reason"),
                }
                continue

            decision = parsed["decision"]
            sel_id = parsed.get("selected_candidate_id")
            confidence = float(parsed.get("confidence") or 0.0)
            origin = _candidate_origin(qid, sel_id, ordering, pool)

            det_checks = _deterministic_checks_for_candidate(qid, sel_id, ordering, pool) if sel_id else {}
            det_ok = (
                decision == "select_candidate" and sel_id is not None
                and det_checks.get("unit_compatible") is True
                and det_checks.get("arithmetic_status") in ALLOWED_ARITH_STATUSES
                and det_checks.get("all_cited_sources_visible") is True
            )

            native_fb_cid = _native_fallback_cand_id(qid, ordering, pool)
            is_native_preserved = (sel_id == native_fb_cid) or (decision == "insufficient_basis_keep_native")

            if decision == "insufficient_basis_keep_native" or not sel_id:
                answer_val = native_fallback_answer
                cited_refs = native_e5_refs
            else:
                answer_val = _normalized_answer_for_candidate(qid, sel_id, ordering, pool)
                cited_refs = _cited_refs_for_candidate(qid, sel_id, ordering, pool)

            off_score: float | None = None
            if gold_row is not None and answer_val is not None:
                try:
                    off_score = _official_score(str(answer_val), json.dumps(cited_refs), gold_row)
                except Exception:
                    off_score = None

            ordering_decisions[ordering] = {
                "status": "ok",
                "decision": decision,
                "selected_candidate_id": sel_id,
                "confidence": confidence,
                "origin": origin,
                "is_native_fallback_selected": is_native_preserved,
                "deterministic_checks": det_checks,
                "deterministic_ok": det_ok,
                "answer_value_used": answer_val,
                "cited_refs": cited_refs,
                "official_score": off_score,
                "comparison_rationale": parsed.get("comparison_rationale"),
                "rejected_candidate_reasons": parsed.get("rejected_candidate_reasons"),
                "cost_usd": resp.get("actual_cost_usd"),
                "finish_reason": resp.get("finish_reason"),
            }

        qr["raw_decisions"] = ordering_decisions
        qr["raw_decision_origins"] = {k: v.get("origin") for k, v in ordering_decisions.items()}
        qr["per_ordering_deterministic_ok"] = {k: v.get("deterministic_ok", False) for k, v in ordering_decisions.items()}

        # --- Conservative replay ---
        fwd = ordering_decisions.get("forward", {})
        rev = ordering_decisions.get("reverse", {})
        fwd_ok = fwd.get("status") == "ok"
        rev_ok = rev.get("status") == "ok"

        fwd_sel_hash = _resolve_hash(qid, fwd.get("selected_candidate_id"), "forward", pool) if fwd_ok else None
        rev_sel_hash = _resolve_hash(qid, rev.get("selected_candidate_id"), "reverse", pool) if rev_ok else None

        both_agree_select = (
            fwd_ok and rev_ok
            and fwd.get("decision") == "select_candidate"
            and rev.get("decision") == "select_candidate"
            and fwd_sel_hash is not None and fwd_sel_hash == rev_sel_hash
            and fwd.get("confidence", 0.0) >= MIN_CONFIDENCE
            and rev.get("confidence", 0.0) >= MIN_CONFIDENCE
            and fwd.get("deterministic_ok") is True
            and rev.get("deterministic_ok") is True
        )
        both_agree_keep_native = (
            fwd_ok and rev_ok
            and fwd.get("decision") == "insufficient_basis_keep_native"
            and rev.get("decision") == "insufficient_basis_keep_native"
        )

        if both_agree_select:
            replay_decision = "select_candidate"
            replay_candidate_id = fwd["selected_candidate_id"]
            replay_answer = fwd["answer_value_used"]
            replay_cited_refs = fwd["cited_refs"]
            replay_origin = fwd["origin"]
            replay_reason = "both_orderings_agree_above_threshold_all_deterministic_checks_pass"
        else:
            replay_decision = "insufficient_basis_keep_native"
            replay_candidate_id = None
            replay_answer = native_fallback_answer
            replay_cited_refs = native_e5_refs
            replay_origin = "native_ensemble"
            if both_agree_keep_native:
                replay_reason = "both_orderings_returned_insufficient_basis"
            elif not (fwd_ok and rev_ok):
                replay_reason = "one_or_both_orderings_missing_or_parse_error"
            else:
                # Diagnose why agreement failed
                reasons = []
                if not (fwd_ok and rev_ok and fwd.get("decision") == rev.get("decision")):
                    reasons.append("decision_mismatch")
                if fwd_sel_hash != rev_sel_hash:
                    reasons.append("candidate_hash_mismatch")
                if fwd.get("confidence", 0) < MIN_CONFIDENCE or rev.get("confidence", 0) < MIN_CONFIDENCE:
                    reasons.append("confidence_below_threshold")
                if not fwd.get("deterministic_ok") or not rev.get("deterministic_ok"):
                    reasons.append("deterministic_check_failed")
                replay_reason = "|".join(reasons) if reasons else "orderings_disagree"

        replay_score: float | None = None
        if gold_row is not None and replay_answer is not None:
            try:
                replay_score = _official_score(str(replay_answer), json.dumps(replay_cited_refs), gold_row)
            except Exception:
                replay_score = None

        score_delta = round(replay_score - native_e5_score, 6) if replay_score is not None else None

        qr["conservative_replay"] = {
            "both_orderings_agree": both_agree_select or both_agree_keep_native,
            "agreement_type": ("select" if both_agree_select else ("keep_native" if both_agree_keep_native else "disagree")),
            "decision": replay_decision,
            "selected_candidate_id": replay_candidate_id,
            "origin": replay_origin,
            "answer_value": replay_answer,
            "reason": replay_reason,
            "official_score": replay_score,
            "native_e5_score": native_e5_score,
            "score_delta_vs_native_e5": score_delta,
        }

        prov = pool[qid]["hidden_provenance_offline_only"]
        qr["pool_origin_breakdown"] = {
            "native_ensemble": sum(1 for p in prov if p["origin"] == "native_ensemble"),
            "native_sample": sum(1 for p in prov if p["origin"] == "native_sample"),
            "phase_b2_calc": sum(1 for p in prov if p["origin"] == "phase_b2_calc"),
            "phase_b2_qual": sum(1 for p in prov if p["origin"] == "phase_b2_qual"),
        }

        results["questions"][qid] = qr

    # Summary
    replay_promotions = sum(
        1 for q in PILOT_COHORT
        if results["questions"][q]["conservative_replay"]["decision"] == "select_candidate"
    )
    targets_promoted = sum(
        1 for q in ("q009", "q029")
        if results["questions"][q]["conservative_replay"]["decision"] == "select_candidate"
    )
    controls_promoted = sum(
        1 for q in ("q004", "q086")
        if results["questions"][q]["conservative_replay"]["decision"] == "select_candidate"
    )
    native_preserved = sum(
        1 for q in PILOT_COHORT
        if results["questions"][q]["conservative_replay"]["decision"] == "insufficient_basis_keep_native"
    )
    deltas = [
        results["questions"][q]["conservative_replay"]["score_delta_vs_native_e5"]
        for q in PILOT_COHORT
        if results["questions"][q]["conservative_replay"]["score_delta_vs_native_e5"] is not None
    ]

    results["summary"] = {
        "total_questions": len(PILOT_COHORT),
        "targets": ["q009", "q029"],
        "controls": ["q004", "q086"],
        "promotions_total_k_of_n": f"{replay_promotions}/{len(PILOT_COHORT)}",
        "targets_promoted_k_of_n": f"{targets_promoted}/2",
        "controls_promoted_k_of_n": f"{controls_promoted}/2",
        "native_e5_preserved_k_of_n": f"{native_preserved}/{len(PILOT_COHORT)}",
        "score_deltas_vs_native_e5": {
            q: results["questions"][q]["conservative_replay"]["score_delta_vs_native_e5"]
            for q in PILOT_COHORT
        },
        "mean_score_delta_across_pilot": round(sum(deltas) / len(deltas), 6) if deltas else None,
        "note": (
            "Exposed feasibility pilot; not independent validation. "
            "Gold used only in this offline evaluation. "
            "Selection reported as k/n, not percentages."
        ),
    }

    out_path = P / "PHASE_C_EVALUATION_RESULTS.json"
    out_path.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({
        "ledger_status": results["ledger_status"],
        "total_cost_usd": results["total_cost_usd"],
        "total_including_prior_usd": results["total_including_prior_usd"],
        "summary": results["summary"],
        "per_question": {
            q: {
                "fwd_decision": results["questions"][q]["raw_decisions"].get("forward", {}).get("decision"),
                "fwd_confidence": results["questions"][q]["raw_decisions"].get("forward", {}).get("confidence"),
                "fwd_origin": results["questions"][q]["raw_decisions"].get("forward", {}).get("origin"),
                "rev_decision": results["questions"][q]["raw_decisions"].get("reverse", {}).get("decision"),
                "rev_confidence": results["questions"][q]["raw_decisions"].get("reverse", {}).get("confidence"),
                "rev_origin": results["questions"][q]["raw_decisions"].get("reverse", {}).get("origin"),
                "replay_decision": results["questions"][q]["conservative_replay"]["decision"],
                "replay_reason": results["questions"][q]["conservative_replay"]["reason"],
                "replay_score": results["questions"][q]["conservative_replay"]["official_score"],
                "score_delta": results["questions"][q]["conservative_replay"]["score_delta_vs_native_e5"],
            }
            for q in PILOT_COHORT
        },
    }, indent=2))


if __name__ == "__main__":
    evaluate(
        P / "PHASE_C_RESPONSES.jsonl",
        P / "PHASE_C_EXECUTION_LEDGER.json",
    )
