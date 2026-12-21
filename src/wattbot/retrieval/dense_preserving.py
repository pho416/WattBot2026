"""Opt-in, source-preserving hybrid retrieval helpers for Stage 8D.

This module does not alter the canonical candidate profile. It operates on
authentic Kohaku RetrievalMatch objects and only treats exact node IDs as
matching evidence. Document/page similarity is never used for deduplication.
"""
from __future__ import annotations

import re
import hashlib
from collections import defaultdict

from wattbot.contracts import ContractError


SCIENTIFIC_TOKEN = re.compile(
    r"(?i)(?:[a-z][a-z0-9]*(?:[-_/][a-z0-9]+)*(?:\.\d+)*|[+-]?\d+(?:[.,]\d+)?(?:e[+-]?\d+)?%?)"
)


def scientific_query_tokens(text: str) -> list[str]:
    """Diagnostic tokenizer preserving whole model IDs, units and numeric forms."""
    return [m.group(0).casefold() for m in SCIENTIFIC_TOKEN.finditer(text)]


def fts5_or_query(text: str) -> str:
    """Build a safely quoted OR query; FTS5 still applies its own tokenizer."""
    tokens = scientific_query_tokens(text)
    return " OR ".join(f'"{token.replace(chr(34), chr(34) * 2)}"' for token in tokens)


def node_id(match) -> str:
    value = getattr(getattr(match, "node", None), "node_id", None)
    if not isinstance(value, str) or not value:
        raise ContractError("Hybrid candidate lacks an authentic Kohaku node ID")
    return value


def unique_ranked(matches):
    """Deduplicate only exact Kohaku node IDs, retaining first rank and object."""
    output, seen = [], set()
    for match in matches:
        identifier = node_id(match)
        if identifier not in seen:
            seen.add(identifier)
            output.append(match)
    return output


def dense_preserving_union(dense, lexical, *, candidate_budget: int = 64):
    """Keep every dense rank first, then append novel authenticated BM25 nodes."""
    if candidate_budget < 1:
        raise ContractError("Candidate budget must be positive")
    dense_unique = unique_ranked(dense)
    if len(dense_unique) > candidate_budget:
        raise ContractError("Candidate budget cannot truncate baseline dense candidates")
    seen = {node_id(item) for item in dense_unique}
    additions = []
    for item in unique_ranked(lexical):
        if node_id(item) not in seen and len(dense_unique) + len(additions) < candidate_budget:
            additions.append(item)
            seen.add(node_id(item))
    return dense_unique + additions, additions


def reciprocal_rank_fusion(dense, lexical, *, rrf_k: int = 60,
                           candidate_budget: int = 64):
    """RRF over two already aggregated ranked lists with rank audit metadata.

    Repeated hits across planner queries are expected to have been aggregated
    by the retriever. Repeated hierarchy levels are counted at most once per
    input list because identity is the exact node ID, never document ID.
    """
    if rrf_k <= 0 or candidate_budget < 1:
        raise ContractError("Invalid RRF or candidate budget")
    ranks = {}
    objects = {}
    for source, ranking in (("dense", dense), ("bm25", lexical)):
        for rank, item in enumerate(unique_ranked(ranking), 1):
            identifier = node_id(item)
            objects.setdefault(identifier, item)
            ranks.setdefault(identifier, {})[source] = rank
    rows = []
    for identifier, source_ranks in ranks.items():
        score = sum(1.0 / (rrf_k + rank) for rank in source_ranks.values())
        rows.append((score, identifier, source_ranks))
    rows.sort(key=lambda row: (-row[0], row[1]))
    chosen = rows[:candidate_budget]
    return [objects[identifier] for _, identifier, _ in chosen], [
        {"node_id": identifier, "rrf_score": score, "rrf_k": rrf_k,
         "source_ranks": dict(source_ranks)}
        for score, identifier, source_ranks in chosen]


def aggregate_query_rankings(rankings):
    """RRF-aggregate one retriever's frozen-query lists without duplicate votes."""
    scores = defaultdict(float)
    objects = {}
    for ranking in rankings:
        seen = set()
        for rank, item in enumerate(ranking, 1):
            identifier = node_id(item)
            if identifier in seen:
                continue
            seen.add(identifier)
            objects.setdefault(identifier, item)
            scores[identifier] += 1.0 / (60 + rank)
    identifiers = sorted(scores, key=lambda key: (-scores[key], key))
    return [objects[key] for key in identifiers]


def needs_local_continuation(text: str) -> bool:
    """Require an explicit open punctuation boundary for sibling completion."""
    value = text.rstrip()
    if not value:
        return False
    return value.endswith(("-", "—", "–", ",", ":", ";"))


def same_source_page(left, right) -> bool:
    """Require identical document, one-based page, and source hash metadata."""
    a, b = left.metadata or {}, right.metadata or {}
    return bool(a.get("document_id") and a.get("document_id") == b.get("document_id")
        and type(a.get("page")) is int and a.get("page") == b.get("page")
        and a.get("source_sha256") and a.get("source_sha256") == b.get("source_sha256"))


def valid_paragraph_continuation(left, right) -> bool:
    """Require paragraph-to-paragraph continuation with authenticated scope."""
    def kind_name(node):
        value = getattr(node, "kind", None)
        return str(getattr(value, "value", value)).casefold().split(".")[-1]
    def is_text_paragraph(node):
        metadata = getattr(node, "metadata", None) or {}
        return (kind_name(node) == "paragraph"
            and metadata.get("attachment_type") != "image"
            and not metadata.get("has_image_data"))
    return (is_text_paragraph(left) and is_text_paragraph(right)
        and needs_local_continuation(getattr(left, "text", ""))
        and bool(getattr(right, "text", "").strip())
        and same_source_page(left, right))


_RELEVANCE_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "by", "for", "from", "how",
    "in", "is", "of", "on", "or", "the", "to", "what", "when", "which",
    "with", "would", "does", "did", "do", "was", "were", "be", "than",
}


def source_span_key(snippet):
    """Return a conservative identity for an authenticated exact source span.

    A node without source hash, document/page identity, and a paragraph or
    native node locator is not collapsed with another node. Text similarity is
    deliberately not used as source-span identity.
    """
    metadata = getattr(snippet, "metadata", None) or {}
    doc = metadata.get("document_id")
    source_hash = metadata.get("source_sha256")
    page = metadata.get("page")
    locator = metadata.get("paragraph_id") or getattr(snippet, "node_id", None)
    text = getattr(snippet, "text", None)
    if (not isinstance(doc, str) or not doc or not isinstance(source_hash, str)
            or not source_hash or type(page) is not int or page < 1
            or not isinstance(locator, str) or not locator
            or not isinstance(text, str) or not text.strip()):
        return None
    digest = hashlib.sha256(text.strip().encode("utf-8")).hexdigest()
    return doc, source_hash, page, locator, digest


def lexical_relevance(text: str, queries) -> tuple[int, float]:
    """Simple deterministic overlap ranking, independent of answer labels."""
    question_tokens = {
        token for query in queries for token in scientific_query_tokens(query)
        if token not in _RELEVANCE_STOPWORDS and len(token) > 1
    }
    evidence_tokens = set(scientific_query_tokens(text))
    overlap = question_tokens & evidence_tokens
    if not question_tokens:
        return 0, 0.0
    return len(overlap), len(overlap) / len(question_tokens)


def bounded_dense_preserving_union(dense_snippets, candidates, queries, *,
                                   request_bytes, supplemental_byte_budget: int,
                                   max_supplemental_spans: int = 16):
    """Append relevant, exact-span-deduplicated evidence under a fixed budget.

    The dense sequence is copied byte-for-byte and never displaced. Each
    omitted candidate receives an explicit reason in the returned audit.
    ``request_bytes`` measures the actual serialized request with a candidate
    context, so formatting/locator overhead is included in the budget.
    """
    if supplemental_byte_budget < 0 or max_supplemental_spans < 0:
        raise ContractError("Supplemental evidence budgets must be nonnegative")
    dense = list(dense_snippets)
    base_bytes = request_bytes(dense)
    selected = list(dense)
    known_ids = {getattr(item, "node_id", None) for item in dense}
    span_keys = {key for item in dense if (key := source_span_key(item)) is not None}
    ranked = []
    seen_ids = set()
    for rank, item in enumerate(candidates, 1):
        identifier = getattr(item, "node_id", None)
        if identifier in seen_ids or identifier in known_ids:
            continue
        seen_ids.add(identifier)
        count, ratio = lexical_relevance(getattr(item, "text", ""), queries)
        ranked.append((-count, -ratio, rank, item, count, ratio))
    ranked.sort(key=lambda row: (row[0], row[1], row[2],
                                 getattr(row[3], "node_id", "")))
    audit = []
    added = 0
    for _, _, rank, item, overlap, ratio in ranked:
        identity = getattr(item, "node_id", None)
        key = source_span_key(item)
        if key is not None and key in span_keys:
            audit.append({"node_id": identity, "candidate_rank": rank,
                          "decision": "omitted", "reason": "duplicate_authenticated_source_span",
                          "lexical_overlap": overlap, "query_token_coverage": ratio})
            continue
        if added >= max_supplemental_spans:
            audit.append({"node_id": identity, "candidate_rank": rank,
                          "decision": "omitted", "reason": "supplemental_span_limit",
                          "lexical_overlap": overlap, "query_token_coverage": ratio})
            continue
        proposal = selected + [item]
        size = request_bytes(proposal)
        if size - base_bytes > supplemental_byte_budget:
            audit.append({"node_id": identity, "candidate_rank": rank,
                          "decision": "omitted", "reason": "supplemental_byte_budget",
                          "incremental_request_bytes": size - base_bytes,
                          "lexical_overlap": overlap, "query_token_coverage": ratio})
            continue
        selected = proposal
        added += 1
        if key is not None:
            span_keys.add(key)
        audit.append({"node_id": identity, "candidate_rank": rank,
                      "decision": "included", "reason": "ranked_authenticated_candidate",
                      "incremental_request_bytes": size - base_bytes,
                      "lexical_overlap": overlap, "query_token_coverage": ratio})
    return selected, {"baseline_request_bytes": base_bytes,
                      "final_request_bytes": request_bytes(selected),
                      "supplemental_request_bytes": request_bytes(selected) - base_bytes,
                      "supplemental_byte_budget": supplemental_byte_budget,
                      "supplemental_span_limit": max_supplemental_spans,
                      "audit": audit}


def candidate_record(match, *, origin: str, rank: int, source_ranks=None):
    node = match.node
    metadata = node.metadata or {}
    return {"node_id": node.node_id, "doc_id": metadata.get("document_id"),
        "page": metadata.get("page"), "source_sha256": metadata.get("source_sha256"),
        "text": node.text, "rank": rank, "origin": origin,
        "source_ranks": source_ranks or {}, "match": match}
