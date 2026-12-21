"""Opt-in, source-authenticated vertical bar-chart extraction from PDF vector objects.

Experimental (Stage 10B1). Not imported by production/submission code.
Input: PDF path, expected source SHA-256, 1-based physical page, optional region.
Everything else (axes, ticks, scale, panels, bars, stacks, groups, category
labels, legend colours, units, captions) is discovered from PDF drawing and text
objects. There are no document-, page-, coordinate-, label- or value-specific
rules here; thresholds are those frozen in
outputs/research/stage10b1_vector_generalization/PREREGISTRATION.json.
Unsupported or ambiguous charts fail closed with an INCOMPLETE status.
"""
from __future__ import annotations

import hashlib
import math
from pathlib import Path
import re

from wattbot.contracts import ContractError

SCHEMA = "wattbot-vector-bar-extraction-v1"
MIN_TICKS = 3
LINEARITY_TOL = 0.02          # x tick pitch
ANCHOR_LOC_TICK = 0.05        # pt
ANCHOR_LOC_LABEL = 0.15       # x median tick-label height
STACK_GAP_TOL = 0.25          # pt
COLOR_TOL = 1.0 / 255.0
RASTER_COVER = 0.30
# Stage 10B.2 structural constants (fixed before rerunning any real chart).
FIGURE_CLUSTER_GAP = 8.0      # pt: drawing/image boxes closer than this form one figure cluster
FIGURE_TEXT_MARGIN = 0.08     # x page width added around clusters for tick labels / axis titles
SPLIT_DOMINANCE = 1.5         # a label split gap must be >= 1.5 x the next candidate gap
TIE_MARGIN = 0.1              # x group pitch: nearer/next-nearer centre closer than this => ambiguous
NUMBER_RE = re.compile(r"^\(?([+\-−]?\d{1,3}(?:,\d{3})+(?:\.\d+)?|[+\-−]?\d*\.?\d+)\)?(%?)$")
CAPTION_RE = re.compile(r"^\s*(Fig\.|Figure|FIGURE|FIG\.)\s*(\d+[a-z]?)\s*[.:]")
UNIT_RE = re.compile(r"\(([^()]+)\)\s*$")


def _sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _hex(color) -> str | None:
    if not color:
        return None
    return "#" + "".join(f"{max(0, min(255, round(c * 255))):02x}" for c in color[:3])


def _same_color(a, b) -> bool:
    return a is not None and b is not None and len(a) == len(b) and all(
        abs(x - y) <= COLOR_TOL + 1e-9 for x, y in zip(a, b))


def _parse_number(text: str):
    match = NUMBER_RE.match(text.strip())
    if not match:
        return None
    return float(match.group(1).replace(",", "").replace("−", "-")), match.group(2)


def _inside(bbox, region) -> bool:
    cx, cy = (bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2
    return region[0] - 0.5 <= cx <= region[2] + 0.5 and region[1] - 0.5 <= cy <= region[3] + 0.5


# ---------------------------------------------------------------- primitives

def _crosses(bbox, region) -> bool:
    """True when ``bbox`` overlaps ``region`` but is not contained in it (clipped)."""
    overlaps = bbox[0] < region[2] and bbox[2] > region[0] and bbox[1] < region[3] and bbox[3] > region[1]
    contained = (bbox[0] >= region[0] - 0.5 and bbox[2] <= region[2] + 0.5
                 and bbox[1] >= region[1] - 0.5 and bbox[3] <= region[3] + 0.5)
    return overlaps and not contained


def _primitives(page, region):
    rects, hlines, vlines, clipped = [], [], [], []
    for d in page.get_drawings():
        fill, width = d.get("fill"), float(d.get("width") or 0.0)
        r = d["rect"]
        if _crosses((r.x0, r.y0, r.x1, r.y1), region):
            clipped.append((r.x0, r.y0, r.x1, r.y1))
        for item in d["items"]:
            if item[0] == "re" and fill is not None:
                r = item[1]
                if _inside((r.x0, r.y0, r.x1, r.y1), region):
                    rects.append({"x0": r.x0, "y0": r.y0, "x1": r.x1, "y1": r.y1, "fill": tuple(fill),
                                  "stroke": width if d.get("color") is not None and "s" in d["type"] else 0.0})
            elif item[0] == "l":
                a, b = item[1], item[2]
                bbox = (min(a.x, b.x), min(a.y, b.y), max(a.x, b.x), max(a.y, b.y))
                if not _inside(bbox, region):
                    continue
                if abs(a.y - b.y) <= 0.01 and abs(a.x - b.x) > 0.01:
                    hlines.append({"x0": bbox[0], "x1": bbox[2], "y": a.y})
                elif abs(a.x - b.x) <= 0.01 and abs(a.y - b.y) > 0.01:
                    vlines.append({"x": a.x, "y0": bbox[1], "y1": bbox[3]})
    words = page.get_text("words")
    lines = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            text = "".join(s["text"] for s in line["spans"]).strip()
            if text and _crosses(tuple(line["bbox"]), region):
                clipped.append(tuple(line["bbox"]))
            if text and _inside(line["bbox"], region):
                x0, y0, x1, y1 = line["bbox"]
                # Word boxes of this PDF text line (used to split merged labels).
                own = sorted((w for w in words if x0 - 0.5 <= (w[0] + w[2]) / 2 <= x1 + 0.5
                              and y0 - 0.5 <= (w[1] + w[3]) / 2 <= y1 + 0.5), key=lambda w: w[0])
                lines.append({"text": text, "bbox": tuple(line["bbox"]), "dir": tuple(line["dir"]),
                              "size": float(line["spans"][0]["size"]),
                              "words": [(w[0], w[1], w[2], w[3], w[4]) for w in own]})
    blocks = [(tuple(b[:4]), b[4]) for b in page.get_text("blocks")]
    images = [tuple(i["bbox"]) for i in page.get_image_info()]
    return rects, hlines, vlines, lines, blocks, images, clipped


def _horizontal(line) -> bool:
    return abs(line["dir"][1]) < 0.1 and line["dir"][0] > 0


# ---------------------------------------------------------------- y axes

def _tick_columns(lines):
    labels = []
    for line in lines:
        parsed = _parse_number(line["text"]) if _horizontal(line) else None
        if parsed is not None:
            labels.append({**line, "value": parsed[0], "suffix": parsed[1],
                           "cy": (line["bbox"][1] + line["bbox"][3]) / 2})
    groups = []
    for label in sorted(labels, key=lambda l: (round(l["bbox"][2], 1), l["cy"])):
        for group in groups:
            if abs(group[0]["bbox"][2] - label["bbox"][2]) <= 1.0:
                group.append(label)
                break
        else:
            groups.append([label])
    columns = []
    for group in groups:
        group.sort(key=lambda l: l["cy"])
        # Values must strictly decrease downward (PDF y grows downward); a break
        # in order or a gap > 2.5 x the run's median pitch starts a new axis.
        runs, run = [], [group[0]]
        for prev, cur in zip(group, group[1:]):
            gaps = sorted(b["cy"] - a["cy"] for a, b in zip(run, run[1:]))
            pitch = gaps[len(gaps) // 2] if gaps else None
            if (cur["value"] >= prev["value"] or cur["cy"] - prev["cy"] < 0.5
                    or (pitch is not None and cur["cy"] - prev["cy"] > 2.5 * pitch)):
                runs.append(run)
                run = [cur]
            else:
                run.append(cur)
        runs.append(run)
        columns.extend(r for r in runs if len(r) >= MIN_TICKS)
    return columns


def _fit(ys, vs):
    n = len(ys)
    my, mv = sum(ys) / n, sum(vs) / n
    sxx = sum((y - my) ** 2 for y in ys)
    if sxx == 0:
        return None
    b = sum((y - my) * (v - mv) for y, v in zip(ys, vs)) / sxx
    a = mv - b * my
    if b == 0:
        return None
    resid_pt = max(abs(y - (v - a) / b) for y, v in zip(ys, vs))
    return a, b, resid_pt


def _axis(column, hlines):
    heights = sorted(l["bbox"][3] - l["bbox"][1] for l in column)
    label_h = heights[len(heights) // 2]
    anchors = []
    for label in column:
        x1 = label["bbox"][2]
        cands = [h for h in hlines if abs(h["y"] - label["cy"]) <= 0.6 * label_h
                 and x1 - 1.0 <= h["x0"] <= x1 + 8.0]
        if cands:
            anchors.append(min(cands, key=lambda h: (abs(h["y"] - label["cy"]), h["x0"]))["y"])
        else:
            anchors.append(None)
    with_lines = [a is not None for a in anchors]
    if sum(with_lines) >= MIN_TICKS and sum(with_lines) * 2 >= len(column):
        pairs = [(a, l["value"]) for a, l in zip(anchors, column) if a is not None]
        kind, loc = "tick_mark_or_gridline", ANCHOR_LOC_TICK
    else:
        pairs = [(l["cy"], l["value"]) for l in column]
        kind, loc = "tick_label_center", ANCHOR_LOC_LABEL * label_h
    ys, vs = [p[0] for p in pairs], [p[1] for p in pairs]
    diffs = [b - a for a, b in zip(vs, vs[1:])]
    if not all(d < 0 for d in diffs):
        return None, "nonlinear_or_ambiguous_axis", None
    gaps = [b - a for a, b in zip(ys, ys[1:])]
    pitch = sorted(gaps)[len(gaps) // 2]
    fit = _fit(ys, vs)
    if fit is None or fit[2] > LINEARITY_TOL * pitch:
        if all(v > 0 for v in vs):
            logfit = _fit(ys, [math.log10(v) for v in vs])
            if logfit is not None and logfit[2] <= LINEARITY_TOL * pitch:
                return None, "log_axis_unsupported", None
        return None, "nonlinear_or_ambiguous_axis", None
    a, b, resid = fit
    suffixes = {l["suffix"] for l in column}
    return {"anchor_kind": kind, "anchor_localisation_pt": loc, "fit_residual_pt": resid,
            "intercept": a, "units_per_pt": b, "pitch_pt": pitch, "label_height_pt": label_h,
            "ticks": [{"value": v, "y_pt": y} for y, v in pairs],
            "tick_min": min(vs), "tick_max": max(vs),
            "tick_suffix": "%" if suffixes == {"%"} else None,
            "label_x0": min(l["bbox"][0] for l in column), "label_x1": max(l["bbox"][2] for l in column)}, None, ys


# ---------------------------------------------------------------- panel parts

def _legend(rects, lines):
    entries = []
    for r in rects:
        rh = r["y1"] - r["y0"]
        cy = (r["y0"] + r["y1"]) / 2
        if rh <= 0:
            continue
        stacked = any(o is not r and abs(o["x0"] - r["x0"]) <= 0.3 and abs(o["x1"] - r["x1"]) <= 0.3
                      and (abs(o["y1"] - r["y0"]) <= STACK_GAP_TOL or abs(o["y0"] - r["y1"]) <= STACK_GAP_TOL)
                      for o in rects)
        if stacked:
            continue
        for line in lines:
            if not _horizontal(line):
                continue
            th = line["bbox"][3] - line["bbox"][1]
            gap = line["bbox"][0] - r["x1"]
            if (rh <= 1.5 * th and 0 < gap <= max(6.0, 1.5 * (r["x1"] - r["x0"]))
                    and abs((line["bbox"][1] + line["bbox"][3]) / 2 - cy) <= 0.6 * th):
                entries.append({"fill": r["fill"], "text": line["text"], "swatch": r, "line": line})
                break
    return entries


def _legend_name(fill, legend):
    names = {e["text"] for e in legend if _same_color(e["fill"], fill)}
    return names.pop() if len(names) == 1 else None


def _label_anchor(line):
    x0, y0, x1, y1 = line["bbox"]
    dx, dy = line["dir"]
    if abs(dy) < 0.1:
        return (x0 + x1) / 2, y0
    if abs(dx) < 0.1:
        return (x0 + x1) / 2, y0
    return (x1, y0) if dy < 0 else (x0, y0)


def _caption(blocks, plot):
    below = [(bbox, text) for bbox, text in blocks if bbox[1] >= plot["bottom"] - 0.5
             and bbox[0] < plot["right"] and bbox[2] > plot["left"] and CAPTION_RE.match(text)]
    if not below:
        return None, None
    bbox, text = min(below, key=lambda b: b[0][1])
    match = CAPTION_RE.match(text)
    return f"{match.group(1)} {match.group(2)}", " ".join(text.split())[:240]


def _split_label(line, centers):
    """Split one PDF text line that spans >= 2 bar-group centres at word gaps.

    A boundary between adjacent centres must fall in a word gap lying between
    them; with several candidate gaps the widest must dominate (>= SPLIT_DOMINANCE
    x the next). Returns label segments, or None when the split is ambiguous.
    Lines spanning <= 1 centre are never split (multi-word labels stay intact).
    """
    x0, _, x1, _ = line["bbox"]
    words = line.get("words") or []
    inside = [c for c in centers if x0 <= c <= x1]
    if not _horizontal(line) or len(inside) <= 1:
        return [{"line": line, "x": _label_anchor(line)[0], "texts": [line["text"]]}]
    if len(words) < len(inside):
        return None
    cuts = []
    for c_left, c_right in zip(inside, inside[1:]):
        gaps = [(words[j + 1][0] - words[j][2], j) for j in range(len(words) - 1)
                if words[j][2] >= c_left and words[j + 1][0] <= c_right]
        if not gaps:
            return None
        gaps.sort(reverse=True)
        if len(gaps) > 1 and gaps[0][0] < SPLIT_DOMINANCE * gaps[1][0]:
            return None
        cuts.append(gaps[0][1])
    if cuts != sorted(set(cuts)):
        return None
    segments, start = [], 0
    for cut in cuts + [len(words) - 1]:
        part = words[start:cut + 1]
        bbox = (part[0][0], min(w[1] for w in part), part[-1][2], max(w[3] for w in part))
        pseudo = {"text": " ".join(w[4] for w in part), "bbox": bbox, "dir": line["dir"],
                  "size": line["size"], "words": list(part)}
        segments.append({"line": pseudo, "x": (bbox[0] + bbox[2]) / 2, "texts": [pseudo["text"]]})
        start = cut + 1
    return segments


def _panel(column, columns, prims):
    rects, hlines, vlines, lines, blocks, images, clipped = prims
    axis, reason, _ = _axis(column, hlines)
    base = {"y_axis_labels": [l["text"] for l in column]}
    if axis is None:
        return {**base, "status": "INCOMPLETE", "reason": reason}
    ys = [t["y_pt"] for t in axis["ticks"]]
    lo_y, hi_y = min(ys), max(ys)
    x_start = axis["label_x1"]
    frame_left = [v for v in vlines if x_start - 0.5 <= v["x"] <= x_start + 10.0
                  and v["y0"] <= lo_y + 1.0 and v["y1"] >= hi_y - 1.0]
    left = min((v["x"] for v in frame_left), default=x_start)
    if frame_left:
        frame = min(frame_left, key=lambda v: v["x"])
        top, bottom = frame["y0"], frame["y1"]
    else:
        top, bottom = lo_y - axis["pitch_pt"], hi_y
    right_limits = [c_x0 for c_x0, c_y0, c_y1 in
                    ((min(l["bbox"][0] for l in c), min(l["cy"] for l in c), max(l["cy"] for l in c))
                     for c in columns if c is not column)
                    if c_x0 > left and c_y0 <= bottom and c_y1 >= top]
    right = min(right_limits, default=float("inf"))
    frames_right = [v for v in vlines if left + 5 < v["x"] < right and v["y0"] <= top + 1.0 and v["y1"] >= bottom - 1.0]
    if frames_right:
        right = max(v["x"] for v in frames_right)
    elif right == float("inf"):
        right = max((r["x1"] for r in rects), default=left)
    plot = {"left": left, "right": right, "top": top, "bottom": bottom}
    # Any drawing/text cut by the region boundary that touches the plot or its
    # label band means the chart may be partial: abstain, never a partial VERIFIED.
    band_bottom = bottom + 2 * axis["label_height_pt"]
    if any(c[0] < right + 1 and c[2] > left - 1 and c[1] < band_bottom and c[3] > top - 1 for c in clipped):
        return {**base, "status": "INCOMPLETE", "reason": "region_clipped", "plot_box_pt": plot}

    legend = _legend(rects, lines)
    swatches = {id(e["swatch"]) for e in legend}
    legend_lines = {id(e["line"]) for e in legend}
    bars = []
    seen = set()
    for r in rects:
        if id(r) in swatches or min(r["fill"]) > 0.97:
            continue
        width = r["x1"] - r["x0"]
        if not (left - 0.5 <= r["x0"] and r["x1"] <= right + 0.5 and top - 0.5 <= r["y0"]
                and r["y1"] <= bottom + 0.5 and 1.0 <= width <= 0.5 * (right - left)):
            continue
        key = tuple(round(r[k], 3) for k in ("x0", "y0", "x1", "y1"))
        if key in seen:
            continue
        seen.add(key)
        bars.append(r)
    if not bars:
        reason = "raster_only" if _raster_covered(images, plot) else "no_bars"
        return {**base, "status": "INCOMPLETE", "reason": reason, "plot_box_pt": plot}

    cols = []
    for r in sorted(bars, key=lambda r: (r["x0"], -r["y1"])):
        for col in cols:
            if abs(col[0]["x0"] - r["x0"]) <= 0.3 and abs(col[0]["x1"] - r["x1"]) <= 0.3:
                col.append(r)
                break
        else:
            cols.append([r])
    for col in cols:
        col.sort(key=lambda r: -r["y1"])
        for lower, upper in zip(col, col[1:]):
            if abs(lower["y0"] - upper["y1"]) > STACK_GAP_TOL:
                return {**base, "status": "INCOMPLETE", "reason": "stack_inconsistent", "plot_box_pt": plot}
    cols.sort(key=lambda c: c[0]["x0"])
    groups = [[cols[0]]]
    for prev, cur in zip(cols, cols[1:]):
        widths = min(prev[0]["x1"] - prev[0]["x0"], cur[0]["x1"] - cur[0]["x0"])
        if cur[0]["x0"] - prev[0]["x1"] <= 0.25 * widths:
            groups[-1].append(cur)
        else:
            groups.append([cur])
    centers = [(g[0][0]["x0"] + g[-1][0]["x1"]) / 2 for g in groups]
    pitch_x = min((b - a for a, b in zip(centers, centers[1:])), default=right - left)

    tick_ids = {id(l) for l in column}
    band = []
    used = set()
    for line in lines:
        if id(line) in tick_ids or id(line) in legend_lines:
            continue
        ax, ay = _label_anchor(line)
        if left - 0.5 * pitch_x <= ax <= right + 0.5 * pitch_x and bottom - 1.0 <= ay <= bottom + axis["label_height_pt"]:
            segments = _split_label(line, centers)
            if segments is None:
                return {**base, "status": "INCOMPLETE", "reason": "category_assignment_ambiguous",
                        "plot_box_pt": plot}
            band.extend(segments)
            used.add(id(line))
    used |= {id(b["line"]) for b in band}
    for item in band:  # multi-line horizontal labels directly below
        if not _horizontal(item["line"]):
            continue
        last = item["line"]
        for line in sorted(lines, key=lambda l: l["bbox"][1]):
            if id(line) in used or id(line) in legend_lines or not _horizontal(line):
                continue
            width = last["bbox"][2] - last["bbox"][0]
            gap = line["bbox"][1] - last["bbox"][3]
            center_shift = abs((line["bbox"][0] + line["bbox"][2]) / 2 - (last["bbox"][0] + last["bbox"][2]) / 2)
            if 0 <= gap <= 0.6 * (last["bbox"][3] - last["bbox"][1]) and center_shift <= 0.25 * width:
                item["texts"].append(line["text"])
                used.add(id(line))
                last = line
    if not band:
        return {**base, "status": "INCOMPLETE", "reason": "no_category_labels", "plot_box_pt": plot}
    assignment = {}
    for item in band:
        dists = sorted((abs(c - item["x"]), i) for i, c in enumerate(centers))
        index = dists[0][1]
        tie = len(dists) > 1 and dists[1][0] - dists[0][0] <= TIE_MARGIN * pitch_x
        if dists[0][0] > 0.5 * pitch_x or index in assignment or tie:
            return {**base, "status": "INCOMPLETE", "reason": "category_assignment_ambiguous", "plot_box_pt": plot}
        assignment[index] = " ".join(item["texts"])
    if len(assignment) != len(groups):
        return {**base, "status": "INCOMPLETE", "reason": "category_assignment_ambiguous", "plot_box_pt": plot}

    b, a = axis["units_per_pt"], axis["intercept"]
    value = lambda y: a + b * y
    categories = []
    for index, group in enumerate(groups):
        grouped = len(group) > 1
        out_cols = []
        for col in group:
            stroke = max(r["stroke"] for r in col)
            u = (axis["fit_residual_pt"] + axis["anchor_localisation_pt"] + 0.5 * stroke) * abs(b)
            top_y, bottom_y = col[-1]["y0"], col[0]["y1"]
            series = _legend_name(col[0]["fill"], legend) if grouped and len(col) == 1 else None
            segments = []
            for seg in col:
                name = _legend_name(seg["fill"], legend)
                segments.append({"y0_pt": seg["y0"], "y1_pt": seg["y1"], "fill": _hex(seg["fill"]),
                                 "legend": name, "value": value(seg["y0"]) - value(seg["y1"]),
                                 "uncertainty": 2 * u,
                                 "status": "VERIFIED" if name and len(col) > 1 else
                                 ("INCOMPLETE" if len(col) > 1 else "N/A_SINGLE_SEGMENT")})
            notes = []
            if abs(value(bottom_y)) > u and abs(bottom_y - bottom) <= 0.5:
                notes.append("axis_offset_baseline")
            identified = not grouped or series is not None
            out_cols.append({"series": series, "x0_pt": col[0]["x0"], "x1_pt": col[0]["x1"],
                             "y_top_pt": top_y, "y_bottom_pt": bottom_y, "total": value(top_y),
                             "bottom_value": value(bottom_y), "uncertainty": u, "segments": segments,
                             "notes": notes, "status": "VERIFIED" if identified else "INCOMPLETE",
                             "reason": None if identified else "series_unresolved"})
        categories.append({"category": assignment[index], "columns": out_cols})

    titles = [l["text"] for l in lines if _horizontal(l) and id(l) not in tick_ids and id(l) not in legend_lines
              and left <= l["bbox"][0] and l["bbox"][2] <= right and top <= l["bbox"][1] and l["bbox"][3] <= bottom
              and _parse_number(l["text"]) is None
              and not any(r["x0"] < l["bbox"][2] and l["bbox"][0] < r["x1"] and r["y0"] < l["bbox"][3]
                          and l["bbox"][1] < r["y1"] for r in bars)]
    vertical = sorted((l for l in lines if abs(l["dir"][0]) < 0.1 and l["bbox"][2] <= axis["label_x0"] + 0.5
                       and l["bbox"][1] < bottom and l["bbox"][3] > top), key=lambda l: l["bbox"][0])
    axis_title = " ".join(" ".join(l["text"].split()) for l in vertical) or None
    unit_match = UNIT_RE.search(axis_title or "")
    unit = unit_match.group(1).strip() if unit_match else axis["tick_suffix"]
    label, caption = _caption(blocks, plot)
    verified_values = sum(c["status"] == "VERIFIED" for cat in categories for c in cat["columns"])
    return {**base, "status": "VERIFIED" if verified_values else "INCOMPLETE",
            "reason": None if verified_values else "series_unresolved",
            "panel_title": " ".join(titles) or None, "y_axis_title": axis_title, "unit": unit,
            "figure_label": label, "caption": caption, "plot_box_pt": plot,
            "axis": axis, "layout": "grouped" if any(len(g) > 1 for g in groups) else
            ("stacked" if any(len(c) > 1 for g in groups for c in g) else "simple"),
            "legend": [{"fill": _hex(e["fill"]), "text": e["text"]} for e in legend],
            "categories": categories}


def _raster_covered(images, box) -> bool:
    area = max(1e-9, (box["right"] - box["left"]) * (box["bottom"] - box["top"]))
    for x0, y0, x1, y1 in images:
        w = max(0.0, min(x1, box["right"]) - max(x0, box["left"]))
        h = max(0.0, min(y1, box["bottom"]) - max(y0, box["top"]))
        if w * h >= RASTER_COVER * area:
            return True
    return False


def _clusters(boxes, gap):
    """Union bounding boxes of drawing/image boxes closer than ``gap`` (deterministic)."""
    parent = list(range(len(boxes)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i, a in enumerate(boxes):
        for j in range(i + 1, len(boxes)):
            b = boxes[j]
            if a[0] - gap <= b[2] and b[0] - gap <= a[2] and a[1] - gap <= b[3] and b[1] - gap <= a[3]:
                parent[find(i)] = find(j)
    merged = {}
    for i, box in enumerate(boxes):
        r = find(i)
        m = merged.get(r, box)
        merged[r] = (min(m[0], box[0]), min(m[1], box[1]), max(m[2], box[2]), max(m[3], box[3]))
    return sorted(merged.values())


def figure_regions(page) -> list[dict]:
    """Figure regions from drawing geometry, localized (not clipped) by captions.

    Vertical band: from the previous horizontally-overlapping caption (or page
    top) down to this caption. Horizontal extent: drawing/image clusters inside
    that band that overlap the caption's x-range, grown transitively, plus a
    text margin for tick labels and axis titles. No page-column assumption.
    """
    pr = page.rect
    page_area = pr.width * pr.height
    boxes = [tuple(d["rect"]) for d in page.get_drawings()] + [tuple(i["bbox"]) for i in page.get_image_info()]
    boxes = [b for b in boxes if (b[2] - b[0]) * (b[3] - b[1]) < 0.9 * page_area]
    clusters = _clusters(boxes, FIGURE_CLUSTER_GAP)
    captions = []
    for b in page.get_text("blocks"):
        match = CAPTION_RE.match(b[4])
        if match:
            captions.append({"label": f"{match.group(1)} {match.group(2)}", "bbox": tuple(b[:4])})
    margin = FIGURE_TEXT_MARGIN * pr.width
    regions = []
    for cap in sorted(captions, key=lambda c: c["bbox"][1]):
        cx0, cy0, cx1, _ = cap["bbox"]
        above = [c["bbox"][3] for c in captions if c is not cap and c["bbox"][3] <= cy0
                 and c["bbox"][0] < cx1 and cx0 < c["bbox"][2]]
        top = max(above, default=pr.y0)
        band = [cl for cl in clusters if cl[1] >= top - 1.0 and cl[3] <= cy0 + 1.0]
        chosen, xr, grown = [], (cx0, cx1), True
        while grown:
            grown = False
            for cl in band:
                if cl not in chosen and cl[0] < xr[1] and cl[2] > xr[0]:
                    chosen.append(cl)
                    xr = (min(xr[0], cl[0]), max(xr[1], cl[2]))
                    grown = True
        x0 = min((cl[0] for cl in chosen), default=cx0)
        x1 = max((cl[2] for cl in chosen), default=cx1)
        regions.append({"label": cap["label"], "drawing_clusters": len(chosen),
                        "region": (max(pr.x0, x0 - margin), top, min(pr.x1, x1 + margin), cy0)})
    return regions


def extract_bar_charts(pdf_path, expected_sha256: str, physical_page: int, region=None) -> dict:
    """Return discovered panels for one authenticated page (or region of it)."""
    import fitz
    pdf_path = Path(pdf_path)
    actual = _sha_file(pdf_path)
    if actual != expected_sha256:
        raise ContractError("Figure source PDF hash does not match the authenticated hash")
    with fitz.open(pdf_path) as doc:
        if type(physical_page) is not int or not 1 <= physical_page <= len(doc):
            raise ContractError("Physical page out of range")
        page = doc[physical_page - 1]
        box = tuple(region) if region is not None else tuple(page.rect)
        prims = _primitives(page, box)
        columns = _tick_columns(prims[3])
        panels = [_panel(c, columns, prims) for c in columns]
    result = {"schema": SCHEMA, "source_sha256": actual, "physical_page": physical_page,
              "region_pt": list(box), "panels": panels}
    if not panels:
        whole = {"left": box[0], "top": box[1], "right": box[2], "bottom": box[3]}
        result["status"] = "INCOMPLETE"
        result["reason"] = "raster_only" if _raster_covered(prims[5], whole) else "no_numeric_y_axis"
    else:
        result["status"] = "VERIFIED" if any(p["status"] == "VERIFIED" for p in panels) else "INCOMPLETE"
        result["reason"] = None if result["status"] == "VERIFIED" else "; ".join(
            sorted({p["reason"] for p in panels if p.get("reason")}))
    return result
