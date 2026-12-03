"""Unit tests for q009 16K prep and QID-agnostic shadow disagreement extraction."""
from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"


def test_q009_16k_preserves_prompts_and_updates_max_tokens():
    man = json.loads((P / "P3_Q009_16K_MANIFEST.json").read_text(encoding="utf-8"))
    assert man["status"] == "PREPARED_NOT_AUTHORIZED"
    assert man["paid_calls"] == 0
    assert man["budget_usd"]["prior_committed_incl_q057_usd"] == "0.107383040"

    arc = P / "P3_Q009_16K_REQUESTS.jsonl.gz"
    assert hashlib.sha256(arc.read_bytes()).hexdigest() == man["request_archive_sha256"]

    orig = [
        json.loads(l) for l in gzip.open(P / "P3_EXPANDED_PILOT_12_REQUESTS.jsonl.gz", "rt", encoding="utf-8")
        if json.loads(l)["question_id"] == "q009"
    ]
    new = [json.loads(l) for l in gzip.open(arc, "rt", encoding="utf-8")]
    assert len(new) == 2
    for o, n in zip(orig, new):
        assert n["ordering"] == o["ordering"]
        assert n["request"]["max_tokens"] == 16384
        assert n["request"]["messages"] == o["request"]["messages"]
        assert n["request"]["provider"] == o["request"]["provider"]
        assert n["request"]["reasoning"] == o["request"]["reasoning"]


def test_shadow_extractor_is_qid_agnostic_and_reports_coverage():
    rep = json.loads((P / "SHADOW_DISAGREEMENT_EXTRACTION_REPORT.json").read_text(encoding="utf-8"))
    assert rep["paid_calls"] == 0
    assert rep["qid_specific_rules_used"] is False
    assert rep["gold_conditioned_logic_used"] is False
    assert rep["native_59_scan"]["total_questions"] == 59
    assert len(rep["failure_cases_and_gaps"]) >= 2
