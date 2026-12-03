"""Unit tests for P4 closure and minimal P3 mechanism diagnostic (q009, q029)."""
from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"


def test_p4_closed_and_e5_frozen():
    cl = json.loads((P / "P4_CLOSURE_RECORD.json").read_text(encoding="utf-8"))
    assert cl["status"] == "CLOSED_FAILED"
    assert cl["paid_calls"] == 0
    e5 = json.loads((P / "ADAPTIVE_E5_BACKBONE_FROZEN.json").read_text(encoding="utf-8"))
    assert e5["frozen_backbone_policy"] == "exact_e5_early_stop_3votes"


def test_p3_minimal_diagnostic_4_requests_and_epistemic_boundary():
    man = json.loads((P / "P3_MINIMAL_DIAGNOSTIC_MANIFEST.json").read_text(encoding="utf-8"))
    assert man["status"] == "PREPARED_NOT_AUTHORIZED"
    assert man["paid_calls"] == 0
    assert man["study_classification"] == "manual_mechanism_diagnostic_not_deployable_logic"
    assert man["epistemic_boundary"]["uses_manually_constructed_qid_specific_questions"] is True
    assert man["epistemic_boundary"]["deployable_generalizable_runtime_logic"] is False
    assert man["frozen_acceptance_gates"]["runtime_promotion_allowed_from_this_diagnostic"] is False

    arc = P / "P3_MINIMAL_DIAGNOSTIC_REQUESTS.jsonl.gz"
    assert hashlib.sha256(arc.read_bytes()).hexdigest() == man["request_archive_sha256"]

    rows = [json.loads(l) for l in gzip.open(arc, "rt", encoding="utf-8")]
    assert len(rows) == 4
    assert [(r["question_id"], r["ordering"]) for r in rows] == [
        ("q009", "forward"), ("q009", "reverse"),
        ("q029", "forward"), ("q029", "reverse"),
    ]

    pool = json.loads((P / "PHASE_C_CANDIDATE_POOL.json").read_text(encoding="utf-8"))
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
