"""Offline adaptive E5 replay on the 59-question x 5-sample native stability store.

Zero paid calls. Evaluates sequential early-stopping policies against static E5
(strict majority of exact parsed answer_value over 5 samples; fallback to sample[0]).
"""
from __future__ import annotations

import collections
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"
STABILITY_PATH = P / "STABILITY_59_F1_RESULTS.json"
OUT_PATH = P / "ADAPTIVE_E5_REPLAY.json"


def _sample_cost_usd(s: dict[str, Any]) -> float:
    c = s.get("cost")
    if c is not None:
        return float(c)
    u = s.get("usage") or {}
    if u.get("cost") is not None:
        return float(u["cost"])
    pt = int(u.get("prompt_tokens") or 0)
    ct = int(u.get("completion_tokens") or 0)
    return pt * 3.6e-8 + ct * 5e-7


def _replay_policy(
    samples: list[dict[str, Any]],
    *,
    policy_name: str,
) -> dict[str, Any]:
    """Simulate sequential sampling over the 5 frozen samples in order."""
    n_max = len(samples)
    used: list[dict[str, Any]] = []
    winner: dict[str, Any] | None = None
    stopped_early = False
    reason = "exhausted_5"

    for idx, s in enumerate(samples, start=1):
        used.append(s)
        vals = collections.Counter(x["parsed"]["answer_value"] for x in used)
        top_val, top_cnt = vals.most_common(1)[0]

        if policy_name == "exact_e5_early_stop_3votes":
            # Mathematically identical to E5 strict majority:
            # once any value has >= 3 votes out of 5, no other value can reach >= 3.
            if top_cnt >= 3:
                winner = next(x for x in used if x["parsed"]["answer_value"] == top_val)
                stopped_early = idx < n_max
                reason = f"reached_3_votes_at_k={idx}"
                break
        elif policy_name == "adaptive_2agree_else_3of5":
            # Stop at k=2 if s1 == s2; otherwise continue until 3 votes or k=5.
            if idx == 2 and top_cnt == 2:
                winner = used[0]
                stopped_early = True
                reason = "agreed_2_of_2"
                break
            if idx >= 3 and top_cnt >= 3:
                winner = next(x for x in used if x["parsed"]["answer_value"] == top_val)
                stopped_early = idx < n_max
                reason = f"reached_3_votes_at_k={idx}"
                break
        elif policy_name == "adaptive_2agree_else_2of3_else_3of5":
            # Stop at k=2 if 2/2, at k=3 if 2/3, at k=4 if 3/4, else k=5.
            if idx == 2 and top_cnt == 2:
                winner = used[0]
                stopped_early = True
                reason = "agreed_2_of_2"
                break
            if idx == 3 and top_cnt >= 2:
                winner = next(x for x in used if x["parsed"]["answer_value"] == top_val)
                stopped_early = True
                reason = f"majority_at_k=3_cnt={top_cnt}"
                break
            if idx == 4 and top_cnt >= 3:
                winner = next(x for x in used if x["parsed"]["answer_value"] == top_val)
                stopped_early = True
                reason = "reached_3_votes_at_k=4"
                break
        else:
            raise ValueError(f"Unknown policy: {policy_name}")

    if winner is None:
        vals = collections.Counter(x["parsed"]["answer_value"] for x in used)
        max_cnt = max(vals.values())
        if max_cnt > len(used) / 2:
            maj_vals = [v for v, c in vals.items() if c == max_cnt]
            winner = next(x for x in used if x["parsed"]["answer_value"] in maj_vals)
            reason = f"majority_at_k={len(used)}"
        else:
            winner = used[0]
            reason = f"no_majority_fallback_sample0_at_k={len(used)}"

    cost_used = sum(_sample_cost_usd(x) for x in used)
    cost_all5 = sum(_sample_cost_usd(x) for x in samples)
    return {
        "samples_used": len(used),
        "stopped_early": stopped_early,
        "reason": reason,
        "answer": winner["parsed"]["answer_value"],
        "refs": winner["parsed"]["ref_id"],
        "correct": bool(winner["correct"]),
        "f1": float(winner["f1"]),
        "official_score": float(winner["official_score"]),
        "cost_used_usd": round(cost_used, 9),
        "cost_all5_usd": round(cost_all5, 9),
    }


def main() -> None:
    stab = json.loads(STABILITY_PATH.read_text(encoding="utf-8"))
    questions = stab["questions"]
    assert len(questions) == 59

    policies = (
        "exact_e5_early_stop_3votes",
        "adaptive_2agree_else_3of5",
        "adaptive_2agree_else_2of3_else_3of5",
    )

    summary_by_policy: dict[str, Any] = {}
    per_question_diffs: dict[str, list[dict[str, Any]]] = {p: [] for p in policies}

    for pol in policies:
        rows = []
        for q in questions:
            qid = q["question_id"]
            e5 = q["ensemble"]
            r = _replay_policy(q["samples"], policy_name=pol)
            score_delta = round(r["official_score"] - float(e5["score"]), 8)
            ans_match = r["answer"] == e5["answer"]
            rows.append({"question_id": qid, "e5": e5, "replay": r, "score_delta": score_delta})
            if not ans_match or abs(score_delta) > 1e-9:
                per_question_diffs[pol].append({
                    "question_id": qid,
                    "e5_answer": e5["answer"],
                    "e5_score": e5["score"],
                    "replay_answer": r["answer"],
                    "replay_score": r["official_score"],
                    "score_delta": score_delta,
                    "samples_used": r["samples_used"],
                    "reason": r["reason"],
                })

        n = len(rows)
        total_samples_used = sum(x["replay"]["samples_used"] for x in rows)
        total_samples_e5 = sum(len(q["samples"]) for q in questions)
        total_cost_used = sum(x["replay"]["cost_used_usd"] for x in rows)
        total_cost_e5 = sum(x["replay"]["cost_all5_usd"] for x in rows)
        summary_by_policy[pol] = {
            "n_questions": n,
            "total_samples_used": total_samples_used,
            "total_samples_static_e5": total_samples_e5,
            "mean_samples_per_question": round(total_samples_used / n, 4),
            "sample_savings_k_of_n": f"{total_samples_e5 - total_samples_used}/{total_samples_e5}",
            "accuracy": round(sum(x["replay"]["correct"] for x in rows) / n, 6),
            "citation_f1": round(sum(x["replay"]["f1"] for x in rows) / n, 6),
            "official_score": round(sum(x["replay"]["official_score"] for x in rows) / n, 6),
            "static_e5_accuracy": round(sum(x["e5"]["correct"] for x in rows) / n, 6),
            "static_e5_official_score": round(sum(x["e5"]["score"] for x in rows) / n, 6),
            "score_delta_vs_static_e5": round(
                sum(x["replay"]["official_score"] - float(x["e5"]["score"]) for x in rows) / n, 6
            ),
            "exact_answer_match_vs_e5_k_of_n": f"{sum(1 for x in rows if x['replay']['answer'] == x['e5']['answer'])}/{n}",
            "cost_used_usd": round(total_cost_used, 6),
            "cost_static_e5_usd": round(total_cost_e5, 6),
            "diffs_vs_static_e5": per_question_diffs[pol],
        }

    out = {
        "schema": "wattbot-adaptive-e5-replay-v1",
        "paid_calls": 0,
        "source": str(STABILITY_PATH.relative_to(ROOT)),
        "policies": summary_by_policy,
    }
    OUT_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary_by_policy, indent=2))


if __name__ == "__main__":
    main()
