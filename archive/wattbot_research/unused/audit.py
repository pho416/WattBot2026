"""Check the current corpus, independently of stale download manifests."""
from __future__ import annotations

from pathlib import Path
import pymupdf

from .common import atomic_json, file_hash, load_metadata, read_csv, reference_ids, write_csv


def audit(metadata: Path, papers: Path, train: Path, test: Path, output: Path) -> dict:
    rows = []
    for meta in load_metadata(metadata):
        path = papers / (meta["id"] + ".pdf")
        row = {"doc_id": meta["id"], "status": "ok", "pages": 0, "empty_text_pages": 0,
               "sha256": "", "error": ""}
        try:
            if not path.exists():
                row["status"] = "missing_pdf"
            else:
                row["sha256"] = file_hash(path)
                with pymupdf.open(path) as doc:
                    if not doc.is_pdf or doc.needs_pass or len(doc) == 0:
                        raise ValueError("Not a readable, unencrypted nonempty PDF")
                    row["pages"] = len(doc)
                    for page in doc:
                        if len(page.get_text("text").strip()) < 20:
                            row["empty_text_pages"] += 1
        except Exception as exc:
            row.update(status="invalid_pdf", error=f"{type(exc).__name__}: {exc}")
        rows.append(row)
    questions = read_csv(train)
    ids = {r["doc_id"] for r in rows}
    # Test labels are neither read nor used. Only schema and row count are inspected.
    with test.open(encoding="utf-8-sig") as f:
        import csv
        reader = csv.reader(f)
        test_columns = next(reader)
        test_count = sum(1 for _ in reader)
    summary = {"metadata_documents": len(rows), "train_questions": len(questions),
               "validation_scope": "PDF open, encryption check, page traversal and native-text extraction; not a formal PDF conformance check. See parsing manifest for low-level extraction warnings.",
               "test_questions": test_count, "metadata_columns": list(read_csv(metadata)[0]),
               "train_columns": list(questions[0]), "test_columns": test_columns,
               "valid_pdfs": sum(r["status"] == "ok" for r in rows),
               "pages": sum(r["pages"] for r in rows),
               "empty_text_pages": sum(r["empty_text_pages"] for r in rows),
               "missing_or_invalid": [r for r in rows if r["status"] != "ok"],
               "unknown_training_refs": sorted({v for q in questions for v in reference_ids(q["ref_id"])} - ids)}
    write_csv(output / "corpus_audit.csv", rows)
    atomic_json(output / "corpus_audit.json", summary)
    return summary

