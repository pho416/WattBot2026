"""Experimental FigureEvidenceRecord sidecar (Stage 10B1). Opt-in; not production.

Turns VERIFIED vector bar-chart extractions into citation-bound evidence blocks
and inserts at most one into a frozen native BD/BD+C2 request at the same
insertion point C2 uses. Records carry only extracted measurements; no oracle,
author or label values ever enter this module.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, dataclass
import hashlib
import json
import math
from pathlib import Path
import re
from typing import Iterable, Mapping

from wattbot.contracts import ContractError
from wattbot.evidence import c2_requests as c2
from wattbot.visual.vector_figures import extract_bar_charts, figure_regions
from wattbot.evidence.same_document_recovery import _tokens

SCHEMA = "wattbot-figure-evidence-record-v1"
MAX_FIGURE_BYTES = 4_000
MAX_FIGURE_RECORDS = 1
MIN_OVERLAP = 2


@dataclass(frozen=True)
class FigureEvidenceRecord:
    document_id: str
    source_sha256: str
    physical_page: int
    figure_label: str | None
    caption: str | None
    panel_title: str | None
    y_axis_title: str | None
    unit: str | None
    rows: tuple  # (category, series|None, total, uncertainty, ((component, value, uncertainty), ...))
    geometry_sha256: str
    extractor_sha256: str
    status: str = "VERIFIED"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def extractor_sha256() -> str:
    return _sha(Path(__file__).with_name("vector_figures.py").read_bytes())


def records_from_extraction(document_id: str, extraction: Mapping) -> list[FigureEvidenceRecord]:
    """One record per VERIFIED panel, keeping only VERIFIED values."""
    records = []
    for panel in extraction.get("panels", []):
        if panel.get("status") != "VERIFIED":
            continue
        rows = []
        for cat in panel["categories"]:
            for col in cat["columns"]:
                if col["status"] != "VERIFIED":
                    continue
                parts = tuple((s["legend"], s["value"], s["uncertainty"]) for s in col["segments"]
                              if s["status"] == "VERIFIED")
                rows.append((cat["category"], col["series"], col["total"], col["uncertainty"], parts))
        if not rows:
            continue
        geometry = json.dumps(panel, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
        records.append(FigureEvidenceRecord(
            document_id=document_id, source_sha256=extraction["source_sha256"],
            physical_page=extraction["physical_page"], figure_label=panel.get("figure_label"),
            caption=panel.get("caption"), panel_title=panel.get("panel_title"),
            y_axis_title=panel.get("y_axis_title"), unit=panel.get("unit"), rows=tuple(rows),
            geometry_sha256=_sha(geometry), extractor_sha256=extractor_sha256()))
    return records


def _decimals(u: float) -> int:
    return max(0, min(6, math.ceil(-math.log10(u)) + 1)) if u > 0 else 4


def render_record(record: FigureEvidenceRecord, title: str | None = None) -> str:
    if record.status != "VERIFIED":
        raise ContractError("Only VERIFIED figure records may be rendered as evidence")
    unit = f" {record.unit}" if record.unit else ""
    head = (f"---\n[ref_id={record.document_id}] {title or record.document_id}; physical page "
            f"{record.physical_page}; figure evidence {record.figure_label or 'figure'}"
            f"{' panel ' + json.dumps(record.panel_title, ensure_ascii=False) if record.panel_title else ''}"
            f" (values measured from PDF vector bar geometry, not printed in the source; y-axis "
            f"{json.dumps(record.y_axis_title, ensure_ascii=False)})\n")
    lines = []
    for category, series, total, u, parts in record.rows:
        d = _decimals(u)
        name = f"{record.panel_title + ' / ' if record.panel_title else ''}{category}{' / ' + series if series else ''}"
        line = f"{name}: total {total:.{d}f}{unit} (±{u:.{d}f})"
        if parts:
            line += "; components: " + ", ".join(f"{p} {v:.{_decimals(pu)}f}" for p, v, pu in parts)
        lines.append(line)
    return head + "\n".join(lines) + "\n"


# Equivalent spellings of the same unit (representation only; no conversions).
UNIT_SYNONYMS = {
    "seconds": {"s", "sec", "secs", "second", "seconds"},
    "milliseconds": {"ms", "msec", "millisecond", "milliseconds"},
    "microseconds": {"μs", "µs", "us", "microsecond", "microseconds"},
    "minutes": {"min", "mins", "minute", "minutes"},
    "hours": {"h", "hr", "hrs", "hour", "hours"},
    "percent": {"%", "percent", "percentage"},
}
FIGURE_REF_RE = re.compile(r"(?i)\bfig(?:ure)?\.?\s*(\d+)")
AMBIGUOUS = "AMBIGUOUS_FIGURE_SCOPE"


def canonical_unit(unit: str | None) -> str | None:
    text = (unit or "").strip().casefold()
    if not text:
        return None
    return next((name for name, forms in UNIT_SYNONYMS.items() if text in forms), text)


def _figure_number(label: str | None) -> str | None:
    match = re.search(r"(\d+)", label or "")
    return match.group(1) if match else None


def select_record(question: str, answer_unit: str | None, records: Iterable[FigureEvidenceRecord]):
    """Source-grounded selection of one VERIFIED record, or abstention.

    Order of evidence: (1) explicit figure number in the question, (2) unit
    (synonym-normalized; conflicts exclude), (3) entity identity: a panel whose
    title is named by the question excludes panels whose title is not,
    (4) measurement definition: question terms found in caption / axis title /
    component names. A record is selected only if its support strictly
    dominates every other remaining candidate; otherwise AMBIGUOUS_FIGURE_SCOPE.
    No numeric values are consulted.
    """
    want_unit = canonical_unit(answer_unit)
    query = _tokens(question)
    refs = set(FIGURE_REF_RE.findall(question))
    candidates, excluded = [], []
    for record in records:
        why = None
        if record.status != "VERIFIED":
            why = "not_verified"
        elif want_unit is None or canonical_unit(record.unit) is None:
            why = "unit_unknown"
        elif canonical_unit(record.unit) != want_unit:
            why = "unit_conflict"
        elif refs and _figure_number(record.figure_label) not in refs:
            why = "explicit_figure_reference_conflict"
        if why:
            excluded.append((record, why))
            continue
        entity = _tokens(record.panel_title or "")
        identity = _tokens(" ".join([r[0] for r in record.rows] + [r[1] or "" for r in record.rows]))
        measure = _tokens(" ".join(filter(None, [record.caption, record.y_axis_title]
                                             + [p[0] or "" for r in record.rows for p in r[4]])))
        candidates.append({"record": record, "entity": entity & query, "entity_named": bool(entity),
                           "identity": identity & query, "measure": measure & query})
    named = [c for c in candidates if c["entity"]]
    if named:
        for c in candidates:
            if c["entity_named"] and not c["entity"]:
                excluded.append((c["record"], "entity_not_named_by_question"))
        candidates = [c for c in candidates if c["entity"] or not c["entity_named"]]
    for c in candidates:
        c["support"] = c["entity"] | c["identity"] | c["measure"]
    candidates = [c for c in candidates if len(c["support"]) >= MIN_OVERLAP]
    candidates.sort(key=lambda c: (c["record"].document_id, c["record"].physical_page,
                                   c["record"].figure_label or "", c["record"].panel_title or "",
                                   c["record"].geometry_sha256))
    dominant = [c for c in candidates if all(o is c or (c["support"] > o["support"]) for o in candidates)]
    audit = {
        "explicit_figure_references": sorted(refs), "question_unit": want_unit,
        "candidates": [{"document_id": c["record"].document_id, "page": c["record"].physical_page,
                        "figure": c["record"].figure_label, "panel": c["record"].panel_title,
                        "entity": sorted(c["entity"]), "identity": sorted(c["identity"]),
                        "measurement_definition": sorted(c["measure"]), "support": sorted(c["support"])}
                       for c in candidates],
        "excluded": [{"document_id": r.document_id, "page": r.physical_page, "figure": r.figure_label,
                      "panel": r.panel_title, "reason": why} for r, why in excluded],
    }
    if len(dominant) == 1:
        audit["decision"], audit["reason"] = "SELECTED", "strictly_dominant_source_support"
        return dominant[0]["record"], audit
    audit["decision"] = "ABSTAIN"
    audit["reason"] = AMBIGUOUS if len(candidates) > 1 else "NO_SUPPORTED_CANDIDATE"
    return None, audit


def collect_records(prompt: str, node_ids: Iterable[str], *, root: Path, sources: Mapping[str, dict]):
    """Extract records only from cited documents and pages visible in BD node ids."""
    cited = set(c2.REF_ID.findall(prompt))
    pages = c2.visible_pages_from_node_ids(node_ids)
    records, audit = [], []
    import fitz
    for doc_id in sorted(cited & set(pages)):
        source = sources.get(doc_id)
        pdf = root / "data/papers" / f"{doc_id}.pdf"
        if source is None or source.get("status") != "ok" or not pdf.is_file():
            continue
        for page_no in sorted(pages[doc_id]):
            with fitz.open(pdf) as doc:
                if not 1 <= page_no <= len(doc):
                    continue
                regions = figure_regions(doc[page_no - 1])
            for reg in regions:
                result = extract_bar_charts(pdf, source["source_sha256"], page_no, reg["region"])
                found = records_from_extraction(doc_id, result)
                records.extend(found)
                audit.append({"document_id": doc_id, "page": page_no, "figure": reg["label"],
                              "status": result["status"], "reason": result.get("reason"),
                              "verified_records": len(found)})
    return records, audit


def insert_figure_evidence(body: dict, record: FigureEvidenceRecord, *, manifest_sha256: str,
                           title: str | None = None, task_contract: str | None = None,
                           max_extra_bytes: int = MAX_FIGURE_BYTES,
                           max_request_bytes: int = c2.MAX_REQUEST_BYTES) -> tuple[dict, dict]:
    """Insert one VERIFIED record before the answer-format tail; fail closed otherwise."""
    c2.validate_native_bd_body(body, task_contract=task_contract, max_request_bytes=max_request_bytes)
    if record.status != "VERIFIED":
        raise ContractError("Figure record is not VERIFIED")
    prompt = body["messages"][1]["content"]
    if record.document_id not in set(c2.REF_ID.findall(prompt)):
        raise ContractError("Figure record cites a document absent from the native request")
    if record.source_sha256 != manifest_sha256:
        raise ContractError("Figure record source hash differs from the authenticated manifest")
    block = render_record(record, title)
    head, tail = prompt.split(c2.ANSWER_CONTRACT_MARKER, 1)
    result = deepcopy(body)
    result["messages"][1]["content"] = head + "\n\n" + block + c2.ANSWER_CONTRACT_MARKER + tail
    before, after = c2.request_bytes(body), c2.request_bytes(result)
    if after - before > max_extra_bytes:
        raise ContractError("Figure evidence exceeds its byte budget")
    if after > max_request_bytes:
        raise ContractError("Request with figure evidence exceeds hard byte limit")
    receipt = {"schema": SCHEMA, "record": asdict(record), "inserted_block": block,
               "inserted_block_sha256": _sha(block.encode("utf-8")),
               "baseline": c2.request_identity(body), "final": c2.request_identity(result),
               "extra_request_bytes": after - before, "provider_calls": 0, "labels_read": 0}
    return result, receipt
