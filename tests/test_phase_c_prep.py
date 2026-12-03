"""Focused unit tests for Phase C blind candidate pool, generic rubric, & dual-ordering invariants."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from repro.m1_scn.prepare_phase_c import (
    COMMON_SCHEMA_KEYS,
    PHASE_C_EVALUATOR_SYSTEM_PROMPT,
    assert_generic_rubric,
    verify_origin_blindness,
)

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"


def test_generic_rubric_forbids_question_and_doc_terms() -> None:
    assert_generic_rubric(PHASE_C_EVALUATOR_SYSTEM_PROMPT)
    with pytest.raises(AssertionError):
        assert_generic_rubric("Prefer jegham2025 for GPT-3 household-years.")


def test_phase_c_pool_origin_blindness_and_dual_orderings() -> None:
    pool = json.loads((P / "PHASE_C_CANDIDATE_POOL.json").read_text(encoding="utf-8"))
    for qid in ("q009", "q029", "q004", "q086"):
        q = pool[qid]
        fwd = q["orderings"]["forward"]["candidates"]
        rev = q["orderings"]["reverse"]["candidates"]
        assert len(fwd) == q["pool_size"] == len(rev)
        verify_origin_blindness(fwd)
        verify_origin_blindness(rev)
        for c in fwd:
            assert tuple(sorted(c.keys())) == tuple(sorted(COMMON_SCHEMA_KEYS))
        fwd_hashes = [q["orderings"]["forward"]["candidate_id_to_content_hash"][c["candidate_id"]] for c in fwd]
        rev_hashes = [q["orderings"]["reverse"]["candidate_id_to_content_hash"][c["candidate_id"]] for c in rev]
        assert fwd_hashes == list(reversed(rev_hashes))
