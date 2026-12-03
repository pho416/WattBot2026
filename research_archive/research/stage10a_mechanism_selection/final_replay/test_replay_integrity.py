import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[4]
OUT = Path(__file__).resolve().parent
CAMPAIGN = ROOT / "outputs/research/full_development_evaluation/paid_runs/option_c_6e7b8f003a29"


def read_rows(path):
    csv.field_size_limit(100_000_000)
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def test_c0_matches_all_archived_wire_request_hashes():
    actual = json.loads((OUT / "replay_outputs.json").read_text(encoding="utf-8"))
    c0 = [r for r in actual if r["arm"] == "C0"]
    assert len(c0) == 24
    ledger = json.loads((CAMPAIGN / "BUDGET_LEDGER.json").read_text(encoding="utf-8"))
    attempts = {r["question_id"]: r for r in ledger["physical_attempts"]
                if r.get("candidate") == "option_c_6e7b8f003a29_BD"}
    for row in c0:
        attempt = attempts[row["question_id"]]
        assert row["request_sha256"] == attempt["request_hash"]
        assert row["request_bytes"] <= 256_000
        assert row["displaced"] == []


def test_all_controls_preserve_every_unique_c0_node_and_fit_guard():
    rows = json.loads((OUT / "replay_outputs.json").read_text(encoding="utf-8"))
    assert len(rows) == 24 * 5
    assert {r["arm"] for r in rows} == {"C0", "N", "K"}
    assert {r["top_k"] for r in rows if r["arm"] == "K"} == {80, 100, 120}
    for row in rows:
        assert row["request_bytes"] <= 256_000
        assert row["baseline_retained"] == row["baseline_total"]
        assert row["displaced"] == []
        ids = row["node_ids"]
        assert len(ids) == len(set(ids)) + row.get("baseline_duplicate_node_occurrences", 0)


def test_c2_replay_matches_authoritative_current_snapshot():
    current = {r["question_id"]: r for r in read_rows(
        ROOT / "outputs/research/stage10a_evidence_fidelity/EVIDENCE_COVERAGE_COMPARISON.csv")}
    replay = {r["question_id"]: r for r in read_rows(
        OUT / "c2_current/EVIDENCE_COVERAGE_COMPARISON.csv")}
    assert len(current) == len(replay) == 24
    for qid in current:
        assert current[qid]["recovered_request_sha256"] == replay[qid]["recovered_request_sha256"]
        assert current[qid]["recovered_span_ids"] == replay[qid]["recovered_span_ids"]
    assert json.loads(replay["q516"]["recovered_span_ids"]) == ["greenserv2026:pdf8:box15"]
    assert json.loads(replay["q482"]["recovered_span_ids"]) == ["shen2024:pdf6:box3"]


def test_only_independently_annotated_diagnostics_are_scored():
    rows = read_rows(OUT / "MATCHED_N_K_C2_COMPARISON.csv")
    assert len(rows) == 24 * 6
    for row in rows:
        if row["question_id"] not in {"q516", "q482", "q565", "q220"}:
            assert row["verified_requirement_status"] == "UNKNOWN_NOT_INDEPENDENTLY_ANNOTATED"
    assert all(r["answer_accuracy"] == "NOT_MEASURED_OFFLINE" for r in rows)
