"""Stage 10B1 extraction over the frozen test set. Reads NO oracle/reference values.

Writes EXTRACTION_RESULTS.jsonl (raw extractor output per chart) and
CHART_VALUES.csv (rows generated mechanically from that output).
"""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import sys
import traceback

import fitz

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from wattbot.figure_vector_extractor import extract_bar_charts, figure_regions  # noqa: E402

OUT = ROOT / "outputs/research/stage10b1_vector_generalization"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest_hashes():
    manifest = json.loads((ROOT / "data/processed/parse_manifest.json").read_text(encoding="utf-8-sig"))
    return {d["doc_id"]: d["source_sha256"] for d in manifest["documents"] if d.get("status") == "ok"}


def run_one(chart_id, group, doc_id, page_no, region, region_source, hashes):
    pdf = ROOT / "data/papers" / f"{doc_id}.pdf"
    row = {"chart_id": chart_id, "group": group, "document_id": doc_id, "physical_page": page_no,
           "region_pt": list(region) if region else None, "region_source": region_source}
    try:
        row["extraction"] = extract_bar_charts(pdf, hashes[doc_id], page_no, region)
    except Exception as error:  # fail closed, keep the traceback
        row["extraction"] = {"status": "INCOMPLETE", "reason": "extractor_error", "panels": [],
                             "error": f"{type(error).__name__}: {error}", "traceback": traceback.format_exc()}
    return row


def regions_for(doc_id, page_no, label=None):
    with fitz.open(ROOT / "data/papers" / f"{doc_id}.pdf") as doc:
        regs = figure_regions(doc[page_no - 1])
    if label is None:
        return [(r["label"], r["region"]) for r in regs]
    return [(r["label"], r["region"]) for r in regs if r["label"] == label]


def main() -> int:
    target = OUT / "EXTRACTION_RESULTS.jsonl"
    if target.exists():
        raise SystemExit("Extraction results already exist; never overwrite")
    prereg = json.loads((OUT / "PREREGISTRATION.json").read_text(encoding="utf-8"))
    unseen = json.loads((OUT / "UNSEEN_SELECTION.json").read_text(encoding="utf-8"))
    hashes = manifest_hashes()
    rows = []
    for group in ("seen_regression", "named_held_out"):
        for item in prereg["test_set"][group]:
            label = item["figure"].replace("Figure", "Figure").strip()
            regs = regions_for(item["document_id"], item["physical_page"], label)
            if len(regs) != 1:
                rows.append({"chart_id": f"{item['document_id']}:{label}", "group": group,
                             "document_id": item["document_id"], "physical_page": item["physical_page"],
                             "extraction": {"status": "INCOMPLETE", "reason": f"caption_region_count={len(regs)}",
                                            "panels": []}})
                continue
            rows.append(run_one(f"{item['document_id']}:{label}", group, item["document_id"],
                                item["physical_page"], regs[0][1], "caption_region", hashes))
    for item in unseen["selected"]:
        regs = regions_for(item["document_id"], item["physical_page"])
        if not regs:
            rows.append(run_one(f"{item['document_id']}:p{item['physical_page']}", "unseen_corpus",
                                item["document_id"], item["physical_page"], None, "whole_page", hashes))
        for label, region in regs:
            rows.append(run_one(f"{item['document_id']}:p{item['physical_page']}:{label}", "unseen_corpus",
                                item["document_id"], item["physical_page"], region, "caption_region", hashes))
    rows.append(run_one("control:xia2024:p1:text_only", "negative_control", "xia2024", 1, None, "whole_page", hashes))
    with fitz.open(ROOT / "data/papers/xia2024.pdf") as doc:
        image_box = tuple(doc[4].get_image_info()[0]["bbox"])
    rows.append(run_one("control:xia2024:p5:raster_image", "negative_control", "xia2024", 5, image_box,
                        "embedded_image_bbox", hashes))
    for row in rows:
        row["extractor_sha256"] = sha(ROOT / "wattbot/figure_vector_extractor.py")
        row["repeat_identical"] = None
        if row.get("region_source"):
            again = run_one(row["chart_id"], row["group"], row["document_id"], row["physical_page"],
                            tuple(row["region_pt"]) if row["region_pt"] else None, row["region_source"], hashes)
            row["repeat_identical"] = (json.dumps(again["extraction"], sort_keys=True, default=str)
                                       == json.dumps(row["extraction"], sort_keys=True, default=str))
    with target.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
    with (OUT / "CHART_VALUES.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["chart_id", "group", "document_id", "source_sha256", "physical_page", "panel_index",
                         "panel_status", "panel_reason", "figure_label", "panel_title", "y_axis_title", "unit",
                         "layout", "anchor_kind", "category", "series", "measure", "x0_pt", "x1_pt", "y_top_pt",
                         "y_bottom_pt", "value", "uncertainty", "value_status", "notes"])
        for row in rows:
            ex = row["extraction"]
            if not ex.get("panels"):
                writer.writerow([row["chart_id"], row["group"], row["document_id"], ex.get("source_sha256"),
                                 row["physical_page"], "", ex["status"], ex.get("reason")] + [""] * 17)
            for i, p in enumerate(ex.get("panels", [])):
                common = [row["chart_id"], row["group"], row["document_id"], ex.get("source_sha256"),
                          row["physical_page"], i, p["status"], p.get("reason"), p.get("figure_label"),
                          p.get("panel_title"), p.get("y_axis_title"), p.get("unit"), p.get("layout"),
                          (p.get("axis") or {}).get("anchor_kind")]
                if not p.get("categories"):
                    writer.writerow(common + [""] * 11)
                for cat in p.get("categories", []):
                    for col in cat["columns"]:
                        writer.writerow(common + [cat["category"], col["series"], "total", col["x0_pt"], col["x1_pt"],
                                                  col["y_top_pt"], col["y_bottom_pt"], col["total"], col["uncertainty"],
                                                  col["status"], ";".join(col["notes"])])
                        for seg in col["segments"]:
                            writer.writerow(common + [cat["category"], col["series"], f"component:{seg['legend']}",
                                                      col["x0_pt"], col["x1_pt"], seg["y0_pt"], seg["y1_pt"],
                                                      seg["value"], seg["uncertainty"], seg["status"], seg["fill"]])
    summary = [(r["chart_id"], r["extraction"]["status"], r["extraction"].get("reason"),
                [(p["status"], p.get("reason"), p.get("figure_label"), p.get("panel_title"), p.get("unit"))
                 for p in r["extraction"].get("panels", [])], r["repeat_identical"]) for r in rows]
    for s in summary:
        print(json.dumps(s, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
