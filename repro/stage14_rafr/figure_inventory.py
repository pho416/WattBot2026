"""Source-linked, context-enriched figure inventory for Stage 14 RAFR.

Reuses authenticated local PDFs, parse_manifest.json, parsed_documents.jsonl,
RASTER_INVENTORY.json, and cached Stage 14 OCR artifacts. Keeps authenticated
source evidence strictly separate from derived/cached metadata.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any, Iterable, Mapping

from wattbot.figure_vector_extractor import FIGURE_CLUSTER_GAP, _clusters

INVENTORY_SCHEMA = "wattbot-rafr-figure-inventory-v1"

# Matches standard captions ("Figure 1:", "Fig. 2.", "Figure  4:", "Figure 4.3.") and
# Springer-style space-separated captions ("Fig. 1 Accuracy-energy-trade-off...")
# while rejecting inline prose ("Figure 1 shows...", "Fig. 3 illustrates...").
_CAPTION_START_RE = re.compile(
    r"^\s*(Fig\.|Figure|FIGURE|FIG\.)\s+(\d+(?:\.\d+)?[a-z]?)(?:\s*([.:])\s*|\s+(?=[A-Z(]))"
)
_PROSE_AFTER_FIG_RE = re.compile(
    r"^(?:shows?|illustrates?|depicts?|presents?|compares?|displays?|demonstrates?|"
    r"highlights?|visualizes?|plots?|summarizes?|reports?|indicates?|reveals?|"
    r"gives?|provides?|lists?|outlines?|describes?|represents?|contains?|"
    r"and|or|to|in|is|are|was|were|can|also|further|below|above)\b",
    re.I,
)
_YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")
_UNIT_PATTERNS = (
    (re.compile(r"(?i)%|\bpercent(?:age)?\b"), "%"),
    (re.compile(r"(?i)\b(?:g|kg|t|mt|kt)\s*co2(?:eq|e)?\b"), "CO2eq"),
    (re.compile(r"(?i)\b(?:wh|kwh|mwh|gwh|twh|j|kj|mj)\b"), "energy"),
    (re.compile(r"(?i)\b(?:w|kw|mw|gw|watts?)\b"), "power"),
    (re.compile(r"(?i)\b(?:l/kwh|liters?/kwh|wue)\b"), "WUE"),
    (re.compile(r"(?i)\b(?:mgd|mld|gallons?|liters?|litres?)\b"), "water_volume"),
    (re.compile(r"(?i)\b(?:seconds?|secs?|ms|minutes?|hours?|days?|years?)\b"), "time"),
    (re.compile(r"(?i)\b(?:bleu|accuracy|mae|rmse|f1|throughput|speedup)\b"), "performance"),
    (re.compile(r"(?i)\b(?:pue|cue)\b"), "efficiency_ratio"),
    (re.compile(r"(?i)\b(?:dollars?|\$|usd|cost)\b"), "cost"),
)
_METRIC_TERMS = (
    "energy", "power", "carbon", "emissions", "co2", "co2eq", "water",
    "withdrawal", "withdrawals", "consumptive", "consumption", "wue", "pue",
    "throughput", "latency", "execution time", "runtime", "duration", "accuracy",
    "bleu", "mae", "efficiency", "dea", "capacity", "electricity", "sales",
    "cost", "health cost", "token", "tokens", "batch size", "lifetime",
    "utilization", "parameters", "disclosure", "transparency", "articles",
)
_ENTITY_RE = re.compile(
    r"\b(?:[A-Z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)+|"
    r"(?:GPT|LLaMA|Llama|Claude|Mixtral|Mamba|BlackMamba|Flan|BERT|T5|BLOOM|"
    r"Qwen|DeepSeek|Mistral|Whisper|RoBERTa|Transformer|Evolved\s+Transformer|"
    r"ChatGPT|OpenRouter|Facebook|Meta|Google|Microsoft|Azure|AWS|Amazon|"
    r"Alphabet|OpenAI|NVIDIA|A100|H100|V100|A40|L4|T4|Wisconsin|Ontario|"
    r"Virginia|Phoenix|Ashburn|Capella)(?:[-\s]?[A-Za-z0-9.]+)?)\b"
)


def _norm_ws(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text or "")).strip()


def _fig_num(label: str | None) -> str | None:
    if not label:
        return None
    m = re.search(r"(\d+(?:\.\d+)?)", label)
    return m.group(1) if m else None


def _is_caption_block(text: str) -> tuple[str, str] | None:
    """Return (normalized_label, figure_number) if block starts a figure caption."""
    cleaned = unicodedata.normalize("NFKC", text or "").strip()
    m = _CAPTION_START_RE.match(cleaned)
    if not m:
        return None
    prefix, num_raw, punct = m.group(1), m.group(2), m.group(3)
    rest = cleaned[m.end():].strip()
    if not punct:
        if not rest or _PROSE_AFTER_FIG_RE.match(rest):
            return None
        # Reject short dangling fragments or mid-sentence references
        if len(rest) < 8:
            return None
    label = f"{prefix} {num_raw}"
    return label, re.search(r"\d+(?:\.\d+)?", num_raw).group(0)


def _extract_derived_metadata(text: str) -> dict[str, list[str]]:
    """Extract lightweight metadata tags from text (kept separate from source facts)."""
    low = text.casefold()
    metrics = [m for m in _METRIC_TERMS if m in low]
    units = sorted({u for pat, u in _UNIT_PATTERNS if pat.search(text)})
    years = sorted(set(_YEAR_RE.findall(text)))
    entities = sorted({
        _norm_ws(m.group(0))
        for m in _ENTITY_RE.finditer(text)
        if len(m.group(0).strip()) >= 2
    })[:24]
    return {
        "entities": entities,
        "metrics": metrics[:16],
        "units": units,
        "years": years[:12],
    }


def _find_explicit_references(
    pages_text: Mapping[int, str],
    figure_number: str,
    caption_snippet: str,
    max_passages: int = 5,
) -> list[dict[str, Any]]:
    """Find same-document passages explicitly referring to ``figure_number``."""
    if not figure_number:
        return []
    pat = re.compile(
        rf"(?i)\b(?:fig(?:ure)?\.?)\s+{re.escape(figure_number)}(?!\d)(?:\s*\([a-z0-9]+\)|[a-z])?\b"
    )
    cap_prefix = _norm_ws(caption_snippet)[:64].casefold()
    passages: list[dict[str, Any]] = []
    seen: set[str] = set()
    for pno in sorted(pages_text):
        text = pages_text[pno]
        if not text:
            continue
        for m in pat.finditer(text):
            start = max(0, m.start() - 180)
            end = min(len(text), m.end() + 260)
            snippet = _norm_ws(text[start:end])
            low = snippet.casefold()
            # Skip the caption block itself
            if cap_prefix and len(cap_prefix) >= 20 and cap_prefix in low:
                continue
            # Also skip if snippet begins directly with "Figure N:" / "Fig. N."
            if _is_caption_block(snippet[max(0, m.start() - start):]):
                continue
            key = low[:90]
            if key in seen:
                continue
            seen.add(key)
            passages.append({"page": pno, "text": snippet})
            if len(passages) >= max_passages:
                return passages
    return passages


def _section_titles_by_page(parsed_doc: Mapping[str, Any] | None) -> dict[int, str]:
    """Map 1-based physical page numbers to nearest section title from parsed_documents."""
    if not parsed_doc:
        return {}
    by_page: dict[int, str] = {}
    for sec in parsed_doc.get("sections") or []:
        title = _norm_ws(sec.get("title") or sec.get("heading") or "")
        if not title:
            continue
        p_start = sec.get("page_start") or sec.get("start_page") or sec.get("page")
        p_end = sec.get("page_end") or sec.get("end_page") or p_start
        if isinstance(p_start, int) and p_start >= 1:
            end = p_end if isinstance(p_end, int) and p_end >= p_start else p_start
            for p in range(p_start, end + 1):
                by_page[p] = title
    # Fallback to page toc_items if sections lack page numbers
    if not by_page:
        last_title = ""
        for idx, page in enumerate(parsed_doc.get("pages") or [], 1):
            tocs = page.get("toc_items") or []
            if tocs:
                item = tocs[-1]
                if isinstance(item, dict):
                    last_title = _norm_ws(str(item.get("title") or item.get("text") or ""))
                elif isinstance(item, (list, tuple)) and len(item) >= 2:
                    last_title = _norm_ws(str(item[1]))
                else:
                    last_title = _norm_ws(str(item))
            if last_title:
                by_page[idx] = last_title
    return by_page


def _load_cached_ocr_index(root: Path) -> dict[str, dict[str, Any]]:
    """Index existing cached Stage 14 OCR JSON files by image_sha256."""
    base = root / "outputs/research/stage14_raster_visual_understanding"
    by_sha: dict[str, dict[str, Any]] = {}
    if not base.is_dir():
        return by_sha
    for path in sorted(base.glob("**/ocr/*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        sha = data.get("image_sha256")
        if isinstance(sha, str) and len(sha) == 64:
            obs = data.get("observations") or []
            texts = [_norm_ws(str(o.get("text", ""))) for o in obs if o.get("text")]
            by_sha[sha] = {
                "ocr_path": str(path.relative_to(root)),
                "image_sha256": sha,
                "ocr_text": " | ".join(texts[:80]),
                "token_count": len(texts),
            }
    return by_sha


def _load_known_image_hashes(root: Path) -> dict[tuple[str, int, str], str]:
    """Map (doc_id, page, norm_figure_or_xref) -> image_sha256 from existing Stage 14 caches."""
    mapping: dict[tuple[str, int, str], str] = {}
    fv = root / "outputs/research/stage14_raster_visual_understanding/final_validation_20261126"
    # From official_pair_v2 receipts
    for rpath in sorted((fv / "official_pair_v2/v6_receipts").glob("*.json")):
        if rpath.name.endswith(".raw.json"):
            continue
        try:
            r = json.loads(rpath.read_text(encoding="utf-8"))
            src = r.get("source") or {}
            sha = r.get("image_sha256")
            if src.get("document_id") and src.get("page") and src.get("figure") and sha:
                mapping[(src["document_id"], int(src["page"]), _norm_ws(src["figure"]).casefold())] = sha
        except Exception:
            continue
    # From HOLDOUT_INPUTS.json
    hi = fv / "HOLDOUT_INPUTS.json"
    if hi.is_file():
        try:
            for c in json.loads(hi.read_text(encoding="utf-8")).get("cases", []):
                src = c.get("source") or {}
                if src.get("doc") and src.get("page") and src.get("xref") and src.get("image_sha256"):
                    mapping[(src["doc"], int(src["page"]), f"xref:{src['xref']}")] = src["image_sha256"]
        except Exception:
            pass
    return mapping


def _bbox_overlap_frac(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1, y1 = min(a[2], b[2]), min(a[3], b[3])
    if x1 <= x0 or y1 <= y0:
        return 0.0
    inter = (x1 - x0) * (y1 - y0)
    area_a = max(1e-6, (a[2] - a[0]) * (a[3] - a[1]))
    return inter / area_a


def _fast_clusters(boxes: list[tuple[float, float, float, float]], gap: float) -> list[tuple[float, float, float, float]]:
    """Fast O(N log N) spatial clustering of drawing/image bounding boxes."""
    if not boxes:
        return []
    # Quantize to a 4pt grid to collapse thousands of tiny map/scatter primitives cleanly
    if len(boxes) > 250:
        grid: dict[tuple[int, int, int, int], tuple[float, float, float, float]] = {}
        for x0, y0, x1, y1 in boxes:
            key = (int(x0 // 6), int(y0 // 6), int(x1 // 6), int(y1 // 6))
            prev = grid.get(key)
            if prev is None:
                grid[key] = (x0, y0, x1, y1)
            else:
                grid[key] = (min(prev[0], x0), min(prev[1], y0), max(prev[2], x1), max(prev[3], y1))
        boxes = list(grid.values())
    # Sort by x0 and sweep only overlapping x-intervals
    ordered = sorted(boxes, key=lambda b: b[0])
    n = len(ordered)
    parent = list(range(n))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(n):
        ax0, ay0, ax1, ay1 = ordered[i]
        limit_x = ax1 + gap
        for j in range(i + 1, n):
            bx0, by0, bx1, by1 = ordered[j]
            if bx0 > limit_x:
                break
            if ay0 - gap <= by1 and by0 - gap <= ay1:
                parent[find(i)] = find(j)
    merged: dict[int, tuple[float, float, float, float]] = {}
    for i, box in enumerate(ordered):
        r = find(i)
        m = merged.get(r, box)
        merged[r] = (min(m[0], box[0]), min(m[1], box[1]), max(m[2], box[2]), max(m[3], box[3]))
    return sorted(merged.values())


def _extract_page_figures(
    page,
    doc_id: str,
    page_no: int,
    source_sha256: str,
    repeated_img_sigs: set[tuple[int, int, int, int]],
    raster_inv_page: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Extract captioned and uncaptioned significant figure regions from one PDF page."""
    pr = page.rect
    page_area = max(1.0, pr.width * pr.height)
    blocks = page.get_text("blocks")
    images = page.get_image_info(xrefs=True)

    # 1. Detect caption blocks on this page first (avoid expensive get_drawings on non-figure pages)
    captions: list[dict[str, Any]] = []
    for idx, b in enumerate(blocks):
        parsed = _is_caption_block(b[4])
        if parsed is None:
            continue
        label, fnum = parsed
        captions.append({
            "block_idx": idx,
            "label": label,
            "figure_number": fnum,
            "bbox": tuple(map(float, b[:4])),
            "text": _norm_ws(b[4]),
        })
    captions.sort(key=lambda c: (c["bbox"][1], c["bbox"][0]))

    draw_boxes: list[tuple[float, float, float, float]] = []
    clusters: list[tuple[float, float, float, float]] = []
    if captions:
        draw_boxes = [tuple(d["rect"]) for d in page.get_drawings()]
        img_boxes = [tuple(i["bbox"]) for i in images]
        all_boxes = [
            b for b in (draw_boxes + img_boxes)
            if 4.0 < (b[2] - b[0]) * (b[3] - b[1]) < 0.92 * page_area
        ]
        clusters = _fast_clusters(all_boxes, FIGURE_CLUSTER_GAP)

    # Deduplicate same figure number on the same page (keep longest caption)
    dedup_caps: dict[str, dict[str, Any]] = {}
    for cap in captions:
        key = cap["figure_number"]
        if key not in dedup_caps or len(cap["text"]) > len(dedup_caps[key]["text"]):
            dedup_caps[key] = cap
    captions = sorted(dedup_caps.values(), key=lambda c: (c["bbox"][1], c["bbox"][0]))

    margin_x = 0.06 * pr.width
    margin_y = 0.04 * pr.height
    records: list[dict[str, Any]] = []
    covered_regions: list[tuple[float, float, float, float]] = []

    for cap in captions:
        cx0, cy0, cx1, cy1 = cap["bbox"]
        # Search for visual clusters ABOVE the caption first (standard layout)
        above_caps = [
            c["bbox"][3] for c in captions
            if c is not cap and c["bbox"][3] <= cy0 + 2.0
            and c["bbox"][0] < cx1 + 15.0 and cx0 - 15.0 < c["bbox"][2]
        ]
        band_top = max(above_caps, default=pr.y0)
        band = [cl for cl in clusters if cl[1] >= band_top - 2.0 and cl[3] <= cy0 + 4.0]
        chosen, xr, grown = [], (cx0 - 12.0, cx1 + 12.0), True
        while grown:
            grown = False
            for cl in band:
                if cl not in chosen and cl[0] < xr[1] and cl[2] > xr[0]:
                    chosen.append(cl)
                    xr = (min(xr[0], cl[0]), max(xr[1], cl[2]))
                    grown = True

        # If nothing above, check BELOW the caption (top-captioned figures)
        placement = "above_caption"
        if not chosen:
            below_caps = [
                c["bbox"][1] for c in captions
                if c is not cap and c["bbox"][1] >= cy1 - 2.0
                and c["bbox"][0] < cx1 + 15.0 and cx0 - 15.0 < c["bbox"][2]
            ]
            band_bottom = min(below_caps, default=pr.y1)
            band_below = [cl for cl in clusters if cl[1] >= cy1 - 4.0 and cl[3] <= band_bottom + 2.0]
            xr = (cx0 - 12.0, cx1 + 12.0)
            grown = True
            while grown:
                grown = False
                for cl in band_below:
                    if cl not in chosen and cl[0] < xr[1] and cl[2] > xr[0]:
                        chosen.append(cl)
                        xr = (min(xr[0], cl[0]), max(xr[1], cl[2]))
                        grown = True
            if chosen:
                placement = "below_caption"

        if chosen:
            rx0 = max(pr.x0, min(cl[0] for cl in chosen) - margin_x)
            rx1 = min(pr.x1, max(cl[2] for cl in chosen) + margin_x)
            if placement == "above_caption":
                # Tighten top boundary to the actual cluster top + small axis-title margin
                # so unrelated prose paragraphs at the top of the page do not leak in!
                ry0 = max(band_top, min(cl[1] for cl in chosen) - margin_y)
                ry1 = min(pr.y1, max(cy0, max(cl[3] for cl in chosen) + 4.0))
            else:
                ry0 = max(pr.y0, min(cy1, min(cl[1] for cl in chosen) - 4.0))
                ry1 = min(pr.y1, max(cl[3] for cl in chosen) + margin_y)
        else:
            # Fallback region directly above caption even if no vector/image cluster found
            rx0 = max(pr.x0, cx0 - margin_x)
            rx1 = min(pr.x1, cx1 + margin_x)
            ry0 = max(band_top, cy0 - 0.35 * pr.height)
            ry1 = cy0

        region = (round(rx0, 2), round(ry0, 2), round(rx1, 2), round(ry1, 2))
        if region[2] - region[0] < 10 or region[3] - region[1] < 10:
            continue
        covered_regions.append(region)

        # Native PDF text strictly inside the tightened figure region (excluding caption)
        native_parts = []
        nearby_parts = []
        for idx, b in enumerate(blocks):
            if idx == cap["block_idx"]:
                continue
            bb = tuple(map(float, b[:4]))
            txt = _norm_ws(b[4])
            if not txt:
                continue
            bcx, bcy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
            inside = (region[0] <= bcx <= region[2] and region[1] <= bcy <= region[3])
            if inside:
                # Skip long prose paragraphs that happen to sit near edges
                if len(txt) <= 240 or len(txt.split()) <= 35:
                    native_parts.append(txt)
                else:
                    nearby_parts.append(txt)
            else:
                # Keep nearby page prose for context
                dist_y = min(abs(bcy - region[1]), abs(bcy - region[3]))
                if dist_y <= 0.30 * pr.height:
                    nearby_parts.append(txt)

        # Check matching raster xref if any
        matched_xref = None
        for im in images:
            ib = tuple(map(float, im["bbox"]))
            if _bbox_overlap_frac(ib, region) >= 0.4:
                matched_xref = im.get("xref")
                break

        source_kind = "raster_embedded" if (matched_xref is not None and not draw_boxes) else (
            "mixed_vector_raster" if matched_xref is not None else "vector_or_layout"
        )
        records.append({
            "figure_id": f"{doc_id}::p{page_no}::fig{cap['figure_number']}",
            "document_id": doc_id,
            "source_sha256": source_sha256,
            "page": page_no,
            "figure": cap["label"],
            "figure_number": cap["figure_number"],
            "xref": matched_xref,
            "region": list(region),
            "drawing_clusters": len(chosen),
            "source_kind": source_kind,
            "caption": cap["text"],
            "native_pdf_text": " ".join(native_parts)[:1600],
            "nearby_page_text": " ".join(nearby_parts)[:1000],
        })

    # 2. Uncaptioned significant raster figures (e.g., policy briefs like wpf2026)
    raster_candidates: list[tuple[tuple[float, float, float, float], int | None, str, tuple[int, int]]] = []
    seen_xrefs: set[int] = set()
    for inv in raster_inv_page:
        bb = tuple(map(float, inv["bbox"]))
        px = tuple(inv.get("px") or (0, 0))
        xref = inv.get("xref")
        if xref is not None:
            seen_xrefs.add(int(xref))
        raster_candidates.append((bb, xref, _norm_ws(inv.get("caption") or ""), (int(px[0]), int(px[1]))))
    for im in images:
        xref = im.get("xref")
        if xref is not None and int(xref) in seen_xrefs:
            continue
        bb = tuple(map(float, im["bbox"]))
        pw, ph = int(im.get("width") or 0), int(im.get("height") or 0)
        if pw >= 220 and ph >= 160:
            raster_candidates.append((bb, xref, "", (pw, ph)))

    r_idx = 0
    for bb, xref, inv_cap, (pw, ph) in raster_candidates:
        # Filter out small icons, headers, footers, and repeated page logos
        w_pt, h_pt = bb[2] - bb[0], bb[3] - bb[1]
        if w_pt < 110 or h_pt < 80 or pw < 200 or ph < 140:
            continue
        sig = (round(bb[0] / 10), round(bb[1] / 10), round(w_pt / 10), round(h_pt / 10))
        if sig in repeated_img_sigs:
            continue
        # Skip full-page decorative backgrounds/photos (>85% of page area with no caption)
        if not inv_cap and (w_pt * h_pt) > 0.80 * page_area:
            continue
        clamped = (
            round(max(pr.x0, bb[0]), 2), round(max(pr.y0, bb[1]), 2),
            round(min(pr.x1, bb[2]), 2), round(min(pr.y1, bb[3]), 2),
        )
        if any(_bbox_overlap_frac(clamped, cov) >= 0.45 for cov in covered_regions):
            continue
        r_idx += 1
        # Collect nearby page text around the raster image
        nearby_parts = []
        for b in blocks:
            txt = _norm_ws(b[4])
            if not txt:
                continue
            nearby_parts.append(txt)
        parsed_cap = _is_caption_block(inv_cap) if inv_cap else None
        fig_label = parsed_cap[0] if parsed_cap else f"Raster Figure p{page_no}.{r_idx}"
        fig_num = parsed_cap[1] if parsed_cap else None
        fid = f"{doc_id}::p{page_no}::xref{xref}" if xref is not None else f"{doc_id}::p{page_no}::raster{r_idx}"
        records.append({
            "figure_id": fid,
            "document_id": doc_id,
            "source_sha256": source_sha256,
            "page": page_no,
            "figure": fig_label,
            "figure_number": fig_num,
            "xref": xref,
            "region": list(clamped),
            "drawing_clusters": 1,
            "source_kind": "raster_embedded",
            "caption": inv_cap,
            "native_pdf_text": "",
            "nearby_page_text": " ".join(nearby_parts)[:1400],
        })
        covered_regions.append(clamped)

    return records


def build_figure_inventory(
    root: Path,
    document_ids: Iterable[str] | None = None,
    cache_path: Path | None = None,
) -> dict[str, Any]:
    """Build (or load cached) source-linked, context-enriched figure inventory."""
    import fitz

    root = Path(root)
    if cache_path is not None and cache_path.is_file() and document_ids is None:
        return json.loads(cache_path.read_text(encoding="utf-8"))

    manifest = json.loads((root / "data/processed/parse_manifest.json").read_text(encoding="utf-8-sig"))
    sources = {d["doc_id"]: d for d in manifest["documents"] if d.get("status") == "ok"}
    selected = sorted(set(document_ids) & set(sources)) if document_ids is not None else sorted(sources)

    # Load parsed_documents metadata (section titles)
    parsed_docs: dict[str, dict[str, Any]] = {}
    with (root / "data/processed/parsed_documents.jsonl").open(encoding="utf-8-sig") as handle:
        for line in handle:
            item = json.loads(line)
            if item.get("doc_id") in selected:
                parsed_docs[item["doc_id"]] = item

    # Load existing RASTER_INVENTORY.json if available
    inv_path = root / "outputs/research/stage13_table_raster_research/stage13_20261124/RASTER_INVENTORY.json"
    raster_inv_by_doc_page: dict[tuple[str, int], list[dict[str, Any]]] = {}
    if inv_path.is_file():
        for entry in json.loads(inv_path.read_text(encoding="utf-8")):
            raster_inv_by_doc_page.setdefault((entry["doc"], int(entry["page"])), []).append(entry)

    cached_ocr = _load_cached_ocr_index(root)
    known_hashes = _load_known_image_hashes(root)

    all_records: list[dict[str, Any]] = []
    doc_counts: dict[str, int] = {}

    for doc_id in selected:
        pdf_path = root / "data/papers" / f"{doc_id}.pdf"
        if not pdf_path.is_file():
            continue
        source_sha = sources[doc_id]["source_sha256"]
        sec_by_page = _section_titles_by_page(parsed_docs.get(doc_id))
        doc_title = _norm_ws((parsed_docs.get(doc_id) or {}).get("title") or
                             (parsed_docs.get(doc_id) or {}).get("metadata", {}).get("title") or "")

        with fitz.open(pdf_path) as pdf:
            # First pass: collect page texts & detect repeated header/footer logo image bboxes
            pages_text: dict[int, str] = {}
            img_sig_counts: Counter = Counter()
            for pno in range(1, len(pdf) + 1):
                page = pdf[pno - 1]
                pages_text[pno] = page.get_text("text") or ""
                for im in page.get_image_info():
                    bb = im["bbox"]
                    sig = (
                        round(bb[0] / 10), round(bb[1] / 10),
                        round((bb[2] - bb[0]) / 10), round((bb[3] - bb[1]) / 10),
                    )
                    img_sig_counts[sig] += 1
            repeated_sigs = {sig for sig, cnt in img_sig_counts.items() if cnt >= 3}

            doc_figs: list[dict[str, Any]] = []
            for pno in range(1, len(pdf) + 1):
                page = pdf[pno - 1]
                page_figs = _extract_page_figures(
                    page, doc_id, pno, source_sha, repeated_sigs,
                    raster_inv_by_doc_page.get((doc_id, pno), []),
                )
                for rec in page_figs:
                    fnum = rec["figure_number"]
                    refs = _find_explicit_references(pages_text, fnum, rec["caption"]) if fnum else []
                    sec_title = sec_by_page.get(pno, "")
                    # Lookup cached OCR by verified image_sha256 when known
                    img_sha = known_hashes.get((doc_id, pno, rec["figure"].casefold()))
                    if img_sha is None and rec.get("xref") is not None:
                        img_sha = known_hashes.get((doc_id, pno, f"xref:{rec['xref']}"))
                    ocr_meta = cached_ocr.get(img_sha) if img_sha else None

                    # Separate authenticated source evidence from derived/cached metadata
                    source_evidence = {
                        "document_title": doc_title,
                        "caption": rec["caption"],
                        "section_title": sec_title,
                        "explicit_reference_passages": refs,
                        "nearby_source_context": rec["nearby_page_text"],
                        "native_pdf_text": rec["native_pdf_text"],
                    }
                    combined_for_meta = " ".join([
                        rec["caption"],
                        sec_title,
                        " ".join(p["text"] for p in refs),
                        rec["native_pdf_text"],
                        ocr_meta["ocr_text"] if ocr_meta else "",
                    ])
                    derived_meta = _extract_derived_metadata(combined_for_meta)
                    generated_metadata = {
                        "cached_ocr": ocr_meta,
                        "derived_tags": derived_meta,
                        "note": "Derived tags and cached OCR are auxiliary retrieval hints, not authenticated source prose.",
                    }
                    doc_figs.append({
                        "figure_id": rec["figure_id"],
                        "document_id": doc_id,
                        "source_sha256": source_sha,
                        "page": pno,
                        "figure": rec["figure"],
                        "figure_number": fnum,
                        "xref": rec["xref"],
                        "region": rec["region"],
                        "drawing_clusters": rec["drawing_clusters"],
                        "source_kind": rec["source_kind"],
                        "source_evidence": source_evidence,
                        "generated_metadata": generated_metadata,
                    })
            doc_counts[doc_id] = len(doc_figs)
            all_records.extend(doc_figs)

    inventory = {
        "schema": INVENTORY_SCHEMA,
        "document_count": len(selected),
        "figure_count": len(all_records),
        "captioned_count": sum(1 for r in all_records if r["figure_number"] is not None),
        "uncaptioned_raster_count": sum(1 for r in all_records if r["figure_number"] is None),
        "cached_ocr_linked_count": sum(1 for r in all_records if r["generated_metadata"]["cached_ocr"] is not None),
        "figures": all_records,
    }
    if cache_path is not None and document_ids is None:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(inventory, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return inventory


def resolve_visible_physical_pages(
    node_ids: Iterable[str],
    fts_db_path: Path | None = None,
) -> dict[str, set[int]]:
    """Map Kohaku node IDs to true 1-based physical PDF pages.

    Fixes the native_c2_challenger bug where `:p<N>` (paragraph index) was
    misinterpreted as a PDF page number. Uses the authenticated FTS5 node table
    when available, falling back to `:sec<N>` (Kohaku page-section index).
    """
    node_list = [str(n) for n in node_ids if n]
    pages: dict[str, set[int]] = {}
    unresolved: list[str] = []

    if fts_db_path is not None and fts_db_path.is_file() and node_list:
        con = sqlite3.connect(str(fts_db_path))
        try:
            placeholders = ",".join("?" for _ in node_list)
            rows = con.execute(
                f"SELECT node_id, document_id, page FROM node_fts WHERE node_id IN ({placeholders})",
                node_list,
            ).fetchall()
            found_ids = set()
            for nid, doc_id, page in rows:
                found_ids.add(nid)
                if doc_id and isinstance(page, int) and page >= 1:
                    pages.setdefault(doc_id, set()).add(page)
            unresolved = [n for n in node_list if n not in found_ids]
        finally:
            con.close()
    else:
        unresolved = node_list

    # Fallback: Kohaku node IDs follow `<doc_id>:sec<physical_page>[:p<para>[:s<sent>]]`
    sec_re = re.compile(r"^([^:]+):sec(\d+)(?::|$)")
    for nid in unresolved:
        m = sec_re.match(nid)
        if m:
            pages.setdefault(m.group(1), set()).add(int(m.group(2)))
    return pages


def searchable_text(record: Mapping[str, Any]) -> str:
    """Build combined retrieval text from a context-enriched figure record."""
    se = record["source_evidence"]
    gm = record["generated_metadata"]
    refs = " ".join(p["text"] for p in se.get("explicit_reference_passages") or [])
    ocr = (gm.get("cached_ocr") or {}).get("ocr_text") or ""
    parts = [
        record.get("figure") or "",
        se.get("document_title") or "",
        se.get("section_title") or "",
        se.get("caption") or "",
        refs,
        se.get("native_pdf_text") or "",
        se.get("nearby_source_context") or "",
        ocr,
    ]
    return _norm_ws(" ".join(p for p in parts if p))
