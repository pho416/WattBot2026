from types import SimpleNamespace

import pytest

from wattbot.structure_aware import (
    build_evidence_groups, dedupe_exact_authenticated_spans, select_groups, table_structure_status,
    verified_table_text,
)


def packet(node_id, text, *, document_id="doc", page=1, source_sha256="abc"):
    return SimpleNamespace(node_id=node_id, text=text, metadata={
        "document_id": document_id, "page": page,
        "source_sha256": source_sha256, "source_origin": "fixture"})


def test_authenticated_relation_is_atomic_and_unrelated_nodes_stay_singletons():
    a, b, c = packet("a", "metric continues -"), packet("b", "with 2 kWh"), packet("c", "other")
    groups = build_evidence_groups([a, b, c], atomic_relations=[{
        "group_id": "pair", "member_ids": ["a", "b"],
        "relation_type": "cross_page", "structural_status": "VERIFIED_CONTINUATION_PAIR"}])
    assert groups[0].member_ids == ("a", "b")
    assert groups[1].member_ids == ("c",)


def test_unavailable_or_overlapping_relation_fails_closed_without_merging():
    groups = build_evidence_groups([packet("a", "one"), packet("b", "two")],
        atomic_relations=[{"group_id": "bad", "member_ids": ["a", "missing"]}])
    assert [g.member_ids for g in groups] == [("a",), ("b",)]


def test_verified_table_requires_geometry_and_exact_parser_grid():
    rows = [[{"bbox": [0,0,1,1], "parsed_table_raw_text": x,
              "pdf_extractor_raw_text": x} for x in row]
            for row in [["Model", "Energy"], ["GPT-X", "12 MWh"]]]
    record = {"authenticated_document": True, "document_id": "doc",
        "source_sha256": "abc", "actual_pdf_sha256": "abc", "rows": rows,
        "parsed_grid_match": "exact row and column cardinality matched",
        "table_id": "doc:table1", "physical_page": 2}
    assert table_structure_status(record) == "VERIFIED_STRUCTURED"
    rendered = verified_table_text(record)
    assert "header='Model' value='GPT-X'" in rendered
    record["rows"][1][1]["pdf_extractor_raw_text"] = "13 MWh"
    assert table_structure_status(record) == "EXTRACTION_CONFLICT"
    with pytest.raises(ValueError):
        verified_table_text(record)


def test_ambiguous_tables_are_not_rendered_as_verified_associations():
    record = {"authenticated_document": True, "document_id": "doc",
        "source_sha256": "abc", "actual_pdf_sha256": "abc",
        "rows": [[{"bbox": [0,0,1,1], "parsed_table_raw_text": None,
                   "pdf_extractor_raw_text": "12"}]],
        "parsed_grid_match": "no exact match", "table_id": "doc:t", "physical_page": 1}
    assert table_structure_status(record) == "AMBIGUOUS_BINDING"


def test_setwise_selection_prefers_complementary_group_and_obeys_whole_group_budget():
    groups = build_evidence_groups([
        packet("g1", "GPT model energy MWh value 12"),
        packet("g2a", "training emissions scope"), packet("g2b", "GPT model 4 tCO2e"),
        packet("g3", "GPT model energy MWh value 12 duplicate redundant"),
    ], atomic_relations=[{"group_id": "atomic", "member_ids": ["g2a", "g2b"],
        "relation_type": "table", "structural_status": "VERIFIED_STRUCTURED"}])
    def snippets(gs):
        return [member for group in gs for member in group.members]
    def size(items):
        return sum(len(x.text) for x in items)
    selected, audit = select_groups(groups, "GPT model energy MWh and emissions scope",
        strategy="setwise", snippets_for_groups=snippets, request_bytes=size,
        byte_budget=70, max_groups=2)
    chosen = {g.group_id for g in selected}
    assert "g1" in chosen
    assert not ({"g2a", "g2b"} & chosen) or "atomic" in chosen
    assert audit["request_bytes"] <= 70


def test_independent_and_setwise_are_deterministic():
    groups = build_evidence_groups([packet("a", "GPT energy 10 MWh"),
                                    packet("b", "GPT scope 12 tCO2e")])
    def snippets(gs): return [m for g in gs for m in g.members]
    def size(items): return sum(len(m.text) for m in items)
    for strategy in ("independent", "setwise"):
        first, _ = select_groups(groups, "GPT energy and scope", strategy=strategy,
            snippets_for_groups=snippets, request_bytes=size, byte_budget=100)
        second, _ = select_groups(groups, "GPT energy and scope", strategy=strategy,
            snippets_for_groups=snippets, request_bytes=size, byte_budget=100)
        assert [g.group_id for g in first] == [g.group_id for g in second]


def test_setwise_selection_can_complete_a_relation_overlapping_fixed_baseline():
    base = packet("left", "The source sentence says energy use continues", page=1)
    right = packet("right", "with 12 MWh in the reported scenario", page=2)
    baseline = build_evidence_groups([base])
    candidates = build_evidence_groups([base, right], atomic_relations=[{
        "group_id": "authenticated-page-pair", "member_ids": ["left", "right"],
        "relation_type": "cross_page_continuation",
        "structural_status": "VERIFIED_CONTINUATION_PAIR"}])
    def unique_members(groups):
        output, seen = [], set()
        for group in groups:
            for member in group.members:
                if member.node_id not in seen:
                    seen.add(member.node_id)
                    output.append(member)
        return output
    selected, audit = select_groups(candidates, "energy consumption MWh",
        strategy="setwise", snippets_for_groups=unique_members,
        request_bytes=lambda items: sum(len(x.text.encode()) for x in items),
        byte_budget=100, initial_groups=baseline)
    result = unique_members(selected)
    assert [x.node_id for x in result] == ["left", "right"]
    assert selected[-1].structural_status == "VERIFIED_CONTINUATION_PAIR"
    assert audit["request_bytes"] <= 100


def test_exact_authenticated_supplemental_span_dedup_preserves_distinct_or_incomplete_spans():
    first = packet("node-a", "same text", document_id="doc", page=2, source_sha256="abc")
    duplicate = packet("node-b", "same text", document_id="doc", page=2, source_sha256="abc")
    duplicate.metadata["source_span_id"] = "span-1"
    first.metadata["source_span_id"] = "span-1"
    distinct = packet("node-c", "same text", document_id="doc", page=3, source_sha256="abc")
    unknown = packet("node-d", "same text", document_id=None, page=None, source_sha256=None)
    kept, audit = dedupe_exact_authenticated_spans([first, duplicate, distinct, unknown])
    assert [x.node_id for x in kept] == ["node-a", "node-c", "node-d"]
    assert audit[0]["reason"] == "duplicate_exact_authenticated_source_span"


def test_zero_relevance_candidate_is_not_selected():
    groups = build_evidence_groups([packet("irrelevant", "unrelated astronomy photons")])
    chosen, audit = select_groups(groups, "GPT energy consumption", strategy="setwise",
        snippets_for_groups=lambda gs: [m for g in gs for m in g.members],
        request_bytes=lambda items: sum(len(x.text) for x in items), byte_budget=500)
    assert chosen == []
    assert audit["audit"][0]["reason"] == "no_query_feature_match"
