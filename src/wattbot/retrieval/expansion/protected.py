"""Stage 18F.1 WP3 — Protected Post-Packer-V2 Context Expansion.

Applies same-paragraph sentence stitching ``[sK-1, sK, sK+1]`` ONLY AFTER canonical Packer V2
has finished selecting supplemental spans:
- Preserves 100% of canonical Packer V2 selected evidence, node IDs, and exact ordering.
- Never evicts any original selected snippet to admit optional expansion.
- Uses an explicit separate ``expansion_byte_budget`` (never steals from Packer V2's 20KB budget).
- Enforces verified same-paragraph boundaries via ``stitch_same_paragraph_neighbors``.
- Zero question-ID or gold-label rules; does not replace Packer V2.
"""
from __future__ import annotations

import copy
from typing import Any, Mapping, Sequence

from wattbot.retrieval.lexical.sentence_stitching import stitch_same_paragraph_neighbors


def apply_protected_post_pack_expansion(
    selected_snippets: Sequence[Any],
    *,
    dense_count: int,
    node_lookup: Mapping[str, Mapping[str, Any]],
    expansion_byte_budget: int = 4_000,
    max_stitched_chars: int = 2_400,
) -> tuple[list[Any], dict[str, Any]]:
    """Expand selected supplemental sentence snippets in-place (on shallow copies) under a separate byte cap."""
    if expansion_byte_budget < 0:
        raise ValueError("expansion_byte_budget must be nonnegative")

    out: list[Any] = list(selected_snippets[:dense_count])
    orig_ids = [getattr(s, "node_id", None) for s in selected_snippets]
    used_bytes = 0
    expanded_ids: list[str] = []
    skipped_budget_ids: list[str] = []

    for snip in selected_snippets[dense_count:]:
        nid = getattr(snip, "node_id", None)
        orig_text = getattr(snip, "text", "") or ""
        if nid and nid in node_lookup and node_lookup[nid].get("kind") == "sentence":
            st = stitch_same_paragraph_neighbors(nid, node_lookup, max_stitched_chars=max_stitched_chars)
            if st.was_stitched:
                delta_bytes = max(0, len(st.stitched_text.encode("utf-8")) - len(orig_text.encode("utf-8")))
                if used_bytes + delta_bytes <= expansion_byte_budget:
                    sc = copy.copy(snip)
                    sc.text = st.stitched_text
                    out.append(sc)
                    used_bytes += delta_bytes
                    expanded_ids.append(str(nid))
                    continue
                skipped_budget_ids.append(str(nid))
        out.append(snip)

    final_ids = [getattr(s, "node_id", None) for s in out]
    assert final_ids == orig_ids, "Protected expansion violated original evidence identity/ordering!"
    return out, {
        "schema": "wattbot-stage18f1-protected-expansion-v1",
        "expansion_byte_budget": expansion_byte_budget,
        "expansion_bytes_used": used_bytes,
        "expanded_count": len(expanded_ids),
        "expanded_node_ids": expanded_ids,
        "skipped_budget_count": len(skipped_budget_ids),
        "original_selected_ids_preserved": final_ids == orig_ids,
    }
