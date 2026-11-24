import hashlib

import fitz

from wattbot.stage8d_sources import (extract_boundary_pairs, valid_table_continuation,
                                    table_continuation_pairs)
from repro.stage8d.run_evidence_quality import make_table_continuation_snippet


def _page(text, physical, *, content_class="text", toc=None):
    return {"metadata": {"page_number": physical}, "toc_items": toc or [],
        "text": text, "page_boxes": [{"index": 0, "class": content_class,
            "pos": [0, len(text)], "bbox": [10, 10, 100, 100]}]}


def test_page_boundary_requires_authenticated_order_and_open_sentence(tmp_path):
    pdf_path = tmp_path / "source.pdf"
    doc = fitz.open()
    for content in ("A source sentence continues", "on the next page."):
        page = doc.new_page()
        page.insert_text((40, 40), content)
    doc.save(pdf_path)
    doc.close()
    digest = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
    source = {"doc_id": "source", "source_sha256": digest,
        "pages": [_page("A source sentence continues", 1),
                  _page("on the next page.", 2)]}
    pairs = extract_boundary_pairs(source, pdf_path)
    assert len(pairs) == 1
    assert pairs[0]["left"]["text"].strip() + " " + pairs[0]["right"]["text"].strip() == "A source sentence continues on the next page."
    assert pairs[0]["actual_pdf_sha256"] == digest

    source["pages"][1] = _page("A new section starts.", 2)
    assert extract_boundary_pairs(source, pdf_path) == []
    source["pages"][1] = _page("on the next page.", 2, content_class="caption")
    assert extract_boundary_pairs(source, pdf_path) == []


def test_table_continuation_requires_same_document_adjacent_page_and_repeated_header():
    def table(page, header):
        return {"document_id": "doc", "source_sha256": "a" * 64,
            "physical_page": page, "authenticated_document": True,
            "page_height": 800,
            "bbox": [10, 600, 200, 790] if page == 4 else [10, 10, 200, 190],
            "rows": [[{"parsed_table_raw_text": cell} for cell in header],
                     [{"parsed_table_raw_text": "value"} for _ in header]]}
    assert valid_table_continuation(table(4, ["Model", "Energy"]),
                                    table(5, ["Model", "Energy"]))
    assert [(left["physical_page"], right["physical_page"])
            for left, right in table_continuation_pairs(
                [table(5, ["Model", "Energy"]), table(4, ["Model", "Energy"])])] == [(4, 5)]
    assert not valid_table_continuation(table(4, ["Model", "Energy"]),
                                        table(5, ["Different", "Energy"]))
    assert not valid_table_continuation(table(4, ["Model", "Energy"]),
                                        table(6, ["Model", "Energy"]))
    middle_left, middle_right = table(4, ["Model", "Energy"]), table(5, ["Model", "Energy"])
    middle_left["bbox"] = [10, 100, 200, 300]
    middle_right["bbox"] = [10, 400, 200, 600]
    assert not valid_table_continuation(middle_left, middle_right)


def test_table_continuation_prompt_keeps_authenticated_parts_separate():
    def part(page, table_id, header, value, y0, y1):
        return {"document_id": "doc", "source_sha256": "a" * 64,
            "actual_pdf_sha256": "a" * 64, "physical_page": page,
            "page_height": 800, "bbox": [10, y0, 200, y1],
            "table_id": table_id, "rows": [
                [{"column": 0, "parsed_table_raw_text": header,
                  "pdf_extractor_raw_text": header}],
                [{"column": 0, "parsed_table_raw_text": value,
                  "pdf_extractor_raw_text": value}],
            ], "caption_raw_text": None,
            "parsed_pipe_table_text": None,
            "cell_binding": "fixture PDF geometry",
            "parsed_grid_match": "fixture exact header"}
    left = part(4, "doc:page4:table0", "Model", "Model A", 600, 790)
    right = part(5, "doc:page5:table0", "Model", "Model B", 10, 190)
    snippet = make_table_continuation_snippet(left, right, title="fixture")
    assert "doc:page4:table0" in snippet.text
    assert "doc:page5:table0" in snippet.text
    assert "r0" in snippet.text and "r1" in snippet.text
    assert snippet.metadata["pages"] == [4, 5]
    assert snippet.metadata["source_table_ids"] == ["doc:page4:table0", "doc:page5:table0"]
    assert snippet.metadata["cell_binding"].endswith("no cross-page cell inference")
