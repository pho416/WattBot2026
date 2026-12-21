"""Stage 18A: deterministic numeric serialization + evidence lineage logging (offline, no model calls)."""
from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from repro.stage15.stage15_runner import normalize_numeric_answer_value, parse_native_answer
from repro.stage18a.lineage import LINEAGE_SCHEMA, LineageRecorder
from repro.stage18a.serialization_cases import CASES
from repro.stage17.submit_pipeline import load_validated_checkpoint

ROOT = Path(__file__).resolve().parents[1]


def _score_module():
    spec = importlib.util.spec_from_file_location("official_score", ROOT / "data/raw/Score.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _parse(val: str, q: str, unit: str, **kw):
    content = json.dumps({"explanation": "e", "answer": "a", "answer_value": val, "ref_id": ["x2020"]})
    return parse_native_answer(content, q, unit, deterministic_v2=True, **kw)


@pytest.mark.parametrize("case", CASES, ids=[c[0] for c in CASES])
def test_serializer_case_and_idempotence(case):
    _id, _cat, q, unit, raw, expected = case
    out = _parse(raw, q, unit)
    assert out["answer_value"] == expected
    assert out["raw_answer_value"] == raw
    # Idempotent: re-serializing the output is a fixed point.
    again = _parse(out["answer_value"], q, unit)
    assert again["answer_value"] == out["answer_value"]
    assert normalize_numeric_answer_value(out["answer_value"], q) == out["answer_value"]


def test_non_v2_path_untouched():
    content = json.dumps({"explanation": "e", "answer": "a", "answer_value": "100,000", "ref_id": ["x"]})
    out = parse_native_answer(content, "q", "gallons per day", deterministic_v2=False)
    assert out["answer_value"] == "100,000"
    assert "raw_answer_value" not in out


@pytest.mark.parametrize(
    "qid,raw,gold,unit,question",
    [
        ("q171", "100,000", "100000", "gallons per day", "Above what daily withdrawal capacity, in gallons per day, must a water user register?"),
        ("q515", "15,14.6", "(15,14.6)", "GW", "What are the 2006 and 2024 values, in GW?"),
    ],
)
def test_official_scorer_accepts_repaired_q171_q515(qid, raw, gold, unit, question):
    sc = _score_module()
    sol = {"answer_value": gold, "answer_unit": unit, "ref_id": "['r']"}
    before = sc.row_bits(sol, {"answer_value": raw, "answer_unit": unit, "ref_id": "['r']"})
    after_val = _parse(raw, question, unit)["answer_value"]
    after = sc.row_bits(sol, {"answer_value": after_val, "answer_unit": unit, "ref_id": "['r']"})
    assert before["val"] is False
    assert after["val"] is True


# ----------------------------------------------------------------------- lineage

def _snip(nid, doc=None, page=1, text="body text"):
    doc = doc or nid.split(":")[0]
    return SimpleNamespace(node_id=nid, text=text, metadata={"document_id": doc, "page": page, "source_sha256": "ab" * 32, "paragraph_id": nid})


def _hit(nid):
    return SimpleNamespace(node=_snip(nid))


def _recorder_with_flow():
    rec = LineageRecorder()
    h1 = [_hit("d1:sec1:p1:s1"), _hit("d1:sec1:p2"), _hit("d2:sec2:p3")]
    rec.record_search("q one", 16, h1)
    rec.record_search("q two", 16, [_hit("d2:sec2:p3"), _hit("d3:sec1:p9")])
    rec.record_fused(h1 + [_hit("d3:sec1:p9")])
    dense = [_snip("d1:sec1:p2")]
    cands = [_snip("d2:sec2:p3"), _snip("d3:sec1:p9"), _snip("d1:sec1:p1:s1")]
    selected = dense + [cands[1], cands[0]]
    report = {
        "packer_version": "v2", "baseline_request_bytes": 100, "final_request_bytes": 400,
        "audit": [
            {"node_id": "d3:sec1:p9", "candidate_rank": 2, "decision": "included"},
            {"node_id": "d2:sec2:p3", "candidate_rank": 1, "decision": "included"},
            {"node_id": "d1:sec1:p1:s1", "candidate_rank": 3, "decision": "omitted", "reason": "supplemental_span_limit"},
        ],
    }
    rec.record_packer(dense, cands, selected, report)
    return rec, dense, selected


def test_lineage_order_and_candidate_selected_packed_distinction():
    rec, dense, selected = _recorder_with_flow()
    out = rec.build(
        planner_mode="cached", queries=["q one", "q two"], a_native_snippets=dense, d_p_snippets=selected,
        c2_receipt={"selected_source_spans": [{"document_id": "d1", "physical_page": 2, "source_span_id": "d1:s7", "source_sha256": "h", "text_sha256": "t", "extra": "dropped"}]},
        packer_expected=True,
    )
    assert out["schema"] == LINEAGE_SCHEMA
    assert out["lexical"]["per_query"][0]["hit_node_ids"] == ["d1:sec1:p1:s1", "d1:sec1:p2", "d2:sec2:p3"]
    assert out["lexical"]["fused_node_ids"] == ["d1:sec1:p1:s1", "d1:sec1:p2", "d2:sec2:p3", "d3:sec1:p9"]
    assert out["packer_candidate_node_ids"] == ["d2:sec2:p3", "d3:sec1:p9", "d1:sec1:p1:s1"]  # candidate order preserved
    assert out["selected_supplemental_node_ids"] == ["d3:sec1:p9", "d2:sec2:p3"]            # selection order preserved
    assert out["packed_supplemental_node_ids"] == ["d3:sec1:p9", "d2:sec2:p3"]
    assert out["d_p_node_ids"] == ["d1:sec1:p2", "d3:sec1:p9", "d2:sec2:p3"]
    assert "d1:sec1:p1:s1" in out["packer_candidate_node_ids"] and "d1:sec1:p1:s1" not in out["packed_supplemental_node_ids"]
    assert out["packer_omitted_reason_counts"] == {"supplemental_span_limit": 1}
    assert out["c2_recovered_source_spans"] == [{"document_id": "d1", "physical_page": 2, "source_span_id": "d1:s7", "source_sha256": "h", "text_sha256": "t"}]
    assert out["counts"]["packer_candidates"] == 3 and out["counts"]["packed_supplemental"] == 2 and out["counts"]["c2_recovered_spans"] == 1
    assert out["consistency"]["packed_equals_selected_ordered"] is True
    assert out["missing_instrumentation"] == []
    loc = out["node_locators"]["d2:sec2:p3"]
    assert loc["document_id"] == "d2" and loc["page"] == 1 and loc["source_sha256"] == "ab" * 32
    assert out["locators_missing_for"] == []
    blob = json.dumps(out)
    assert "body text" not in blob  # no document text is logged


def test_lineage_missing_instrumentation_is_explicit():
    rec = LineageRecorder()
    out = rec.build(planner_mode="dry_run_literal", queries=["q"], a_native_snippets=None,
                    d_p_snippets=[_snip("d1:sec1:p1")], c2_receipt=None, packer_expected=True)
    for flag in ("lexical_hits_not_observed", "fused_ranking_not_observed", "packer_v2_not_observed",
                 "dense_baseline_A_native_not_available", "c2_receipt_absent"):
        assert flag in out["missing_instrumentation"]
    assert out["packed_supplemental_node_ids"] is None and out["counts"]["packer_candidates"] is None
    out2 = rec.build(planner_mode="x", queries=[], a_native_snippets=[], d_p_snippets=[], c2_receipt={}, packer_expected=False)
    assert "packer_v2_disabled_no_audit" in out2["missing_instrumentation"]


def test_lineage_is_read_only_and_never_raises():
    rec = LineageRecorder()
    hits = [_hit("d1:sec1:p1"), _hit("d1:sec1:p2")]
    snapshot = copy.deepcopy([(h.node.node_id, h.node.text, dict(h.node.metadata)) for h in hits])
    rec.record_search("q", 8, hits)
    rec.record_fused(hits)
    assert [(h.node.node_id, h.node.text, dict(h.node.metadata)) for h in hits] == snapshot
    rec.record_search("q", 8, 12345)          # malformed input must not raise
    rec.record_packer(None, None, None, None)
    out = rec.build(planner_mode="m", queries=["q"], a_native_snippets=None, d_p_snippets=hits, c2_receipt=None, packer_expected=True)
    assert out["schema"] == LINEAGE_SCHEMA
    assert any(e.startswith("lexical:") for e in out["missing_instrumentation"])


def test_checkpoint_schema_accepts_lineage_and_roundtrips(tmp_path: Path):
    rec, dense, selected = _recorder_with_flow()
    lineage = rec.build(planner_mode="cached", queries=["a"], a_native_snippets=dense, d_p_snippets=selected,
                        c2_receipt=None, packer_expected=True)
    sha = "f" * 64
    record = {"question_id": "q1", "mode": "validate", "dry_run": True, "config_sha256": "c" * 64, "request_sha256": sha,
              "receipt": {"final_request_sha256": sha}, "lineage": lineage, "prediction": {"answer_value": "is_blank"}}
    p = tmp_path / "ck.jsonl"
    p.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")
    loaded = load_validated_checkpoint(p, expected_config_sha256="c" * 64, expected_dry_run=True)
    assert loaded["q1"]["lineage"] == json.loads(json.dumps(lineage))
    assert len(json.dumps(lineage)) < 20_000  # compact


def test_pipeline_hooks_wrap_without_changing_return_objects():
    src = (ROOT / "repro/stage17/submit_pipeline.py").read_text(encoding="utf-8")
    assert "return packed_result" in src and "lineage.record_search(query, limit, hits)" in src
    assert "lineage.record_fused(res)" in src and '"lineage": lineage_rec' in src
