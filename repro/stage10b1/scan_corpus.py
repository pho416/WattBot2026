"""Stage 10B1 frozen corpus eligibility scan for unseen vector bar charts.

Deliberately independent of the extractor: a coarse structural screen only
(numeric right-aligned label column + >= 3 filled rectangles sharing a bottom
edge to its right). Writes the frozen unseen selection per PREREGISTRATION.json.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import sys

import fitz

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs/research/stage10b1_vector_generalization"
EXCLUDE = {"xia2024", "greenserv2026"}
NUM = re.compile(r"^[+-]?\d+(?:\.\d+)?$")


def numeric_columns(words):
    nums = [w for w in words if NUM.match(w[4].replace(",", ""))]
    cols = []
    for w in nums:
        for col in cols:
            if abs(col[0][2] - w[2]) <= 1.0:
                col.append(w)
                break
        else:
            cols.append([w])
    return [c for c in cols if len({round((w[1] + w[3]) / 2, 1) for w in c}) >= 3]


def filled_rects(page):
    out = []
    for d in page.get_drawings():
        fill = d.get("fill")
        if not fill or min(fill) > 0.97:
            continue
        for item in d["items"]:
            if item[0] == "re":
                r = item[1]
                if 1 < r.width < page.rect.width / 3 and r.height > 0.5:
                    out.append(r)
    return out


def eligible(page) -> bool:
    words = page.get_text("words")
    rects = filled_rects(page)
    for col in numeric_columns(words):
        x1 = max(w[2] for w in col)
        y_lo, y_hi = min(w[1] for w in col) - 5, max(w[3] for w in col) + 5
        inside = [r for r in rects if r.x0 > x1 and y_lo <= r.y0 and r.y1 <= y_hi]
        bottoms = {}
        for r in inside:
            bottoms.setdefault(round(r.y1), []).append(r)
        if any(len(v) >= 3 for v in bottoms.values()):
            return True
    return False


def main() -> int:
    target = OUT / "UNSEEN_SELECTION.json"
    if target.exists():
        raise SystemExit("Unseen selection already frozen; never overwrite")
    manifest = json.loads((ROOT / "data/processed/parse_manifest.json").read_text(encoding="utf-8-sig"))
    hits = []
    for item in sorted(manifest["documents"], key=lambda d: d["doc_id"]):
        doc_id = item["doc_id"]
        pdf = ROOT / "data/papers" / f"{doc_id}.pdf"
        if doc_id in EXCLUDE or item.get("status") != "ok" or not pdf.is_file():
            continue
        if hashlib.sha256(pdf.read_bytes()).hexdigest() != item["source_sha256"]:
            continue
        with fitz.open(pdf) as doc:
            for index, page in enumerate(doc):
                if eligible(page):
                    hits.append((doc_id, index + 1, item["source_sha256"]))
    ranked = sorted(hits, key=lambda h: hashlib.sha256(f"stage10b1-unseen:{h[0]}:{h[1]}".encode()).hexdigest())
    chosen, docs = [], set()
    for doc_id, page, sha in ranked:
        if doc_id not in docs:
            chosen.append({"document_id": doc_id, "physical_page": page, "source_sha256": sha})
            docs.add(doc_id)
        if len(chosen) == 6:
            break
    payload = {"preregistration_sha256": hashlib.sha256((OUT / "PREREGISTRATION.json").read_bytes()).hexdigest(),
               "scanner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               "eligible_pages": len(hits), "eligible_documents": len({h[0] for h in hits}),
               "selected": chosen}
    target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
