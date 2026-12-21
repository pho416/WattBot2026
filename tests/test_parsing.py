from wattbot.corpus.chunking import chunk_document, split_text, token_count
from wattbot.corpus.parsing import structure_document
import pymupdf
from wattbot.common import write_csv
from wattbot.corpus.parsing import parse_corpus


def test_section_page_table_caption_and_stable_ids():
    parts = [("section-header", "## Methods\n\n"), ("text", "Water cooling. " * 60),
             ("section-header", "## Results\n\n"), ("section-header", "Table 1: Energy consumption.\n\n"),
             ("table", "| Model | Energy |\n|---|---|\n| A | 10 |\n")]
    text = ""
    boxes = []
    for kind, content in parts:
        boxes.append({"class": kind, "bbox": [0, 0, 10, 10], "pos": [len(text), len(text) + len(content)]})
        text += content
    pages = [{"text": text, "page_boxes": boxes, "metadata": {"page_number": 1}}]
    d = structure_document({"id": "paper", "title": "Title"}, pages, "sha", {})
    chunks = chunk_document(d, 64)
    assert chunks == chunk_document(d, 64)
    assert len({c["chunk_id"] for c in chunks}) == len(chunks)
    assert all(c["page_number"] == 1 for c in chunks)
    assert not any("Water" in c["text"] and "Energy" in c["text"] for c in chunks)
    table = next(c for c in chunks if c["content_type"] == "table")
    assert table["caption"] == "Table 1: Energy consumption."
    assert "| A | 10 |" in table["text"]
    assert all(c["token_count"] <= 64 for c in chunks if c["content_type"] != "table")
    assert all(s["parent_section_id"] == d["sections"][0]["section_id"] for s in d["sections"][1:])
    old_ids = {c["chunk_id"] for c in chunks}
    d["title"] = "Corrected title"
    assert not old_ids & {c["chunk_id"] for c in chunk_document(d, 64)}


def test_chunking_retains_text_and_boundaries():
    text = "Some text. " * 200 + "Final words."
    pieces = split_text(text, 64)
    assert all(token_count(p) <= 64 for p in pieces)
    assert " ".join(" ".join(pieces).split()) == " ".join(text.split())


def test_blank_page_kept_without_creating_chunks():
    doc = structure_document({"id": "blank", "title": "Spacer"},
                             [{"text": "", "page_boxes": [], "metadata": {"page_number": 1}}], "sha", {})
    assert len(doc["pages"]) == 1
    assert chunk_document(doc) == []


def test_page_cache_resume_failure_retry_and_source_invalidation(tmp_path, monkeypatch):
    papers = tmp_path / "papers"
    papers.mkdir()
    pdf = pymupdf.open()
    for _ in range(2):
        pdf.new_page()
    pdf.save(papers / "paper.pdf")
    pdf.close()
    metadata = tmp_path / "metadata.csv"
    write_csv(metadata, [{"id": "paper", "title": "Research paper"}])
    calls = []
    fail = {1}

    def fake(doc, *, pages, **kwargs):
        pno = pages[0]
        calls.append(pno)
        if pno in fail:
            raise RuntimeError("Transient page failure")
        text = "## Results\n\nEnergy use fell by ten percent.\n"
        boundary = len("## Results\n\n")
        return [{"text": text, "metadata": {"page_number": pno + 1}, "page_boxes": [
            {"class": "section-header", "bbox": [0, 0, 1, 1], "pos": [0, boundary]},
            {"class": "text", "bbox": [0, 1, 1, 2], "pos": [boundary, len(text)]}]}]

    monkeypatch.setattr("wattbot.corpus.parsing.pymupdf4llm.to_markdown", fake)
    output = tmp_path / "processed"
    first = parse_corpus(metadata, papers, output)
    assert first["partial_or_failed"] == ["paper"]
    assert calls == [0, 1]
    calls.clear()
    fail.clear()
    second = parse_corpus(metadata, papers, output)
    assert second["complete_documents"] == 1
    assert calls == [1]  # Successful first page is reused; failed second page is retried.
    calls.clear()
    chunks_before = (output / "chunks.jsonl").read_bytes()
    parse_corpus(metadata, papers, output)
    assert calls == []
    assert (output / "chunks.jsonl").read_bytes() == chunks_before
    # Alter the PDF without changing its number of pages: content hash must invalidate.
    with (papers / "paper.pdf").open("ab") as f:
        f.write(b"\n% source changed\n")
    parse_corpus(metadata, papers, output)
    assert calls == [0, 1]

