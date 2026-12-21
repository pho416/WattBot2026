"""Stage 18C focused offline tests: R1-A, R1-B, R1-C, and ECLL Module 3 relational bundles."""
from __future__ import annotations

import copy
import sqlite3
from pathlib import Path

import pytest

from repro.stage13 import lexical_ranking as lr
from repro.stage18b.demand_manifest import build_demand_manifest
from repro.stage18c.c2_unit_recovery import detect_measure_classes, evaluate_c2_unit_gate
from repro.stage18c.evidence_bundles import BundleWeights, evaluate_bundle_objective, select_relational_bundle_shadow
from repro.stage18c.retrieval_controls import (
    TREATMENTS,
    aggregate_cross_query_rrf,
    classify_node_kind,
    kind_aware_admit,
    run_per_query_retrieval,
)
from repro.stage18c.sentence_stitching import parse_sentence_node_id, stitch_same_paragraph_neighbors


def test_classify_node_kind_and_kind_aware_floor_preserves_short_nodes():
    assert classify_node_kind("d:sec1:p1:s1", "sentence", "Short GPU finding.") == "sentence"
    assert classify_node_kind("d:sec1:p1", "paragraph", "Long paragraph text.") == "paragraph"
    assert classify_node_kind("d:sec1:p1:s5", "sentence", "Table 1: Reported energy | 520 MWh |") == "table_structural"

    # Simulate BM25L-heavy top ranks dominated by paragraphs pushing a short sentence to rank 19
    ranked = [f"d:sec1:p{i}" for i in range(1, 16)] + [f"d:sec2:p2:s{i}" for i in range(1, 6)] + ["d:sec3:p3:s9"]
    kind_of = {n: ("sentence" if n.rsplit(":", 1)[1].startswith("s") else "paragraph") for n in ranked}
    kind_of["d:sec3:p3:s9"] = "table_structural"

    admitted = kind_aware_admit(
        ranked, limit=16, kind_of=kind_of,
        min_sentence=5, min_paragraph=4, min_table_structural=1,
    )
    assert len(admitted) == 16
    ids = [a["node_id"] for a in admitted]
    assert "d:sec2:p2:s1" in ids and "d:sec2:p2:s5" in ids  # short sentences preserved
    assert "d:sec3:p3:s9" in ids                           # table node preserved
    assert "d:sec1:p1" in ids                              # paragraph preserved
    # Order matches original RRF ranks
    assert [a["rrf_rank"] for a in admitted] == sorted(a["rrf_rank"] for a in admitted)


def test_independent_retrieval_treatments_have_explicit_provenance():
    bm25 = [f"d:sec1:p1:s{i}" for i in range(1, 35)]
    bm25l = [f"d:sec1:p{i}" for i in range(1, 35)]
    kind_of = {n: ("sentence" if n.rsplit(":", 1)[1].startswith("s") else "paragraph") for n in bm25 + bm25l}
    res_b0 = run_per_query_retrieval(bm25, bm25l, TREATMENTS["B0_baseline_F1"], kind_of=kind_of)
    res_t2 = run_per_query_retrieval(bm25, bm25l, TREATMENTS["T2_cutoff24"], kind_of=kind_of)
    res_t3 = run_per_query_retrieval(bm25, bm25l, TREATMENTS["T3_kind_aware_16"], kind_of=kind_of)
    assert len(res_b0) == 16 and len(res_t2) == 24 and len(res_t3) == 16
    assert sum(1 for x in res_t3 if x["node_kind"] == "sentence") >= 8
    assert sum(1 for x in res_t3 if x["node_kind"] == "paragraph") >= 4
    agg = aggregate_cross_query_rrf([res_t3, res_t3])
    assert agg[0]["agg_rank"] == 1 and len(agg) == 16


def test_sentence_stitching_same_paragraph_only_and_real_q176_q189():
    lookup = {
        "d1:sec1:p1:s1": {"document_id": "d1", "page": 1, "kind": "sentence", "text": "Sentence one."},
        "d1:sec1:p1:s2": {"document_id": "d1", "page": 1, "kind": "sentence", "text": "This data shows X."},
        "d1:sec1:p1:s3": {"document_id": "d1", "page": 1, "kind": "sentence", "text": "Sentence three."},
        "d1:sec1:p2:s4": {"document_id": "d1", "page": 1, "kind": "sentence", "text": "Other paragraph."},
        "d2:sec1:p1:s0": {"document_id": "d2", "page": 1, "kind": "sentence", "text": "Other doc."},
    }
    st = stitch_same_paragraph_neighbors("d1:sec1:p1:s2", lookup)
    assert st.was_stitched is True
    assert st.stitched_node_ids == ("d1:sec1:p1:s1", "d1:sec1:p1:s2", "d1:sec1:p1:s3")
    assert st.added_neighbor_ids == ("d1:sec1:p1:s1", "d1:sec1:p1:s3")
    assert st.paragraph_id == "d1:sec1:p1"
    assert "Other paragraph" not in st.stitched_text and "Other doc" not in st.stitched_text

    # Paragraph boundary: s3 must NOT pull in p2:s4
    st3 = stitch_same_paragraph_neighbors("d1:sec1:p1:s3", lookup)
    assert st3.stitched_node_ids == ("d1:sec1:p1:s2", "d1:sec1:p1:s3")

    # Verify against real corpus FTS5 for q176 (ebert2024:sec6:p6:s245) and q189 (patterson2021:sec4:p10:s91)
    if lr.FTS.is_file():
        db = sqlite3.connect(f"file:{lr.FTS.as_posix()}?mode=ro", uri=True)
        rows = db.execute(
            "SELECT node_id, document_id, page, kind, text FROM node_fts WHERE node_id LIKE 'ebert2024:sec6:p6:%' OR node_id LIKE 'patterson2021:sec4:p10:%'"
        ).fetchall()
        db.close()
        real_lk = {r[0]: {"document_id": r[1], "page": r[2], "kind": r[3], "text": r[4]} for r in rows}
        st176 = stitch_same_paragraph_neighbors("ebert2024:sec6:p6:s245", real_lk)
        assert st176.was_stitched and "ebert2024:sec6:p6:s244" in st176.added_neighbor_ids
        st189 = stitch_same_paragraph_neighbors("patterson2021:sec4:p10:s91", real_lk)
        assert st189.was_stitched and "patterson2021:sec4:p10:s92" in st189.added_neighbor_ids
        assert "1.59" in st189.stitched_text


def test_c2_pue_wue_unit_recovery_preserves_measure_separation():
    # q189/PUE span: baseline UNIT_RE misses "PUE ... 1.59", Stage 18C recovers it
    r_pue = evaluate_c2_unit_gate(
        "What is the datacenter PUE reported for 2020?",
        "The US national datacenter average PUE in 2018 was 1.58; in 2020 it was 1.59.",
    )
    assert r_pue["baseline_unit_re_match"] is False
    assert r_pue["stage18c_admitted"] is True and r_pue["recovered_by_18c"] is True

    # WUE span must NOT be admitted for a PUE question (measure separation!)
    r_cross = evaluate_c2_unit_gate(
        "What is the datacenter PUE?",
        "AWS reports a water-use effectiveness (WUE) of 0.18 L/kWh.",
    )
    assert r_cross["measure_compatible"] is False and r_cross["stage18c_admitted"] is False

    # WUE span IS admitted for a WUE question
    r_wue = evaluate_c2_unit_gate(
        "What is AWS data center WUE?",
        "AWS reports a water-use effectiveness (WUE) of 0.18 L/kWh.",
    )
    assert r_wue["stage18c_admitted"] is True
    assert "gpu_hours" in detect_measure_classes("Training took 10000 GPU-hours.")
    assert "pue" not in detect_measure_classes("Training took 10000 GPU-hours.")


def test_relational_bundle_shadow_selection_respects_budgets_and_unknowns():
    manifest = build_demand_manifest(
        qid="q029",
        question="Using per-kWh water consumed generating U.S. electricity and AWS WUE, how many times more water?",
        answer_unit="multiplier",
        planner_queries=["U.S. electricity water per kWh", "AWS WUE"],
        planner_status="success",
        planner_provenance="test",
    )
    dense = [{"node_id": "d0:sec1:p1:s1", "document_id": "d0", "kind": "sentence", "text": "Dense baseline text."}]
    cands = [
        {"node_id": "li2025b:sec10:p21:s361", "document_id": "li2025b", "kind": "sentence", "agg_rank": 1,
         "text": "U.S. electricity generation consumes about 3.1 L of water per kWh."},
        {"node_id": "amazon2023:sec42:p92:s1206", "document_id": "amazon2023", "kind": "sentence", "agg_rank": 2,
         "text": "AWS data centers report water-use effectiveness WUE of 0.18 L/kWh."},
        {"node_id": "partial:sec1:p1:s1", "document_id": "partial", "kind": "sentence", "agg_rank": 3,
         "text": "Qualitative note without numbers or units."},
    ]
    snap = copy.deepcopy(cands)
    res = select_relational_bundle_shadow(
        dense_nodes=dense, candidate_nodes=cands, manifest=manifest,
        supplemental_byte_budget=20_000, max_supplemental_spans=16,
    )
    assert cands == snap  # read-only
    assert res["cross_document_bundle"] is True
    assert "partial:sec1:p1:s1" in res["selected_node_ids"]           # incomplete metadata NOT rejected!
    assert "partial:sec1:p1:s1" in res["unknown_relation_nodes"]      # marked unknown, not verified
    assert res["supplemental_bytes_used"] <= 20_000
    assert res["guarantees"]["replaces_canonical_packer_v2"] is False
    assert res["guarantees"]["rejects_incomplete_metadata"] is False
    assert res["guarantees"]["forces_abstention"] is False
