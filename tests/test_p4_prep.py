"""Unit tests for P4 B2-guided native reasoning, adaptive E5 backbone freeze, and P3 audit."""
from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"


def test_adaptive_e5_backbone_frozen():
    b = json.loads((P / "ADAPTIVE_E5_BACKBONE_FROZEN.json").read_text(encoding="utf-8"))
    assert b["paid_calls"] == 0
    assert b["frozen_backbone_policy"] == "exact_e5_early_stop_3votes"
    assert b["metrics_on_59x5"]["exact_answer_match_vs_e5_k_of_n"] == "59/59"
    assert len(b["experimental_policies_kept_unfrozen"]) == 2


def test_p3_audit_flags_qid_rules_and_preserves_precision():
    a = json.loads((P / "P3_QID_AUDIT.json").read_text(encoding="utf-8"))
    assert a["paid_calls"] == 0
    assert a["qid_specific_rules_found"] >= 2
    assert a["numerical_clustering_and_precision_check"]["treats_numerical_proximity_as_semantic_equivalence"] is False
    assert a["numerical_clustering_and_precision_check"]["discards_precision_alternatives"] is False


def test_p4_requests_preserve_cp_evidence_and_contract():
    man = json.loads((P / "P4_B2_GUIDED_MANIFEST.json").read_text(encoding="utf-8"))
    assert man["status"] == "PREPARED_NOT_AUTHORIZED"
    assert man["paid_calls"] == 0

    cp = {r["question_id"]: r for r in (json.loads(l) for l in gzip.open(P / "FROZEN_60_PINNED_REQUESTS.jsonl.gz", "rt", encoding="utf-8"))}
    arc = P / "P4_B2_GUIDED_REQUESTS.jsonl.gz"
    assert hashlib.sha256(arc.read_bytes()).hexdigest() == man["p4_primary"]["request_archive_sha256"]

    rows = [json.loads(l) for l in gzip.open(arc, "rt", encoding="utf-8")]
    assert [r["question_id"] for r in rows] == ["q009", "q029", "q004", "q086"]
    for r in rows:
        qid = r["question_id"]
        orig_req = cp[qid]["request"]
        p4_req = r["request"]
        assert p4_req["model"] == orig_req["model"]
        assert p4_req["max_tokens"] == orig_req["max_tokens"] == 8192
        assert p4_req["temperature"] == orig_req["temperature"] == 0.0
        assert p4_req["reasoning"] == orig_req["reasoning"]
        assert p4_req["provider"] == orig_req["provider"]
        assert p4_req["messages"][0]["content"] == orig_req["messages"][0]["content"]
        # Original CP user content before trailing "\n\nJSON Answer:" must be preserved verbatim
        orig_prefix = orig_req["messages"][1]["content"][:-len("\n\nJSON Answer:")]
        assert p4_req["messages"][1]["content"].startswith(orig_prefix)
        assert p4_req["messages"][1]["content"].endswith("\n\nJSON Answer:")
        assert r["wire_bytes"] <= 256000
