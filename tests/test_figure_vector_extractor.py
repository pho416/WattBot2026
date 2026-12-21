"""Stage 10B1: direct tests of the vector bar-chart extractor and figure sidecar.

Synthetic charts are drawn as real PDF vector objects with PyMuPDF; the generator
parameters are the test oracle. No provider, index, or label access.
"""
from dataclasses import replace
import hashlib
import json
from pathlib import Path

import fitz
import pytest

from wattbot.visual import figure_evidence as fe
from wattbot.evidence import c2_requests as c2
from wattbot.contracts import ContractError
from wattbot.visual.vector_figures import extract_bar_charts, figure_regions

ROOT = Path(__file__).resolve().parents[1]
RED, BLUE, GREEN, GRAY = (0.8, 0.1, 0.1), (0.1, 0.3, 0.8), (0.2, 0.6, 0.2), (0.5, 0.5, 0.5)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def draw_chart(page, *, ticks, categories, origin=(60, 30), size=(260, 140), bar_width=18.0,
               tick_marks=True, gridlines=False, rotate_labels=False, legend=(), axis_title="Time (s)",
               label_style=None, extra_labels=(), log=False, caption=True, category_labels=True):
    """Draw a vertical bar chart. categories: [(label, [column, ...])], column = [(value, fill), ...]
    with segment heights stacked upward from max(axis minimum, 0)."""
    import math
    left, top = origin
    right, bottom = left + size[0], top + size[1]
    f = math.log10 if log else (lambda v: v)
    vmin, vmax = f(min(ticks)), f(max(ticks))
    y_top_tick = top + 10
    y = lambda v: bottom - (f(v) - vmin) / (vmax - vmin) * (bottom - y_top_tick)
    page.draw_line((left, top), (left, bottom), color=(0, 0, 0), width=0.3)
    page.draw_line((right, top), (right, bottom), color=(0, 0, 0), width=0.3)
    page.draw_line((left, bottom), (right, bottom), color=(0, 0, 0), width=0.3)
    for t in ticks:
        ty = y(t)
        text = label_style(t) if label_style else f"{t:g}"
        width = fitz.get_text_length(text, fontname="helv", fontsize=6)
        page.insert_text((left - 4 - width, ty + 2.1), text, fontsize=6)
        if tick_marks:
            page.draw_line((left - 3, ty), (left, ty), color=(0, 0, 0), width=0.3)
        if gridlines:
            page.draw_line((left, ty), (right, ty), color=GRAY, width=0.3, dashes="[1 1] 0")
    page.insert_text((left - 22, (top + bottom) / 2 + 15), axis_title, fontsize=6, rotate=90)
    pitch = size[0] / (len(categories) + 1)
    for i, (label, columns) in enumerate(categories):
        cx = left + pitch * (i + 1)
        x0 = cx - bar_width * len(columns) / 2
        for col in columns:
            level = max(min(ticks), 0.0) if min(ticks) >= 0 else 0.0
            for value, fill in col:
                page.draw_rect(fitz.Rect(x0, y(level + value), x0 + bar_width, y(level)),
                               color=(0, 0, 0), fill=fill, width=0.2)
                level += value
            x0 += bar_width
        width = fitz.get_text_length(label, fontname="helv", fontsize=6)
        if not category_labels:
            continue
        if rotate_labels:
            page.insert_text((cx + 2, bottom + 2 + width), label, fontsize=6, rotate=90)
        else:
            page.insert_text((cx - width / 2, bottom + 7), label, fontsize=6)
    for text, x in extra_labels:
        page.insert_text((x, bottom + 7), text, fontsize=6)
    for j, (text, fill) in enumerate(legend):
        lx = left + 10 + 60 * j
        page.draw_rect(fitz.Rect(lx, top - 12, lx + 8, top - 8), color=(0, 0, 0), fill=fill, width=0.2)
        page.insert_text((lx + 10, top - 8.3), text, fontsize=5)
    if caption:
        page.insert_text((left, bottom + 30), "Figure 1: Synthetic chart.", fontsize=7)
    return {"y": y, "left": left, "bottom": bottom, "pitch": pitch}


def chart_pdf(tmp_path, name="c.pdf", **kw):
    doc = fitz.open()
    page = doc.new_page(width=400, height=260)
    draw_chart(page, **kw)
    path = tmp_path / name
    doc.save(path)
    return path


def panel_of(result, index=0):
    assert result["panels"], result
    return result["panels"][index]


def totals(panel):
    return {(c["category"], col["series"]): (col["total"], col["uncertainty"], col["status"])
            for c in panel["categories"] for col in c["columns"]}


@pytest.mark.parametrize("ticks, values, origin, bar_width", [
    ([0, 1, 2, 3, 4, 5], [2.05, 4.8, 1.97], (60, 30), 18.0),
    ([0, 500, 1000, 1500, 2000], [138.0, 1766.0, 950.0, 1999.0], (90, 50), 10.0),
    ([-1.0, -0.5, 0.0, 0.5, 1.0], [0.73, 0.12, 0.99], (70, 40), 25.0),
])
def test_simple_bars_scales_positions(tmp_path, ticks, values, origin, bar_width):
    cats = [(f"C{i}", [[(v, BLUE)]]) for i, v in enumerate(values)]
    path = chart_pdf(tmp_path, ticks=ticks, categories=cats, origin=origin, bar_width=bar_width)
    result = extract_bar_charts(path, sha(path), 1)
    panel = panel_of(result)
    assert panel["status"] == "VERIFIED" and panel["layout"] == "simple" and panel["unit"] == "s"
    assert panel["axis"]["anchor_kind"] == "tick_mark_or_gridline"
    got = totals(panel)
    for i, v in enumerate(values):
        total, u, status = got[(f"C{i}", None)]
        assert status == "VERIFIED" and abs(total - v) <= u and u < 0.01 * (max(ticks) - min(ticks))


def test_offset_axis_bars_measured_from_origin(tmp_path):
    # Bars drawn from the visible axis minimum (50) up to 72.5 and 88.0.
    path = chart_pdf(tmp_path, ticks=[50, 60, 70, 80, 90], categories=[("A", [[(22.5, RED)]]), ("B", [[(38.0, RED)]])])
    panel = panel_of(extract_bar_charts(path, sha(path), 1))
    got = totals(panel)
    assert all("axis_offset_baseline" in col["notes"] for c in panel["categories"] for col in c["columns"])
    assert abs(got[("A", None)][0] - 72.5) <= got[("A", None)][1]
    assert abs(got[("B", None)][0] - 88.0) <= got[("B", None)][1]


def test_stacked_components_and_legend(tmp_path):
    cats = [("Dense", [[(1.0, RED), (0.5, GREEN), (2.25, BLUE)]]), ("Sparse", [[(0.25, RED), (1.5, GREEN), (0.2, BLUE)]])]
    path = chart_pdf(tmp_path, ticks=[0, 1, 2, 3, 4, 5], categories=cats,
                     legend=[("Norm", RED), ("Attn", GREEN), ("MoE", BLUE)])
    panel = panel_of(extract_bar_charts(path, sha(path), 1))
    assert panel["layout"] == "stacked"
    dense = next(c for c in panel["categories"] if c["category"] == "Dense")["columns"][0]
    assert abs(dense["total"] - 3.75) <= dense["uncertainty"]
    assert [s["legend"] for s in dense["segments"]] == ["Norm", "Attn", "MoE"]
    for seg, want in zip(dense["segments"], (1.0, 0.5, 2.25)):
        assert seg["status"] == "VERIFIED" and abs(seg["value"] - want) <= seg["uncertainty"]


def test_grouped_bars_resolved_by_colour(tmp_path):
    cats = [("X", [[(0.6, RED)], [(0.3, BLUE)]]), ("Y", [[(0.4, RED)], [(0.9, BLUE)]])]
    path = chart_pdf(tmp_path, ticks=[0, 0.2, 0.4, 0.6, 0.8, 1.0], categories=cats, bar_width=14,
                     legend=[("Accuracy", RED), ("Energy", BLUE)])
    panel = panel_of(extract_bar_charts(path, sha(path), 1))
    got = totals(panel)
    assert panel["layout"] == "grouped" and panel["status"] == "VERIFIED"
    assert abs(got[("Y", "Energy")][0] - 0.9) <= got[("Y", "Energy")][1]
    assert abs(got[("X", "Accuracy")][0] - 0.6) <= got[("X", "Accuracy")][1]


def test_grouped_bars_with_non_colour_legend_fail_closed(tmp_path):
    cats = [("X", [[(0.6, RED)], [(0.3, BLUE)]]), ("Y", [[(0.4, GREEN)], [(0.9, (0.9, 0.6, 0.1))]])]
    path = chart_pdf(tmp_path, ticks=[0, 0.5, 1.0], categories=cats, bar_width=14,
                     legend=[("Accuracy", GRAY), ("Energy", (0.7, 0.7, 0.7))])
    panel = panel_of(extract_bar_charts(path, sha(path), 1))
    assert panel["status"] == "INCOMPLETE" and panel["reason"] == "series_unresolved"
    assert all(col["status"] == "INCOMPLETE" for c in panel["categories"] for col in c["columns"])
    assert fe.records_from_extraction("doc", {"panels": [panel], "source_sha256": "x", "physical_page": 1}) == []


@pytest.mark.parametrize("ticks, log, reason", [
    ([0, 5], False, "no_numeric_y_axis"),
    ([1, 10, 100, 1000], True, "log_axis_unsupported"),
])
def test_missing_ticks_and_log_axis_abstain(tmp_path, ticks, log, reason):
    path = chart_pdf(tmp_path, ticks=ticks, categories=[("A", [[(2, RED)]])], log=log)
    result = extract_bar_charts(path, sha(path), 1)
    assert result["status"] == "INCOMPLETE" and reason in result["reason"]


def test_ambiguous_nonlinear_axis_abstains(tmp_path):
    labels = {0: "0", 1: "1", 2: "3", 3: "4"}
    path = chart_pdf(tmp_path, ticks=[0, 1, 2, 3], categories=[("A", [[(1.5, RED)]])],
                     label_style=lambda t: labels[int(t)])
    result = extract_bar_charts(path, sha(path), 1)
    assert result["status"] == "INCOMPLETE" and "nonlinear_or_ambiguous_axis" in result["reason"]


def test_missing_tick_marks_use_gridlines_or_label_centres(tmp_path):
    cats = [("A", [[(2.3, RED)]]), ("B", [[(4.1, RED)]])]
    grid = chart_pdf(tmp_path, "g.pdf", ticks=[0, 1, 2, 3, 4, 5], categories=cats, tick_marks=False, gridlines=True)
    bare = chart_pdf(tmp_path, "b.pdf", ticks=[0, 1, 2, 3, 4, 5], categories=cats, tick_marks=False)
    pg = panel_of(extract_bar_charts(grid, sha(grid), 1))
    pb = panel_of(extract_bar_charts(bare, sha(bare), 1))
    assert pg["axis"]["anchor_kind"] == "tick_mark_or_gridline"
    assert pb["axis"]["anchor_kind"] == "tick_label_center"
    for panel in (pg, pb):
        got = totals(panel)
        assert abs(got[("A", None)][0] - 2.3) <= got[("A", None)][1]
    assert totals(pb)[("A", None)][1] > totals(pg)[("A", None)][1]


def test_rotated_category_labels(tmp_path):
    cats = [("Random", [[(0.5, RED)]]), ("Largest", [[(0.38, GREEN)]]), ("Smallest", [[(0.32, BLUE)]])]
    path = chart_pdf(tmp_path, ticks=[0, 0.2, 0.4, 0.6, 0.8, 1.0], categories=cats, rotate_labels=True)
    panel = panel_of(extract_bar_charts(path, sha(path), 1))
    got = totals(panel)
    assert set(c["category"] for c in panel["categories"]) == {"Random", "Largest", "Smallest"}
    assert abs(got[("Largest", None)][0] - 0.38) <= got[("Largest", None)][1]


def test_extra_label_makes_assignment_ambiguous(tmp_path):
    path = chart_pdf(tmp_path, ticks=[0, 1, 2], categories=[("A", [[(1.0, RED)]]), ("B", [[(1.5, RED)]])],
                     extra_labels=[("C", 190.0)])
    result = extract_bar_charts(path, sha(path), 1)
    assert result["status"] == "INCOMPLETE" and "category_assignment_ambiguous" in result["reason"]


def test_two_vertical_panels_are_separate(tmp_path):
    doc = fitz.open()
    page = doc.new_page(width=400, height=420)
    draw_chart(page, ticks=[0, 1, 2, 3], categories=[("A", [[(2.5, RED)]])], origin=(60, 30))
    draw_chart(page, ticks=[0, 100, 200], categories=[("A", [[(150, RED)]]), ("B", [[(50, RED)]])], origin=(60, 230))
    path = tmp_path / "two.pdf"
    doc.save(path)
    result = extract_bar_charts(path, sha(path), 1)
    assert [p["status"] for p in result["panels"]] == ["VERIFIED", "VERIFIED"]
    found = sorted(round(t[0]) for p in result["panels"] for t in totals(p).values())
    assert found == [2, 50, 150]


def test_raster_only_and_scatter_abstain(tmp_path):
    vector = chart_pdf(tmp_path, ticks=[0, 1, 2, 3], categories=[("A", [[(2.0, RED)]])])
    pix = fitz.open(vector)[0].get_pixmap(dpi=100)
    doc = fitz.open()
    doc.new_page(width=400, height=260).insert_image(fitz.Rect(0, 0, 400, 260), pixmap=pix)
    raster = tmp_path / "raster.pdf"
    doc.save(raster)
    result = extract_bar_charts(raster, sha(raster), 1)
    assert result["status"] == "INCOMPLETE" and result["reason"] == "raster_only"
    doc = fitz.open()
    page = doc.new_page(width=400, height=260)
    draw_chart(page, ticks=[0, 1, 2, 3], categories=[])
    for x, v in ((120, 1.0), (180, 2.2), (240, 0.4)):
        page.draw_circle((x, 170 - v * 40), 3, color=RED, fill=RED)
    scatter = tmp_path / "scatter.pdf"
    doc.save(scatter)
    result = extract_bar_charts(scatter, sha(scatter), 1)
    assert result["status"] == "INCOMPLETE" and "no_bars" in result["reason"]


def test_source_hash_and_page_are_enforced(tmp_path):
    path = chart_pdf(tmp_path, ticks=[0, 1, 2], categories=[("A", [[(1.0, RED)]])])
    with pytest.raises(ContractError, match="hash"):
        extract_bar_charts(path, "0" * 64, 1)
    with pytest.raises(ContractError, match="page"):
        extract_bar_charts(path, sha(path), 2)


def test_deterministic_repeated_execution(tmp_path):
    cats = [("Dense", [[(1.0, RED), (2.25, BLUE)]])]
    path = chart_pdf(tmp_path, ticks=[0, 1, 2, 3, 4], categories=cats, legend=[("N", RED), ("M", BLUE)])
    runs = [json.dumps(extract_bar_charts(path, sha(path), 1), sort_keys=True) for _ in range(3)]
    assert len(set(runs)) == 1


# ------------------------------------------------------------- sidecar

CONTRACT = "answer_value is the substantive supported answer."
MARKER = c2.ANSWER_CONTRACT_MARKER


def native_body(doc="paper"):
    user = (f"Answer.\nQuestion: What is the Dense time?\n\nContext:\n---\n[ref_id={doc}] Original evidence."
            '\n\nAdditional info: {"answer_unit": "s"}' + MARKER + "\n- answer_value\n\nJSON Answer:")
    return {"model": "m", "temperature": 0, "max_tokens": 4096, "reasoning": {"enabled": False},
            "provider": {"only": ["wafer"], "max_price": {"request": "0"}},
            "messages": [{"role": "system", "content": "Rules.\n\nTask serialization contract: " + CONTRACT},
                         {"role": "user", "content": user}]}


@pytest.fixture
def record(tmp_path):
    path = chart_pdf(tmp_path, ticks=[0, 1, 2, 3, 4, 5], categories=[("Dense", [[(1.0, RED), (2.25, BLUE)]])],
                     legend=[("Norm", RED), ("MoE", BLUE)])
    records = fe.records_from_extraction("paper", extract_bar_charts(path, sha(path), 1))
    assert len(records) == 1
    return records[0]


def test_sidecar_insertion_preserves_request(record):
    body = native_body()
    out, receipt = fe.insert_figure_evidence(body, record, manifest_sha256=record.source_sha256,
                                             title="Paper", task_contract=CONTRACT)
    head, tail = body["messages"][1]["content"].split(MARKER, 1)
    new = out["messages"][1]["content"]
    assert new == head + "\n\n" + fe.render_record(record, "Paper") + MARKER + tail
    assert out["messages"][0] == body["messages"][0]
    assert {k: v for k, v in out.items() if k != "messages"} == {k: v for k, v in body.items() if k != "messages"}
    assert "Dense: total 3.25" in new and "[ref_id=paper]" in fe.render_record(record)
    assert receipt["final"]["wire_bytes"] == len(c2.wire_bytes(out)) <= c2.MAX_REQUEST_BYTES


def test_sidecar_rejects_cross_document_and_hash_mismatch(record):
    with pytest.raises(ContractError, match="absent"):
        fe.insert_figure_evidence(native_body("other"), record, manifest_sha256=record.source_sha256)
    with pytest.raises(ContractError, match="manifest"):
        fe.insert_figure_evidence(native_body(), record, manifest_sha256="0" * 64)
    with pytest.raises(ContractError, match="VERIFIED"):
        fe.insert_figure_evidence(native_body(), replace(record, status="INCOMPLETE"),
                                  manifest_sha256=record.source_sha256)
    with pytest.raises(ContractError, match="byte budget"):
        fe.insert_figure_evidence(native_body(), record, manifest_sha256=record.source_sha256, max_extra_bytes=10)
    body = native_body()
    with pytest.raises(ContractError, match="already exceeds"):
        fe.insert_figure_evidence(body, record, manifest_sha256=record.source_sha256,
                                  max_request_bytes=len(c2.wire_bytes(body)) - 1)


def test_selection_requires_unit_and_unique_best(record):
    chosen, _ = fe.select_record("What is the Dense MoE time in seconds?", "s", [record])
    assert chosen == record
    assert fe.select_record("What is the Dense MoE time?", "kWh", [record])[0] is None
    twin = replace(record, geometry_sha256="f" * 64)
    assert fe.select_record("What is the Dense MoE time?", "s", [record, twin])[0] is None


XIA = ROOT / "data/papers/xia2024.pdf"


@pytest.mark.skipif(not XIA.is_file(), reason="corpus PDF not present")
def test_seen_regression_xia_fig5_q565_bar():
    """Seen-case regression only (not generalization evidence). Oracle applied after extraction."""
    manifest = json.loads((ROOT / "data/processed/parse_manifest.json").read_text(encoding="utf-8-sig"))
    source = next(d for d in manifest["documents"] if d["doc_id"] == "xia2024")["source_sha256"]
    page = fitz.open(XIA)[4]
    region = next(r["region"] for r in figure_regions(page) if r["label"] == "Fig. 5")
    runs = [extract_bar_charts(XIA, source, 5, region) for _ in range(2)]
    assert json.dumps(runs[0], sort_keys=True) == json.dumps(runs[1], sort_keys=True)
    records = fe.records_from_extraction("xia2024", runs[0])
    chosen, _ = fe.select_record(
        "What is the total execution time, in seconds, of a sparse Mixtral model with a batch size of 1 "
        "fine-tuned with a NVIDIA A40-48 GB GPU?", "seconds", records)
    assert chosen is not None and chosen.panel_title == "Mixtral"
    row = next(r for r in chosen.rows if r[0] == "Sparse(bsz=1)")
    oracle = 1.97018  # author-published value stated in the task; used only after extraction
    assert abs(row[2] - oracle) <= row[3]
