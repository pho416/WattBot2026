"""Stage 10B.2 focused tests: geometry-based figure regions, clipped-region
abstention, and word-box splitting of merged category labels. Synthetic vector
PDFs (generator parameters are the oracle) plus seen-case regressions."""
import hashlib
import json
from pathlib import Path
import sys

import fitz
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_figure_vector_extractor import BLUE, GREEN, RED, draw_chart, sha, totals  # noqa: E402

from wattbot.contracts import ContractError
from wattbot.figure_vector_extractor import _split_label, extract_bar_charts, figure_regions

ROOT = Path(__file__).resolve().parents[1]


def save(doc, path):
    doc.save(path)
    return path


def categories(result):
    return sorted(c["category"] for p in result["panels"] for c in p.get("categories", []))


def test_single_column_figure_spanning_midline(tmp_path):
    doc = fitz.open()
    page = doc.new_page(width=612, height=400)
    cats = [(str(y), [[(v, BLUE), (1.0, RED)]]) for y, v in ((2005, 3.0), (2013, 2.5), (2020, 2.2), (2024, 1.9))]
    draw_chart(page, ticks=[0, 1, 2, 3, 4, 5], categories=cats, origin=(200, 40), size=(220, 160),
               legend=[("Lakes", BLUE), ("Canals", RED)], caption=False)
    # Narrow caption centred just left of the midline (the Stage 10B.1 failure shape).
    page.insert_text((180, 265), "Figure 6: Statistics of a single-column chart.", fontsize=9)
    path = save(doc, tmp_path / "single.pdf")
    regions = figure_regions(page)
    region = next(r["region"] for r in regions if r["label"] == "Figure 6")
    assert region[0] < 200 and region[2] > 420  # not clipped at x = 306
    result = extract_bar_charts(path, sha(path), 1, region)
    assert categories(result) == ["2005", "2013", "2020", "2024"]
    got = totals(result["panels"][0])
    assert abs(got[("2024", None)][0] - 2.9) <= got[("2024", None)][1]


def test_clipped_region_abstains_instead_of_partial_verified(tmp_path):
    doc = fitz.open()
    page = doc.new_page(width=612, height=400)
    cats = [(str(y), [[(v, BLUE)]]) for y, v in ((2005, 3.0), (2013, 2.5), (2020, 2.2), (2024, 1.9))]
    draw_chart(page, ticks=[0, 1, 2, 3, 4, 5], categories=cats, origin=(200, 40), size=(220, 160))
    path = save(doc, tmp_path / "clip.pdf")
    half = (0, 0, 306, 260)  # Stage 10B.1-style half-page region
    result = extract_bar_charts(path, sha(path), 1, half)
    assert result["status"] == "INCOMPLETE"
    assert [p["reason"] for p in result["panels"]] == ["region_clipped"]
    full = extract_bar_charts(path, sha(path), 1)
    assert full["status"] == "VERIFIED"


def test_two_column_page_with_two_independent_figures(tmp_path):
    doc = fitz.open()
    page = doc.new_page(width=612, height=400)
    draw_chart(page, ticks=[0, 1, 2], categories=[("L1", [[(1.5, RED)]]), ("L2", [[(0.5, RED)]])],
               origin=(70, 40), size=(200, 150), caption=False)
    draw_chart(page, ticks=[0, 100, 200], categories=[("R1", [[(150, BLUE)]]), ("R2", [[(30, BLUE)]])],
               origin=(370, 40), size=(200, 150), caption=False)
    page.insert_text((60, 255), "Figure 1: Left chart.", fontsize=9)
    # Different baseline: PyMuPDF merges same-baseline text into one block
    # (known limitation, reported), which would hide the second caption.
    page.insert_text((360, 270), "Figure 2: Right chart.", fontsize=9)
    path = save(doc, tmp_path / "two_col.pdf")
    regs = {r["label"]: r["region"] for r in figure_regions(page)}
    left = extract_bar_charts(path, sha(path), 1, regs["Figure 1"])
    right = extract_bar_charts(path, sha(path), 1, regs["Figure 2"])
    assert categories(left) == ["L1", "L2"] and categories(right) == ["R1", "R2"]
    assert all(p["status"] == "VERIFIED" for p in left["panels"] + right["panels"])
    runs = {json.dumps([figure_regions(page), extract_bar_charts(path, sha(path), 1, regs["Figure 2"])],
                       sort_keys=True, default=str) for _ in range(3)}
    assert len(runs) == 1  # deterministic repeated execution


def test_merged_adjacent_labels_are_split_at_bar_aligned_gap(tmp_path):
    """Two category labels written as ONE PDF text line, each word centred on its bar."""
    doc = fitz.open()
    page = doc.new_page(width=400, height=260)
    info = draw_chart(page, ticks=[0, 1, 2, 3, 4], categories=[("x", [[(2.0, BLUE)]]), ("y", [[(3.0, BLUE)]])],
                      category_labels=False)
    centers = [info["left"] + info["pitch"] * (i + 1) for i in range(2)]
    a, b = "Sparse(b=10)", "Sparse(b=32)"
    wa, wb = (fitz.get_text_length(t, fontname="helv", fontsize=6) for t in (a, b))
    space = fitz.get_text_length(" ", fontname="helv", fontsize=6)
    start = centers[0] - wa / 2
    pad = " " * round((centers[1] - wb / 2 - (start + wa)) / space)
    page.insert_text((start, info["bottom"] + 7), a + pad + b, fontsize=6)
    path = save(doc, tmp_path / "merged.pdf")
    lines = ["".join(sp["text"] for sp in ln["spans"]) for blk in fitz.open(path)[0].get_text("dict")["blocks"]
             for ln in blk.get("lines", [])]
    assert any(a in t and b in t for t in lines)  # really one PDF text line
    result = extract_bar_charts(path, sha(path), 1)
    assert categories(result) == [a, b]
    got = totals(result["panels"][0])
    assert abs(got[(b, None)][0] - 3.0) <= got[(b, None)][1]


def test_multi_word_label_under_one_bar_is_not_split():
    line = {"text": "Kansas City", "bbox": (100, 10, 135, 16), "dir": (1.0, 0.0), "size": 6.0,
            "words": [(100, 10, 117, 16, "Kansas"), (118.6, 10, 135, 16, "City")]}
    segments = _split_label(line, [117.5, 180.0])
    assert [s["texts"] for s in segments] == [["Kansas City"]]


def test_ambiguous_merged_line_abstains():
    # Two equal candidate gaps between the two centres: no dominant split.
    line = {"text": "Alpha Beta Gamma", "bbox": (90, 10, 170, 16), "dir": (1.0, 0.0), "size": 6.0,
            "words": [(90, 10, 110, 16, "Alpha"), (120, 10, 140, 16, "Beta"), (150, 10, 170, 16, "Gamma")]}
    assert _split_label(line, [100.0, 160.0]) is None


def test_label_midway_between_groups_abstains(tmp_path):
    doc = fitz.open()
    page = doc.new_page(width=400, height=260)
    info = draw_chart(page, ticks=[0, 1, 2], categories=[("A", [[(1.0, RED)]]), ("B", [[(1.5, GREEN)]])],
                      category_labels=False)
    c1, c2 = info["left"] + info["pitch"], info["left"] + 2 * info["pitch"]
    for text, cx in (("A", c1), ("Mid", (c1 + c2) / 2), ("B", c2)):  # "Mid" is equidistant
        w = fitz.get_text_length(text, fontname="helv", fontsize=6)
        page.insert_text((cx - w / 2, info["bottom"] + 7), text, fontsize=6)
    path = save(doc, tmp_path / "mid.pdf")
    result = extract_bar_charts(path, sha(path), 1)
    assert result["status"] == "INCOMPLETE" and "category_assignment_ambiguous" in result["reason"]


def test_source_hash_enforced_with_region(tmp_path):
    doc = fitz.open()
    page = doc.new_page(width=400, height=260)
    draw_chart(page, ticks=[0, 1, 2], categories=[("A", [[(1.0, RED)]])])
    path = save(doc, tmp_path / "h.pdf")
    with pytest.raises(ContractError, match="hash"):
        extract_bar_charts(path, "0" * 64, 1, (0, 0, 400, 260))


XIA = ROOT / "data/papers/xia2024.pdf"
OLD = ROOT / "outputs/research/stage10b1_vector_generalization/EXTRACTION_RESULTS.jsonl"


@pytest.mark.skipif(not (XIA.is_file() and OLD.is_file()), reason="corpus PDF / Stage 10B.1 results absent")
def test_xia_fig5_values_identical_to_stage10b1():
    """q565 / Fig. 5 numerical regression: every measured value unchanged vs Stage 10B.1."""
    manifest = json.loads((ROOT / "data/processed/parse_manifest.json").read_text(encoding="utf-8-sig"))
    source = next(d for d in manifest["documents"] if d["doc_id"] == "xia2024")["source_sha256"]
    region = next(r["region"] for r in figure_regions(fitz.open(XIA)[4]) if r["label"] == "Fig. 5")
    new = extract_bar_charts(XIA, source, 5, region)
    old = next(json.loads(l) for l in OLD.read_text(encoding="utf-8").splitlines()
               if l.strip() and json.loads(l)["chart_id"] == "xia2024:Fig. 5")["extraction"]

    def values(ex):
        return [(p["panel_title"], c["category"], col["total"], col["uncertainty"],
                 [(s["legend"], s["value"]) for s in col["segments"]])
                for p in ex["panels"] for c in p["categories"] for col in c["columns"]]
    assert values(new) == values(old)
    q565 = next(v for v in values(new) if v[0] == "Mixtral" and v[1] == "Sparse(bsz=1)")
    assert abs(q565[2] - 1.97018) <= q565[3]  # author value, applied after extraction only
