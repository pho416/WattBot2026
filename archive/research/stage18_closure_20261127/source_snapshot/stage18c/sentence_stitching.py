"""Stage 18C R1-B — Same-paragraph sentence stitching ``[sK-1, sK, sK+1]``.

Targeted contextual expansion ONLY when neighboring sentences belong to the exact same verified
paragraph (matching ``doc:sec:p`` prefix, ``document_id``, and ``page``). Preserves original
sentence IDs, paragraph identity, document/page locators, source order, and verbatim source text.
Never stitches across paragraphs or across documents.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any, Mapping

SENTENCE_NODE_RE = re.compile(r"^(?P<paragraph_id>.+:p\d+):s(?P<sent_idx>\d+)$")


@dataclass(frozen=True)
class StitchedSentenceContext:
    anchor_node_id: str
    paragraph_id: str | None
    document_id: str
    page: int | None
    stitched_node_ids: tuple[str, ...]
    added_neighbor_ids: tuple[str, ...]
    original_anchor_text: str
    stitched_text: str
    was_stitched: bool
    skip_reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def parse_sentence_node_id(node_id: str) -> tuple[str, int] | None:
    m = SENTENCE_NODE_RE.match(str(node_id or ""))
    if not m:
        return None
    return m.group("paragraph_id"), int(m.group("sent_idx"))


def stitch_same_paragraph_neighbors(
    node_id: str,
    node_lookup: Mapping[str, Mapping[str, Any]],
    *,
    window: int = 1,
    max_stitched_chars: int = 2400,
) -> StitchedSentenceContext:
    """Expand a sentence node ``sK`` to ``[sK-window .. sK+window]`` within the same verified paragraph.

    ``node_lookup`` maps ``node_id -> {"document_id": str, "page": int|None, "kind": str, "text": str}``.
    """
    anchor = node_lookup.get(node_id)
    if anchor is None:
        return StitchedSentenceContext(
            anchor_node_id=node_id, paragraph_id=None, document_id="", page=None,
            stitched_node_ids=(node_id,), added_neighbor_ids=(), original_anchor_text="",
            stitched_text="", was_stitched=False, skip_reason="anchor_not_in_index",
        )
    doc_id = str(anchor.get("document_id") or "")
    page = anchor.get("page")
    orig_text = str(anchor.get("text") or "")

    parsed = parse_sentence_node_id(node_id)
    if parsed is None:
        return StitchedSentenceContext(
            anchor_node_id=node_id, paragraph_id=None, document_id=doc_id, page=page,
            stitched_node_ids=(node_id,), added_neighbor_ids=(), original_anchor_text=orig_text,
            stitched_text=orig_text, was_stitched=False, skip_reason="not_sentence_node",
        )

    para_id, idx = parsed
    # Candidate indices in strict source order
    candidate_ids: list[str] = []
    added: list[str] = []
    texts: list[str] = []
    total_chars = len(orig_text)

    ordered_offsets = list(range(-window, window + 1))
    # Verify each candidate belongs to the EXACT same paragraph_id, document_id, and page (if present)
    verified: dict[int, tuple[str, str]] = {0: (node_id, orig_text)}
    for off in ordered_offsets:
        if off == 0:
            continue
        n_idx = idx + off
        if n_idx < 0:
            continue
        nid = f"{para_id}:s{n_idx}"
        nb = node_lookup.get(nid)
        if nb is None:
            continue
        # Strict same-document and same-paragraph verification
        if str(nb.get("document_id") or "") != doc_id:
            continue
        nb_parsed = parse_sentence_node_id(nid)
        if nb_parsed is None or nb_parsed[0] != para_id:
            continue
        if page is not None and nb.get("page") is not None and nb.get("page") != page:
            continue
        nb_text = str(nb.get("text") or "").strip()
        if not nb_text:
            continue
        if total_chars + len(nb_text) + 1 > max_stitched_chars:
            continue
        verified[off] = (nid, nb_text)
        total_chars += len(nb_text) + 1

    for off in sorted(verified):
        nid, txt = verified[off]
        candidate_ids.append(nid)
        texts.append(txt)
        if off != 0:
            added.append(nid)

    stitched_text = " ".join(t.strip() for t in texts if t.strip())
    return StitchedSentenceContext(
        anchor_node_id=node_id,
        paragraph_id=para_id,
        document_id=doc_id,
        page=page,
        stitched_node_ids=tuple(candidate_ids),
        added_neighbor_ids=tuple(added),
        original_anchor_text=orig_text,
        stitched_text=stitched_text,
        was_stitched=bool(added),
        skip_reason=None if added else "no_same_paragraph_neighbors",
    )
