"""Unit tests for P4-C2 closure and P3 expanded 12-request pilot + 36-request extension."""
from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"


def test_p4_c2_closed_and_e5_preserved():
    cl = json.loads((P / "P4_C2_CLOSURE_RECORD.json").read_text(encoding="utf-8"))
    assert cl["status"] == "CLOSED_FAILED"
    assert cl["paid_calls"] == 0
    assert cl["total_committed_usd"] == "0.077159388"
    e5 = json.loads((P / "ADAPTIVE_E5_BACKBONE_FROZEN.json").read_text(encoding="utf-8"))
    assert e5["frozen_backbone_policy"] == "exact_e5_early_stop_3votes"


def test_p3_expanded_pilot_12_and_ext_36():
    man = json.loads((P / "P3_EXPANDED_PILOT_MANIFEST.json").read_text(encoding="utf-8"))
    assert man["status"] == "PREPARED_NOT_AUTHORIZED"
    assert man["paid_calls"] == 0
    assert man["study_classification"] == "manual_mechanism_diagnostic_not_deployable_logic"
    assert man["epistemic_boundary"]["deployable_generalizable_runtime_logic"] is False
    assert man["epistemic_boundary"]["runtime_promotion_allowed"] is False

    # Verify the 4 target requests match P3_MINIMAL_DIAGNOSTIC_REQUESTS byte-for-byte in hashes
    orig_targets = [json.loads(l) for l in gzip.open(P / "P3_MINIMAL_DIAGNOSTIC_REQUESTS.jsonl.gz", "rt", encoding="utf-8")]
    pilot_rows = [json.loads(l) for l in gzip.open(P / "P3_EXPANDED_PILOT_12_REQUESTS.jsonl.gz", "rt", encoding="utf-8")]
    assert len(pilot_rows) == 12
    for i in range(4):
        assert pilot_rows[i]["canonical_sha256"] == orig_targets[i]["canonical_sha256"]
        assert pilot_rows[i]["wire_sha256"] == orig_targets[i]["wire_sha256"]

    ext_rows = [json.loads(l) for l in gzip.open(P / "P3_STABILITY_EXT_36_REQUESTS.jsonl.gz", "rt", encoding="utf-8")]
    assert len(ext_rows) == 36
    assert hashlib.sha256((P / "P3_EXPANDED_PILOT_12_REQUESTS.jsonl.gz").read_bytes()).hexdigest() == man["initial_pilot_12"]["archive_sha256"]
    assert hashlib.sha256((P / "P3_STABILITY_EXT_36_REQUESTS.jsonl.gz").read_bytes()).hexdigest() == man["optional_stability_extension_36"]["archive_sha256"]
