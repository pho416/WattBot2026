"""Opt-in, authenticated same-document evidence completion for Stage 10A.

This module is intentionally not imported by the canonical or submission path.
It appends original PDF text spans only; it does not calculate answers or
promote OCR/chart estimates into facts. Callers must verify the PDF hash against
the pinned parse manifest before passing the parsed document here.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable, Iterable

from wattbot.contracts import ContractError


TOKEN_RE = re.compile(r"(?i)[a-z][a-z0-9]*(?:[-_/][a-z0-9]+)*(?:\.\d+)*|[+-]?\d+(?:[.,]\d+)?(?:e[+-]?\d+)?%?")
NUMERIC_RE = re.compile(r"(?<![\w.])[+-]?\d[\d,.]*(?:e[+-]?\d+)?\s*(?:%|[a-zA-Z]+(?:/[a-zA-Z]+)?)?")
UNIT_RE = re.compile(r"(?i)\b(?:gpu|gpus|h\d{2,4}s?|wh|kwh|mwh|gwh|twh|w|kw|mw|gw|seconds?|secs?|minutes?|mins?|hours?|hrs?|days?|percent|percentage|\d+%)\b|%")
STOP = {
    "a", "an", "and", "are", "as", "at", "be", "been", "by", "can", "did",
    "do", "does", "for", "from", "given", "how", "in", "is", "it", "of", "on",
    "or", "that", "the", "their", "this", "to", "used", "using", "was", "were",
    "what", "when", "which", "with", "would", "number", "total", "reported",
    "model", "time", "used", "gpu-hours", "water", "energy", "consumption",
    "data", "center", "centers", "llm", "inference", "hour", "hours", "day", "days",
}
ENTITY_RE = re.compile(r"\b[A-Z][A-Za-z0-9]+(?:-[A-Za-z0-9]+)+\b")
NUMBER_VALUE_RE = re.compile(r"(?<![\w.])[+-]?\d[\d,]*(?:\.\d+)?(?:e[+-]?\d+)?%?", re.I)
GPU_COUNT_QUERY_RE = re.compile(r"(?i)\b(?:number of (?:the )?GPUs|how many GPUs|count of GPUs)\b")
GPU_COUNT_VALUE_RE = re.compile(r"(?i)\b\d[\d,]*\s+(?:nvidia\s+)?(?:h\d{2,4}s?|gpus?)\b(?!\s+gpu\s+hours)")
NON_DISTINCTIVE_NUMERIC_TERMS = {"percent", "percentage", "gallon", "gallons", "year", "years",
                                 "day", "days", "hour", "hours", "second", "seconds",
                                 "minute", "minutes", "million", "billion", "billions"}
# Measurements that are commonly confused by lexical retrieval. Completion
# requires the source span to preserve the requested measure itself, not only
# a matching number/unit or a shared model name. This is deliberately a small
# phrase gate; it is not a table of answers or query-specific rules.
MEASURE_PHRASES = (
    ("energy consumption",), ("power draw",), ("token usage",),
    ("flops utilization", "flops utilisation"), ("emissions", "emission", "carbon emissions"),
    ("water consumption", "water usage"), ("gpu hours", "gpu-hours"),
    ("wall-clock time", "wall clock time"), ("accuracy",), ("latency",),
)


@dataclass(frozen=True)
class AuthenticatedTextSpan:
    span_id: str
    document_id: str
    physical_page: int
    source_sha256: str
    text_sha256: str
    text: str
    bbox: tuple[float, float, float, float]


def authenticated_page_spans(document: dict, pdf_path, *, expected_sha256: str,
                             span_extractor: Callable | None = None) -> list[AuthenticatedTextSpan]:
    """Extract exact parser-position text spans after PDF/manifest hash checks."""
    from wattbot.common import file_hash
    if file_hash(pdf_path) != expected_sha256 or document.get("source_sha256") != expected_sha256:
        raise ContractError("Stage10A source PDF does not match the frozen parse-manifest hash")
    if span_extractor is None:
        from wattbot.retrieval.source_spans import _page_spans
        span_extractor = _page_spans
    rows = span_extractor(document, pdf_path)
    result = []
    for row in rows:
        if (row.get("actual_pdf_sha256") != expected_sha256
                or row.get("source_sha256") != expected_sha256
                or row.get("document_id") != document.get("doc_id")
                or type(row.get("physical_page")) is not int
                or row["physical_page"] < 1
                or not isinstance(row.get("text"), str) or not row["text"].strip()
                or not isinstance(row.get("span_id"), str)
                or not isinstance(row.get("text_sha256"), str)):
            raise ContractError("Unauthenticated or incomplete Stage10A source span")
        bbox = row.get("bbox")
        if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
            raise ContractError("Source span is missing original page geometry")
        result.append(AuthenticatedTextSpan(
            row["span_id"], row["document_id"], row["physical_page"],
            expected_sha256, row["text_sha256"], row["text"], tuple(map(float, bbox))))
    return result


def _tokens(text: str) -> set[str]:
    values = {m.group(0).casefold() for m in TOKEN_RE.finditer(text)}
    values |= {x[:-1] for x in values if len(x) > 4 and x.endswith("s")}
    # Hardware-family equivalence is only used for candidate discovery; the
    # original source words and values remain unchanged in the emitted span.
    if values & {"gpu", "gpus", "h100", "h100s", "a100", "a100s", "a40", "a40s"}:
        values.add("accelerator_unit")
    return {x for x in values if x not in STOP and len(x) > 1}


def relevant_source_documents(question: str, prompt: str, visible_document_ids: Iterable[str], *,
                              max_documents: int = 4) -> list[str]:
    """Bound source scanning to high-overlap documents already in the prompt."""
    query = _tokens(question)
    entities = {x.casefold() for x in ENTITY_RE.findall(question)}
    blocks = {}
    for match in re.finditer(r"\[ref_id=([a-zA-Z0-9_-]+)\](.*?)(?=\n---|\Z)", prompt, re.S):
        blocks.setdefault(match.group(1), "")
        blocks[match.group(1)] += " " + match.group(2)
    scored = []
    for doc_id in set(visible_document_ids):
        terms = _tokens(blocks.get(doc_id, ""))
        overlap = query & terms
        entity_count = len(entities & terms)
        if len(overlap) < 2 and not entity_count:
            continue
        scored.append((-(4 * entity_count + len(overlap)), -entity_count,
                       doc_id, overlap))
    scored.sort()
    return [row[2] for row in scored[:max_documents]]


def ranked_source_neighbors(question: str, prompt: str, visible_document_ids: Iterable[str],
                            spans: Iterable[AuthenticatedTextSpan], *,
                            required_unit: str | None = None) -> list[tuple[float, AuthenticatedTextSpan]]:
    """Rank numeric original spans from already-visible documents only.

    Query overlap is a candidate-generation heuristic, not a sufficiency or
    correctness judgment. A span needs lexical support plus a literal numeric
    expression and a recognized measurement token. No cross-document joins.
    """
    query = _tokens(question)
    visible = set(visible_document_ids)
    prompt_folded = re.sub(r"\s+", " ", prompt).casefold()
    gram_size = 48
    prompt_grams = {prompt_folded[i:i + gram_size]
                    for i in range(max(0, len(prompt_folded) - gram_size + 1))}
    doc_context = {}
    for match in re.finditer(r"\[ref_id=([a-zA-Z0-9_-]+)\](.*?)(?=\n---|\Z)", prompt, re.S):
        doc_context.setdefault(match.group(1), "")
        doc_context[match.group(1)] += " " + match.group(2)
    entities = {x.casefold() for x in ENTITY_RE.findall(question)}
    unit = (required_unit or "").strip().casefold()
    gpu_count_request = bool(GPU_COUNT_QUERY_RE.search(question))
    folded_question = re.sub(r"\s+", " ", question).casefold()
    required_measure = next((phrase for group in MEASURE_PHRASES
                             if any(phrase in folded_question for phrase in group)
                             for phrase in group if phrase in folded_question), None)
    doc_terms = {doc_id: _tokens(text) for doc_id, text in doc_context.items()}
    doc_numbers = {doc_id: {x.replace(",", "").casefold()
                            for x in NUMBER_VALUE_RE.findall(text)}
                   for doc_id, text in doc_context.items()}
    doc_has_entity = {doc_id: (not entities or bool(entities & terms))
                      for doc_id, terms in doc_terms.items()}
    ranked = []
    for span in spans:
        if span.document_id not in visible:
            continue
        context_terms = doc_terms.get(span.document_id, set())
        # If the question names a versioned/model-like entity, the existing
        # prompt must already bind that entity to this exact source document.
        if not doc_has_entity.get(span.document_id, not entities):
            continue
        text = span.text
        folded = re.sub(r"\s+", " ", text).casefold()
        if not folded:
            continue
        # Quickly rule out exact duplicate source text. Full substring search
        # is needed only when the candidate's first normalized 48 characters
        # occur in the prompt, avoiding repeated scans of large contexts.
        if ((len(folded) < gram_size and folded in prompt_folded)
                or (len(folded) >= gram_size and folded[:gram_size] in prompt_grams
                    and folded in prompt_folded)):
            continue
        overlap = query & _tokens(text)
        source_anchors = overlap & context_terms
        specific_terms = {term for term in query if len(term) >= 6
                          and term not in NON_DISTINCTIVE_NUMERIC_TERMS}
        specific_overlap = overlap & specific_terms
        candidate_numbers = {x.replace(",", "").casefold()
                             for x in NUMBER_VALUE_RE.findall(text)}
        novel_numbers = candidate_numbers - doc_numbers.get(span.document_id, set())
        hardware_completion = (gpu_count_request and GPU_COUNT_VALUE_RE.search(text)
            and "accelerator_unit" in overlap and
            "accelerator_unit" in context_terms and bool(entities & context_terms)
            and bool(novel_numbers))
        # A number and compatible unit are insufficient if they describe a
        # different measure. Preserve the explicit number-of-GPUs operand
        # exception because that complementary quantity is a hardware count.
        measure_supported = (not required_measure or
                             required_measure in re.sub(r"\s+", " ", text).casefold())
        if unit and unit not in {"is_blank", "none", "unitless"}:
            if unit in {"%", "percent", "percentage"}:
                unit_supported = bool(re.search(r"(?i)%|\bpercent(?:age)?\b", text))
            elif "kwh" in unit and ("/" in unit or "per" in unit):
                unit_supported = bool(re.search(r"(?i)(?:l|liters?|litres?)\s*/\s*kwh|liters?\s+per\s+(?:kilowatt[- ]?hours?|kwh)", text))
            elif unit in {"days", "day"}:
                unit_supported = bool(re.search(r"(?i)\bdays?\b", text))
            elif unit in {"seconds", "second", "s"}:
                unit_supported = bool(re.search(r"(?i)\bseconds?\b|\bsecs?\b", text))
            else:
                unit_token = re.escape(unit)
                unit_supported = bool(re.search(rf"(?i)(?<!\w){unit_token}(?!\w)", text))
        else:
            unit_supported = False
        if (not source_anchors or not NUMERIC_RE.search(text)
                or not UNIT_RE.search(text) or not novel_numbers
                or (not unit_supported and not hardware_completion)
                or (not measure_supported and not hardware_completion)
                or (len(specific_overlap) < 2 and not hardware_completion)):
            continue
        # Prefer specific query features corroborated in that same source's
        # already-visible context. Compactness breaks ties; this is only a
        # candidate-ordering heuristic, never a fact verifier.
        score = (12.0 * len(specific_overlap) + 5.0 * len(source_anchors)
                 + 1.0 * len(overlap) + (2.0 if hardware_completion else 0.0))
        ranked.append((score, span))
    ranked.sort(key=lambda row: (-row[0], len(row[1].text.encode("utf-8")),
                                 row[1].document_id, row[1].physical_page, row[1].span_id))
    # At most three options per source document are enough for byte packing to
    # try a smaller alternative without turning every paper into context.
    by_doc = {}
    for item in ranked:
        bucket = by_doc.setdefault(item[1].document_id, [])
        if len(bucket) < 3:
            bucket.append(item)
    return sorted((item for bucket in by_doc.values() for item in bucket),
                  key=lambda row: (-row[0], len(row[1].text.encode("utf-8")),
                                   row[1].document_id, row[1].physical_page, row[1].span_id))


def render_original_span(span: AuthenticatedTextSpan, title: str | None = None) -> str:
    """Render source text with its existing citation ID and physical locator."""
    label = title or span.document_id
    return (f"---\n[ref_id={span.document_id}] {label}; physical page {span.physical_page}; "
            f"source span {span.span_id}\n{span.text.rstrip()}\n")


def append_bounded_source_spans(prompt: str, ranked: list[tuple[float, AuthenticatedTextSpan]], *,
                                request_bytes: Callable[[str], int],
                                max_request_bytes: int = 256_000,
                                supplemental_byte_budget: int = 10_000,
                                max_spans: int = 2,
                                titles: dict[str, str] | None = None):
    """Append exact text spans atomically, preserving all baseline prompt bytes.

    ``request_bytes`` must serialize the entire provider body after replacing
    only the user prompt. The returned prompt begins with the exact input bytes
    through its insertion point; evidence is inserted before the fixed answer
    contract tail.
    """
    if max_request_bytes < 1 or supplemental_byte_budget < 0 or max_spans < 0:
        raise ContractError("Invalid Stage10A evidence budget")
    marker = "\n\nReturn STRICT JSON with the following keys, in this order:"
    if prompt.count(marker) != 1:
        raise ContractError("Cannot locate the single frozen native answer-contract tail")
    head, tail = prompt.split(marker, 1)
    base_size = request_bytes(prompt)
    if base_size > max_request_bytes:
        raise ContractError("Frozen baseline request already exceeds the Stage10A request ceiling")
    selected, selected_docs, audit = [], set(), []
    current = prompt
    for score, span in ranked:
        if len(selected) >= max_spans:
            break
        if span.document_id in selected_docs:
            audit.append({"span_id": span.span_id, "decision": "omitted", "reason": "one_span_per_source_document"})
            continue
        rendered = render_original_span(span, (titles or {}).get(span.document_id))
        proposal = head + "\n\n" + rendered + marker + tail
        size = request_bytes(proposal)
        if size > max_request_bytes:
            audit.append({"span_id": span.span_id, "decision": "omitted", "reason": "absolute_request_limit",
                          "request_bytes": size})
            continue
        if size - base_size > supplemental_byte_budget:
            audit.append({"span_id": span.span_id, "decision": "omitted", "reason": "supplemental_byte_budget",
                          "incremental_request_bytes": size - base_size})
            continue
        current, head = proposal, head + "\n\n" + rendered
        selected.append(span)
        selected_docs.add(span.document_id)
        audit.append({"span_id": span.span_id, "document_id": span.document_id,
                      "physical_page": span.physical_page, "source_sha256": span.source_sha256,
                      "text_sha256": span.text_sha256, "decision": "included",
                      "reason": "bounded_same_document_numeric_source_span",
                      "candidate_score": score, "incremental_request_bytes": size - base_size,
                      "text_bytes": len(span.text.encode("utf-8"))})
    return current, {"baseline_request_bytes": base_size,
                     "final_request_bytes": request_bytes(current),
                     "supplemental_request_bytes": request_bytes(current) - base_size,
                     "supplemental_byte_budget": supplemental_byte_budget,
                     "max_spans": max_spans, "selected_spans": [s.span_id for s in selected],
                     "audit": audit}
