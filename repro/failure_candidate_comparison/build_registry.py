"""Phase 1: machine-verifiable historical failure registry from official scored artifacts.

Reads only per-question rows written by the official scorer (Score.py sha 73f3099a...)
after each run's prediction freeze, plus cohort manifests for question wording.
Does not open data/raw/train_QA.csv. Each experiment is its own cohort.
"""
from __future__ import annotations

import csv
import glob
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
R = ROOT / "outputs/research"
OUT = R / "failure_candidate_comparison"
INVESTIGATE = ["q014", "q027", "q057", "q085", "q133", "q153", "q220", "q243", "q289", "q355", "q389", "q416",
               "q430", "q460", "q469", "q474", "q482", "q496", "q516", "q536", "q565"]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_csv(path: Path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def truthy(v) -> bool:
    return v is True or str(v).strip().lower() == "true"


def questions_text():
    text = {}
    for path in sorted(glob.glob(str(R / "**/FRESH_COHORT_MANIFEST.json"), recursive=True)):
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        for q in data.get("selected_questions", []):
            text.setdefault(q["id"], (q["question"], q.get("answer_unit"), str(Path(path).relative_to(ROOT))))
    return text


def experiments():
    """(experiment, cohort description, source artifact, arms, baseline arm, rows)."""
    out = []
    # --- Stage 8C A/B/C (completed and scored in revision 001; earlier "partial" notes are superseded)
    p = R / "stage8c_fresh_abc/runs/run_stage8c_abc_20261120T172445Z_703a1ca2/scoring/PER_QUESTION_COMPARISON_REVISION_001.csv"
    rows = [{"question_id": r["question_id"], "arms": {a: (r[f"{a}_answer"], r[f"{a}_citations"], r[f"{a}_correct"] == "1",
                                                           r[f"{a}_citation_f1"], None) for a in "ABC"},
             "reference": None, "question": r["question"]} for r in read_csv(p)]
    out.append(("stage8c_A_B_C", p, ["A", "B", "C"], "A", rows))
    # --- Stage 8D AX-six five-question partial evaluation
    p = R / "stage8d_ax_six_v1/five_question_partial_evaluation_20261121/FIVE_QUESTION_SCORE_RECEIPT.json"
    data = json.loads(p.read_text(encoding="utf-8-sig"))
    rows = [{"question_id": r["question_id"], "arms": {a: (r[f"{a}_answer"], r.get(f"{a}_citations"), r[f"{a}_correct"],
                                                           r[f"{a}_citation_f1"], None) for a in ("A", "X")},
             "reference": r.get("ground_truth_answer")} for r in data["per_question"]]
    out.append(("stage8d_AX_five_question", p, ["A", "X"], "A", rows))
    # --- Pre-Stage-8 paid pilots (long format: one row per id x arm)
    for name, rel in (("round2b_paired_pilot", "round2b_paired_pilot/PAIRED_EVALUATION.csv"),
                      ("round2e2_paid_pilot", "round2e2_paid_pilot/PAIRED_EVALUATION.csv")):
        p = R / rel
        long = read_csv(p)
        arms = sorted({r["arm"] for r in long})
        by_q = {}
        for r in long:
            by_q.setdefault(r["id"], {})[r["arm"]] = (r["answer_value"], r["ref_id"], r["value_correct"],
                                                      r["citation_f1"], r["official_score"])
        rows = [{"question_id": q, "arms": v, "reference": None} for q, v in sorted(by_q.items()) if len(v) == len(arms)]
        out.append((name, p, arms, "CONTROL" if "CONTROL" in arms else arms[0], rows))
    p = R / "final_pipeline_simplification/PER_QUESTION_SCORE.csv"
    rows = [{"question_id": r["id"], "arms": {"FINAL": (r["predicted_answer_value"], r["predicted_ref_id"],
                                                        r["answer_correct"], r["citation_f1"], r["official_row_score"])},
             "reference": None} for r in read_csv(p)]
    out.append(("final_pipeline_simplification", p, ["FINAL"], "FINAL", rows))
    p = R / "native_vs_proof_architecture/PAIRED_20_QUESTION_MATRIX.csv"
    rows = [{"question_id": r["question_id"], "question": r["question"], "arms": {
        "native": (r["native_answer_value"], r["native_citation_ids"], r["native_label_correct"], None, None),
        "proof": (r["proof_pre_operand_answer_value"], r["proof_citation_ids"], r["proof_label_correct"], None, None),
        "proof_only": (r["proof_only_current_final"], r["proof_only_citation_ids"], r["proof_only_label_correct"], None,
                       r["official_proof_only_row_score"])}, "reference": None} for r in read_csv(p)]
    out.append(("native_vs_proof_20q", p, ["native", "proof", "proof_only"], "native", rows))
    p = R / "backbone_duel_20261114/paired_evaluation.json"
    data = json.loads(p.read_text(encoding="utf-8-sig"))
    arms = list(data["candidates"])
    by_q = {}
    for a in arms:
        for r in data["candidates"][a]["per_question"]:
            by_q.setdefault(r["id"], {})[a] = (r.get("answer_value"), r.get("ref_id"), r["value_correct"],
                                               r["citation_f1"], r["official_row_score"])
    rows = [{"question_id": q, "arms": v, "reference": None} for q, v in sorted(by_q.items()) if len(v) == len(arms)]
    out.append(("backbone_duel_20261114", p, arms, arms[0], rows))
    p = R / "native_ab_a_vs_d/run_20261121T202047Z_final_b78a5c5b/PAIRED_SCORES.csv"
    rows = [{"question_id": r["question_id"], "arms": {
        "A_native": (r["A_answer"], None, r["A_correct"], r["A_citation_f1"], r["A_row_score"]),
        "D_P": (r["D_answer"], None, r["D_correct"], r["D_citation_f1"], r["D_row_score"])}, "reference": None}
        for r in read_csv(p)]
    out.append(("stage8d_A_vs_DP", p, ["A_native", "D_P"], "A_native", rows))
    p = R / "native_multiarm_fresh_cohort/run_20261121T211524Z_multiarm_9539c7dc/PAIRED_COMPARISON.csv"
    arms = ["A_native", "D_P", "E_P", "F_P", "G_P"]
    rows = [{"question_id": r["question_id"], "arms": {a: (r[f"{a}_answer"], r[f"{a}_citations"], r[f"{a}_correct"],
                                                           r[f"{a}_citation_f1"], r[f"{a}_row_score"]) for a in arms},
             "reference": None} for r in read_csv(p)]
    out.append(("stage8f_multiarm", p, arms, "A_native", rows))
    p = R / "stage9_native_ab/stage9_native_ab_20261122T021512Z_4e7622ab/PAIRED_SCORES.csv"
    rows = [{"question_id": r["question_id"], "arms": {a: (r[f"{a}_answer"], r[f"{a}_citations"], r[f"{a}_correct"],
                                                           r[f"{a}_citation_f1"], None) for a in ("A", "B")},
             "reference": r["ground_truth"]} for r in read_csv(p)]
    out.append(("stage9_A_vs_B", p, ["A", "B"], "A", rows))
    for name, rel in (("stage9_B_BD_BF", "stage9_b_bd_bf_native/stage9_b_bd_bf_253cc83f_666bd47f/OFFICIAL_SCORES.json"),
                      ("option_c_B_BD_BF", "full_development_evaluation/paid_runs/option_c_6e7b8f003a29/OFFICIAL_SCORES.json")):
        p = R / rel
        data = json.loads(p.read_text(encoding="utf-8-sig"))
        rows = [{"question_id": r["question_id"], "arms": {a: (r[f"{a}_answer"], r[f"{a}_citations"], r[f"{a}_correct"],
                                                               r.get(f"{a}_citation_f1"), r.get(f"{a}_official_row_score"))
                                                           for a in ("B", "BD", "BF")},
                 "reference": r.get("ground_truth")} for r in data["paired"]]
        out.append((name, p, ["B", "BD", "BF"], "B", rows))
    p = R / "full_development_evaluation/paid_runs/option_c_6e7b8f003a29/proof_phase/OFFICIAL_SCORES_P1.json"
    data = json.loads(p.read_text(encoding="utf-8-sig"))
    arms = [a for a, v in data["scores"].items() if isinstance(v, dict) and "per_question" in v]
    by_q = {}
    for a in arms:
        for r in data["scores"][a]["per_question"]:
            # Values are not stored per row; the artifact's own false_abstention flag decides blankness.
            value = "is_blank" if r.get("false_abstention") else r.get("answer_value", "NONBLANK_VALUE_NOT_IN_ARTIFACT")
            by_q.setdefault(r["id"], {})[a] = (value, r.get("ref_id"), r["value_correct"],
                                               r["citation_f1"], r["official_row_score"])
    rows = [{"question_id": q, "arms": v, "reference": None} for q, v in sorted(by_q.items()) if len(v) == len(arms)]
    out.append(("option_c_proof_phase", p, arms, arms[0], rows))
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / "HISTORICAL_FAILURE_REGISTRY.csv"
    if target.exists():
        raise SystemExit("Registry exists; never overwrite")
    text = questions_text()
    registry, summary = [], {}
    evaluated = {}
    for exp, path, arms, base, rows in experiments():
        summary[exp] = {"source": str(path.relative_to(ROOT)), "source_sha256": sha(path), "questions": len(rows),
                        "arms": arms, "correct": {a: sum(truthy(r["arms"][a][2]) for r in rows) for a in arms}}
        for r in rows:
            qid = r["question_id"]
            evaluated.setdefault(qid, []).append(exp)
            states = {a: truthy(r["arms"][a][2]) for a in arms}
            if all(states.values()):
                continue  # registry holds failures and regressions only
            for a in arms:
                ans, cites, correct, f1, row_score = r["arms"][a]
                blank = str(ans).strip().lower() == "is_blank"
                ok = truthy(correct)
                registry.append({
                    "experiment": exp, "question_id": qid, "question": r.get("question") or text.get(qid, ("UNKNOWN",))[0],
                    "answer_unit": text.get(qid, (None, None))[1], "arm": a, "baseline_arm": base,
                    "prediction": ans, "citations": cites if cites is not None else "NOT_IN_ARTIFACT",
                    "reference_answer": r["reference"] if r["reference"] is not None else "NOT_IN_SCORING_ARTIFACT",
                    "answer_correct": ok, "citation_f1": f1, "official_row_score":
                        row_score if row_score is not None else "NOT_IN_ARTIFACT",
                    "false_abstention": blank and not ok, "incorrect_nonblank": (not blank) and not ok,
                    "classification": "PASS" if ok else ("FAIL_FALSE_ABSTENTION" if blank else "FAIL_INCORRECT_NONBLANK"),
                    "regression_vs_baseline": (a != base) and states[base] and not ok,
                    "fix_vs_baseline": (a != base) and (not states[base]) and ok,
                    "evaluated": True, "source_artifact": str(path.relative_to(ROOT)),
                })
    s8c_ids = []
    for qid in sorted(set(INVESTIGATE) | set(s8c_ids or [])):
        exps = evaluated.get(qid, [])
        if qid in (s8c_ids or []):
            registry.append({"experiment": "stage8c_abc", "question_id": qid, "question": text.get(qid, ("UNKNOWN",))[0],
                             "answer_unit": text.get(qid, (None, None))[1], "arm": "A/B/C", "baseline_arm": "A",
                             "prediction": "NO_FROZEN_PREDICTION", "citations": "", "reference_answer": "",
                             "answer_correct": "", "citation_f1": "", "official_row_score": "",
                             "false_abstention": "", "incorrect_nonblank": "", "classification": "NOT_EVALUATED",
                             "regression_vs_baseline": "", "fix_vs_baseline": "", "evaluated": False,
                             "source_artifact": summary["stage8c_abc"]["source"]})
        if qid in INVESTIGATE and not exps:
            registry.append({"experiment": "ANY_SCORED_RUN", "question_id": qid, "question": text.get(qid, ("UNKNOWN",))[0],
                             "answer_unit": text.get(qid, (None, None))[1], "arm": "", "baseline_arm": "",
                             "prediction": "", "citations": "", "reference_answer": "", "answer_correct": "",
                             "citation_f1": "", "official_row_score": "", "false_abstention": "",
                             "incorrect_nonblank": "", "classification": "NOT_EVALUATED",
                             "regression_vs_baseline": "", "fix_vs_baseline": "", "evaluated": False,
                             "source_artifact": "no scored per-question row in Stage 8D/8F/9/OptionC artifacts"})
    fields = list(registry[0])
    with target.open("w", encoding="utf-8", newline="") as handle:
        w = csv.DictWriter(handle, fieldnames=fields)
        w.writeheader()
        w.writerows(registry)
    coverage = {q: evaluated.get(q, []) for q in INVESTIGATE}
    (OUT / "REGISTRY_SUMMARY.json").write_text(json.dumps({"experiments": summary, "investigation_list_coverage": coverage,
                                                           "train_QA_opened": False}, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=1))
    print(json.dumps(coverage, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
