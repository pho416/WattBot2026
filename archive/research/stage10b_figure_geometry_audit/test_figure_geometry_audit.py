"""Focused deterministic test suite for Stage 10B Figure Geometry Feasibility Audit."""
import csv
import json
import hashlib
from pathlib import Path
import pytest
import fitz

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024*1024), b""):
            h.update(chunk)
    return h.hexdigest()

def test_xia2024_pdf_hash_and_page_count():
    pdf_path = ROOT / "data/papers/xia2024.pdf"
    assert pdf_path.exists(), "xia2024.pdf must exist in corpus"
    expected_hash = "5355078fa0bf3c8c6d112915c4672bba7d85fc6554d597de8de723369b8adf99"
    actual_hash = sha256_file(pdf_path)
    assert actual_hash == expected_hash, f"Hash mismatch: {actual_hash} != {expected_hash}"
    doc = fitz.open(pdf_path)
    assert len(doc) == 14, f"Expected 14 pages in xia2024.pdf, got {len(doc)}"

def test_figure5_vector_extraction_q565():
    csv_path = HERE / "VECTOR_GEOMETRY_MEASUREMENTS.csv"
    assert csv_path.exists()
    with open(csv_path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    
    # Target: Mixtral Sparse(bsz=1) TOTAL_STACK
    target = next((r for r in rows if r["panel"] == "Mixtral (upper)" and r["category"] == "Sparse(bsz=1)" and r["element_type"] == "total_bar"), None)
    assert target is not None, "Sparse(bsz=1) total_bar record must exist"
    
    measured_val = float(target["measured_value"])
    author_val = float(target["author_ground_truth"])
    
    # Must match author ground truth within 0.0001 s
    assert abs(measured_val - author_val) < 0.0001, f"Measured {measured_val} differs from author {author_val}"
    # Must fall strictly within benchmark gold evaluation interval [1.85, 2.10]
    assert 1.85 <= measured_val <= 2.10, f"Measured value {measured_val} outside benchmark interval [1.85, 2.10]"

def test_figure5_stacked_layer_decomposition():
    csv_path = HERE / "VECTOR_GEOMETRY_MEASUREMENTS.csv"
    with open(csv_path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    
    # Check that for all 10 categories (5 Mixtral + 5 BlackMamba), sum of components equals total_bar
    panels = ["Mixtral (upper)", "BlackMamba (lower)"]
    for panel in panels:
        cats = set(r["category"] for r in rows if r["panel"] == panel)
        for cat in cats:
            total_row = next(r for r in rows if r["panel"] == panel and r["category"] == cat and r["element_type"] == "total_bar")
            comp_rows = [r for r in rows if r["panel"] == panel and r["category"] == cat and r["element_type"] == "stacked_component"]
            
            total_val = float(total_row["measured_value"])
            comp_sum = sum(float(r["measured_value"]) for r in comp_rows)
            assert abs(total_val - comp_sum) < 0.0002, f"Panel {panel} Cat {cat}: total {total_val} != comp sum {comp_sum}"

def test_cross_figure_controls_abstention():
    csv_path = HERE / "CROSS_FIGURE_CONTROLS.csv"
    assert csv_path.exists()
    with open(csv_path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 6
    
    # Supported charts must be COMPLETED
    supported = [r for r in rows if r["control_class"].startswith("PRIMARY") or r["control_class"].startswith("COMPARABLE")]
    assert len(supported) == 3
    for r in supported:
        assert r["abstention_or_completion"] == "COMPLETED"
        assert r["extraction_status"] == "EXACT_VECTOR_SUCCESS"
    
    # Negative/ambiguous controls must safely abstain
    controls = [r for r in rows if r["control_class"].startswith("NEGATIVE") or r["control_class"].startswith("AMBIGUOUS")]
    assert len(controls) == 3
    for r in controls:
        assert r["abstention_or_completion"].startswith("INCOMPLETE")
        assert r["extraction_status"] == "SAFE_FAIL_CLOSED_ABSTENTION"
        assert r["measured_key_value"] == "NONE"

def test_raster_validation_file():
    csv_path = HERE / "RASTER_VALIDATION.csv"
    assert csv_path.exists()
    with open(csv_path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 4 # 150, 300, 600, 1200 DPI
    for r in rows:
        assert float(r["calibrated_raster_value"]) > 1.85
        assert float(r["calibrated_raster_value"]) < 2.10

def test_deliverable_artifacts_exist_and_nonempty():
    required_files = [
        "FIGURE_RECOVERY_REPORT.md",
        "VECTOR_GEOMETRY_MEASUREMENTS.csv",
        "RASTER_VALIDATION.csv",
        "AUTHOR_DATA_AVAILABILITY.md",
        "CROSS_FIGURE_CONTROLS.csv",
        "PROVENANCE_AND_UNCERTAINTY.md",
        "PIPELINE_INTEGRATION_FEASIBILITY.md",
    ]
    for fname in required_files:
        p = HERE / fname
        assert p.exists(), f"Missing deliverable: {fname}"
        assert p.stat().st_size > 100, f"Deliverable too small or empty: {fname}"
