"""Unit tests for P4-C2 preparation, P4-C1 closure clarification, and P3/E5 preservation."""
from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"


def test_p4_c1_closure_clarification_and_p3_frozen():
    cl = json.loads((P / "P4_CLOSURE_RECORD.json").read_text(encoding="utf-8"))
    assert cl["closure_scope"] == "P4-C1_implementation_only"
    assert cl["broader_p4_hypothesis_closed"] is False
    p3 = json.loads((P / "P3_MINIMAL_DIAGNOSTIC_MANIFEST.json").read_text(encoding="utf-8"))
    assert p3["status"] == "PREPARED_NOT_AUTHORIZED"
    e5 = json.loads((P / "ADAPTIVE_E5_BACKBONE_FROZEN.json").read_text(encoding="utf-8"))
    assert e5["frozen_backbone_policy"] == "exact_e5_early_stop_3votes"


def test_p4_c2_scrubs_computed_answers_and_preserves_cp_contract():
    man = json.loads((P / "P4_C2_MANIFEST.json").read_text(encoding="utf-8"))
    assert man["status"] == "PREPARED_NOT_AUTHORIZED"
    assert man["paid_calls"] == 0

    cp = {r["question_id"]: r for r in (json.loads(l) for l in gzip.open(P / "FROZEN_60_PINNED_REQUESTS.jsonl.gz", "rt", encoding="utf-8"))}
    arc = P / "P4_C2_REQUESTS.jsonl.gz"
    assert hashlib.sha256(arc.read_bytes()).hexdigest() == man["request_archive_sha256"]

    rows = [json.loads(l) for l in gzip.open(arc, "rt", encoding="utf-8")]
    assert [r["question_id"] for r in rows] == ["q009", "q029", "q004", "q086"]
    for r in rows:
        qid = r["question_id"]
        orig_req = cp[qid]["request"]
        c2_req = r["request"]
        assert c2_req["model"] == orig_req["model"]
        assert c2_req["max_tokens"] == 8192
        assert c2_req["messages"][0]["content"] == orig_req["messages"][0]["content"]
        orig_prefix = orig_req["messages"][1]["content"][:-len("\n\nJSON Answer:")]
        u = c2_req["messages"][1]["content"]
        assert u.startswith(orig_prefix)
        assert u.endswith("\n\nJSON Answer:")
        adv_part = u[len(orig_prefix):-len("\n\nJSON Answer:")]
        assert '"computed_result"' not in adv_part
        assert '"claim_value"' not in adv_part
        assert "17.2222222222" not in adv_part
        assert "40.1056338028169" not in adv_part
        assert "40.1x" not in adv_part
        assert "119.3" not in adv_part
        assert "123.2" not in adv_part
