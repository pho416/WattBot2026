"""Stage 18F.1 focused unit tests for WP3 protected post-Packer-V2 context expansion."""
from __future__ import annotations

from types import SimpleNamespace

from wattbot.retrieval.expansion.protected import apply_protected_post_pack_expansion


def test_protected_expansion_preserves_order_and_respects_separate_budget():
    lk = {
        "d1:sec1:p1:s1": {"document_id": "d1", "page": 1, "kind": "sentence", "text": "Prev sentence."},
        "d1:sec1:p1:s2": {"document_id": "d1", "page": 1, "kind": "sentence", "text": "Anchor sentence."},
        "d1:sec1:p1:s3": {"document_id": "d1", "page": 1, "kind": "sentence", "text": "Next sentence."},
        "d2:sec1:p1:s1": {"document_id": "d2", "page": 1, "kind": "sentence", "text": "A" * 200},
        "d2:sec1:p1:s2": {"document_id": "d2", "page": 1, "kind": "sentence", "text": "Second anchor."},
    }
    dense = [SimpleNamespace(node_id="dense:sec1:p1", text="Dense untouched.")]
    supp = [
        SimpleNamespace(node_id="d1:sec1:p1:s2", text="Anchor sentence."),
        SimpleNamespace(node_id="d2:sec1:p1:s2", text="Second anchor."),
    ]
    out, rcpt = apply_protected_post_pack_expansion(
        dense + supp, dense_count=1, node_lookup=lk, expansion_byte_budget=60,
    )
    assert [s.node_id for s in out] == ["dense:sec1:p1", "d1:sec1:p1:s2", "d2:sec1:p1:s2"]
    assert rcpt["original_selected_ids_preserved"] is True
    assert rcpt["expanded_node_ids"] == ["d1:sec1:p1:s2"]
    assert rcpt["skipped_budget_count"] == 1
    assert "Prev sentence." in out[1].text and "Next sentence." in out[1].text
    assert out[2].text == "Second anchor."  # preserved intact, never evicted!
    assert rcpt["expansion_bytes_used"] <= 60
