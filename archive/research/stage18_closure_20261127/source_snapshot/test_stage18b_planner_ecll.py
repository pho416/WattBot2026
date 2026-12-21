"""Stage 18B focused offline tests: planner controls (R2) and ECLL shadow modules. No network, no model calls."""
from __future__ import annotations

import copy
import csv
import json
from pathlib import Path

import pytest

from repro.stage17 import submit_pipeline as sp
from repro.stage18b import demand_manifest as dm
from repro.stage18b import evidence_ledger as el
from repro.stage18b import planner_controls as pc
from wattbot.common import digest

ROOT = Path(__file__).resolve().parents[1]
G3 = ROOT / "outputs/research/stage17_finalization/stage17_20261126/gate3_ind_val_60q"
MODEL = "deepseek/deepseek-v4.1-flash-1017"
Q = "What is the water use effectiveness of AWS data centers?"


# ------------------------------------------------------------------ R2: configuration
def test_preset_resolution_and_independent_overrides():
    assert pc.PLANNER_PRESETS["P0"].reasoning_param is None and pc.PLANNER_PRESETS["P0"].max_tokens == 256
    assert pc.PLANNER_PRESETS["P1"].reasoning_param == {"enabled": False} and pc.PLANNER_PRESETS["P1"].max_tokens == 256
    assert pc.PLANNER_PRESETS["P2"].reasoning_param == {"enabled": False} and pc.PLANNER_PRESETS["P2"].max_tokens == 512
    assert pc.resolve_planner_config("P0") is pc.PLANNER_PRESETS["P0"]
    o = pc.resolve_planner_config("P0", reasoning_enabled=False)         # reasoning knob alone
    assert o.reasoning_param == {"enabled": False} and o.max_tokens == 256
    o = pc.resolve_planner_config("P1", max_tokens=384)                  # token knob alone
    assert o.max_tokens == 384 and o.reasoning_param == {"enabled": False}
    assert pc.resolve_planner_config("P2", reasoning_enabled=None).reasoning_param is None
    with pytest.raises(ValueError):
        pc.resolve_planner_config("P9")
    with pytest.raises(ValueError):
        pc.resolve_planner_config("P1", max_tokens=0)


def test_requests_carry_explicit_reasoning_and_budget():
    b0 = pc.build_planner_request(MODEL, Q, pc.PLANNER_PRESETS["P0"])
    b1 = pc.build_planner_request(MODEL, Q, pc.PLANNER_PRESETS["P1"])
    b2 = pc.build_planner_request(MODEL, Q, pc.PLANNER_PRESETS["P2"])
    assert "reasoning" not in b0 and b0["max_tokens"] == 256
    assert b1["reasoning"] == {"enabled": False} and b1["max_tokens"] == 256
    assert b2["reasoning"] == {"enabled": False} and b2["max_tokens"] == 512
    assert len({pc.PLANNER_PRESETS[k].config_sha256() for k in ("P0", "P1", "P2")}) == 3
    assert len({digest(b0), digest(b1), digest(b2)}) == 3


def test_planner_cache_isolation_across_configs(tmp_path: Path):
    p = tmp_path / "cache.jsonl"
    p.write_text(
        "\n".join([
            json.dumps({"question_id": "q1", "planner_queries": ["old p0"], "planner_config_sha256": P0.config_sha256()}),
            json.dumps({"question_id": "q2", "planner_queries": ["p1 q"], "planner_config_sha256": P1.config_sha256()}),
            json.dumps({"question_id": "q3", "planner_queries": ["untagged legacy"]}),
        ]) + "\n",
        encoding="utf-8",
    )
    loaded_p1 = sp.load_planner_cache([p], expected_planner_config_sha256=P1.config_sha256())
    assert "q1" not in loaded_p1 and loaded_p1["q2"] == ["p1 q"] and loaded_p1["q3"] == ["untagged legacy"]
    loaded_p2 = sp.load_planner_cache([p], expected_planner_config_sha256=P2.config_sha256())
    assert "q1" not in loaded_p2 and "q2" not in loaded_p2 and loaded_p2["q3"] == ["untagged legacy"]


def test_p0_reproduces_historical_stage17_request_hash():
    """P0 request digest must equal the ledger-recorded Stage 17 Gate 3 planner request_sha256."""
    led = json.loads((G3 / "ledger_validate.json").read_text())
    pl = {e["question_id"]: e for e in led["entries"] if "planner" in e["arm_id"]}
    qs = {r["id"]: r["question"] for r in csv.DictReader((ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig"))}
    for qid in ("q004", "q008", "q171", "q515"):
        body = pc.build_planner_request(MODEL, qs[qid], pc.PLANNER_PRESETS["P0"])
        assert digest(body) == pl[qid]["request_sha256"], qid


def test_pipeline_wiring_defaults_and_config_identity():
    assert sp._PLANNER_SYSTEM_PROMPT == pc.PLANNER_SYSTEM_PROMPT
    assert not any("planner" in k for k in sp.SubmissionPipelineConfig().to_dict())  # config_sha256 unchanged
    src = (ROOT / "repro/stage17/submit_pipeline.py").read_text()
    assert 'pcfg = planner_cfg or PLANNER_PRESETS["P0"]' in src and "planner_receipts_" in src


# ------------------------------------------------------------------ R2: parsing / telemetry
P0, P1, P2 = (pc.PLANNER_PRESETS[k] for k in ("P0", "P1", "P2"))


def test_valid_multi_and_legit_single_query_plans():
    r = pc.parse_planner_content('["a b", "c d", "e f"]', Q, "stop", P1)
    assert r["planner_status"] == "success" and not r["fallback_used"] and r["queries"] == ["a b", "c d", "e f"]
    r = pc.parse_planner_content('["water use effectiveness AWS"]', Q, "stop", P1)   # single query is NOT a failure
    assert r["planner_status"] == "success" and r["fallback_reason"] is None and len(r["queries"]) == 1
    r = pc.parse_planner_content('```json\n["x"]\n```', Q, "stop", P1)
    assert r["planner_status"] == "success"
    r = pc.parse_planner_content('["1","2","3","4"]', Q, "stop", P1)
    assert r["queries"] == ["1", "2", "3"] and "extra_queries_dropped:1" in r["warnings"]


@pytest.mark.parametrize("content,finish,reason,schema", [
    ("", "stop", pc.FB_EMPTY, "not_attempted"),
    ("", "length", pc.FB_TRUNCATED, "not_attempted"),
    ('["only one", "unfinis', "length", pc.FB_TRUNCATED, "not_attempted"),
    ("no array here", "stop", pc.FB_NO_ARRAY, "not_attempted"),
    ('["a", "b",]', "stop", pc.FB_INVALID_JSON, "invalid_json"),
    ("[]", "stop", pc.FB_EMPTY_LIST, "invalid_schema"),
    ('[1, 2]', "stop", pc.FB_SCHEMA_ITEMS, "invalid_schema"),
    ('["  ", ""]', "stop", pc.FB_EMPTY_LIST, "invalid_schema"),
])
def test_fallback_is_explicit_and_preserves_original_question(content, finish, reason, schema):
    r = pc.parse_planner_content(content, Q, finish, P1)
    assert r["planner_status"] == "fallback" and r["fallback_used"] is True
    assert r["fallback_reason"] == reason and r["schema_validation_status"] == schema
    assert r["queries"] == [Q]


def test_array_complete_but_budget_exhausted_is_flagged_not_hidden():
    r = pc.parse_planner_content('["a","b"]', Q, "length", P1)
    assert r["planner_status"] == "success" and "completion_budget_exhausted_but_array_complete" in r["warnings"]


def test_p0_queries_equal_legacy_parser_on_all_inputs():
    samples = ['["a","b"]', "", "garbage", '["x",]', "[1,2]", "[]", '```["a"]```', 'pre ["a","b","c","d"] post', '[null, "z"]',
               '["a", "b"', '{"k": ["a"]}']
    for s in samples:
        got = pc.parse_planner_content(s, Q, "stop", P0)["queries"]
        assert got == pc.legacy_stage17_queries(s, Q), s


def _provider(content, finish="stop", usage=None, rid="gen-123"):
    return json.dumps({"id": rid, "choices": [{"finish_reason": finish, "message": {"content": content}}],
                       "usage": usage or {"prompt_tokens": 120, "completion_tokens": 40,
                                          "completion_tokens_details": {"reasoning_tokens": 0}, "cost": 0.00005}})


def test_full_telemetry_persistence_success_and_truncation():
    r = pc.run_planner(qid="qX", question=Q, model_id=MODEL, cfg=P2, send=lambda b: (200, _provider('["a","b"]')))
    assert r["planner_status"] == "success" and r["finish_reason"] == "stop" and r["response_id"] == "gen-123"
    assert r["raw_response_available"] and json.loads(r["raw_response"])["id"] == "gen-123"
    assert r["usage"]["prompt_tokens"] == 120 and r["usage"]["completion_tokens"] == 40 and r["usage"]["cost"] == 0.00005
    assert r["request"]["max_tokens"] == 512 and r["request"]["reasoning_field"] == '{"enabled": false}'
    assert r["planner_config"]["name"] == "P2" and len(r["request"]["request_sha256"]) == 64
    t = pc.run_planner(qid="qY", question=Q, model_id=MODEL, cfg=P1,
                       send=lambda b: (200, _provider("", finish="length", usage={"prompt_tokens": 100, "completion_tokens": 256,
                                                                                  "completion_tokens_details": {"reasoning_tokens": 256}})))
    assert t["planner_status"] == "fallback" and t["fallback_reason"] == pc.FB_TRUNCATED and t["finish_reason"] == "length"
    assert t["usage"]["reasoning_tokens"] == 256 and t["queries"] == [Q] and t["raw_response_available"]
    assert t["request"]["reasoning_field"] == '{"enabled": false}'
    h = pc.run_planner(qid="qZ", question=Q, model_id=MODEL, cfg=P0, send=lambda b: (200, _provider("[]")))
    assert h["request"]["reasoning_field"] == "omitted(provider_default)" and h["planner_status"] == "fallback"


def test_provider_and_envelope_failures_are_observable():
    def boom(_):
        raise TimeoutError("t/o")
    r = pc.run_planner(qid="q", question=Q, model_id=MODEL, cfg=P1, send=boom)
    assert r["fallback_reason"] == pc.FB_PROVIDER_ERROR and r["planner_status"] == "fallback" and not r["raw_response_available"]
    r = pc.run_planner(qid="q", question=Q, model_id=MODEL, cfg=P1, send=lambda b: (200, "<html>"))
    assert r["fallback_reason"] == pc.FB_INVALID_JSON and r["raw_response_available"] and r["queries"] == [Q]
    r = pc.run_planner(qid="q", question=Q, model_id=MODEL, cfg=P1, send=lambda b: (200, json.dumps({"id": "x", "choices": []})))
    assert r["fallback_reason"] == pc.FB_NO_CHOICES and r["response_id"] == "x"


def test_historical_fallback_counts_match_stage18_audit():
    plan = {}
    for line in (G3 / "planner_cache_validate.jsonl").read_text().splitlines():
        r = json.loads(line); plan[r["question_id"]] = r["planner_queries"]
    qs = {r["id"]: r["question"] for r in csv.DictReader((ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig"))}
    led = json.loads((G3 / "ledger_validate.json").read_text())
    ct = {e["question_id"]: e["completion_tokens"] for e in led["entries"] if "planner" in e["arm_id"]}
    fb = [q for q, v in plan.items() if len(v) == 1 and v[0].strip() == qs[q].strip()]
    assert len(plan) == 60 and len(fb) == 21
    assert sum(1 for q in fb if ct[q] == 256) == 14 and sum(1 for q in fb if ct[q] < 256) == 7


# ------------------------------------------------------------------ ECLL1
def test_manifest_states_unknown_vs_not_required_and_no_second_llm():
    m = dm.build_demand_manifest(qid="q", question="What was the estimated average GPU lifetime (in years) in 2024?",
                                 answer_unit="years", planner_queries=["GPU lifetime years 2024", "average GPU retirement age"],
                                 planner_status="success", planner_provenance="test")
    d0 = m["demands"][0]
    assert d0["required_unit"]["state"] == "explicit" and d0["required_scope"]["time"]["state"] == "explicit"
    assert d0["required_scope"]["geography"]["state"] == "unknown"       # unknown, NOT not_required
    assert d0["required_relation"]["state"] == "unknown"
    assert [d["demand_id"] for d in m["demands"]] == ["D0", "D1", "D2"] and m["demands"][1]["source"]["query_index"] == 0
    unitless = dm.build_demand_manifest(qid="q", question="Was it linear?", answer_unit="is_blank", planner_queries=["Was it linear?"],
                                        planner_status="fallback", planner_provenance="test")
    assert unitless["demands"][0]["required_unit"]["state"] == "not_required"
    assert len(unitless["demands"]) == 1 and unitless["demands"][0]["resolution"] == "unresolved"
    assert unitless["demands"][0]["question_text_retained"] == "Was it linear?"
    assert m["guarantees"] == {"filters_evidence": False, "changes_retrieval": False, "forces_abstention": False, "invented_attributes": False}
    src = (ROOT / "repro/stage18b/demand_manifest.py").read_text()
    assert "urllib" not in src and "openrouter" not in src.lower().replace("llm planner", "")


def test_manifest_cached_plan_without_telemetry_is_flagged_not_trusted():
    m = dm.build_demand_manifest(qid="q", question=Q, answer_unit="is_blank", planner_queries=[Q], planner_status=None, planner_provenance="cache")
    assert m["planner"]["status"] is None and any("planner_status_unknown" in n for n in m["notes"])
    assert any("cannot distinguish legitimate single query from fallback" in n for n in m["notes"])


# ------------------------------------------------------------------ ECLL2
def _lineage():
    loc = lambda d, p: {"document_id": d, "page": p, "paragraph_id": None, "source_sha256": d * 8, "text_sha256": "t" * 8, "text_chars": 10}  # noqa: E731
    return {
        "schema": "wattbot-evidence-lineage-v1",
        "lexical": {"per_query": [{"query_index": 0, "query": "q one", "limit": 16, "hit_node_ids": ["a:s1:p1:s1", "b:s2:p3"], "count": 2},
                                  {"query_index": 1, "query": "q two", "limit": 16, "hit_node_ids": ["b:s2:p3"], "count": 1}],
                    "fused_node_ids": ["b:s2:p3", "a:s1:p1:s1"]},
        "dense_baseline_node_ids": ["a:s1:p1"], "packer_candidate_node_ids": ["b:s2:p3", "a:s1:p1:s1"],
        "selected_supplemental_node_ids": ["b:s2:p3"], "packed_supplemental_node_ids": ["b:s2:p3"],
        "d_p_node_ids": ["a:s1:p1", "b:s2:p3"],
        "c2_recovered_source_spans": [{"document_id": "c", "physical_page": 7, "source_span_id": "c:pdf7:box1", "source_sha256": "c" * 8, "text_sha256": "x"}],
        "node_locators": {"a:s1:p1:s1": loc("a", 1), "b:s2:p3": loc("b", 2), "a:s1:p1": loc("a", 1)},
        "missing_instrumentation": [],
    }


def _manifest():
    return dm.build_demand_manifest(qid="q", question="How many times more water than energy for AWS?", answer_unit="multiplier",
                                    planner_queries=["q one", "q two"], planner_status="success", planner_provenance="t")


def test_ledger_preserves_source_identity_lineage_and_unknowns():
    lin, man = _lineage(), _manifest()
    snap = copy.deepcopy(lin)
    led = el.build_evidence_ledger(lineage=lin, manifest=man, lineage_provenance="test")
    assert lin == snap                                                    # inputs (and thus model-visible context) not mutated
    by_node = {e["source"]["node_id"]: e for e in led["entries"] if e["source"]["node_id"]}
    b = by_node["b:s2:p3"]
    assert b["source"]["document_id"] == "b" and b["source"]["page"] == 2 and b["source"]["source_sha256"] == "b" * 8
    assert b["lineage"]["selected"] and b["lineage"]["packed"] and b["lineage"]["in_d_p_context"]
    assert [r["rank"] for r in b["lineage"]["retrieval"]] == [2, 1] and b["lineage"]["fused_rank"] == 1
    assert b["lineage"]["demand_ids"] == ["D0", "D1", "D2"]                # multi-query retrieval -> both facets (provenance only)
    assert b["lineage"]["demand_association_basis"] == "retrieval_provenance_only"
    a1 = by_node["a:s1:p1:s1"]
    assert a1["lineage"]["selected"] is False and a1["lineage"]["packed"] is False
    assert a1["lineage"]["parent_evidence_ids"] == [by_node["a:s1:p1"]["evidence_id"]]
    assert by_node["a:s1:p1"]["lineage"]["dense_baseline"] is True
    for e in led["entries"]:                                              # nothing fabricated
        assert all(e["fact"][k]["state"] == "unknown" and e["fact"][k]["value"] is None for k in el.FACT_FIELDS)
        assert e["fact"]["extraction_status"] == "not_attempted"
        assert e["verification"]["relation_status"] == "unknown" and e["verification"]["source_span_verification"] in ("not_verified", "authenticated_by_c2_receipt")
        assert set(e["verification"]["scope_status"].values()) == {"unknown"}
    c2 = [e for e in led["entries"] if e["kind"] == "c2_recovered_source_span"][0]
    assert c2["source_authentication"]["status"] == "c2_authenticated_span" and c2["source"]["locator"]["source_span_id"] == "c:pdf7:box1"
    m = led["metrics"]
    assert m["unknown_metadata_rate"] == 1.0 and m["scope_verification_coverage"] == 0.0 and m["lineage_completeness"] == 1.0
    assert "NOT Complete Evidence Demand Rate" in m["evidence_demand_coverage_note"]


def test_partial_lineage_missing_stages_are_explicit_and_evidence_kept():
    trace_like = {"stage_outputs": {"planner": {"mode": "live_generated", "queries": ["q one"]},
                                    "lexical_fusion_summary": [{"query": "q one", "fused_top16_node_ids": ["a:s1:p1:s1"]}],
                                    "c2_status_reconstructed": "FAILED"}}
    lin = el.lineage_from_historical_trace({"qid": "q", **trace_like})
    led = el.build_evidence_ledger(lineage=lin, manifest=dm.build_demand_manifest(qid="q", question="Q?", answer_unit="is_blank", planner_queries=["q one"],
                                                                                    planner_status=None, planner_provenance="t"),
                                   lineage_provenance="hist")
    assert len(led["entries"]) == 1 and led["entries"][0]["anchor_ref"] is None   # kept, attribution unknown
    assert led["entries"][0]["source_authentication"]["status"] == "no_source_hash"
    assert led["metrics"]["lineage_completeness"] < 0.5 and led["metrics"]["source_attribution_coverage"] == 0.0
    assert any("node_locators_absent" in x for x in led["missing_artifacts"])


def test_conflict_is_distinguishable_and_absence_is_not_compatibility():
    led = el.build_evidence_ledger(lineage=_lineage(), manifest=_manifest(), lineage_provenance="t")
    ids = [e["evidence_id"] for e in led["entries"][:2]]
    assert all(e["verification"]["conflict_status"] == "not_assessed" for e in led["entries"])
    el.link_conflict(led, ids[0], ids[1], basis="test_assertion")
    by = {e["evidence_id"]: e for e in led["entries"]}
    assert by[ids[0]]["verification"]["conflicting_evidence_refs"] == [{"evidence_id": ids[1], "basis": "test_assertion"}]
    assert by[ids[1]]["verification"]["conflict_status"] == "conflict_asserted"
    assert len(led["entries"]) == 4                                        # no merging / dropping


def test_dry_run_requests_unchanged_by_18b_vs_18a():
    a, b = (ROOT / "outputs/research/stage18a_20261127/dry_run_lineage/checkpoint_validate_dry_run.jsonl",
            ROOT / "outputs/research/stage18b_20261127/dry_run_lineage/checkpoint_validate_dry_run.jsonl")
    if not (a.exists() and b.exists()):
        pytest.skip("dry-run artifacts absent")
    ra = {json.loads(l)["question_id"]: json.loads(l) for l in a.read_text().splitlines()}
    rb = {json.loads(l)["question_id"]: json.loads(l) for l in b.read_text().splitlines()}
    for q in ("q171", "q515"):
        assert ra[q]["request_sha256"] == rb[q]["request_sha256"] and ra[q]["lineage"] == rb[q]["lineage"]
