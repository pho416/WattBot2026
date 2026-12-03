"""Unit tests for Phase D disagreement-resolution preparation and adaptive E5 replay."""
from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"


def test_adaptive_e5_replay_matches_static_e5():
    data = json.loads((P / "ADAPTIVE_E5_REPLAY.json").read_text(encoding="utf-8"))
    assert data["paid_calls"] == 0
    exact = data["policies"]["exact_e5_early_stop_3votes"]
    assert exact["exact_answer_match_vs_e5_k_of_n"] == "59/59"
    assert exact["score_delta_vs_static_e5"] == 0.0
    assert exact["total_samples_used"] < exact["total_samples_static_e5"]


def test_phase_d_clustering_and_value_hiding():
    diag = json.loads((P / "PHASE_D_CLUSTERING_AND_DISAGREEMENTS.json").read_text(encoding="utf-8"))
    cases = diag["clustering_stress_test"]["cases"]
    # Verify q004, q052, q183 are stress-tested and show tight proximity (<0.5%)
    for qid in ("q004", "q052", "q183"):
        assert qid in cases
        assert any(p["rel_diff"] < 0.005 for p in cases[qid]["pairwise_scalar_distances"])

    man = json.loads((P / "PHASE_D_MANIFEST.json").read_text(encoding="utf-8"))
    assert man["status"] == "PREPARED_NOT_AUTHORIZED"
    assert man["paid_calls"] == 0
    assert "track_a_5q_b2_controls_separate_budget" in man
    assert "track_b_phase_d_resolution_pilot_separate_budget" in man

    pool = json.loads((P / "PHASE_C_CANDIDATE_POOL.json").read_text(encoding="utf-8"))
    arc = P / "PHASE_D_RESOLUTION_REQUESTS.jsonl.gz"
    assert hashlib.sha256(arc.read_bytes()).hexdigest() == man["track_b_phase_d_resolution_pilot_separate_budget"]["request_archive_sha256"]

    rows = [json.loads(l) for l in gzip.open(arc, "rt", encoding="utf-8")]
    assert len(rows) == 8
    for r in rows:
        qid = r["question_id"]
        header_only = r["request"]["messages"][1]["content"].split("Evidence Context:\n")[0]
        forbidden = [pool[qid]["native_fallback_answer"]] + [
            c["normalized_answer_value"] for c in pool[qid]["orderings"]["forward"]["candidates"]
        ]
        for val in forbidden:
            v = str(val).strip()
            if v and v not in ("0", "1", "is_blank"):
                assert v not in header_only, f"Leaked {v} in {qid} {r['ordering']}"
