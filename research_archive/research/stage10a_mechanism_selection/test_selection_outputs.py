from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(name: str) -> list[dict[str, str]]:
    csv.field_size_limit(20_000_000)
    with (HERE / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def test_frozen_receipt_matches_stage10a_implementation_and_outputs():
    receipt = json.loads((HERE / "FROZEN_IMPLEMENTATION_RECEIPT.json").read_text(encoding="utf-8"))
    completion = json.loads((ROOT / "outputs/research/stage10a_evidence_fidelity/COMPLETION_RECEIPT.json").read_text(encoding="utf-8-sig"))
    for rel, expected in completion["implementation_file_sha256"].items():
        assert sha(ROOT / rel) == expected == receipt["frozen_source_and_code_hashes_sha256"][rel]
    for name, expected in completion["deliverables_sha256"].items():
        assert sha(ROOT / "outputs/research/stage10a_evidence_fidelity" / name) == expected


def test_all_24_comparison_rows_exist_and_unknowns_are_explicit():
    data = rows("SIMPLE_CONTROL_COMPARISON.csv")
    assert len(data) == 24 * 6
    assert {r["question_id"] for r in data}.__len__() == 24
    assert all(r["measurement_status"] != "" for r in data)
    assert all(r["measurement_status"] == "NOT_MEASURED_AT_SERIALIZED_PROMPT_LEVEL"
               for r in data if r["configuration"] == "N_DIRECT_CANDIDATE_NEIGHBOR")


def test_q516_q482_current_c2_outputs_match_only_two_historical_rows():
    current = {r["question_id"]: r for r in rows_from("../stage10a_evidence_fidelity/EVIDENCE_COVERAGE_COMPARISON.csv")}
    historical = {r["question_id"]: r for r in rows_from("../stage10a_parallel_audit/CONTEXT_ABLATION_COMPARISON.csv")}
    mismatches = [q for q in current if current[q]["recovered_request_sha256"] != historical[q]["C2_FIXED_request_hash"]]
    assert mismatches == ["q244", "q286", "q478", "q568"]
    assert all(current[q]["recovered_request_sha256"] == historical[q]["C2_FIXED_request_hash"] for q in ("q516", "q482"))


def rows_from(rel: str) -> list[dict[str, str]]:
    csv.field_size_limit(20_000_000)
    with (HERE / rel).resolve().open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def test_bm25_workload_is_read_only_retrieval_only():
    data = rows("BM25_DEPTH_WORKLOAD.csv")
    assert len(data) == 24 * 3 * 3
    assert {int(r["top_k"]) for r in data} == {80, 100, 120}
    assert all(len(r["query_sha256"]) == 64 for r in data)

