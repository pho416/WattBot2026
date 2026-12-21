"""Build demo/data.json from the frozen 0.904 submission and corpus metadata.

Usage: python demo/build_data.py
No network, no API key, no assets beyond the repository itself.
"""
import ast
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUB = ROOT / "frozen/submission_final_20261203/submission_final.csv"
META = ROOT / "frozen/corpus/metadata.csv"
OUT = ROOT / "demo/data.json"


def as_list(cell):
    cell = (cell or "").strip()
    if not cell or cell == "is_blank":
        return []
    try:
        v = ast.literal_eval(cell)
    except (ValueError, SyntaxError):
        return [cell]
    return [str(x) for x in v] if isinstance(v, (list, tuple)) else [str(v)]


def blank(x):
    x = (x or "").strip()
    return "" if x == "is_blank" else x


with META.open(encoding="utf-8-sig", newline="") as f:
    docs = {
        r["id"]: {"t": r["title"], "y": r["year"], "k": r["type"], "u": r["url"]}
        for r in csv.DictReader(f)
    }

qs = []
with SUB.open(encoding="utf-8", newline="") as f:
    for r in csv.DictReader(f):
        qs.append({
            "id": r["id"],
            "q": r["question"],
            "a": blank(r["answer"]),
            "v": blank(r["answer_value"]),
            "u": blank(r["answer_unit"]),
            "r": as_list(r["ref_id"]),
            "e": blank(r["explanation"]),
        })

OUT.write_text(json.dumps({"docs": docs, "qs": qs}, ensure_ascii=False, separators=(",", ":")),
               encoding="utf-8")
print(f"wrote {OUT.relative_to(ROOT)}: {len(qs)} answers, {len(docs)} documents")
