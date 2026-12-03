"""Render figure bodies above a caption (raster or vector) at 200 dpi, recording provenance (audit-only)."""
import hashlib, json, re, sys
from pathlib import Path
import pymupdf as fitz

ROOT = Path(__file__).resolve().parents[5]
OUT = Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
specs = json.loads(Path(sys.argv[1]).read_text())
records = []
for s in specs:
    pdf = ROOT / "data/papers" / f"{s['doc']}.pdf"
    d = fitz.open(pdf); p = d[s["page"] - 1]
    cap = next(b for b in p.get_text("blocks") if re.match(s["caption_regex"], b[4].strip()))
    cx0, cy0, cx1, cy1 = cap[:4]
    rects = [fitz.Rect(i["bbox"]) for i in p.get_image_info()] + [dr["rect"] for dr in p.get_drawings()]
    above = s.get("max_height", 420)
    keep = [r for r in rects if r.y1 <= cy0 + 4 and r.y0 >= cy0 - above and r.x1 > cx0 - 40 and r.x0 < cx1 + 40
            and r.width < p.rect.width * 0.98]
    texts = [fitz.Rect(b[:4]) for b in p.get_text("blocks") if b[3] <= cy0 + 2 and b[1] >= cy0 - above
             and any(fitz.Rect(b[:4]).intersects(k) for k in keep)]
    clip = fitz.Rect(keep[0])
    for r in keep[1:] + texts:
        clip |= r
    if "clip" in s:
        clip = fitz.Rect(s["clip"])
    clip = clip + (-4, -4, 4, 4)
    pix = p.get_pixmap(dpi=200, clip=clip)
    name = s["id"] + ".png"; pix.save(OUT / name)
    records.append({**s, "pdf_sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(), "clip_pt": [round(v, 1) for v in clip],
                    "caption_text": cap[4].strip(), "file": name, "px": [pix.width, pix.height],
                    "image_sha256": hashlib.sha256((OUT / name).read_bytes()).hexdigest(),
                    "source_kind": "raster" if p.get_image_info() and any(fitz.Rect(i["bbox"]).intersects(clip) for i in p.get_image_info()) else "vector"})
    print(s["id"], records[-1]["source_kind"], records[-1]["px"], records[-1]["clip_pt"])
(OUT / "_crops.json").write_text(json.dumps(records, indent=1))
