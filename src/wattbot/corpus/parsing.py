"""PyMuPDF4LLM neural layout extraction with source-keyed, page-level resume."""
from __future__ import annotations

import inspect
import json
import logging
import re
import warnings
from importlib.metadata import version
from pathlib import Path

import pymupdf
import pymupdf4llm

from wattbot.corpus.chunking import chunk_document
from wattbot.common import atomic_json, digest, file_hash, load_metadata, write_jsonl

LOG = logging.getLogger(__name__)
PARSER_SCHEMA = 1
STRUCTURE_SCHEMA = 2
CAPTION = re.compile(r"^(?:table|fig(?:ure)?\.?|equation)\s+(?:[A-Z]?\d+(?:\.\d+)*|[IVX]+)\b", re.I)


def parser_config() -> dict:
    # The public 2.1 wrapper is (*args, **kwargs); inspect the selected implementation.
    impl = getattr(pymupdf4llm, "_layout_to_markdown", None)
    if impl is None:
        raise RuntimeError("This adapter requires the installed PyMuPDF4LLM 2.1 layout API")
    signature = inspect.signature(impl)
    required = {"pages", "page_chunks", "use_ocr", "header", "footer"}
    if not required <= signature.parameters.keys():
        raise RuntimeError(f"Unsupported installed API: {signature}")
    return {"schema": PARSER_SCHEMA, "pymupdf4llm": version("pymupdf4llm"),
            "pymupdf": version("pymupdf"), "backend": "neural_layout",
            "public_signature": str(inspect.signature(pymupdf4llm.to_markdown)),
            "implementation_signature": str(signature), "use_ocr": False,
            "header": False, "footer": False}


def clean_heading(text: str) -> tuple[int, str]:
    match = re.match(r"^(#{1,6})\s+(.*)", text.strip(), re.S)
    level, heading = (len(match[1]), match[2]) if match else (2, text.strip())
    heading = re.sub(r"[*_`]|<[^>]+>", "", heading).strip()
    return level, re.sub(r"\s+", " ", heading)


def structure_document(meta: dict, pages: list[dict], source_hash: str, config: dict) -> dict:
    doc_id = meta["id"]
    sections: list[dict] = []
    stack: list[tuple[int, str, str]] = []

    def new_section(level: int, heading: str) -> dict:
        while stack and stack[-1][0] >= level:
            stack.pop()
        sid = f"{doc_id}:s:{digest([len(sections), level, heading])[:16]}"
        parent = stack[-1][2] if stack else None
        stack.append((level, heading, sid))
        section = {"section_id": sid, "parent_section_id": parent, "level": level,
                   "heading": heading, "path": [s[1] for s in stack], "blocks": []}
        sections.append(section)
        return section

    current = new_section(0, meta["title"])
    for page in pages:
        text = page["text"]
        boxes = page.get("page_boxes")
        if boxes is None or (not boxes and text.strip()):
            raise ValueError("Layout response lacks page_boxes: refusing silent plain-text fallback")
        blocks = []
        for box in boxes:
            start, end = box["pos"]
            content = text[start:end].strip()
            label = box["class"]
            if not content or label in {"page-header", "page-footer"}:
                continue
            # Layout models sometimes label a visually bold figure/table caption
            # as a section heading. Keep that caption with its surrounding section.
            _, plain = clean_heading(content)
            is_caption = label in {"section-header", "title"} and bool(CAPTION.match(plain))
            if label in {"section-header", "title"} and not is_caption:
                level, heading = clean_heading(content)
                current = new_section(level, heading)
                continue
            kind = ("caption" if is_caption or "caption" in label else "table" if "table" in label
                    else "figure" if label in {"picture", "figure"} else "math" if label in {"formula", "equation"} else "text")
            block = {"text": content, "content_type": kind, "layout_class": label,
                     "page_number": page["metadata"]["page_number"], "bbox": box["bbox"]}
            current["blocks"].append(block)
            blocks.append((current["section_id"], block))
        for i, (sid, block) in enumerate(blocks):
            if block["content_type"] in {"table", "figure"}:
                for j in (i - 1, i + 1):
                    if 0 <= j < len(blocks) and blocks[j][0] == sid and blocks[j][1]["content_type"] == "caption":
                        block["caption"] = blocks[j][1]["text"]
                        break
    return {"doc_id": doc_id, "ref_id": doc_id, "title": meta["title"], "metadata": meta,
            "structure_schema": STRUCTURE_SCHEMA,
            "source_sha256": source_hash, "parser": config, "pages": pages, "sections": sections}


def parse_corpus(metadata: Path, papers: Path, output: Path, chunk_size: int = 400,
                 limit: int | None = None) -> dict:
    if chunk_size < 32 or (limit is not None and limit <= 0):
        raise ValueError("Require chunk_size >= 32 and a positive limit")
    output.mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(output / "extraction.log", encoding="utf-8")
    LOG.addHandler(handler)
    LOG.setLevel(logging.INFO)
    config = parser_config()
    pymupdf4llm.use_layout(True)
    manifests, documents = [], []
    all_chunks = []
    try:
        for meta in load_metadata(metadata)[:limit]:
            path = papers / (meta["id"] + ".pdf")
            record = {"doc_id": meta["id"], "status": "failed", "page_errors": [], "warnings": []}
            try:
                source_hash = file_hash(path)
                key = digest([source_hash, config])
                cache = output / "cache" / meta["id"] / key
                pages = []
                with pymupdf.open(path) as pdf:
                    if not pdf.is_pdf or pdf.needs_pass:
                        raise ValueError("Unreadable PDF")
                    record["expected_pages"] = len(pdf)
                    for pno in range(len(pdf)):
                        cached = cache / f"page-{pno + 1:04d}.json"
                        try:
                            if cached.exists():
                                page = json.loads(cached.read_text(encoding="utf-8"))
                            else:
                                with warnings.catch_warnings(record=True) as caught:
                                    warnings.simplefilter("always")
                                    result = pymupdf4llm.to_markdown(pdf, pages=[pno], page_chunks=True,
                                        use_ocr=False, header=False, footer=False, show_progress=False)
                                    if len(result) != 1:
                                        raise ValueError("Expected exactly one page chunk")
                                    page = dict(result[0])
                                    page["extraction_warnings"] = [str(w.message) for w in caught]
                                native = pymupdf.TOOLS.mupdf_warnings(reset=True)
                                if native:
                                    page["extraction_warnings"].append(native)
                                if len(page["text"].strip()) < 20:
                                    page["extraction_warnings"].append("Little/no text; OCR disabled; page may need OCR")
                                atomic_json(cached, page)
                            pages.append(page)
                            for warning in page.get("extraction_warnings", []):
                                record["warnings"].append({"page": pno + 1, "message": warning})
                                LOG.warning("%s page %d: %s", meta["id"], pno + 1, warning)
                        except Exception as exc:
                            error = {"page": pno + 1, "error": f"{type(exc).__name__}: {exc}"}
                            record["page_errors"].append(error)
                            LOG.exception("%s page %d failed", meta["id"], pno + 1)
                doc = structure_document(meta, pages, source_hash, config)
                chunks = chunk_document(doc, chunk_size)
                atomic_json(output / "documents" / f'{meta["id"]}.json', doc)
                documents.append(doc)
                all_chunks.extend(chunks)
                record.update(status="partial" if record["page_errors"] else "ok", parsed_pages=len(pages),
                              sections=len(doc["sections"]), chunks=len(chunks), source_sha256=source_hash)
            except Exception as exc:
                record["error"] = f"{type(exc).__name__}: {exc}"
                LOG.exception("Document %s failed", meta["id"])
            manifests.append(record)
            atomic_json(output / "parse_manifest.json", {"config": config, "structure_schema": STRUCTURE_SCHEMA, "chunk_size": chunk_size,
                        "tokenizer": "unicode word-or-punctuation regex v1", "documents": manifests})
            print(f'{meta["id"]}: {record["status"]}, {record.get("parsed_pages", 0)} pages, {record.get("chunks", 0)} chunks', flush=True)
        write_jsonl(output / "parsed_documents.jsonl", documents)
        write_jsonl(output / "chunks.jsonl", all_chunks)
        summary = {"documents": len(documents), "pages": sum(len(d["pages"]) for d in documents),
                   "sections": sum(len(d["sections"]) for d in documents), "chunks": len(all_chunks),
                   "complete_documents": sum(r["status"] == "ok" for r in manifests),
                   "partial_or_failed": [r["doc_id"] for r in manifests if r["status"] != "ok"],
                   "oversized_chunks": sum(c["oversized"] for c in all_chunks), "chunk_size": chunk_size,
                   "mean_chunk_tokens": sum(c["token_count"] for c in all_chunks) / len(all_chunks) if all_chunks else 0,
                   "detected_table_blocks": sum(b["content_type"] == "table" for d in documents for s in d["sections"] for b in s["blocks"]),
                   "table_blocks_with_attached_captions": sum(b["content_type"] == "table" and bool(b.get("caption")) for d in documents for s in d["sections"] for b in s["blocks"]),
                   "content_types": {k: sum(c["content_type"] == k for c in all_chunks)
                                     for k in sorted({c["content_type"] for c in all_chunks})}}
        atomic_json(output / "statistics.json", summary)
        return summary
    finally:
        LOG.removeHandler(handler)
        handler.close()

