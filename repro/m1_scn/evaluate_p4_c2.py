"""Offline evaluation of P4-C2 against P4-C1, saved E5 answers, and native stability."""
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

import Score as sc  # noqa: E402
from repro.stage15.stage15_runner import ModelResponseError, parse_native_answer  # noqa: E402
from repro.stage17.submit_pipeline import load_metadata_index, validate_and_ground_citations  # noqa: E402

P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"
STABILITY_PATH = P / "STABILITY_59_F1_RESULTS.json"
GOLD_PATH = ROOT / "outputs/research/cp_offline_review_20261128/gold_exposed_60.json"
CP_ARC = P / "FROZEN_60_PINNED_REQUESTS.jsonl.gz"

COHORT = ("q009", "q029", "q004", "q086")


def main() -> None:
    gold = json.loads(GOLD_PATH.read_text(encoding="utf-8"))
    meta = load_metadata_index()
    cp_reqs = {r["question_id"]: r["request"] for r in (json.loads(l) for l in gzip.open(CP_ARC, "rt", encoding="utf-8"))}
    stab = {q["question_id"]: q for q in json.loads(STABILITY_PATH.read_text(encoding="utf-8"))["questions"]}
    c1_eval = json.loads((P / "P4_EVALUATION_RESULTS.json").read_text(encoding="utf-8"))
    c1_resps = {json.loads(l)["question_id"]: json.loads(l) for l in (P / "P4_RESPONSES.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
    ledger = json.loads((P / "P4_C2_EXECUTION_LEDGER.json").read_text(encoding="utf-8"))
    resps = {json.loads(l)["question_id"]: json.loads(l) for l in (P / "P4_C2_RESPONSES.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}

    c2_cost = sum((Decimal(e["actual_cost_usd"]) for e in ledger["entries"] if e["status"] == "completed"), Decimal("0"))
    prior_committed = Decimal(ledger["prior_committed_usd"])

    per_q: dict[str, Any] = {}
    for qid in COHORT:
        g = gold[qid]
        r = resps[qid]
        visible = set(re.findall(r"\[ref_id=([A-Za-z0-9_.-]+)", cp_reqs[qid]["messages"][1]["content"]))
        try:
            parsed = parse_native_answer(r["raw_content"], g["question"], g["answer_unit"], deterministic_v2=True)
            parse_ok = True
        except ModelResponseError:
            parsed = {
                "answer": "is_blank",
                "answer_value": "is_blank",
                "answer_unit": g["answer_unit"],
                "ref_id": "is_blank",
                "ref_url": "is_blank",
                "supporting_materials": "is_blank",
                "explanation": "parse failure",
            }
            parse_ok = False

        grounded, cit_audit = validate_and_ground_citations(parsed, visible_refs=visible, metadata_index=meta)
        sub = {"answer_value": grounded["answer_value"], "answer_unit": g["answer_unit"], "ref_id": grounded["ref_id"]}
        bits = sc.row_bits(g, sub)
        pr, rc, f1 = sc.ref_prf(g["ref_id"], grounded["ref_id"])
        off_score = round(0.75 * float(bits["val"]) + 0.20 * float(f1) + 0.05 * float(bits["na"]), 6)

        st = stab[qid]
        e5 = st["ensemble"]
        e5_score = float(e5["score"])
        c1q = c1_eval["questions"][qid]

        c1_parsed = parse_native_answer(c1_resps[qid]["raw_content"], g["question"], g["answer_unit"], deterministic_v2=True)

        cited_list = sorted(sc.canon_refs(grounded["ref_id"]))
        all_visible_grounded = bool(cited_list) and all(ref in visible for ref in cited_list)

        per_q[qid] = {
            "role": "target" if qid in ("q009", "q029") else "control",
            "parse_ok": parse_ok,
            "finish_reason": r["finish_reason"],
            "c2_answer_value": grounded["answer_value"],
            "c2_ref_id": cited_list,
            "c2_val_correct": bool(bits["val"]),
            "c2_citation_f1": round(float(f1), 6),
            "c2_official_score": off_score,
            "c2_explanation": grounded.get("explanation"),
            "all_cited_sources_visible_grounded": all_visible_grounded,
            "c1_answer_value": c1q["p4_answer_value"],
            "c1_ref_id": c1q["p4_ref_id"],
            "c1_official_score": c1q["p4_official_score"],
            "c1_explanation": c1_parsed.get("explanation"),
            "e5_answer": e5["answer"],
            "e5_score": e5_score,
            "native_5_accuracy": st["accuracy"],
            "native_5_score_mean": st["score_mean"],
            "delta_vs_e5": round(off_score - e5_score, 6),
            "delta_vs_c1": round(off_score - float(c1q["p4_official_score"]), 6),
            "usage": r["usage"],
            "actual_cost_usd": r["actual_cost_usd"],
            "elapsed_seconds": r["elapsed_seconds"],
        }

    targets_recovered = sum(1 for q in ("q009", "q029") if per_q[q]["c2_val_correct"])
    controls_preserved = sum(1 for q in ("q004", "q086") if per_q[q]["c2_val_correct"] and per_q[q]["delta_vs_e5"] >= 0.0)
    all_grounded = all(per_q[q]["all_cited_sources_visible_grounded"] for q in COHORT)
    net_delta = round(sum(per_q[q]["delta_vs_e5"] for q in COHORT), 6)
    mean_delta = round(net_delta / len(COHORT), 6)

    gates = {
        "target_recovery_ge_1_of_2": targets_recovered >= 1,
        "targets_recovered_k_of_n": f"{targets_recovered}/2",
        "control_preservation_2_of_2": controls_preserved == 2,
        "controls_preserved_k_of_n": f"{controls_preserved}/2",
        "source_grounding_all_4": all_grounded,
        "positive_net_official_score_delta": net_delta > 0.0,
        "net_official_score_delta_vs_e5": net_delta,
        "mean_official_score_delta_vs_e5": mean_delta,
        "ALL_FROZEN_GATES_PASSED": (
            targets_recovered >= 1 and controls_preserved == 2 and all_grounded and net_delta > 0.0
        ),
    }

    out = {
        "schema": "wattbot-p4-c2-evaluation-v1",
        "ledger_status": ledger["status"],
        "p4_c2_cost_usd": str(c2_cost),
        "prior_committed_usd": str(prior_committed),
        "total_committed_usd": str(prior_committed + c2_cost),
        "cap_usd": ledger["cap_usd"],
        "frozen_acceptance_gates": gates,
        "questions": per_q,
    }
    (P / "P4_C2_EVALUATION_RESULTS.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "ledger_status": out["ledger_status"],
        "p4_c2_cost_usd": out["p4_c2_cost_usd"],
        "total_committed_usd": out["total_committed_usd"],
        "frozen_acceptance_gates": gates,
        "summary": {
            q: {
                "c2_val": per_q[q]["c2_answer_value"],
                "c2_refs": per_q[q]["c2_ref_id"],
                "c2_score": per_q[q]["c2_official_score"],
                "c1_val": per_q[q]["c1_answer_value"],
                "c1_score": per_q[q]["c1_official_score"],
                "e5_val": per_q[q]["e5_answer"],
                "e5_score": per_q[q]["e5_score"],
                "delta_vs_e5": per_q[q]["delta_vs_e5"],
                "delta_vs_c1": per_q[q]["delta_vs_c1"],
            }
            for q in COHORT
        },
    }, indent=2))


if __name__ == "__main__":
    main()
