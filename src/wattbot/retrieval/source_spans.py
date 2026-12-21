"""Read-only authenticated source spans and table-cell sidecars for Stage 8D."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

from wattbot.common import file_hash
from wattbot.contracts import ContractError


BODY_CLASSES = {"text", "list-item"}
EXCLUDED_CLASSES = {"page-header", "page-footer", "section-header", "caption",
                    "picture", "footnote", "formula", "table"}


def _page_spans(document: dict, pdf_path: Path) -> list[dict]:
    """Extract exact parser text spans whose positional slice is authenticated."""
    doc_id = document.get("doc_id")
    expected = document.get("source_sha256")
    if not isinstance(doc_id, str) or not doc_id or not expected:
        raise ContractError("Parsed source is missing document identity/hash")
    actual = file_hash(pdf_path)
    if actual != expected:
        raise ContractError(f"PDF source hash mismatch: {doc_id}")
    output = []
    for page_index, page in enumerate(document.get("pages", []), start=1):
        text = page.get("text")
        if not isinstance(text, str):
            continue
        physical = page.get("metadata", {}).get("page_number")
        if type(physical) is not int or physical != page_index:
            raise ContractError(f"Parsed physical page identity mismatch: {doc_id}/{page_index}")
        for box in page.get("page_boxes", []):
            cls = box.get("class")
            if cls not in BODY_CLASSES:
                continue
            pos = box.get("pos")
            bbox = box.get("bbox")
            if (not isinstance(pos, list) or len(pos) != 2
                    or any(type(x) is not int for x in pos)
                    or not isinstance(bbox, list) or len(bbox) != 4
                    or any(not isinstance(x, (int, float)) for x in bbox)):
                continue
            start, end = pos
            if start < 0 or end <= start or end > len(text):
                continue
            original = text[start:end]
            if not original.strip():
                continue
            output.append({
                "span_id": f"{doc_id}:pdf{physical}:box{box.get('index', -1)}",
                "document_id": doc_id, "physical_page": physical,
                "source_sha256": expected, "actual_pdf_sha256": actual,
                "box_index": box.get("index"), "content_class": cls,
                "position": [start, end], "bbox": [float(v) for v in bbox],
                "text": original, "text_sha256": hashlib.sha256(original.encode("utf-8")).hexdigest(),
                "authentication": "parsed-position-slice plus pinned-manifest and actual-PDF SHA-256",
            })
    return output


def _printed_page(pdf_page) -> int | None:
    """Read a printed page number only from the bottom physical-page region."""
    height = float(pdf_page.rect.height)
    candidates = []
    for block in pdf_page.get_text("blocks"):
        y0, y1, text = float(block[1]), float(block[3]), str(block[4])
        if y0 < height * 0.70 or y1 > height * 1.02:
            continue
        numbers = re.findall(r"(?<!\d)(\d{1,4})(?!\d)", text)
        if numbers and re.search(r"(?i)chapter\s+\d|international energy agency", text):
            candidates.extend(int(value) for value in numbers)
    return candidates[-1] if candidates else None


def _cell_source_lines(pdf_page, cell_box, blocks=None) -> list[dict]:
    """Return literal PDF text lines fully contained in one cell box."""
    if cell_box is None:
        return []
    if blocks is None:
        blocks = pdf_page.get_text("dict").get("blocks", [])
    x0, y0, x1, y1 = map(float, cell_box)
    lines = []
    for block in blocks:
        for line in block.get("lines", []):
            bx0, by0, bx1, by1 = map(float, line.get("bbox", (0, 0, 0, 0)))
            if (bx0 < x0 - 1 or by0 < y0 - 1 or bx1 > x1 + 1 or by1 > y1 + 1):
                continue
            text = "".join(str(span.get("text", "")) for span in line.get("spans", [])).strip()
            if text:
                lines.append({"text": text, "bbox": [bx0, by0, bx1, by1],
                              "baseline_y": by1})
    lines.sort(key=lambda item: (item["baseline_y"], item["bbox"][0]))
    return lines


def extract_boundary_pairs(document: dict, pdf_path: Path, *, pdf_module=None) -> list[dict]:
    """Recover only adjacent-page, open-sentence continuations in reading order."""
    spans = _page_spans(document, pdf_path)
    by_page: dict[int, list[dict]] = {}
    for span in spans:
        by_page.setdefault(span["physical_page"], []).append(span)
    pdf = pdf_module
    if pdf is None:
        import fitz as pdf
    doc = pdf.open(pdf_path)
    pairs = []
    last_page = max(by_page, default=0)
    for page_no in range(1, last_page):
        lefts, rights = by_page.get(page_no, []), by_page.get(page_no + 1, [])
        if not lefts or not rights:
            continue
        left, right = lefts[-1], rights[0]
        left_text, right_text = left["text"].strip(), right["text"].lstrip()
        if (not left_text or not right_text or re.search(r"[.!?;:]\s*$", left_text)
                or not re.match(r"[a-z0-9]", right_text)):
            continue
        # A heading or a fresh section starts a new reading unit; no cross-section join.
        next_page = document["pages"][page_no]
        if next_page.get("toc_items"):
            continue
        left_index, right_index = left.get("box_index", -1), right.get("box_index", -1)
        left_tail_classes = [b.get("class") for b in document["pages"][page_no - 1].get("page_boxes", [])
                             if b.get("index", -1) > left_index]
        right_head_classes = [b.get("class") for b in next_page.get("page_boxes", [])
                              if b.get("index", -1) < right_index]
        if any(c not in {"page-footer", "page-header"} for c in left_tail_classes + right_head_classes):
            continue
        if any(b.get("class") in {"section-header", "heading"} for b in next_page.get("page_boxes", [])):
            continue
        pairs.append({"document_id": document["doc_id"],
            "source_sha256": document["source_sha256"],
            "actual_pdf_sha256": spans[0]["actual_pdf_sha256"] if spans else None,
            "left": left, "right": right,
            "printed_page_left": _printed_page(doc[page_no - 1]),
            "printed_page_right": _printed_page(doc[page_no]),
            "relation": "consecutive parsed body spans; open sentence; lowercase/number continuation",
            "authenticated": True})
    doc.close()
    return pairs


def table_records(document: dict, pdf_path: Path, *, pdf_module=None,
                  physical_pages: set[int] | None = None) -> list[dict]:
    """Extract table grids only when PDF cell geometry overlaps parsed table geometry.

    Cell text is preserved as extracted; no numeric/decimal repair is attempted.
    """
    expected = document.get("source_sha256")
    actual = file_hash(pdf_path)
    if actual != expected:
        raise ContractError(f"PDF source hash mismatch: {document.get('doc_id')}")
    pdf = pdf_module
    if pdf is None:
        import fitz as pdf
    doc = pdf.open(pdf_path)
    results = []
    for page_index, page_record in enumerate(document.get("pages", []), start=1):
        if physical_pages is not None and page_index not in physical_pages:
            continue
        table_boxes = [b for b in page_record.get("page_boxes", []) if b.get("class") == "table"]
        if not table_boxes:
            continue
        pdf_page = doc[page_index - 1]
        try:
            tables = pdf_page.find_tables().tables
        except Exception:
            continue
        for table_index, table in enumerate(tables):
            source_blocks = pdf_page.get_text("dict").get("blocks", [])
            bbox = tuple(float(x) for x in table.bbox)
            matches = []
            for box in table_boxes:
                bb = box.get("bbox")
                if not isinstance(bb, list) or len(bb) != 4:
                    continue
                x0, y0, x1, y1 = map(float, bb)
                ix = max(0.0, min(x1, bbox[2]) - max(x0, bbox[0]))
                iy = max(0.0, min(y1, bbox[3]) - max(y0, bbox[1]))
                intersection = ix * iy
                area = max(1.0, (bbox[2] - bbox[0]) * (bbox[3] - bbox[1]))
                if intersection / area >= 0.15:
                    matches.append(box)
            if not matches:
                continue
            rows = table.extract()
            if not rows or len(rows) < 2 or not rows[0]:
                continue
            ncols = max(len(row) for row in rows)
            if len(table.rows) != len(rows) or any(len(row.cells) != ncols for row in table.rows):
                continue
            # The canonical page parser emits pipe-delimited table rows. Require
            # exact row/column cardinality agreement with independently
            # detected PDF cell geometry before attaching parsed cell text.
            parsed_rows = []
            parsed_pipe_text = None
            page_text = page_record.get("text", "")
            for box in matches:
                start, end = box.get("pos", [None, None])
                if type(start) is not int or type(end) is not int or not (0 <= start < end <= len(page_text)):
                    continue
                raw_table = page_text[start:end]
                lines = [line.strip() for line in raw_table.splitlines() if "|" in line]
                if lines:
                    parsed_pipe_text = raw_table
                grid = []
                for line in lines:
                    parts = [part.strip() for part in line.strip().strip("|").split("|")]
                    if not parts or all(re.fullmatch(r":?-{2,}:?", p or "") for p in parts):
                        continue
                    grid.append(parts)
                if len(grid) == len(rows) and all(len(row) == ncols for row in grid):
                    parsed_rows = grid
                    break
                if (len(grid) == len(rows) + 1 and grid
                        and any(re.search(r"(?i)\btable\s+[ivx0-9]+\b", cell or "")
                                for cell in grid[-1])):
                    parsed_rows = grid[:-1]
                    break
            grid = []
            for row_index, row in enumerate(rows):
                cell_rows = []
                for col_index in range(ncols):
                    raw = row[col_index] if col_index < len(row) else None
                    cell_box = table.rows[row_index].cells[col_index]
                    # `Table.extract()` can reorder punctuation inside PDF cells
                    # (for example `1,287` -> `1287\n,`). Preserve the exact
                    # text selected by the authenticated cell geometry as a
                    # separate channel; never silently replace detector text.
                    source_text = (doc[page_index - 1].get_textbox(cell_box)
                                   if cell_box is not None else None)
                    cell_rows.append({"row": row_index, "column": col_index,
                        "pdf_extractor_raw_text": raw,
                        "source_textbox_raw_text": source_text,
                        "source_textbox_lines": _cell_source_lines(pdf_page, cell_box, source_blocks),
                        "source_textbox_method": ("PyMuPDF Page.get_textbox on authenticated cell geometry"
                            if cell_box is not None else None),
                        "parsed_table_raw_text": (parsed_rows[row_index][col_index]
                            if parsed_rows else None),
                        "bbox": list(cell_box) if cell_box else None})
                grid.append(cell_rows)
            table_caption = None
            if parsed_rows and page_record.get("text"):
                start, end = matches[0].get("pos", [0, 0])
                table_text = page_record["text"][start:end]
                caption_match = re.search(r"(?is)(\*\*?Table\s+[IVX0-9]+\..*?)(?:\n|$)", table_text)
                if caption_match:
                    table_caption = caption_match.group(1)
            results.append({"table_id": f"{document['doc_id']}:pdf{page_index}:table{table_index}",
                "document_id": document["doc_id"], "physical_page": page_index,
                "page_height": float(doc[page_index - 1].rect.height),
                "source_sha256": expected, "actual_pdf_sha256": actual,
                "bbox": list(bbox), "rows": grid, "caption_raw_text": table_caption,
                "parsed_pipe_table_text": parsed_pipe_text,
                "parsed_table_box_indices": [box.get("index") for box in matches],
                "caption_boxes": [b for b in page_record.get("page_boxes", [])
                    if b.get("class") == "caption"],
                "cell_binding": "PyMuPDF find_tables cell geometry; overlapping parsed table region",
                "parsed_grid_match": ("exact row and column cardinality matched to pinned parser pipe table"
                                      if parsed_rows else "no exact cardinality cross-match; preserve PDF cell grid only"),
                "numeric_normalization": "none; both parser strings preserved separately",
                "authenticated_document": True})
    doc.close()
    return results


def valid_table_continuation(left: dict, right: dict) -> bool:
    """A repeated-header table may continue only across adjacent page geometry."""
    if (left.get("document_id") != right.get("document_id")
            or left.get("source_sha256") != right.get("source_sha256")
            or right.get("physical_page") != left.get("physical_page", 0) + 1):
        return False
    lrows, rrows = left.get("rows", []), right.get("rows", [])
    if not lrows or not rrows or len(lrows[0]) != len(rrows[0]):
        return False
    left_bbox, right_bbox = left.get("bbox"), right.get("bbox")
    page_height = left.get("page_height")
    if (not isinstance(left_bbox, list) or len(left_bbox) != 4
            or not isinstance(right_bbox, list) or len(right_bbox) != 4
            or not isinstance(page_height, (int, float)) or page_height <= 0
            or left_bbox[3] < page_height * 0.75 or right_bbox[1] > page_height * 0.25):
        return False
    lheader = [" ".join((c.get("parsed_table_raw_text") or "").split()).casefold() for c in lrows[0]]
    rheader = [" ".join((c.get("parsed_table_raw_text") or "").split()).casefold() for c in rrows[0]]
    if not any(lheader) or lheader != rheader:
        return False
    return bool(left.get("authenticated_document") and right.get("authenticated_document"))


def table_continuation_pairs(records: list[dict]) -> list[tuple[dict, dict]]:
    """Return only authenticated adjacent-page table parts with repeated headers."""
    ordered = sorted(records, key=lambda record: (
        record.get("document_id", ""), record.get("physical_page", 0),
        record.get("bbox", [0, 0])[1] if isinstance(record.get("bbox"), list) else 0,
        record.get("table_id", "")))
    pairs = []
    for left, right in zip(ordered, ordered[1:]):
        if valid_table_continuation(left, right):
            pairs.append((left, right))
    return pairs
