"""Write a separate initial-blocker snapshot without replacing final results.

This utility consumes only the frozen cohort split and independent source
annotations. It never opens answer labels, predictions, or provider clients.
"""
from __future__ import annotations
import csv
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARMS = ["A_native", "A_P", "A_O", "B_P", "B_O", "C_P", "C_O",
        "D_P", "D_O", "E_P", "E_O", "F_P", "F_O", "G_P", "G_O"]
BLOCKER = "Initial validation used an empty HF_MODULES_CACHE override, hiding the authenticated pinned dynamic modules in the prior run cache. This initial blocked snapshot predates the corrected cache resolution."

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main() -> None:
    split_path = HERE / "FROZEN_COHORT_SPLIT.json"
    annotations_path = HERE / "EVIDENCE_ANNOTATIONS.json"
    split = json.loads(split_path.read_text(encoding="utf-8"))
    annotations = {r["question_id"]: r for r in json.loads(annotations_path.read_text(encoding="utf-8"))["annotations"]}
    rows = []
    for question in split["development_questions"]:
        annotation = annotations[question["id"]]
        for arm in ARMS:
            rows.append({
                "question_id": question["id"], "arm": arm,
                "annotation_status": annotation["annotation_status"],
                "retrieval_status": "NOT_EVALUABLE_BLOCKED_PINNED_JINA_DYNAMIC_MODULE",
                "required_evidence_coverage": "UNKNOWN",
                "complete_evidence_set": "UNKNOWN",
                "source_relevant_evidence_precision": "UNKNOWN",
                "table_binding_correctness": "UNKNOWN",
                "table_retrieval_coverage": "UNKNOWN",
                "measurement_scope_preservation": "UNKNOWN",
                "baseline_useful_evidence_retention": "UNKNOWN",
                "atomic_group_integrity": "UNKNOWN",
                "source_provenance_correctness": "UNKNOWN",
                "request_bytes": "UNKNOWN", "model_token_count": "UNAVAILABLE",
                "local_latency_seconds": "NOT_MEASURED",
                "blocker": BLOCKER,
            })
    # This is an archival fallback only. Never overwrite a completed offline
    # retrieval evaluation or its primary receipt.
    out = HERE / "EVIDENCE_EVALUATION_BLOCKED_INITIAL.csv"
    fields = list(rows[0])
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    receipt = {
        "status": "BLOCKED_BEFORE_RETRIEVAL",
        "development_question_count": len(split["development_questions"]),
        "arm_count_per_question": len(ARMS), "row_count": len(rows),
        "cohort_split_sha256": sha(split_path),
        "annotations_sha256": sha(annotations_path),
        "evaluation_csv_sha256": sha(out),
        "provider_calls": 0, "answer_generations": 0,
        "labels_or_predictions_read": False,
        "blocker": BLOCKER,
        "metrics_interpretation": "Unknown values are not zeros and are not pass/fail results. No retrieval candidates or model-visible contexts were produced."
    }
    (HERE / "OFFLINE_EVALUATION_BLOCKED_INITIAL_RECEIPT.json").write_text(
        json.dumps(receipt, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(receipt, indent=2))

if __name__ == "__main__":
    main()
