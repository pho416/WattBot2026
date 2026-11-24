import json
from pathlib import Path

import pytest

from wattbot.common import file_hash
from wattbot.stage8d_sources import table_records
from wattbot.structure_aware import (
    render_verified_table_cell_relation,
    render_verified_table_row_relation,
    render_verified_visual_subrow,
    render_verified_visual_subrow_group,
    table_structure_status,
    verified_table_cell_relations,
    verified_table_row_relations,
    verified_table_visual_subrows,
)


class _Table:
    bbox = (0.0, 0.0, 20.0, 20.0)

    def __init__(self):
        self._grid = [["Metric", "Model A"], ["Energy (MWh)", "1,287"]]
        boxes = [[(0, 0, 10, 5), (10, 0, 20, 5)],
                 [(0, 5, 10, 10), (10, 5, 20, 10)]]
        self.rows = [type("Row", (), {"cells": row}) for row in boxes]

    def extract(self):
        # Mimics PyMuPDF's detector text ordering artifact; direct source text
        # must be recorded independently rather than silently replacing this.
        return [["Metric", "Model A"], ["Energy (MWh)", "1287\n,"]]


class _Page:
    rect = type("Rect", (), {"height": 20.0})()

    def __init__(self):
        self.table = _Table()
        self.text = {
            (0, 0, 10, 5): "Metric", (10, 0, 20, 5): "Model A",
            (0, 5, 10, 10): "Energy (MWh)", (10, 5, 20, 10): "1,287",
        }

    def find_tables(self):
        return type("Found", (), {"tables": [self.table]})()

    def get_textbox(self, box):
        return self.text.get(tuple(box), "")

    def get_text(self, _kind):
        return {"blocks": []}


class _PDF:
    def __init__(self, _path):
        self.page = _Page()

    def __getitem__(self, _index):
        return self.page

    @classmethod
    def open(cls, path):
        return cls(path)

    def close(self):
        pass


def test_table_sidecar_preserves_page_text_without_rewriting_detector_text(tmp_path):
    pdf_path = tmp_path / "source.pdf"
    pdf_path.write_bytes(b"authenticated fixture pdf bytes")
    source_hash = file_hash(pdf_path)
    table_text = "|Metric|Model A|\n|---|---|\n|Energy (MWh)|1,287|"
    parsed = {"doc_id": "fixture", "source_sha256": source_hash, "pages": [{
        "text": table_text,
        "page_boxes": [{"class": "table", "bbox": [0, 0, 20, 20],
                        "pos": [0, len(table_text)]}],
    }]}
    record = table_records(parsed, pdf_path, pdf_module=_PDF)[0]
    cell = record["rows"][1][1]
    assert cell["pdf_extractor_raw_text"] == "1287\n,"
    assert cell["parsed_table_raw_text"] == "1,287"
    assert cell["source_textbox_raw_text"] == "1,287"
    assert cell["source_textbox_method"].startswith("PyMuPDF Page.get_textbox")


def _cell(row, column, text, bbox):
    return {"row": row, "column": column, "bbox": bbox,
        "pdf_extractor_raw_text": text, "parsed_table_raw_text": text,
        "source_textbox_raw_text": text}


def test_partial_relation_survives_unrelated_missing_table_geometry():
    record = {"authenticated_document": True, "document_id": "paper",
        "source_sha256": "abc", "actual_pdf_sha256": "abc",
        "table_id": "paper:pdf1:table0", "physical_page": 1,
        "parsed_grid_match": "exact row and column cardinality matched",
        "rows": [[_cell(0, 0, "Metric", [0, 0, 10, 5]),
                   _cell(0, 1, "Model", [10, 0, 20, 5])],
                 [_cell(1, 0, "Energy (MWh)", [0, 5, 10, 10]),
                   _cell(1, 1, "1,287", [10, 5, 20, 10])],
                 [_cell(2, 0, "Other", [0, 10, 10, 15]),
                   {"row": 2, "column": 1, "bbox": None,
                    "pdf_extractor_raw_text": "2", "parsed_table_raw_text": "2",
                    "source_textbox_raw_text": None}]]}
    assert table_structure_status(record) == "AMBIGUOUS_BINDING"
    relations = verified_table_cell_relations(record)
    assert len(relations) == 1
    assert (relations[0]["row_label"], relations[0]["column_header"],
            relations[0]["value"]) == ("Energy (MWh)", "Model", "1,287")
    rendered = render_verified_table_cell_relation(relations[0])
    assert "VERIFIED_PARTIAL_TABLE_CELL_RELATION" in rendered
    assert "does not verify the whole table" in rendered


def test_partial_relation_rejects_hash_conflict_missing_grid_or_merged_boxes():
    record = {"authenticated_document": True, "document_id": "paper",
        "source_sha256": "abc", "actual_pdf_sha256": "abc",
        "parsed_grid_match": "exact row and column cardinality matched",
        "rows": [[_cell(0, 0, "Metric", [0, 0, 10, 5]),
                   _cell(0, 1, "Model", [10, 0, 20, 5])],
                 [_cell(1, 0, "Energy", [0, 5, 10, 10]),
                   _cell(1, 1, "1", [10, 5, 20, 10])]]}
    assert len(verified_table_cell_relations(record)) == 1
    record["actual_pdf_sha256"] = "different"
    assert verified_table_cell_relations(record) == []
    record["actual_pdf_sha256"] = "abc"
    record["parsed_grid_match"] = "no exact cardinality match"
    assert verified_table_cell_relations(record) == []
    record["parsed_grid_match"] = "exact row and column cardinality matched"
    record["rows"][1][1]["bbox"] = record["rows"][1][0]["bbox"]
    assert verified_table_cell_relations(record) == []


def test_partial_row_is_atomic_and_retains_all_comparison_columns():
    record = {"authenticated_document": True, "document_id": "paper",
        "source_sha256": "abc", "actual_pdf_sha256": "abc",
        "parsed_grid_match": "exact row and column cardinality matched",
        "table_id": "paper:pdf1:table0", "physical_page": 1,
        "rows": [[_cell(0, 0, "Metric", [0, 0, 10, 5]),
                   _cell(0, 1, "GPT-3", [10, 0, 20, 5]),
                   _cell(0, 2, "GShard-600B", [20, 0, 30, 5])],
                 [_cell(1, 0, "Energy (MWh)", [0, 5, 10, 10]),
                   _cell(1, 1, "1,287", [10, 5, 20, 10]),
                   _cell(1, 2, "24.1", [20, 5, 30, 10])]]}
    rows = verified_table_row_relations(record)
    assert len(rows) == 1
    rendered = render_verified_table_row_relation(rows[0])
    assert "'GPT-3'='1,287'" in rendered
    assert "'GShard-600B'='24.1'" in rendered
    record["rows"][1][2]["bbox"] = None
    assert verified_table_row_relations(record) == []


def test_visual_subrows_require_aligned_original_pdf_text_baselines():
    def line(text, y):
        return {"text": text, "bbox": [0.0, y - 1.0, 10.0, y], "baseline_y": y}
    def cell(text, box, lines):
        return {"bbox": box, "source_textbox_raw_text": text,
            "source_textbox_lines": lines, "parsed_table_raw_text": None,
            "pdf_extractor_raw_text": text}
    record = {"authenticated_document": True, "document_id": "paper",
        "source_sha256": "abc", "actual_pdf_sha256": "abc",
        "table_id": "paper:pdf9:table0", "physical_page": 9,
        "rows": [[cell("SLO", [0,0,10,5], [line("SLO", 4)]),
                   cell("Instance", [10,0,20,5], [line("Instance", 4)]),
                   cell("Cost", [20,0,30,5], [line("Cost", 4)])],
                 [cell("400 TPS", [0,5,10,30], [line("400 TPS", 18)]),
                   cell("a\nb\nc", [10,5,20,30], [line("a", 10),line("b",18),line("c",26)]),
                   cell("1\n2\n3", [20,5,30,30], [line("1",10.5),line("2",18.5),line("3",26.5)])]]}
    records = verified_table_visual_subrows(record)
    assert len(records) == 3
    rendered = render_verified_visual_subrow(records[2])
    assert "scope_label='400 TPS'" in rendered
    assert "'Instance'='c'" in rendered and "'Cost'='3'" in rendered
    grouped = render_verified_visual_subrow_group(records)
    assert "aligned_subrows=3" in grouped
    assert "'Instance'='a'" in grouped and "'Instance'='c'" in grouped
    with pytest.raises(ValueError):
        render_verified_visual_subrow_group(records[:2])
    record["rows"][1][2]["source_textbox_lines"][1]["baseline_y"] += 5
    assert verified_table_visual_subrows(record) == []


def _real_parsed_docs(root):
    path = root / "data/processed/parsed_documents.jsonl"
    return {record["doc_id"]: record for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip() for record in [json.loads(line)]}


def test_source_backed_patterson_cells_are_preserved_as_partial_row():
    root = Path(__file__).resolve().parents[1]
    parsed = _real_parsed_docs(root)["patterson2021"]
    records = table_records(parsed, root / "data/papers/patterson2021.pdf", physical_pages={6})
    record = next(x for x in records if x["table_id"] == "patterson2021:pdf6:table0")
    assert record["actual_pdf_sha256"] == record["source_sha256"]
    assert table_structure_status(record) == "AMBIGUOUS_BINDING"
    rows = verified_table_row_relations(record)
    energy = next(row for row in rows if row["row"] == 16)
    model_values = {cell["header"].replace("\n", " ").strip(): cell["value"].strip()
                    for cell in energy["cells"]}
    assert model_values["GPT-3"] == "1,287"
    gshard = next(cell for cell in energy["cells"] if "Gshard" in cell["header"] and "600B" in cell["header"])
    assert gshard["value"].strip() == "24.1"


def test_source_backed_kim_lines_recover_aligned_subrows_without_label_upgrade():
    root = Path(__file__).resolve().parents[1]
    parsed = _real_parsed_docs(root)["kim2025"]
    records = table_records(parsed, root / "data/papers/kim2025.pdf", physical_pages={9})
    record = next(x for x in records if x["table_id"] == "kim2025:pdf9:table1")
    assert record["actual_pdf_sha256"] == record["source_sha256"]
    assert record["parsed_grid_match"].startswith("no exact cardinality")
    assert table_structure_status(record) == "PARTIAL_STRUCTURE"
    subrows = verified_table_visual_subrows(record)
    rows_400 = [item for item in subrows if item["scope_label"] == "400 TPS"]
    max_perf = next(item for item in rows_400
        if any(cell["header"] == "Evaluated Policies" and "Max-Performance" in cell["value"]
               for cell in item["cells"]))
    cells = {cell["header"]: cell["value"] for cell in max_perf["cells"]}
    assert cells["Selected Instances"] == "g6e.xlarge"
    assert cells["TPS(avg.)"] == "1506.54"
    assert cells["Total Cost($)"] == "2.699"
