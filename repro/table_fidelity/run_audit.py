"""Reproduce the local table-fidelity audit without provider calls."""
from __future__ import annotations

import csv
from decimal import Decimal, InvalidOperation
import copy
import hashlib
import json
import os
import re
import sys
from types import SimpleNamespace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "repro/stage8d"))
import run_evidence_quality as source_tools
from wattbot.common import file_hash
from wattbot.stage8d_sources import table_records
from wattbot.structure_aware import (
    build_evidence_groups,
    render_verified_table_cell_relation,
    render_verified_table_row_relation,
    render_verified_visual_subrow_group,
    select_groups,
    table_structure_status,
    verified_table_cell_relations,
    verified_table_row_relations,
    verified_table_visual_subrows,
)

V19 = ROOT / "outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v19"
OUT = ROOT / "outputs/research/table_fidelity_audit"
REVIEW = OUT / "source_review"

# These are source-page-reviewed relationships. q389 is intentionally left
# UNKNOWN at row/value binding because the detected cells aggregate subrows.
ANNOTATIONS = {
    "dodge2022:pdf7:table0": {
        "classification": "INDEPENDENT_CONTROL",
        "requirements": [{"status": "VERIFIED", "entity": "BERT finetune",
            "metric": "energy consumption", "value": "3.1", "unit": "kWh",
            "scope": "reported fine-tuning run", "row": 3, "column": 1,
            "source_review": "rendered original PDF table; nested model/task headers read together",
            "binding_adapter_status": "NOT_EMITTED_EXACT_GRID_MISSING"}],
    },
    "dodge2022:pdf10:table0": {"classification": "INDEPENDENT_CONTROL",
        "requirements": [{"status": "UNKNOWN", "reason": "table is visually readable, but no independently frozen cell annotation was made for this region"}]},
    "iea2025:pdf76:table0": {"classification": "INDEPENDENT_CONTROL",
        "requirements": [{"status": "UNKNOWN", "reason": "dense multi-column table; no single independently annotated relation frozen"}]},
    "iea2025:pdf79:table0": {"classification": "INDEPENDENT_CONTROL",
        "requirements": [{"status": "UNKNOWN", "reason": "multi-level emissions table; exact scope relation not frozen"}]},
    "iea2025:pdf240:table0": {
        "classification": "INDEPENDENT_CONTROL",
        "requirements": [{"status": "VERIFIED", "entity": "Global", "metric": "PUE (2023)",
            "value": "1.43", "unit": "PUE ratio", "scope": "global row, year 2023",
            "row": 7, "column": 1, "source_review": "rendered original PDF; simple 8-row by 3-column grid"}],
    },
    "iea2025:pdf241:table0": {"classification": "INDEPENDENT_CONTROL",
        "requirements": [{"status": "UNKNOWN", "reason": "wide policy matrix with merged/blank cells; specific relation not frozen"}]},
    "iea2025:pdf136:table0": {"classification": "INDEPENDENT_CONTROL",
        "requirements": [{"status": "UNKNOWN", "reason": "categorical table; no relation-level annotation frozen"}]},
    "kim2025:pdf9:table0": {
        "classification": "Q389_DIAGNOSTIC",
        "requirements": [{"status": "UNKNOWN", "entity": "Kim 2025 table V", "metric": "throughput/cost by serving configuration",
            "reason": "source text is readable but detector cells combine three vertically stacked policy subrows; per-policy binding is unresolved"}],
    },
    "kim2025:pdf9:table1": {
        "classification": "Q389_DIAGNOSTIC",
        "requirements": [{"status": "UNKNOWN", "entity": "Kim 2025 table VI", "metric": "throughput/cost by serving configuration",
            "reason": "source text is readable but detector cells combine three vertically stacked policy subrows; per-policy binding is unresolved"}],
    },
    "luccioni2024:pdf4:table0": {"classification": "INDEPENDENT_CONTROL",
        "requirements": [{"status": "UNKNOWN", "reason": "extraction conflict prevents safe independent relation annotation"}]},
    "luccioni2024:pdf6:table0": {"classification": "INDEPENDENT_CONTROL",
        "requirements": [{"status": "UNKNOWN", "reason": "no independently frozen relation annotation"}]},
    "luccioni2024:pdf10:table0": {"classification": "INDEPENDENT_CONTROL",
        "requirements": [{"status": "UNKNOWN", "reason": "no independently frozen relation annotation"}]},
    "luccioni2024:pdf11:table0": {"classification": "INDEPENDENT_CONTROL",
        "requirements": [{"status": "UNKNOWN", "reason": "no independently frozen relation annotation"}]},
    "luccioni2024:pdf12:table0": {"classification": "INDEPENDENT_CONTROL",
        "requirements": [{"status": "UNKNOWN", "reason": "no independently frozen relation annotation"}]},
    "luccioni2025c:pdf11:table0": {"classification": "INDEPENDENT_CONTROL",
        "requirements": [{"status": "UNKNOWN", "reason": "no independently frozen relation annotation"}]},
    "patterson2021:pdf5:table0": {"classification": "INDEPENDENT_CONTROL",
        "requirements": [{"status": "UNKNOWN", "reason": "source visually inspected; no relation label frozen"}]},
    "patterson2021:pdf6:table0": {
        "classification": "Q085_DIAGNOSTIC",
        "requirements": [
            {"status": "VERIFIED", "entity": "GPT-3", "metric": "Energy Consumption",
             "value": "1,287", "unit": "MWh", "scope": "row 16; energy consumption for the reported model",
             "row": 16, "column": 6, "source_review": "rendered original PDF and source cell boxes"},
            {"status": "VERIFIED", "entity": "GShard-600B", "metric": "Energy Consumption",
             "value": "24.1", "unit": "MWh", "scope": "row 16; energy consumption for the reported model",
             "row": 16, "column": 4, "source_review": "rendered original PDF and source cell boxes"},
        ],
    },
    "glc2025:pdf76:table0": {"classification": "INDEPENDENT_CONTROL",
        "requirements": [{"status": "UNKNOWN", "reason": "table was a Stage 8F candidate but was not part of the source-verified numeric annotation subset"}]},
    "glc2025:pdf77:table1": {"classification": "INDEPENDENT_CONTROL",
        "requirements": [{"status": "UNKNOWN", "reason": "table was a Stage 8F candidate but was not part of the source-verified numeric annotation subset"}]},
    "shehabi2024:pdf11:table0": {"classification": "INDEPENDENT_CONTROL",
        "requirements": [{"status": "UNKNOWN", "reason": "table was a Stage 8F candidate but was not part of the source-verified numeric annotation subset"}]},
}


def sha_file(path: Path) -> str:
    return file_hash(path)


def write_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def numeric_cell(text):
    if not isinstance(text, str):
        return None
    cleaned = re.sub(r"<[^>]*>|\*", " ", text)
    match = re.search(r"(?<![\w.])[-+]?(?:(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?", cleaned)
    if not match:
        return None
    try:
        return Decimal(match.group(0).replace(",", ""))
    except InvalidOperation:
        return None


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    original_path = V19 / "TABLE_CELL_SIDECAR.jsonl"
    original = [json.loads(line) for line in original_path.read_text(encoding="utf-8").splitlines() if line]
    v7_status_path = ROOT / "outputs/research/stage8f_structure_aware/offline_run_20261121_v7/TABLE_STRUCTURE_STATUS.json"
    v7_status = json.loads(v7_status_path.read_text(encoding="utf-8"))["by_table_id"]
    parsed_docs = source_tools.extract_parsed_docs(ROOT / "data/processed/parsed_documents.jsonl")
    original_ids = {record["table_id"] for record in original}
    reconstructed_ids = sorted(set(v7_status) - original_ids)
    baseline_status_by_id = {table_id: table_structure_status(record) for table_id, record in
                             ((r["table_id"], r) for r in original)}
    for table_id in reconstructed_ids:
        match = re.fullmatch(r"([^:]+):pdf(\d+):table(\d+)", table_id)
        if not match:
            raise RuntimeError(f"Unexpected Stage 8F table ID: {table_id}")
        doc_id, page = match.group(1), int(match.group(2))
        pdf = ROOT / "data/papers" / f"{doc_id}.pdf"
        candidates = table_records(parsed_docs[doc_id], pdf, physical_pages={page})
        record = next((x for x in candidates if x["table_id"] == table_id), None)
        if record is None:
            raise RuntimeError(f"Cannot reconstruct missing Stage 8F table region {table_id}")
        baseline_status_by_id[table_id] = v7_status[table_id]
        # The new direct-text fields are supplemental. Remove them from this
        # reconstructed pre-repair record so its baseline exactly reflects the
        # old sidecar contract.
        for row in record["rows"]:
            for cell in row:
                cell.pop("source_textbox_raw_text", None)
                cell.pop("source_textbox_method", None)
                cell.pop("source_textbox_lines", None)
        original.append(record)
    if set(ANNOTATIONS) != {record["table_id"] for record in original}:
        raise RuntimeError("Annotation manifest does not exactly cover frozen source sidecar table IDs")

    # Freeze human/source annotations using original frozen source identities
    # before regenerating or comparing the repaired sidecar.
    benchmark = {"schema_version": 1,
        "selection": "All 20 table regions recorded by immutable Stage 8F v7 table status; 17 reuse the v19 authenticated sidecar and 3 are reconstructed from their pinned source PDFs using the pre-repair fields only. No question-answer labels used.",
        "diagnostics": ["q085/Patterson 2021 physical page 6", "q389/Kim 2025 physical page 9"],
        "source_sidecar": {"path": str(original_path.relative_to(ROOT)), "sha256": sha_file(original_path)},
        "stage8f_v7_table_status": {"path": str(v7_status_path.relative_to(ROOT)), "sha256": sha_file(v7_status_path)},
        "annotation_status_counts": {}, "tables": []}
    for table_index, record in enumerate(original, start=1):
        doc_id = record["document_id"]
        pdf = ROOT / "data/papers" / f"{doc_id}.pdf"
        actual = sha_file(pdf)
        if actual != record["source_sha256"] or actual != record["actual_pdf_sha256"]:
            raise RuntimeError(f"Source hash mismatch for {record['table_id']}")
        parsed = parsed_docs.get(doc_id)
        if not parsed or parsed.get("source_sha256") != actual:
            raise RuntimeError(f"Parsed-document source identity mismatch for {doc_id}")
        image_path = REVIEW / f"{table_index:02d}_{doc_id}_p{record['physical_page']}_table.png"
        if not image_path.is_file():
            import pymupdf
            with pymupdf.open(pdf) as source_pdf:
                page = source_pdf[record["physical_page"] - 1]
                crop = pymupdf.Rect(record["bbox"])
                page.get_pixmap(matrix=pymupdf.Matrix(2, 2), clip=crop, alpha=False).save(image_path)
        annotation = ANNOTATIONS[record["table_id"]]
        requirements = copy.deepcopy(annotation["requirements"])
        verified_requirements = [req for req in requirements if req.get("status") == "VERIFIED"]
        if verified_requirements:
            import pymupdf
            with pymupdf.open(pdf) as source_pdf:
                page = source_pdf[record["physical_page"] - 1]
                for req in verified_requirements:
                    row_index, column = req["row"], req["column"]
                    value_cell = record["rows"][row_index][column]
                    row_cell = record["rows"][row_index][0]
                    header_cell = record["rows"][0][column]
                    req["source_geometry"] = {
                        "row_label_cell_bbox": row_cell.get("bbox"),
                        "column_header_cell_bbox": header_cell.get("bbox"),
                        "value_cell_bbox": value_cell.get("bbox"),
                        "row_label_source_text": page.get_textbox(row_cell["bbox"]) if row_cell.get("bbox") else None,
                        "column_header_source_text": page.get_textbox(header_cell["bbox"]) if header_cell.get("bbox") else None,
                        "value_source_text": page.get_textbox(value_cell["bbox"]) if value_cell.get("bbox") else None,
                        "text_provenance": "independent PDF text layer constrained to original table cell geometry; annotation cross-checked against source_review image",
                    }
        benchmark["tables"].append({"table_id": record["table_id"],
            "document_id": doc_id, "source_sha256": actual,
            "physical_page": record["physical_page"], "table_bbox": record["bbox"],
            "caption": record.get("caption_raw_text"),
            "grid_shape": [len(record["rows"]), len(record["rows"][0]) if record["rows"] else 0],
            "missing_cell_bbox_count": sum(cell.get("bbox") is None for row in record["rows"] for cell in row),
            "source_review_image": f"source_review/{table_index:02d}_{doc_id}_p{record['physical_page']}_table.png",
            "classification": annotation["classification"],
            "requirements": requirements})
    statuses = {}
    for table in benchmark["tables"]:
        for req in table["requirements"]:
            status = req["status"]
            statuses[status] = statuses.get(status, 0) + 1
    benchmark["annotation_status_counts"] = statuses
    benchmark_path = OUT / "TABLE_BENCHMARK.json"
    write_json(benchmark_path, benchmark)
    benchmark_hash = sha_file(benchmark_path)

    repaired = []
    for record in original:
        doc_id, page = record["document_id"], record["physical_page"]
        parsed = parsed_docs[doc_id]
        pdf = ROOT / "data/papers" / f"{doc_id}.pdf"
        page_records = table_records(parsed, pdf, physical_pages={page})
        matching = [item for item in page_records if item["table_id"] == record["table_id"]]
        if len(matching) != 1:
            raise RuntimeError(f"Could not reconstruct exactly one source table: {record['table_id']}")
        fresh = matching[0]
        if fresh["source_sha256"] != record["source_sha256"]:
            raise RuntimeError(f"Regenerated sidecar source hash changed: {record['table_id']}")
        repaired.append(fresh)
    repaired_path = OUT / "REPAIRED_TABLE_SIDECAR.jsonl"
    repaired_path.write_text("".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in repaired), encoding="utf-8")
    if sha_file(benchmark_path) != benchmark_hash:
        raise RuntimeError("Frozen benchmark changed during comparison")

    old_by_id = {x["table_id"]: x for x in original}
    fresh_by_id = {x["table_id"]: x for x in repaired}
    annotation_by_id = {x["table_id"]: x for x in benchmark["tables"]}
    rows = []
    end_to_end = []
    for table_id, old in old_by_id.items():
        new = fresh_by_id[table_id]
        ann = annotation_by_id[table_id]
        old_status, new_status = baseline_status_by_id[table_id], table_structure_status(new)
        relations = verified_table_cell_relations(new)
        relation_keys = {(x["row"], x["column"]): x for x in relations}
        for req in ann["requirements"]:
            if req["status"] != "VERIFIED":
                rows.append({"table_id": table_id, "doc_id": old["document_id"],
                    "physical_page": old["physical_page"], "annotation_status": req["status"],
                    "metric": "UNKNOWN", "baseline_value_exact": "UNKNOWN",
                    "repaired_value_exact": "UNKNOWN", "baseline_binding": "UNKNOWN",
                    "repaired_binding": "UNKNOWN", "e2e_context": "UNKNOWN",
                    "baseline_table_status": old_status, "repaired_table_status": new_status})
                continue
            row_index, column = req.get("row"), req.get("column")
            old_cell = old["rows"][row_index][column]
            new_cell = new["rows"][row_index][column]
            old_source = old_cell.get("parsed_table_raw_text")
            old_detector = old_cell.get("pdf_extractor_raw_text")
            repaired_source = new_cell.get("source_textbox_raw_text")
            relation = relation_keys.get((row_index, column))
            exact = lambda value: value == req["value"] if isinstance(value, str) else False
            expected_numeric = numeric_cell(req["value"])
            rows.append({"table_id": table_id, "doc_id": old["document_id"],
                "physical_page": old["physical_page"], "annotation_status": "VERIFIED",
                "entity": req["entity"], "metric": req["metric"], "expected_value": req["value"],
                "unit": req.get("unit"), "row": row_index, "column": column,
                "baseline_detector_text": old_detector, "baseline_parsed_text": old_source,
                "repaired_source_text": repaired_source,
                "baseline_value_exact": exact(old_source),
                "baseline_detector_value_exact": exact(old_detector),
                "repaired_value_exact": exact(repaired_source),
                "baseline_detector_numeric_exact": numeric_cell(old_detector) == expected_numeric,
                "baseline_parsed_numeric_exact": numeric_cell(old_source) == expected_numeric,
                "repaired_source_numeric_exact": numeric_cell(repaired_source) == expected_numeric,
                "baseline_binding": "UNKNOWN" if old_status != "VERIFIED_STRUCTURED" else "TABLE_VERIFIED",
                "repaired_binding": "VERIFIED_CELL_RELATION" if relation else "NOT_EMITTED",
                "e2e_context": "PENDING_STAGE8F_REPLAY",
                "baseline_table_status": old_status, "repaired_table_status": new_status})
            if relation:
                end_to_end.append({"table_id": table_id, "document_id": old["document_id"],
                    "physical_page": old["physical_page"], "source_sha256": old["source_sha256"],
                    "row": row_index, "column": column,
                    "entity": req["entity"], "metric": req["metric"], "value": req["value"],
                    "emitted_text": render_verified_table_cell_relation(relation),
                    "integrity": "source PDF SHA-256 matches parsed manifest and sidecar",
                    "table_level_status_preserved": new_status,
                    "model_visible_context": "PENDING_STAGE8F_REPLAY"})

    # Frozen q085 prompt replay: exercise the authenticated table-cell adapter
    # against the exact archived native prompt without any model/provider call.
    q085_path = ROOT / "outputs/research/strong_native_kohaku/run_20261120T100507Z_a96987b5de/questions/q085.json"
    q085 = json.loads(q085_path.read_text(encoding="utf-8"))
    archived = q085["requests"]["control_answer"]
    messages = archived["request_messages"]
    from wattbot.common import digest
    if digest(messages) != archived["request_messages_sha256"]:
        raise RuntimeError("Frozen q085 baseline prompt hash mismatch")
    user_message = next((m for m in reversed(messages) if m.get("role") == "user"), None)
    if not user_message or "Return STRICT JSON" not in user_message.get("content", ""):
        raise RuntimeError("Frozen q085 native prompt schema boundary missing")
    q085_question = q085["question"]
    q085_candidates = []
    for record in repaired:
        for relation in verified_table_row_relations(record):
            snippet_id = f"{record['table_id']}:row:r{relation['row']}"
            q085_candidates.append(SimpleNamespace(node_id=snippet_id,
                text=render_verified_table_row_relation(relation),
                metadata={"document_id": record["document_id"],
                    "source_sha256": record["source_sha256"],
                    "source_origin": "authenticated source-cell relation"}))
    q085_groups = build_evidence_groups(q085_candidates)
    def candidate_messages(snippets):
        extra = "\n\nAuthenticated source-cell relations retrieved from the local table sidecar:\n" + "\n\n".join(s.text for s in snippets)
        updated = [dict(message) for message in messages]
        user = next(m for m in reversed(updated) if m.get("role") == "user")
        marker = "Return STRICT JSON"
        user["content"] = user["content"].replace(marker, extra + "\n\n" + marker, 1)
        return updated
    selected, selection_audit = select_groups(q085_groups, q085_question,
        strategy="independent", snippets_for_groups=lambda gs: [m for g in gs for m in g.members],
        request_bytes=lambda snippets: len(json.dumps(candidate_messages(snippets),
            ensure_ascii=False, separators=(",", ":")).encode("utf-8")),
        byte_budget=12_000, max_groups=4)
    selected_snippets = [m for group in selected for m in group.members]
    replay_messages = candidate_messages(selected_snippets)
    q085_replay = {"question_id": "q085", "question": q085_question,
        "historical_prompt_sha256": archived["request_messages_sha256"],
        "historical_request_id": archived.get("response_id"),
        "source_answer_labels_read": False, "provider_calls": 0,
        "selection_strategy": selection_audit["strategy"],
        "selected_relation_ids": [s.node_id for s in selected_snippets],
        "selected_relation_texts": [s.text for s in selected_snippets],
        "selection_audit": selection_audit,
        "replayed_prompt_sha256": digest(replay_messages),
        "system_prompt_unchanged": replay_messages[0] == messages[0],
        "answer_contract_suffix_unchanged": (
            next(m for m in reversed(replay_messages) if m.get("role") == "user")["content"].endswith(
                next(m for m in reversed(messages) if m.get("role") == "user")["content"].split("Return STRICT JSON", 1)[1])),
        "historical_baseline_immutable": True,
        "native_generation_performed": False}
    write_json(OUT / "Q085_PARTIAL_RELATION_PROMPT_REPLAY.json", q085_replay)
    end_to_end.append({"table_id": "patterson2021:pdf6:table0", "document_id": "patterson2021",
        "physical_page": 6, "source_sha256": next(r for r in repaired if r["table_id"] == "patterson2021:pdf6:table0")["source_sha256"],
        "question_id": "q085", "selected_relation_ids": q085_replay["selected_relation_ids"],
        "model_visible_context": bool(selected_snippets),
        "replayed_archived_prompt": True, "provider_call": False,
        "prompt_sha256": q085_replay["replayed_prompt_sha256"]})
    # q389 source-geometry diagnostic replay. Its benchmark requirement remains
    # UNKNOWN; this checks only whether aligned PDF line spans can be preserved
    # in the archived native prompt without a generation or label read.
    q389_table = fresh_by_id["kim2025:pdf9:table1"]
    visual_rows = verified_table_visual_subrows(q389_table)
    visual_groups = {}
    for relation in visual_rows:
        visual_groups.setdefault(relation["detector_row"], []).append(relation)
    visual_group_snippets = [SimpleNamespace(
        node_id=f"{q389_table['table_id']}:subrowgroup:r{detector_row}",
        text=render_verified_visual_subrow_group(members), metadata={
            "document_id": q389_table["document_id"], "source_sha256": q389_table["source_sha256"],
            "source_origin": "authenticated PDF text-line geometry"})
        for detector_row, members in visual_groups.items()]
    q389_path = ROOT / "outputs/research/strong_native_kohaku/run_20261120T100507Z_a96987b5de/questions/q389.json"
    q389 = json.loads(q389_path.read_text(encoding="utf-8"))
    q389_archived = q389["requests"]["control_answer"]
    q389_messages = q389_archived["request_messages"]
    if digest(q389_messages) != q389_archived["request_messages_sha256"]:
        raise RuntimeError("Frozen q389 baseline prompt hash mismatch")
    q389_selected, q389_selection = select_groups(build_evidence_groups(visual_group_snippets),
        q389["question"], strategy="independent",
        snippets_for_groups=lambda gs: [m for g in gs for m in g.members],
        request_bytes=lambda snippets: len(json.dumps(snippets, ensure_ascii=False,
            default=lambda value: value.text, separators=(",", ":")).encode("utf-8")),
        byte_budget=12_000)
    q389_snippets = [m for group in q389_selected for m in group.members]
    q389_updated_messages = [dict(message) for message in q389_messages]
    q389_user = next(m for m in reversed(q389_updated_messages) if m.get("role") == "user")
    q389_marker = "Return STRICT JSON"
    q389_extra = "\n\nAuthenticated PDF-aligned subrow group:\n" + "\n\n".join(
        snippet.text for snippet in q389_snippets)
    if q389_marker not in q389_user.get("content", ""):
        raise RuntimeError("Frozen q389 prompt output-contract boundary missing")
    q389_user["content"] = q389_user["content"].replace(q389_marker,
        q389_extra + "\n\n" + q389_marker, 1)
    q389_replay = {"question_id": "q389", "question": q389["question"],
        "historical_prompt_sha256": q389_archived["request_messages_sha256"],
        "replayed_prompt_sha256": digest(q389_updated_messages),
        "selected_subrow_group_ids": [m.node_id for m in q389_snippets],
        "selected_subrow_group_texts": [m.text for m in q389_snippets],
        "benchmark_relation_annotation": "UNKNOWN; this diagnostic replay does not upgrade the frozen benchmark",
        "system_prompt_unchanged": q389_updated_messages[0] == q389_messages[0],
        "provider_calls": 0, "native_generation": False, "answer_labels_read": False}
    write_json(OUT / "Q389_VISUAL_SUBROW_PROMPT_REPLAY.json", q389_replay)
    end_to_end.append({"table_id": q389_table["table_id"], "document_id": "kim2025",
        "physical_page": 9, "source_sha256": q389_table["source_sha256"],
        "question_id": "q389", "selected_relation_ids": q389_replay["selected_subrow_group_ids"],
        "model_visible_context": bool(q389_snippets), "replayed_archived_prompt": True,
        "provider_call": False, "prompt_sha256": q389_replay["replayed_prompt_sha256"],
        "limitation": "Diagnostic source fidelity only; q389 remains UNKNOWN in the frozen benchmark."})

    # Attach proof that the same row adapter actually traversed frozen Stage
    # 8F retrieval candidate selection and became visible in a serialized arm
    # context. Selected IDs and hashes are from the offline runner, not an LLM.
    replay_csv = OUT / "stage8f_final_replay_v4" / "OFFLINE_ABLATION_RESULTS.csv"
    replay_rows = []
    if replay_csv.is_file():
        with replay_csv.open(encoding="utf-8-sig", newline="") as f:
            replay_rows = list(csv.DictReader(f))
            for context in replay_rows:
                selected_ids = json.loads(context["selected_node_ids"])
                row_ids = [identifier for identifier in selected_ids if ":row:r" in identifier]
                if not row_ids:
                    continue
                provenance = json.loads(context["selected_member_provenance"])
                row_provenance = [item for item in provenance
                    if item.get("member_id") in row_ids]
                for item in row_provenance:
                    member_id = item.get("member_id", "")
                    if ":row:r" in member_id:
                        source_table_id = member_id.rsplit(":row:r", 1)[0]
                    elif ":subrowgroup:r" in member_id:
                        source_table_id = member_id.rsplit(":subrowgroup:r", 1)[0]
                    else:
                        source_table_id = item.get("source_table_id")
                    end_to_end.append({"question_id": context["question_id"],
                        "context_arm": context["arm"], "table_id": source_table_id,
                        "selected_relation_ids": [member_id],
                        "source_sha256": item.get("source_sha256"),
                        "model_visible_context": True,
                        "prompt_sha256": context["prompt_sha256"],
                        "context_sha256": context["context_sha256"],
                        "request_bytes": context["request_bytes"],
                        "source_provenance_origin": item.get("source_origin"),
                        "provider_call": False})
        q105_dense = next((item for item in replay_rows
            if item["question_id"] == "q105" and item["arm"] == "D_P"), None)
        if q105_dense:
            dense_ids = json.loads(q105_dense["selected_node_ids"])
            if "iea2025:pdf240:table0" in dense_ids:
                for row in rows:
                    if row.get("table_id") == "iea2025:pdf240:table0" and row.get("row") == 7 and row.get("column") == 1:
                        row["e2e_context"] = "PRESENT_IN_EXISTING_D_P_TABLE_PACKET; partial adapter relation itself was not separately selected"
                for item in end_to_end:
                    if item.get("table_id") == "iea2025:pdf240:table0" and item.get("row") == 7:
                        item.update({"question_id": "q105", "context_arm": "D_P",
                            "model_visible_context": True,
                            "prompt_sha256": q105_dense["prompt_sha256"],
                            "context_sha256": q105_dense["context_sha256"],
                            "request_bytes": q105_dense["request_bytes"],
                            "adapter_delta": "none; this relation was already in the retrieved Stage 8D table packet"})

    q085_visible = any("patterson2021:pdf6:table0:row:r16" == rid
        for rid in q085_replay["selected_relation_ids"])
    for row in rows:
        if row.get("table_id") == "patterson2021:pdf6:table0" and row.get("row") == 16:
            row["e2e_context"] = ("TRUE: q085 archived prompt replay includes complete source-bound row"
                if q085_visible else "FALSE: relevant q085 row was not selected")

    with (OUT / "PARSER_FIDELITY_BASELINE.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)
    with (OUT / "END_TO_END_VALIDATION.csv").open("w", newline="", encoding="utf-8") as f:
        fields = list(dict.fromkeys(key for item in end_to_end for key in item)) or [
            "table_id", "document_id", "model_visible_context"]
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader(); writer.writerows(end_to_end)

    stage8f_context_rows = sum(bool(item.get("context_arm")) and item.get("context_arm") != "D_P"
                               for item in end_to_end)
    existing_d_table_relations = sum(item.get("context_arm") == "D_P" for item in end_to_end)
    receipt = {"frozen_benchmark_sha256": benchmark_hash,
        "original_v19_table_sidecar_sha256": sha_file(original_path),
        "repaired_experiment_sidecar_sha256": sha_file(repaired_path),
        "table_records": len(repaired),
        "source_pdfs_hash_verified": len(repaired),
        "verified_relation_annotations": sum(r["annotation_status"] == "VERIFIED" for r in rows),
        "unknown_relation_annotations": sum(r["annotation_status"] == "UNKNOWN" for r in rows),
        "authenticated_partial_rows_available": sum(len(verified_table_row_relations(r)) for r in repaired),
        "authenticated_visual_subrows_available": sum(len(verified_table_visual_subrows(r)) for r in repaired),
        "q085_prompt_row_groups_visible": len(q085_replay["selected_relation_ids"]),
        "q389_prompt_subrow_groups_visible": len(q389_replay["selected_subrow_group_ids"]),
        "stage8f_model_visible_partial_rows": stage8f_context_rows,
        "existing_d_table_relation_contexts": existing_d_table_relations,
        "partial_relation_table_status_counts": {status: sum(table_structure_status(r) == status for r in repaired)
            for status in ("VERIFIED_STRUCTURED", "PARTIAL_STRUCTURE", "AMBIGUOUS_BINDING", "EXTRACTION_CONFLICT")},
        "provider_calls": 0, "index_rebuild": False, "canonical_candidate_changed": False}
    write_json(OUT / "AUDIT_RECEIPT.json", receipt)
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
