"""Regression: Stage 8F partial-table candidates must group visual subrows by detector row.

q389 failed to build for every candidate because ``_partial_table_candidates`` passed
each single visual-subrow dict to ``render_verified_visual_subrow_group`` (which needs
the complete detector-row group). The fix lives in the experiment-scoped
``repro/native_a_vs_bd_c2/table_group_fix.py`` because the shared runner is hash-pinned.
Uses the real authenticated kim2025 PDF table.
"""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from repro.native_a_vs_bd_c2 import table_group_fix as fix
from repro.stage8f import native_multiarm_runner as runner
from wattbot.stage8d_sources import table_records
from wattbot.structure_aware import verified_table_row_relations, verified_table_visual_subrows

ROOT = Path(__file__).resolve().parents[1]
TABLE = "kim2025:pdf9:table1"


def _kim():
    for line in (ROOT / "data/processed/parsed_documents.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            record = json.loads(line)
            if record["doc_id"] == "kim2025":
                return record
    raise AssertionError("kim2025 not in parsed corpus")


def _inputs():
    parsed = _kim()
    corpus = SimpleNamespace(documents={"kim2025": {"source_sha256": parsed["source_sha256"]}})
    candidate = SimpleNamespace(node_id=TABLE, metadata={"source_table_ids": [TABLE]})
    s8dq = SimpleNamespace(relevant_tables=lambda q, tables, titles, cap: ([candidate], [{"table_ids": [TABLE]}]))
    question = SimpleNamespace(id="q389", question="400 TPS SLO Max-Performance g6e.xlarge cost", answer_unit="percent")
    args = (question, {"kim2025"}, {"kim2025": {9}}, {"kim2025": parsed}, corpus,
            {"kim2025": "Kim 2025"}, s8dq, runner.s8f, ROOT)
    return parsed, candidate, args


def test_pinned_runner_still_reproduces_the_original_build_failure():
    import importlib
    _, _, args = _inputs()
    original = importlib.reload(runner)._partial_table_candidates  # unpatched, hash-pinned source
    with pytest.raises(AttributeError):
        original(*args)


def test_visual_subrows_are_emitted_as_complete_detector_row_groups():
    parsed, candidate, args = _inputs()
    raw, structured, audit = fix.partial_table_candidates(*args)

    record = next(r for r in table_records(parsed, ROOT / "data/papers/kim2025.pdf", physical_pages={7, 8, 9, 10, 11})
                  if r["table_id"] == TABLE)
    assert verified_table_row_relations(record) == []  # the visual path is the one exercised
    subrows = verified_table_visual_subrows(record)
    expected_rows = list(dict.fromkeys(r["detector_row"] for r in subrows))
    assert raw == [candidate]
    assert [s.node_id for s in structured] == [f"{TABLE}:subrowgroup:r{row}" for row in expected_rows]
    # No table evidence silently dropped: every verified subrow is rendered exactly once.
    assert sum(s.text.count("\nsubrow=") for s in structured) == len(subrows)
    for snip in structured:
        meta = snip.metadata
        assert meta["source_sha256"] == parsed["source_sha256"] and meta["source_table_id"] == TABLE
        assert meta["attachment_type"] == "verified_table_visual_subrow" and meta["source_cell_boxes"]
        assert snip.text.startswith("VERIFIED_PDF_TEXT_BASELINE_SUBROW_GROUP")
    q389_group = next(s for s in structured if "scope_label='400 TPS'" in s.text)
    assert "'Selected Instances'='g6e.xlarge'" in q389_group.text
    assert audit["structured_table_relations"][0]["verified_visual_groups"] == len(expected_rows)


def test_install_requires_the_pinned_unmodified_runner_and_is_idempotent():
    import importlib
    module = importlib.reload(runner)
    receipt = fix.install(module)
    assert receipt["installed"] and module._partial_table_candidates is fix.partial_table_candidates
    assert fix.install(module)["already_installed"] is True
    importlib.reload(runner)  # restore the original binding for other tests
