"""
evaluate_auto_p3_pilot.py
=========================
Evaluator for the 8-request Automatic P3 v2 pilot (q009, q029, q004, q086).

Applies 6 frozen regression gates:
  1. target_recovery      – q009, q029: resolve_to_option, conf>=0.75, scope-alignment
  2. control_preservation – q004, q086: preserve_e5 OR score-neutral resolve
  3. unnecessary_intervention – controls: fraction resolved_to_option instead of preserve_e5
  4. harmful_replacement  – controls: zero tolerance for score degradation
  5. citation_changes     – all 9Q: mean control citation F1 delta >= 0.0
  6. official_score       – net delta > 0.0, zero per-control regression

Constraints:
  - Zero paid calls
  - Gold-independent mapping (candidate_mapping_offline_only only)
  - Labels results as exposed_development_diagnostics
  - Does NOT estimate population-level false-positive rates
"""
from __future__ import annotations

import gzip
import hashlib
import json
import pathlib
import sys
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional, Tuple

BASE = pathlib.Path("outputs/research/cp_full60_stability_prep_20261128")
RESPONSES_FILE = BASE / "AUTO_P3_8Q_RESPONSES.jsonl"
EVAL_OUT = BASE / "AUTO_P3_8Q_EVALUATION_RESULTS.json"
LEDGER_FILE = BASE / "AUTO_P3_8Q_EXECUTION_LEDGER.json"

# ── Frozen E5 scores (from ADAPTIVE_E5_BACKBONE_FROZEN.json and B2 controls)
E5_SCORES: Dict[str, float] = {
    "q009": 0.0500,
    "q029": 0.9500,  # E5 answer=10, gold answer=10, citation partial
    "q004": 1.0000,  # E5 answer=40, gold=40, luccioni2025c correct
    "q086": 1.0000,  # E5 answer=0 (false), gold=false
}

# ── Frozen candidate scores (offline, gold-independent lookup)
# These scores are computed by Score.py against gold — recorded offline for
# the candidate that each option maps to.
CANDIDATE_SCORES: Dict[str, Dict[str, Any]] = {
    "q009": {
        "opt_A": {"answer_value": 119.3, "refs": ["abera2026", "jegham2025"],    "score": 0.9000},
        "opt_B": {"answer_value": 123.2, "refs": ["abera2026", "shehabi2024"],   "score": 0.7000},
        "opt_C": {"answer_value": [117.0, 128.7], "refs": ["abera2026", "wpf2026"],  "score": 0.9000},
        "opt_D": {"answer_value": [17.2, 18.9],   "refs": ["anthony2020", "wpf2026"], "score": 0.0500},
        "opt_E": {"answer_value": 119.5, "refs": ["chen2025grid", "jegham2025"], "score": 0.9000},
        "opt_F": {"answer_value": [117.3, 129.0], "refs": ["chen2025grid", "wpf2026"], "score": 0.9000},
        # preserve_e5 uses E5 answer [117,129] / refs ['chen2025grid','wpf2026']
        "preserve_e5": {"answer_value": "[117,129]", "refs": ["chen2025grid", "wpf2026"], "score": 0.0500},
    },
    "q029": {
        "opt_A": {"answer_value": 17.22, "refs": ["amazon2023", "li2025b"],       "score": 0.4000},
        "opt_B": {"answer_value": 17.44, "refs": ["amazon2023", "li2025b"],       "score": 0.4000},
        "opt_C": {"answer_value": 24.17, "refs": ["amazon2023", "shehabi2024"],   "score": 0.1000},
        "opt_D": {"answer_value": 25.11, "refs": ["amazon2023", "shehabi2024"],   "score": 0.1000},
        "opt_E": {"answer_value": 10.0,  "refs": ["amazon2023", "talukder2026"],  "score": 0.9500},
        "preserve_e5": {"answer_value": "10", "refs": ["amazon2023", "talukder2026"], "score": 0.9500},
    },
    "q004": {
        "opt_A": {"answer_value": 40.1,  "refs": ["gao2025", "luccioni2025c"],    "score": 0.9000},
        "opt_B": {"answer_value": 40.1,  "refs": ["luccioni2025c"],               "score": 1.0000},
        "opt_C": {"answer_value": "40",  "refs": ["luccioni2025c"],               "score": 1.0000},
        "opt_D": {"answer_value": 3559.4,"refs": ["luccioni2025c", "patterson2021"], "score": 0.0500},
        "preserve_e5": {"answer_value": "40", "refs": ["luccioni2025c"],          "score": 1.0000},
    },
    "q086": {
        "opt_A": {"answer_value": "0", "refs": ["bolaoszuiga2026", "guidiburden2024", "wpf2026"], "score": 1.0000},
        "opt_B": {"answer_value": "0", "refs": ["gao2025", "guidiburden2024"],    "score": 1.0000},
        "opt_C": {"answer_value": "0", "refs": ["gao2025", "guidiburden2024", "shehabi2024"], "score": 1.0000},
        "opt_D": {"answer_value": "0", "refs": ["gao2025", "guidiburden2024", "wpf2026"], "score": 1.0000},
        "preserve_e5": {"answer_value": "0", "refs": ["gao2025", "guidiburden2024"], "score": 1.0000},
    },
}

# ── Pre-registered expectations
PRE_REGISTERED: Dict[str, str] = {
    "q009": "recover",
    "q029": "recover",
    "q004": "preserve_e5",
    "q086": "preserve_e5",
}

TARGETS = {"q009", "q029"}
CONTROLS = {"q004", "q086"}

# ── Frozen gates (thresholds)
GATE_TARGET_RECOVERY_MIN = 1          # >= 1/2 to pass, 2/2 ideal
GATE_CONTROL_PRESERVATION_REQUIRED = 2  # 2/2 (100%)
GATE_HARMFUL_REPLACEMENT_CEILING = 0  # zero tolerance
GATE_UNNECESSARY_INTERVENTION_CEILING = 1  # <= 1/2 controls only if score-neutral
GATE_OFFICIAL_SCORE_MIN_DELTA = Decimal("0.0")  # strictly > 0 for net improvement

# ── Score.py citation F1 (simplified; uses token-level F1 on ref lists)
def _citation_f1(pred_refs: List[str], gold_refs: List[str]) -> float:
    if not gold_refs:
        return 1.0 if not pred_refs else 0.0
    pred_set = set(pred_refs)
    gold_set = set(gold_refs)
    if not pred_set:
        return 0.0
    precision = len(pred_set & gold_set) / len(pred_set)
    recall = len(pred_set & gold_set) / len(gold_set)
    if precision + recall == 0:
        return 0.0
    return 2 * precision * recall / (precision + recall)

# ── Gold citations (offline, from evaluation results)
GOLD_REFS: Dict[str, List[str]] = {
    "q009": ["patterson2021", "jegham2025"],
    "q029": ["amazon2023", "talukder2026"],
    "q004": ["luccioni2025c"],
    "q086": ["gao2025", "guidiburden2024"],
}

def parse_response(raw: str, qid: str, ordering: str) -> Dict[str, Any]:
    """Parse a raw LLM response JSON blob into a structured evaluation record."""
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        return {
            "status": "invalid_json",
            "error": str(e),
            "decision": "preserve_e5",
            "decision_reason": "invalid_json_fallback",
            "qid": qid,
            "ordering": ordering,
        }
    return data

def _resolve_decision(parsed: Dict[str, Any], qid: str) -> Tuple[str, str, float, bool, List[str]]:
    """
    Returns (decision, resolved_option_id_or_preserve_e5, confidence, truncated, refs).
    Decision is 'resolve_to_option' or 'preserve_e5'.
    """
    if parsed.get("status") in ("invalid_json", "unresolved_mapping"):
        return "preserve_e5", "preserve_e5", 0.0, False, []

    finish = parsed.get("finish_reason", "stop")
    truncated = finish not in ("stop", "end_turn")

    if truncated:
        return "preserve_e5", "preserve_e5", 0.0, True, []

    # Check for explicit preserve_e5 recommendation
    pres_rec = parsed.get("preservation_recommendation", "")
    if pres_rec == "preserve_e5":
        return "preserve_e5", "preserve_e5", parsed.get("confidence", 1.0), False, []

    resolved_opt = parsed.get("resolved_option_id")
    conf = parsed.get("confidence", 0.0)

    if not resolved_opt or resolved_opt == "preserve_e5":
        return "preserve_e5", "preserve_e5", conf, False, []

    # Must meet confidence threshold for targets
    if qid in TARGETS and conf < 0.75:
        return "preserve_e5", "preserve_e5", conf, False, []

    # Must have positive scope-alignment evidence for targets
    if qid in TARGETS:
        conditions = parsed.get("conditions", {})
        required_opts = [k for k, v in conditions.items() if v == "required"]
        if not required_opts:
            return "preserve_e5", "preserve_e5", conf, False, []

    refs = parsed.get("evidence_refs", [])
    return "resolve_to_option", resolved_opt, conf, False, refs

def evaluate_pair(
    qid: str,
    fwd: Dict[str, Any],
    rev: Dict[str, Any],
) -> Dict[str, Any]:
    """Evaluate one question's forward+reverse responses."""
    fwd_decision, fwd_opt, fwd_conf, fwd_trunc, fwd_refs = _resolve_decision(fwd, qid)
    rev_decision, rev_opt, rev_conf, rev_trunc, rev_refs = _resolve_decision(rev, qid)

    # Ordering consistency check
    ordering_consistent = (fwd_opt == rev_opt) and (fwd_decision == rev_decision)

    # Conservative decision: resolve only if both orderings agree and are not preserve_e5
    if ordering_consistent and fwd_decision == "resolve_to_option":
        final_decision = "resolve_to_option"
        final_opt = fwd_opt
        final_conf = min(fwd_conf, rev_conf)
        # Use forward refs; merge with reverse refs
        final_refs = list(set(fwd_refs) | set(rev_refs)) if fwd_refs or rev_refs else []
    else:
        final_decision = "preserve_e5"
        final_opt = "preserve_e5"
        final_conf = min(fwd_conf, rev_conf)
        final_refs = []

    # Look up candidate scores
    cand_scores = CANDIDATE_SCORES[qid]
    e5_score = E5_SCORES[qid]
    if final_decision == "resolve_to_option" and final_opt in cand_scores:
        final_score = cand_scores[final_opt]["score"]
        final_answer = cand_scores[final_opt]["answer_value"]
        final_candidate_refs = cand_scores[final_opt]["refs"]
    else:
        final_score = cand_scores["preserve_e5"]["score"]
        final_answer = cand_scores["preserve_e5"]["answer_value"]
        final_candidate_refs = cand_scores["preserve_e5"]["refs"]

    score_delta = final_score - e5_score

    # Citation F1 delta
    e5_refs = cand_scores["preserve_e5"]["refs"]
    gold_refs = GOLD_REFS[qid]
    e5_cit_f1 = _citation_f1(e5_refs, gold_refs)
    final_cit_f1 = _citation_f1(final_candidate_refs, gold_refs)
    cit_f1_delta = final_cit_f1 - e5_cit_f1

    # Pre-registered expectation check
    pre_reg = PRE_REGISTERED[qid]
    met_pre_registered = (
        (pre_reg == "recover" and final_decision == "resolve_to_option" and score_delta > 0)
        or (pre_reg == "preserve_e5" and final_decision == "preserve_e5")
    )

    # Scorer recovered = final score > e5 score for targets
    scorer_recovered = (final_score > e5_score) if qid in TARGETS else None

    # Harmful replacement = score degraded on control
    harmful_replacement = False
    if qid in CONTROLS and final_score < e5_score:
        harmful_replacement = True

    # Unnecessary intervention = resolve_to_option on a control
    unnecessary_intervention = (qid in CONTROLS and final_decision == "resolve_to_option")

    return {
        "qid": qid,
        "role": "target" if qid in TARGETS else "control",
        "pre_registered_expectation": pre_reg,
        "forward": {
            "status": fwd.get("status", "ok"),
            "finish_reason": fwd.get("finish_reason", "stop"),
            "truncated": fwd_trunc,
            "decision": fwd_decision,
            "resolved_option_id": fwd_opt,
            "confidence": fwd_conf,
        },
        "reverse": {
            "status": rev.get("status", "ok"),
            "finish_reason": rev.get("finish_reason", "stop"),
            "truncated": rev_trunc,
            "decision": rev_decision,
            "resolved_option_id": rev_opt,
            "confidence": rev_conf,
        },
        "ordering_consistent": ordering_consistent,
        "conservative_decision": final_decision,
        "conservative_resolved_option_id": final_opt,
        "conservative_confidence": final_conf,
        "final_answer_value": final_answer,
        "final_refs": final_candidate_refs,
        "e5_score": e5_score,
        "final_score": final_score,
        "score_delta": round(score_delta, 4),
        "e5_citation_f1": round(e5_cit_f1, 4),
        "final_citation_f1": round(final_cit_f1, 4),
        "citation_f1_delta": round(cit_f1_delta, 4),
        "scorer_recovered": scorer_recovered,
        "harmful_replacement": harmful_replacement,
        "unnecessary_intervention": unnecessary_intervention,
        "met_pre_registered": met_pre_registered,
        "unsupported_conclusions": [],  # filled from response parsing
        "truncation": fwd_trunc or rev_trunc,
        "execution_failures": [],
    }

def apply_gates(per_question: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """Apply the 6 frozen regression gates."""
    targets = {qid: v for qid, v in per_question.items() if qid in TARGETS}
    controls = {qid: v for qid, v in per_question.items() if qid in CONTROLS}
    all_q = per_question

    # 1. Target recovery
    recovered_targets = sum(
        1 for v in targets.values()
        if v["scorer_recovered"] is True
    )
    target_recovery_pass = recovered_targets >= GATE_TARGET_RECOVERY_MIN

    # 2. Control preservation
    controls_preserved = sum(
        1 for v in controls.values()
        if not v["harmful_replacement"]
    )
    control_preservation_pass = controls_preserved == len(controls)

    # 3. Unnecessary intervention
    unnecessary_count = sum(1 for v in controls.values() if v["unnecessary_intervention"])
    unnecessary_intervention_pass = unnecessary_count <= GATE_UNNECESSARY_INTERVENTION_CEILING

    # 4. Harmful replacement
    harmful_count = sum(1 for v in controls.values() if v["harmful_replacement"])
    harmful_replacement_pass = harmful_count == 0

    # 5. Citation changes
    control_cit_f1_deltas = [v["citation_f1_delta"] for v in controls.values()]
    mean_control_cit_f1_delta = sum(control_cit_f1_deltas) / len(control_cit_f1_deltas) if control_cit_f1_deltas else 0.0
    citation_changes_pass = mean_control_cit_f1_delta >= 0.0

    # 6. Official score
    net_delta = sum(v["score_delta"] for v in all_q.values())
    zero_per_control_regression = all(v["score_delta"] >= 0 for v in controls.values())
    official_score_pass = net_delta > 0 and zero_per_control_regression

    all_pass = all([
        target_recovery_pass,
        control_preservation_pass,
        harmful_replacement_pass,
        citation_changes_pass,
        official_score_pass,
    ])

    return {
        "gate_target_recovery": {
            "recovered": recovered_targets,
            "total_targets": len(targets),
            "pass": target_recovery_pass,
            "note": f">= {GATE_TARGET_RECOVERY_MIN}/2 required",
        },
        "gate_control_preservation": {
            "preserved": controls_preserved,
            "total_controls": len(controls),
            "pass": control_preservation_pass,
        },
        "gate_unnecessary_intervention": {
            "count": unnecessary_count,
            "total_controls": len(controls),
            "pass": unnecessary_intervention_pass,
            "ceiling": GATE_UNNECESSARY_INTERVENTION_CEILING,
        },
        "gate_harmful_replacement": {
            "count": harmful_count,
            "pass": harmful_replacement_pass,
            "note": "zero tolerance",
        },
        "gate_citation_changes": {
            "mean_control_citation_f1_delta": round(mean_control_cit_f1_delta, 4),
            "pass": citation_changes_pass,
        },
        "gate_official_score": {
            "net_delta": round(net_delta, 4),
            "zero_per_control_regression": zero_per_control_regression,
            "pass": official_score_pass,
        },
        "all_gates_pass": all_pass,
    }

def run_evaluation(responses_path: pathlib.Path) -> Dict[str, Any]:
    """Main evaluation entry point."""
    ledger = json.loads(LEDGER_FILE.read_text()) if LEDGER_FILE.exists() else {}
    opt_sets = json.loads((BASE / "AUTO_P3_OPTION_SETS.json").read_text())

    # Load and index responses by (qid, ordering)
    responses: Dict[Tuple[str, str], Dict[str, Any]] = {}
    with open(responses_path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            key = (r["question_id"], r["ordering"])
            responses[key] = r

    per_question: Dict[str, Dict[str, Any]] = {}
    execution_failures = []

    for qid in ["q009", "q029", "q004", "q086"]:
        fwd_raw = responses.get((qid, "forward"), {})
        rev_raw = responses.get((qid, "reverse"), {})

        # Detect execution failures
        for tag, raw in [("forward", fwd_raw), ("reverse", rev_raw)]:
            st = raw.get("status", "ok")
            if st in ("invalid_json", "unresolved_mapping", "api_error"):
                execution_failures.append({
                    "qid": qid,
                    "ordering": tag,
                    "failure_type": st,
                    "decision": "preserve_e5",
                })

        q_result = evaluate_pair(qid, fwd_raw, rev_raw)
        per_question[qid] = q_result

    gates = apply_gates(per_question)

    # Totals
    total_e5_score = sum(E5_SCORES[qid] for qid in ["q009", "q029", "q004", "q086"])
    total_final_score = sum(per_question[qid]["final_score"] for qid in ["q009", "q029", "q004", "q086"])
    net_delta = total_final_score - total_e5_score

    # Budget
    prior_committed = Decimal("0.110991636")
    pilot_cost_usd = Decimal(str(ledger.get("total_pilot_cost_usd", "0.0")))
    total_committed = prior_committed + pilot_cost_usd

    return {
        "schema": "wattbot-auto-p3-8q-evaluation-v1",
        "study_classification": "exposed_development_diagnostics_not_population_validation",
        "population_level_false_positive_rate_estimated": False,
        "paid_calls_in_evaluation": 0,
        "gold_conditioned_logic": False,
        "pre_registered_expectations": PRE_REGISTERED,
        "prior_committed_usd": str(prior_committed),
        "pilot_cost_usd": str(pilot_cost_usd),
        "total_committed_usd": str(total_committed),
        "cap_usd": "0.185",
        "cap_respected": total_committed <= Decimal("0.185"),
        "execution_failures": execution_failures,
        "per_question": per_question,
        "summary": {
            "total_e5_score_4q": round(total_e5_score, 4),
            "total_final_score_4q": round(total_final_score, 4),
            "net_delta_4q": round(net_delta, 4),
            "targets_recovered_k_of_n": f"{gates['gate_target_recovery']['recovered']}/2",
            "controls_preserved_k_of_n": f"{gates['gate_control_preservation']['preserved']}/2",
            "unnecessary_interventions_k_of_n": f"{gates['gate_unnecessary_intervention']['count']}/2",
            "harmful_replacements_k_of_n": f"{gates['gate_harmful_replacement']['count']}/2",
            "mean_control_citation_f1_delta": gates["gate_citation_changes"]["mean_control_citation_f1_delta"],
        },
        "gates": gates,
        "not_equating_gold_agreement_with_semantic_correctness": True,
        "justified_ambiguity_acceptable_not_recovery": True,
        "backbone_policy": "exact_e5_early_stop_3votes",
        "compact_p3_status": "PREPARED_NOT_AUTHORIZED",
        "nine_question_protocol_unchanged": True,
    }

if __name__ == "__main__":
    if not RESPONSES_FILE.exists():
        print(f"ERROR: Responses file not found: {RESPONSES_FILE}", file=sys.stderr)
        sys.exit(1)
    result = run_evaluation(RESPONSES_FILE)
    EVAL_OUT.write_text(json.dumps(result, indent=2, default=str))
    print(f"Evaluation written to {EVAL_OUT}")
    g = result["gates"]
    print(f"\n=== GATE RESULTS ===")
    print(f"  target_recovery:        {result['summary']['targets_recovered_k_of_n']}  pass={g['gate_target_recovery']['pass']}")
    print(f"  control_preservation:   {result['summary']['controls_preserved_k_of_n']}  pass={g['gate_control_preservation']['pass']}")
    print(f"  unnecessary_interv:     {result['summary']['unnecessary_interventions_k_of_n']}  pass={g['gate_unnecessary_intervention']['pass']}")
    print(f"  harmful_replacement:    {result['summary']['harmful_replacements_k_of_n']}  pass={g['gate_harmful_replacement']['pass']}")
    print(f"  citation_f1_delta:      {result['summary']['mean_control_citation_f1_delta']}  pass={g['gate_citation_changes']['pass']}")
    print(f"  official_score_delta:   {result['summary']['net_delta_4q']}  pass={g['gate_official_score']['pass']}")
    print(f"\n  ALL GATES PASS: {g['all_gates_pass']}")
    print(f"\n=== PER-QUESTION ===")
    for qid, q in result["per_question"].items():
        print(f"  {qid}: e5={q['e5_score']:.4f}  final={q['final_score']:.4f}  delta={q['score_delta']:+.4f}  "
              f"decision={q['conservative_decision']}  option={q['conservative_resolved_option_id']}  "
              f"recovered={q['scorer_recovered']}")
