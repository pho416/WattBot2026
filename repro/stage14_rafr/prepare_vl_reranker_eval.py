"""Prepare authenticated candidate figure PNGs and context JSON for Qwen3-VL-Reranker-2B evaluation.

Runs completely offline inside the sandbox. Renders top-5 RAFR candidates from
authenticated local PDFs (reusing figure_bytes), keeping image, caption,
source context, and localized requirement together.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import pathlib
import sqlite3
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from repro.stage14_gave.native_integration import figure_bytes
from repro.stage14_rafr.diagnose_recall import EVAL_GOLD_FIGURES
from repro.stage14_rafr.figure_inventory import build_figure_inventory
from repro.stage14_rafr.rafr_ranker import DenseFigureScorer, rank_rafr_candidates
from repro.stage14_rafr.validate_rafr import _build_offline_bm25_body


def prepare_inputs(root: pathlib.Path = ROOT) -> pathlib.Path:
    out_dir = root / "outputs/research/stage14_raster_visual_understanding/rafr_20261126"
    img_dir = out_dir / "reranker_images"
    img_dir.mkdir(parents=True, exist_ok=True)

    inventory = build_figure_inventory(root, cache_path=out_dir / "figure_inventory_v1.json")
    inv_by_id = {f["figure_id"]: f for f in inventory["figures"]}
    ds = DenseFigureScorer(root, cache_path=out_dir / "figure_bge_embeddings.npz", device="cpu")
    fts_db = root / "outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v13/authenticated_kohaku_nodes_fts5.sqlite"

    with open(root / "data/raw/train_QA.csv", encoding="utf-8-sig") as fh:
        train_rows = {r["id"]: r for r in csv.DictReader(fh)}

    p2 = root / "outputs/research/stage14_raster_visual_understanding/final_validation_20261126/official_pair_v2"
    cohort_v2 = json.loads((p2 / "COHORT_INPUTS_FROZEN.json").read_text(encoding="utf-8"))

    s13 = root / "outputs/research/stage13_table_raster_research/stage13_20261124"
    with gzip.open(s13 / "R_BODIES.jsonl.gz", "rt", encoding="utf-8") as fh:
        r0_bodies = {r["question_id"]: r["body"] for line in fh if (r := json.loads(line))["config"] == "R0"}
    r0_meta = {
        r["question_id"]: r
        for line in open(s13 / "R_RESULTS.jsonl", encoding="utf-8")
        if (r := json.loads(line))["config"] == "R0" and r["depth"] == 16
    }

    cases: list[tuple[str, str, dict, list[str], str]] = []
    # 1. official_pair_v2 (2 fig + 4 nonvisual)
    for item in cohort_v2["questions"]:
        qid = item["id"]
        nat = json.loads((p2 / "native" / f"{qid}.json").read_text(encoding="utf-8"))
        cases.append((qid, "official_pair_v2", nat["arm_A_body"], nat["nodes"], item.get("answer_unit") or ""))
    # 2. stage13 R0 (5 Figure=1)
    for qid in ("q244", "q257", "q511", "q519", "q565"):
        cases.append((qid, "stage13_r0", r0_bodies[qid], r0_meta[qid].get("supplements", []), (train_rows[qid].get("answer_unit") or "")))
    # 3. untouched 10 Figure=1
    used = {c[0] for c in cases}
    fts_con = sqlite3.connect(str(fts_db))
    try:
        for qid in sorted(q for q in EVAL_GOLD_FIGURES if q not in used):
            r = train_rows[qid]
            body, nodes = _build_offline_bm25_body(qid, r["question"], r.get("answer_unit") or "", fts_con)
            cases.append((qid, "untouched", body, nodes, r.get("answer_unit") or ""))
    finally:
        fts_con.close()

    items_out = []
    rendered_cache: dict[str, str] = {}

    for qid, cohort, body, nodes, unit in cases:
        ret = rank_rafr_candidates(
            body, nodes, root, inventory, answer_unit=unit,
            limit=5, fts_db_path=fts_db, dense_scorer=ds, force_retrieve=True,
        )
        sub_reqs = ret["requirements"]["sub_requirements"]
        localized_req = " | ".join(sub_reqs[1:]) if len(sub_reqs) > 1 else ret["question"]

        cand_entries = []
        for cand in ret["candidates"][:5]:
            fid = cand["figure_id"]
            if fid not in rendered_cache:
                safe_name = fid.replace("::", "__").replace("/", "_") + ".png"
                img_path = img_dir / safe_name
                if not img_path.is_file():
                    raw = figure_bytes(cand, root, dpi=144)
                    img_path.write_bytes(raw)
                rendered_cache[fid] = str(img_path)
            full_rec = inv_by_id.get(fid) or {}
            se = full_rec.get("source_evidence") or {}
            refs = " ".join(p["text"] for p in (se.get("explicit_reference_passages") or [])[:2])
            src_ctx = " ".join(
                p for p in (
                    se.get("section_title") or "",
                    refs,
                    se.get("native_pdf_text") or "",
                    se.get("nearby_source_context") or "",
                ) if p
            )[:800]
            cand_entries.append({
                "figure_id": fid,
                "document_id": cand["document_id"],
                "page": cand["page"],
                "figure": cand["figure"],
                "figure_number": cand["figure_number"],
                "rafr_score": cand["score"],
                "caption": cand.get("caption") or "",
                "source_context": src_ctx,
                "image_path": rendered_cache[fid],
            })
        items_out.append({
            "question_id": qid,
            "cohort": cohort,
            "is_figure_dependent": qid in EVAL_GOLD_FIGURES,
            "question": ret["question"],
            "requirement": localized_req,
            "candidates": cand_entries,
        })

    out_path = out_dir / "reranker_eval_inputs.json"
    out_path.write_text(json.dumps({"items": items_out}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Prepared {len(items_out)} questions, {sum(len(x['candidates']) for x in items_out)} candidates, {len(rendered_cache)} unique PNGs")
    return out_path


if __name__ == "__main__":
    prepare_inputs(ROOT)
