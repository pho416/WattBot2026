"""Verify frozen source identities and prepare label-free inference requests."""
from __future__ import annotations

from collections import Counter
from hashlib import file_digest
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STAGE13 = ROOT / "outputs/research/stage13_table_raster_research/stage13_20261124"
HERE = Path(__file__).resolve().parent
DEFAULT_RUN = ROOT / "outputs/research/stage14_raster_visual_understanding/stage14_20261125"
RAW_FILES = {
    "R1": "R1_QWEN_RAW_PREDICTIONS.jsonl",
    "R2": "R2_CHARTVERSE_RAW_PREDICTIONS.jsonl",
    "R3": "R3_PP_CHART2TABLE_RAW_PREDICTIONS.jsonl",
}


def read(path):
    return json.loads(path.read_bytes())


def write(path, value):
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temp.replace(path)


def sha(path):
    with path.open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


def audit(out):
    classification = read(STAGE13 / "RASTER_CLASSIFICATION_SET.json")["items"]
    benchmark = read(STAGE13 / "RASTER_BENCHMARK_MANIFEST.json")["figures"]
    inventory = read(STAGE13 / "RASTER_INVENTORY.json")
    q511 = read(STAGE13 / "Q511_FIGURE_TRACE.json")["figure"]
    selection = read(STAGE13 / "figures/benchmark/_selection.json")
    sample = read(STAGE13 / "figures/cls/_sample.json")
    pdf_hashes = {}
    rows = []
    for figure, label in classification.items():
        image = STAGE13 / label["file"]
        if figure == "q511":
            identity = {
                "doc": q511["document"], "page": q511["page"], "xref": q511["xref"],
                "px": q511["pixels"], "bbox": q511["bbox_pt"], "image_sha256": q511["sha256"],
            }
        else:
            identity = (selection if figure in benchmark else sample["items"])[figure]
        document = identity["doc"]
        if document not in pdf_hashes:
            pdf_hash = sha(ROOT / "data/papers" / f"{document}.pdf")
            canonical = read(ROOT / "data/processed/documents" / f"{document}.json")["source_sha256"]
            if pdf_hash != canonical:
                raise ValueError(f"PDF differs from canonical parsed record: {document}")
            pdf_hashes[document] = pdf_hash
        image_hash = sha(image)
        if image_hash != label["image_sha256"] or image_hash != identity["image_sha256"]:
            raise ValueError(f"Frozen image hash mismatch: {figure}")
        if pdf_hashes[document] != identity.get("pdf_sha256", pdf_hashes[document]):
            raise ValueError(f"Frozen PDF hash mismatch: {figure}")
        inventory_matches = [entry for entry in inventory if
                             (entry["doc"], entry["page"], entry["xref"]) ==
                             (document, identity["page"], identity["xref"])]
        if len(inventory_matches) != 1 or inventory_matches[0]["px"] != identity["px"]:
            raise ValueError(f"Missing or inconsistent inventory identity: {figure}")
        rows.append({
            "figure_id": figure, "is_extraction_benchmark": figure in benchmark,
            "relative_image": str(image.relative_to(ROOT)), "image_sha256": image_hash,
            "document_id": document, "source_pdf_sha256": pdf_hashes[document],
            "physical_page": identity["page"], "xref": identity["xref"],
            "image_px": identity["px"], "bounding_box_pt": identity["bbox"],
        })
    out.mkdir(parents=True, exist_ok=True)
    write(out / "AUTHENTICATED_INPUTS.json", rows)
    write(out / "MODEL_REVISION_PINS.json", read(HERE / "models.json"))
    write(out / "EVALUATION_PROTOCOL.json", read(HERE / "protocol.json"))
    artifacts = [
        "RASTER_BENCHMARK_MANIFEST.json", "RASTER_CLASSIFICATION_SET.json", "RASTER_INVENTORY.json",
        "RASTER_EVALUATION.json", "RASTER_EXTRACTION_RESULTS.jsonl", "RASTER_METHOD_COMPARISON.md",
        "RASTER_RESOURCE_FEASIBILITY.md", "RASTER_VLM_EVALUATION.json", "RASTER_VLM_RESULTS.jsonl",
        "Q511_FIGURE_TRACE.json", "figures/benchmark/_selection.json", "figures/cls/_sample.json",
    ]
    write(out / "STAGE13_AUDIT.json", {
        "inventory_count": len(inventory), "sample_pool": sample["pool"], "sample_seed": sample["seed"],
        "classification_counts": dict(Counter(item["class"] for item in classification.values())),
        "benchmark_count": len(benchmark), "verified_images": len(rows), "verified_pdf_count": len(pdf_hashes),
        "source_artifact_hashes": {name: sha(STAGE13 / name) for name in artifacts},
        "development_exposed": True,
    })


if __name__ == "__main__":
    audit(DEFAULT_RUN)
