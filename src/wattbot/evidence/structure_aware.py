"""Deterministic source-aware evidence groups and bounded set selection.

This module is experimental and is not called by the canonical WattBot profile.
It operates on authenticated source packets assembled by the Stage 8D adapters.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import math
import re
from typing import Callable, Iterable

from wattbot.retrieval.dense_preserving import scientific_query_tokens


@dataclass(frozen=True)
class EvidenceGroup:
    group_id: str
    member_ids: tuple[str, ...]
    members: tuple[object, ...]
    relation_type: str
    structural_status: str
    document_ids: tuple[str, ...]
    origin: tuple[str, ...]

    @property
    def text(self) -> str:
        return "\n--- authenticated group member ---\n".join(
            str(getattr(member, "text", "")) for member in self.members)


def table_structure_status(record: dict) -> str:
    """Classify PDF table extraction without repairing or inferring cell text."""
    if (not record.get("authenticated_document")
            or not record.get("document_id")
            or not record.get("source_sha256")
            or record.get("actual_pdf_sha256") != record.get("source_sha256")):
        return "AMBIGUOUS_BINDING"
    rows = record.get("rows")
    if not isinstance(rows, list) or len(rows) < 2 or not rows[0]:
        return "AMBIGUOUS_BINDING"
    width = len(rows[0])
    if any(not isinstance(row, list) or len(row) != width for row in rows):
        return "AMBIGUOUS_BINDING"
    if any(cell.get("bbox") is None for row in rows for cell in row):
        return "AMBIGUOUS_BINDING"

    exact_grid = str(record.get("parsed_grid_match", "")).startswith(
        "exact row and column cardinality")
    if not exact_grid or any(cell.get("parsed_table_raw_text") is None
                             for row in rows for cell in row):
        return "PARTIAL_STRUCTURE"

    # Both extractions are retained. If their numeric tokens disagree in the
    # same geometry-bound cell, never promote the table as verified.
    number_re = re.compile(r"(?<![A-Za-z])[-+]?\d[\d,]*(?:\.\d+)?%?")
    for row in rows:
        for cell in row:
            parsed = str(cell.get("parsed_table_raw_text") or "")
            extracted = str(cell.get("pdf_extractor_raw_text") or "")
            left = [x.replace(",", "") for x in number_re.findall(parsed)]
            right = [x.replace(",", "") for x in number_re.findall(extracted)]
            if left and right and left != right:
                return "EXTRACTION_CONFLICT"
    headers = [" ".join(str(cell.get("parsed_table_raw_text") or "").split()).casefold()
               for cell in rows[0]]
    if not all(headers) or len(set(headers)) != len(headers):
        return "AMBIGUOUS_BINDING"
    return "VERIFIED_STRUCTURED"


def verified_table_text(record: dict) -> str:
    """Render only authenticated, geometry- and parser-aligned table relations."""
    status = table_structure_status(record)
    if status != "VERIFIED_STRUCTURED":
        raise ValueError(f"Table relationships are not verified: {status}")
    rows = record["rows"]
    headers = [cell["parsed_table_raw_text"] for cell in rows[0]]
    lines = [f"STRUCTURE_STATUS={status}",
             f"Table={record['table_id']} document={record['document_id']} "
             f"physical_page={record['physical_page']} source_sha256={record['source_sha256']}"]
    if record.get("caption_raw_text"):
        lines.append("Original caption: " + record["caption_raw_text"])
    lines.append("Verified column headers: " + " | ".join(
        f"c{column}={value!r}" for column, value in enumerate(headers)))
    for row_index, row in enumerate(rows[1:], 1):
        lines.append(f"Verified row r{row_index}: " + " | ".join(
            f"c{column} header={headers[column]!r} value={cell['parsed_table_raw_text']!r}"
            for column, cell in enumerate(row)))
    return "\n".join(lines)


def verified_table_cell_relations(record: dict) -> list[dict]:
    """Return only individually geometry-bound cells from an authenticated grid.

    This is deliberately weaker in scope than `VERIFIED_STRUCTURED`: the full
    table may remain ambiguous. Each emitted relation requires a rectangular,
    exact-cardinality parser/grid match and nonempty source-page text plus
    distinct geometry for its row label, column header and value. Raw detector,
    parsed-grid and page-text strings remain separate for audit.
    """
    if (not record.get("authenticated_document")
            or not record.get("document_id")
            or not record.get("source_sha256")
            or record.get("actual_pdf_sha256") != record.get("source_sha256")
            or not str(record.get("parsed_grid_match", "")).startswith(
                "exact row and column cardinality")):
        return []
    rows = record.get("rows")
    if (not isinstance(rows, list) or len(rows) < 2 or not rows[0]
            or any(not isinstance(row, list) or len(row) != len(rows[0]) for row in rows)):
        return []

    def usable(cell):
        box = cell.get("bbox")
        return (isinstance(box, list) and len(box) == 4
                and all(isinstance(x, (int, float)) and math.isfinite(x) for x in box)
                and box[0] < box[2] and box[1] < box[3]
                and isinstance(cell.get("source_textbox_raw_text"), str)
                and bool(cell["source_textbox_raw_text"].strip())
                and isinstance(cell.get("parsed_table_raw_text"), str)
                and bool(cell["parsed_table_raw_text"].strip()))

    output = []
    for row_index, row in enumerate(rows[1:], 1):
        label = row[0]
        if not usable(label):
            continue
        for column, value in enumerate(row[1:], 1):
            header = rows[0][column]
            if not (usable(header) and usable(value)):
                continue
            boxes = [tuple(label["bbox"]), tuple(header["bbox"]), tuple(value["bbox"])]
            # Merged/duplicated detector boxes cannot establish a row/column
            # intersection, even if their extracted text looks plausible.
            if len(set(boxes)) != 3:
                continue
            output.append({
                "table_id": record.get("table_id"),
                "document_id": record["document_id"],
                "physical_page": record.get("physical_page"),
                "source_sha256": record["source_sha256"],
                "row": row_index, "column": column,
                "row_label": label["source_textbox_raw_text"],
                "column_header": header["source_textbox_raw_text"],
                "value": value["source_textbox_raw_text"],
                "row_label_bbox": list(label["bbox"]),
                "column_header_bbox": list(header["bbox"]),
                "value_bbox": list(value["bbox"]),
                "row_label_parsed_text": label["parsed_table_raw_text"],
                "column_header_parsed_text": header["parsed_table_raw_text"],
                "value_parsed_text": value["parsed_table_raw_text"],
                "row_label_detector_text": label.get("pdf_extractor_raw_text"),
                "column_header_detector_text": header.get("pdf_extractor_raw_text"),
                "value_detector_text": value.get("pdf_extractor_raw_text"),
                "verification": "VERIFIED_CELL_RELATION",
                "verification_basis": "pinned source hash, exact parser grid cardinality, distinct cell geometry, and nonempty page text extracted within each cell box",
            })
    return output


def render_verified_table_cell_relation(relation: dict) -> str:
    """Serialize one partial row/header/value relation with explicit scope."""
    if relation.get("verification") != "VERIFIED_CELL_RELATION":
        raise ValueError("Cell relation is not verified")
    return ("VERIFIED_PARTIAL_TABLE_CELL_RELATION\n"
            f"table={relation['table_id']} document={relation['document_id']} "
            f"physical_page={relation['physical_page']} source_sha256={relation['source_sha256']}\n"
            f"row={relation['row']} label={relation['row_label']!r}\n"
            f"column={relation['column']} header={relation['column_header']!r}\n"
            f"value={relation['value']!r}\n"
            "Scope: one source-geometry-bound cell relation; this does not verify the whole table.")


def verified_table_row_relations(record: dict) -> list[dict]:
    """Return complete geometry-bound rows as atomic partial table evidence.

    A row is emitted only when its row label and every column header/value cell
    has distinct valid geometry, source-page text and parser-grid text. This
    avoids exposing a comparative row with one of its requested columns cut
    off. Table-wide ambiguity elsewhere does not promote or invalidate this
    individually complete row.
    """
    if (not record.get("authenticated_document")
            or not record.get("document_id")
            or not record.get("source_sha256")
            or record.get("actual_pdf_sha256") != record.get("source_sha256")
            or not str(record.get("parsed_grid_match", "")).startswith(
                "exact row and column cardinality")):
        return []
    rows = record.get("rows")
    if (not isinstance(rows, list) or len(rows) < 2 or not rows[0]
            or any(not isinstance(row, list) or len(row) != len(rows[0]) for row in rows)):
        return []

    def valid(cell):
        box = cell.get("bbox")
        return (isinstance(box, list) and len(box) == 4
                and all(isinstance(x, (int, float)) and math.isfinite(x) for x in box)
                and box[0] < box[2] and box[1] < box[3]
                and isinstance(cell.get("source_textbox_raw_text"), str)
                and bool(cell["source_textbox_raw_text"].strip())
                and isinstance(cell.get("parsed_table_raw_text"), str)
                and bool(cell["parsed_table_raw_text"].strip()))

    headers = rows[0]
    if not all(valid(cell) for cell in headers):
        return []
    if len({tuple(cell["bbox"]) for cell in headers}) != len(headers):
        return []
    output = []
    for row_index, row in enumerate(rows[1:], 1):
        if not all(valid(cell) for cell in row):
            continue
        boxes = [tuple(cell["bbox"]) for cell in row]
        if len(set(boxes)) != len(boxes):
            continue
        output.append({"table_id": record.get("table_id"),
            "document_id": record["document_id"], "physical_page": record.get("physical_page"),
            "source_sha256": record["source_sha256"], "row": row_index,
            "row_label": row[0]["source_textbox_raw_text"],
            "cells": [{"column": column,
                "header": headers[column]["source_textbox_raw_text"],
                "value": cell["source_textbox_raw_text"],
                "header_bbox": list(headers[column]["bbox"]),
                "value_bbox": list(cell["bbox"]),
                "header_parsed_text": headers[column]["parsed_table_raw_text"],
                "value_parsed_text": cell["parsed_table_raw_text"],
                "header_detector_text": headers[column].get("pdf_extractor_raw_text"),
                "value_detector_text": cell.get("pdf_extractor_raw_text")}
                for column, cell in enumerate(row)],
            "verification": "VERIFIED_PARTIAL_ROW",
            "verification_basis": "pinned source hash, exact parser grid cardinality, complete distinct row/header/value geometry, and nonempty page text from each cell box"})
    return output


def render_verified_table_row_relation(relation: dict) -> str:
    """Serialize one complete source-geometry-bound row, preserving cell text."""
    if relation.get("verification") != "VERIFIED_PARTIAL_ROW":
        raise ValueError("Table row is not verified")
    pairs = " | ".join(f"{cell['header']!r}={cell['value']!r}" for cell in relation["cells"])
    return ("VERIFIED_PARTIAL_TABLE_ROW\n"
            f"table={relation['table_id']} document={relation['document_id']} "
            f"physical_page={relation['physical_page']} source_sha256={relation['source_sha256']}\n"
            f"row={relation['row']} label={relation['row_label']!r}\n{pairs}\n"
            "Scope: one complete geometry-bound row; this does not verify the whole table.")


def verified_table_visual_subrows(record: dict, *, y_tolerance: float = 1.5) -> list[dict]:
    """Recover subrows only when original PDF text baselines align by column.

    This handles detector rows that group several line-aligned entries in one
    large cell. It does not infer values from order alone: every non-scope
    column needs the same number of source text lines and corresponding y
    baselines within the declared tolerance. A single group-scope label must
    be geometrically centered inside that aligned line group.
    """
    if (not record.get("authenticated_document") or not record.get("document_id")
            or not record.get("source_sha256")
            or record.get("actual_pdf_sha256") != record.get("source_sha256")
            or not isinstance(y_tolerance, (int, float)) or y_tolerance < 0):
        return []
    rows = record.get("rows")
    if (not isinstance(rows, list) or len(rows) < 2 or not rows[0]
            or any(not isinstance(row, list) or len(row) != len(rows[0]) for row in rows)):
        return []
    headers = rows[0]
    if len(headers) < 3:
        return []
    header_texts = []
    for cell in headers:
        lines = cell.get("source_textbox_lines")
        if not isinstance(lines, list) or len(lines) != 1 or not lines[0].get("text", "").strip():
            return []
        if not cell.get("bbox"):
            return []
        header_texts.append(lines[0]["text"])
    output = []
    for row_index, row in enumerate(rows[1:], 1):
        grouped = [cell.get("source_textbox_lines") for cell in row[1:]]
        if not grouped or any(not isinstance(lines, list) or len(lines) < 2
                              or any(not line.get("text", "").strip() for line in lines)
                              for lines in grouped):
            continue
        count = len(grouped[0])
        if any(len(lines) != count for lines in grouped):
            continue
        baselines = [[float(line["baseline_y"]) for line in lines] for lines in grouped]
        if any(any(abs(baselines[0][i] - values[i]) > y_tolerance
                   for i in range(count)) for values in baselines[1:]):
            continue
        scope_lines = row[0].get("source_textbox_lines")
        if not isinstance(scope_lines, list) or len(scope_lines) != 1:
            continue
        scope = scope_lines[0]
        first_y, last_y = baselines[0][0], baselines[0][-1]
        scope_center = (float(scope["bbox"][1]) + float(scope["bbox"][3])) / 2
        if not (first_y - y_tolerance <= scope_center <= last_y + y_tolerance):
            continue
        for line_index in range(count):
            cells = []
            for column, lines in enumerate(grouped, 1):
                header_cell = headers[column]
                source_line = lines[line_index]
                cell = row[column]
                cells.append({"column": column, "header": header_texts[column],
                    "value": source_line["text"], "header_bbox": list(header_cell["bbox"]),
                    "value_line_bbox": source_line["bbox"],
                    "baseline_y": source_line["baseline_y"],
                    "detector_cell_text": cell.get("pdf_extractor_raw_text"),
                    "parsed_cell_text": cell.get("parsed_table_raw_text")})
            output.append({"table_id": record.get("table_id"),
                "document_id": record["document_id"], "physical_page": record.get("physical_page"),
                "source_sha256": record["source_sha256"],
                "detector_row": row_index, "subrow": line_index,
                "subrow_count": count,
                "scope_label": scope["text"], "scope_label_bbox": scope["bbox"],
                "cells": cells, "alignment_y_tolerance_points": float(y_tolerance),
                "verification": "VERIFIED_VISUAL_SUBROW",
                "verification_basis": "pinned source hash; original PDF text-line boxes; equal per-column line counts; aligned baselines; scope label centered within detector-row group"})
    return output


def render_verified_visual_subrow(relation: dict) -> str:
    """Serialize one visually aligned source subrow without altering cell text."""
    if relation.get("verification") != "VERIFIED_VISUAL_SUBROW":
        raise ValueError("Visual subrow is not verified")
    cells = " | ".join(f"{cell['header']!r}={cell['value']!r}" for cell in relation["cells"])
    return ("VERIFIED_PDF_TEXT_BASELINE_SUBROW\n"
            f"table={relation['table_id']} document={relation['document_id']} "
            f"physical_page={relation['physical_page']} source_sha256={relation['source_sha256']}\n"
            f"scope_label={relation['scope_label']!r} detector_row={relation['detector_row']} "
            f"subrow={relation['subrow']}\n{cells}\n"
            "Scope: columns were aligned by original PDF text-line baselines; this does not verify other table rows.")


def render_verified_visual_subrow_group(relations: list[dict]) -> str:
    """Render every aligned subrow in one detector-row group atomically."""
    if not relations or any(r.get("verification") != "VERIFIED_VISUAL_SUBROW" for r in relations):
        raise ValueError("Visual subrow group contains an unverified member")
    first = relations[0]
    expected = first.get("subrow_count")
    if (type(expected) is not int or len(relations) != expected
            or {r.get("subrow") for r in relations} != set(range(expected))
            or any((r.get("table_id"), r.get("document_id"), r.get("source_sha256"),
                    r.get("detector_row"), r.get("scope_label"), r.get("subrow_count"))
                   != (first.get("table_id"), first.get("document_id"), first.get("source_sha256"),
                       first.get("detector_row"), first.get("scope_label"), expected)
                   for r in relations)):
        raise ValueError("Visual subrow group is incomplete or combines unrelated source spans")
    lines = ["VERIFIED_PDF_TEXT_BASELINE_SUBROW_GROUP",
        f"table={first['table_id']} document={first['document_id']} "
        f"physical_page={first['physical_page']} source_sha256={first['source_sha256']}",
        f"scope_label={first['scope_label']!r} detector_row={first['detector_row']} "
        f"aligned_subrows={expected}"]
    for relation in sorted(relations, key=lambda r: r["subrow"]):
        cells = " | ".join(f"{cell['header']!r}={cell['value']!r}" for cell in relation["cells"])
        lines.append(f"subrow={relation['subrow']}: {cells}")
    lines.append("Scope: all subrows from one detector row are kept atomically; columns align by original PDF text-line baselines.")
    return "\n".join(lines)


def build_evidence_groups(snippets: Iterable[object], *, atomic_relations=(),
                          atomic_tables=()) -> list[EvidenceGroup]:
    """Group only exact supplied IDs named by authenticated relations.

    Each relation is a mapping with `group_id`, `member_ids`, `relation_type`,
    and optional `structural_status`. Unrelated nodes remain singleton groups.
    """
    items = list(snippets)
    by_id: dict[str, object] = {}
    for item in items:
        node_id = getattr(item, "node_id", None)
        if isinstance(node_id, str) and node_id:
            by_id.setdefault(node_id, item)

    relations = list(atomic_relations) + list(atomic_tables)
    groups: list[EvidenceGroup] = []
    consumed: set[str] = set()
    for relation in relations:
        member_ids = tuple(relation.get("member_ids", ()))
        if (len(member_ids) < 2 or any(node_id not in by_id for node_id in member_ids)
                or any(node_id in consumed for node_id in member_ids)):
            continue
        members = tuple(by_id[node_id] for node_id in member_ids)
        docs = tuple(dict.fromkeys((getattr(member, "metadata", None) or {}).get("document_id", "")
                                   for member in members))
        origins = tuple(dict.fromkeys(str((getattr(member, "metadata", None) or {}).get(
            "source_origin", "retrieved_node")) for member in members))
        groups.append(EvidenceGroup(str(relation["group_id"]), member_ids, members,
            str(relation.get("relation_type", "authenticated_relation")),
            str(relation.get("structural_status", "VERIFIED_RELATION")),
            tuple(doc for doc in docs if doc), origins))
        consumed.update(member_ids)

    for item in items:
        node_id = getattr(item, "node_id", None)
        if not isinstance(node_id, str) or not node_id or node_id in consumed:
            continue
        metadata = getattr(item, "metadata", None) or {}
        doc_id = metadata.get("document_id")
        groups.append(EvidenceGroup(node_id, (node_id,), (item,),
            "single_source_span", str(metadata.get("structure_status", "UNSTRUCTURED")),
            (doc_id,) if isinstance(doc_id, str) and doc_id else (),
            (str(metadata.get("source_origin", metadata.get("retrieval_origin", "retrieved_node"))),)))
        consumed.add(node_id)
    return groups


def dedupe_exact_authenticated_spans(snippets: Iterable[object]):
    """Drop only exact same-document/hash/page/locator/text supplemental repeats.

    Unauthenticated or incomplete locators are retained. This is intended for
    supplemental candidates; callers must preserve their frozen dense baseline.
    Returns (kept, audit) so every removal is visible.
    """
    kept, seen_ids, seen_spans, audit = [], set(), set(), []
    for item in snippets:
        identifier = getattr(item, "node_id", None)
        if identifier in seen_ids:
            audit.append({"node_id": identifier, "decision": "omitted",
                          "reason": "duplicate_candidate_id"})
            continue
        seen_ids.add(identifier)
        metadata = getattr(item, "metadata", None) or {}
        document_id = metadata.get("document_id")
        source_hash = metadata.get("source_sha256")
        page = metadata.get("page")
        locator = (metadata.get("source_span_id") or metadata.get("paragraph_id")
                   or identifier)
        text = getattr(item, "text", None)
        key = None
        if (isinstance(document_id, str) and document_id
                and isinstance(source_hash, str) and source_hash
                and type(page) is int and page > 0
                and isinstance(locator, str) and locator
                and isinstance(text, str) and text.strip()):
            key = (document_id, source_hash, page, locator,
                   hashlib.sha256(text.strip().encode("utf-8")).hexdigest())
        if key is not None and key in seen_spans:
            audit.append({"node_id": identifier, "decision": "omitted",
                          "reason": "duplicate_exact_authenticated_source_span"})
            continue
        if key is not None:
            seen_spans.add(key)
        kept.append(item)
    return kept, audit


_STOP = {"a", "an", "and", "are", "as", "at", "by", "for", "from", "how", "in", "is",
         "it", "of", "on", "or", "the", "to", "what", "when", "which", "with", "does",
         "did", "do", "than", "that", "this", "was", "were", "would", "could", "can",
         "under", "using", "based", "reported", "reports", "per"}


def _features(question: str, groups: list[EvidenceGroup]):
    q_tokens = [t for t in scientific_query_tokens(question) if t not in _STOP and len(t) > 1]
    q_terms = set(q_tokens)
    df = {term: sum(term in set(scientific_query_tokens(group.text)) for group in groups)
          for term in q_terms}
    weights = {term: 1.0 + math.log((len(groups) + 1) / (df[term] + 1)) for term in q_terms}
    anchor_terms = {term for term in q_terms if any(c.isdigit() for c in term)
                    or any(mark in term for mark in ("-", "_", ".", "/", "%"))}
    unit_terms = {term for term in q_terms if term in {"kwh", "mwh", "gwh", "twh", "wh", "kw",
        "mw", "gw", "w", "co2e", "co2eq", "percent", "hours", "days", "seconds", "usd"}}
    return q_terms, weights, anchor_terms, unit_terms


def _group_coverage(group: EvidenceGroup, q_terms, weights, anchors, units):
    terms = set(scientific_query_tokens(group.text))
    matched = q_terms & terms
    anchor_count = len(anchors & terms)
    unit_count = len(units & terms)
    structural = 1.0 if group.structural_status in {
        "VERIFIED_STRUCTURED", "VERIFIED_CONTINUATION_PAIR", "VERIFIED_TABLE_CONTINUATION"} else 0.0
    base = sum(weights[t] for t in matched) + 2.0 * anchor_count + 1.5 * unit_count + structural
    return base, matched, terms, anchor_count, unit_count


def select_groups(groups: list[EvidenceGroup], question: str, *, strategy: str,
                  snippets_for_groups: Callable[[list[EvidenceGroup]], list[object]],
                  request_bytes: Callable[[list[object]], int], byte_budget: int,
                  initial_groups: list[EvidenceGroup] | None = None,
                  max_groups: int | None = None):
    """Select whole evidence groups under exact serialized request-byte budget.

    `independent` ranks groups individually. `setwise` greedily rewards marginal
    query-feature coverage and novel content, while penalizing overlap with the
    already selected set. The score is diagnostic and never an answer veto.
    """
    if strategy not in {"independent", "setwise"} or byte_budget < 0:
        raise ValueError("Invalid evidence selection strategy/budget")
    if initial_groups is None:
        initial_groups = []
    q_terms, weights, anchors, units = _features(question, groups)
    selected = list(initial_groups)
    selected_ids = {m for g in selected for m in g.member_ids}
    selected_terms = set().union(*(set(scientific_query_tokens(g.text)) for g in selected)) if selected else set()
    base_size = request_bytes(snippets_for_groups(selected))
    audit = []
    feature_rows = []
    for index, group in enumerate(groups):
        score, matched, terms, anchor_count, unit_count = _group_coverage(
            group, q_terms, weights, anchors, units)
        feature_rows.append((index, group, score, matched, terms, anchor_count, unit_count))

    while (feature_rows and
           (max_groups is None or len(selected) - len(initial_groups) < max_groups)):
        ranked = []
        for index, group, score, matched, terms, anchors_n, units_n in feature_rows:
            # A structural group may intentionally overlap a fixed baseline
            # member while adding its authenticated continuation sibling. Skip
            # only groups that are already completely represented.
            if set(group.member_ids).issubset(selected_ids):
                continue
            cost = max(1, len(group.text.encode("utf-8")))
            if strategy == "independent":
                marginal = score
            else:
                uncovered = matched - selected_terms
                marginal = sum(weights[t] for t in uncovered)
                marginal += 2.0 * len((anchors & terms) - selected_terms)
                novel_ratio = len(terms - selected_terms) / max(1, len(terms))
                overlap_ratio = len(terms & selected_terms) / max(1, len(terms))
                marginal += 0.75 * novel_ratio
                if group.structural_status.startswith("VERIFIED_"):
                    marginal += 1.0
                marginal -= 0.35 * overlap_ratio
            key = (-marginal / cost, -marginal, index, group.group_id)
            ranked.append((key, index, group, score, matched, terms, anchors_n, units_n))
        if not ranked:
            break
        ranked.sort(key=lambda row: row[0])
        _, chosen_index, group, score, matched, terms, anchors_n, units_n = ranked[0]
        feature_rows = [row for row in feature_rows if row[0] != chosen_index]
        proposal = selected + [group]
        size = request_bytes(snippets_for_groups(proposal))
        if size - base_size > byte_budget:
            audit.append({"group_id": group.group_id, "decision": "omitted",
                          "reason": "serialized_byte_budget", "request_bytes": size,
                          "incremental_bytes": size - base_size})
            continue
        if score <= 0:
            audit.append({"group_id": group.group_id, "decision": "omitted",
                          "reason": "no_query_feature_match"})
            continue
        selected.append(group)
        selected_ids.update(group.member_ids)
        selected_terms.update(terms)
        audit.append({"group_id": group.group_id, "member_ids": list(group.member_ids),
                      "decision": "selected", "strategy": strategy,
                      "individual_feature_score": round(score, 6),
                      "matched_query_features": sorted(matched),
                      "anchor_matches": anchors_n, "unit_matches": units_n,
                      "serialized_request_bytes": size,
                      "incremental_bytes": size - base_size})
    return selected, {"strategy": strategy, "selected_group_count": len(selected),
                      "initial_group_count": len(initial_groups),
                      "request_bytes": request_bytes(snippets_for_groups(selected)),
                      "byte_budget": byte_budget, "audit": audit}
