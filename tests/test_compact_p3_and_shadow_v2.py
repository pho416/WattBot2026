"""Unit tests for Compact P3 and Shadow Disagreement Extractor v2."""
from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"


def test_compact_p3_preserves_evidence_and_q009_16k_untouched():
    q16 = json.loads((P / "P3_Q009_16K_MANIFEST.json").read_text(encoding="utf-8"))
    assert q16["status"] == "PREPARED_NOT_AUTHORIZED"
    e5 = json.loads((P / "ADAPTIVE_E5_BACKBONE_FROZEN.json").read_text(encoding="utf-8"))
    assert e5["frozen_backbone_policy"] == "exact_e5_early_stop_3votes"

    man = json.loads((P / "P3_COMPACT_MANIFEST.json").read_text(encoding="utf-8"))
    assert man["status"] == "PREPARED_NOT_AUTHORIZED"
    assert man["paid_calls"] == 0
    arc = P / "P3_COMPACT_12_REQUESTS.jsonl.gz"
    assert hashlib.sha256(arc.read_bytes()).hexdigest() == man["request_archive_sha256"]
    rows = [json.loads(l) for l in gzip.open(arc, "rt", encoding="utf-8")]
    assert len(rows) == 12
    for qid, audit in man["per_question_token_and_evidence_audit"].items():
        assert audit["all_b2_sources_preserved"] is True
        assert audit["all_e5_refs_preserved"] is True
        assert audit["compact_est_input_tokens"] < audit["original_est_input_tokens"]


def test_shadow_v2_splits_same_source_reported_vs_derived_and_audits_q029():
    rep = json.loads((P / "SHADOW_DISAGREEMENT_EXTRACTION_V2_REPORT.json").read_text(encoding="utf-8"))
    assert rep["paid_calls"] == 0
    assert rep["qid_specific_rules_used"] is False
    assert rep["gold_conditioned_logic_used"] is False
    assert rep["q004_same_source_reported_vs_derived_resolved"] is True
    trig = rep["trigger_coverage_audit_59q"]
    assert "q029" in trig["unanimous_but_wrong_e5_qids"]
    assert trig["native_instability_catches_q029"] is False
    assert trig["b2_multi_group_catches_q029"] is True
