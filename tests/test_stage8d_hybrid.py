from types import SimpleNamespace
import sqlite3

import pytest

from wattbot.stage8d_hybrid import (
    aggregate_query_rankings, dense_preserving_union, needs_local_continuation,
    fts5_or_query, reciprocal_rank_fusion, same_source_page, scientific_query_tokens,
    valid_paragraph_continuation, bounded_dense_preserving_union,
)


def hit(identifier, doc="paper", page=1, source_hash="a" * 64, text="evidence"):
    return SimpleNamespace(node=SimpleNamespace(node_id=identifier, text=text,
        metadata={"document_id": doc, "page": page, "source_sha256": source_hash}), score=0.5)


def test_scientific_query_tokens_preserve_models_units_numbers_and_symbols():
    tokens = scientific_query_tokens("GPT-4.1 nano: 0.0023 kWh/1,000 inferences CO2eq ± 5%")
    assert "gpt-4.1" in tokens
    assert "nano" in tokens
    assert "0.0023" in tokens
    assert "kwh/1" in tokens
    assert "co2eq" in tokens
    assert "5%" in tokens


def test_scientific_tokens_form_safe_real_fts5_search_terms():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE VIRTUAL TABLE evidence USING fts5(text, tokenize='unicode61')")
    conn.execute("INSERT INTO evidence(text) VALUES(?)", ("GPT-4.1 nano uses 0.0023 kWh per 1,000 inferences CO2eq",))
    query = fts5_or_query("GPT-4.1 nano 0.0023 kWh/1,000 CO2eq")
    assert conn.execute("SELECT count(*) FROM evidence WHERE evidence MATCH ?", (query,)).fetchone()[0] == 1
    assert '"gpt-4.1"' in query and '"co2eq"' in query


def test_dense_preserving_union_keeps_all_dense_order_and_only_novel_lexical():
    dense = [hit("d1"), hit("d2")]
    lexical = [hit("d2"), hit("b1"), hit("b1"), hit("b2")]
    selected, additions = dense_preserving_union(dense, lexical, candidate_budget=3)
    assert [item.node.node_id for item in selected] == ["d1", "d2", "b1"]
    assert [item.node.node_id for item in additions] == ["b1"]


def test_union_refuses_to_drop_baseline_candidates_to_fit_cap():
    with pytest.raises(Exception, match="cannot truncate baseline"):
        dense_preserving_union([hit("a"), hit("b")], [hit("c")], candidate_budget=1)


def test_rrf_uses_exact_node_identity_and_records_each_rank_once():
    dense = [hit("same"), hit("dense")]
    lexical = [hit("same"), hit("lex"), hit("same")]
    selected, audit = reciprocal_rank_fusion(dense, lexical, rrf_k=60)
    assert [item.node.node_id for item in selected] == ["same", "dense", "lex"]
    assert audit[0]["source_ranks"] == {"dense": 1, "bm25": 1}
    assert audit[0]["rrf_score"] == pytest.approx(2 / 61)


def test_same_document_different_nodes_are_not_same_evidence():
    a, b = hit("doc:page:1"), hit("doc:page:2")
    assert a.node.metadata["document_id"] == b.node.metadata["document_id"]
    assert len(dense_preserving_union([a], [b])[0]) == 2


def test_adjacent_completion_requires_same_authenticated_page_scope():
    a, b = hit("n1", text="fragment-").node, hit("n2", text="continuation").node
    a.kind = b.kind = "paragraph"
    assert needs_local_continuation(a.text)
    assert not needs_local_continuation("A complete sentence.")
    assert same_source_page(a, b)
    assert valid_paragraph_continuation(a, b)
    b.kind = "image"
    assert not valid_paragraph_continuation(a, b)
    b.kind = "paragraph"
    b.metadata["attachment_type"] = "image"
    b.metadata["has_image_data"] = True
    assert not valid_paragraph_continuation(a, b)
    assert not same_source_page(a, hit("n3", page=2).node)
    assert not same_source_page(a, hit("n4", source_hash="b" * 64).node)


def test_query_rank_aggregation_does_not_multiply_duplicate_hits():
    result = aggregate_query_rankings([[hit("a"), hit("a"), hit("b")],
                                       [hit("b"), hit("a")]])
    assert {item.node.node_id for item in result} == {"a", "b"}


def test_bounded_union_preserves_baseline_and_ranks_relevant_candidates():
    base = SimpleNamespace(node_id="base", text="dense evidence", metadata={
        "document_id": "doc", "source_sha256": "a" * 64, "page": 1,
        "paragraph_id": "p1"})
    relevant = SimpleNamespace(node_id="new-relevant", text="Flan-T5-base emissions energy",
        metadata={"document_id": "doc", "source_sha256": "a" * 64, "page": 2,
                 "paragraph_id": "p2"})
    irrelevant = SimpleNamespace(node_id="new-irrelevant", text="unrelated history passage",
        metadata={"document_id": "doc", "source_sha256": "a" * 64, "page": 3,
                 "paragraph_id": "p3"})
    sizes = lambda items: 100 + sum(len(x.text) for x in items)
    selected, audit = bounded_dense_preserving_union(
        [base], [irrelevant, relevant], ["Flan-T5-base carbon emissions energy"],
        request_bytes=sizes, supplemental_byte_budget=1000)
    assert selected[0] is base
    assert selected[1] is relevant
    assert len(selected) == 3
    assert audit["supplemental_request_bytes"] <= 1000


def test_bounded_union_does_not_silently_displace_or_overrun():
    base = SimpleNamespace(node_id="base", text="baseline", metadata={})
    add = SimpleNamespace(node_id="addition", text="source fact", metadata={})
    selected, audit = bounded_dense_preserving_union(
        [base], [add], ["source fact"],
        request_bytes=lambda items: sum(len(item.text) for item in items),
        supplemental_byte_budget=1)
    assert selected == [base]
    assert audit["audit"][0]["reason"] == "supplemental_byte_budget"
    assert audit["final_request_bytes"] == len(base.text)


