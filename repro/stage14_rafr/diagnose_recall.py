"""Diagnose candidate recall and failure modes of existing Stage 14 figure selection.

Evaluates figure-dependent questions separately from nonvisual controls across:
1. official_pair_v2 (6 questions: 2 figure-dependent + 4 nonvisual controls)
2. stage13 R0 saved native requests (61 questions: 5 figure-dependent + 56 nonvisual controls)
3. All 17 Figure=1 questions in train_QA.csv for corpus-wide figure inventory coverage

Evaluation labels are used ONLY for offline recall/error measurement, never by retrieval.
"""
from __future__ import annotations

import csv
import gzip
import json
import pathlib
import re
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from repro.stage14_gave.native_integration import source_candidates
from repro.stage14_rafr.figure_inventory import (
    build_figure_inventory,
    resolve_visible_physical_pages,
)
from wattbot.native_c2_challenger import REF_ID, visible_pages_from_node_ids

# Evaluation-only gold figure targets derived from train_QA.csv supporting_materials
# and verified against source PDFs. Never imported by RAFR ranking or admission code.
EVAL_GOLD_FIGURES: dict[str, dict[str, Any]] = {
    "q001": {"document_id": "luccioni2025c", "page": 5, "figure_number": "3", "figure_only": False},
    "q196": {"document_id": "jegham2025", "page": 18, "figure_number": "6", "figure_only": False},
    "q244": {"document_id": "luccioni2025c", "page": 3, "figure_number": "2", "figure_only": False},
    "q257": {"document_id": "wu2021a", "page": 6, "figure_number": "8", "figure_only": False},
    "q264": {"document_id": "wpf2026", "page": 1, "figure_number": None, "figure_only": True, "raster_page": 1},
    "q274": {"document_id": "luccioni2024", "page": 8, "figure_number": "3", "figure_only": False},
    "q279": {"document_id": "luccioni2024", "page": 7, "figure_number": "2", "figure_only": False},
    "q284": {"document_id": "dodge2022", "page": 11, "figure_number": "3", "figure_only": False},
    "q387": {"document_id": "zschache2025", "page": 11, "figure_number": "6", "figure_only": False},
    "q410": {"document_id": "wpf2026", "page": 2, "figure_number": None, "figure_only": True, "raster_page": 2},
    "q445": {"document_id": "argerich2026", "page": 14, "figure_number": "2", "figure_only": False},
    "q504": {"document_id": "wu2021a", "page": 2, "figure_number": "2", "figure_only": False},
    "q510": {"document_id": "wu2021a", "page": 2, "figure_number": "2", "figure_only": False},
    "q511": {"document_id": "patterson2021", "page": 9, "figure_number": "4", "figure_only": True},
    "q519": {"document_id": "erben2023", "page": 6, "figure_number": "9", "figure_only": False},
    "q565": {"document_id": "xia2024", "page": 5, "figure_number": "5", "figure_only": True},
    "q566": {"document_id": "xia2024", "page": 5, "figure_number": "6", "figure_only": True},
}


def matches_gold_figure(cand: dict[str, Any], gold: dict[str, Any]) -> bool:
    if cand.get("document_id") != gold["document_id"]:
        return False
    if int(cand.get("page", -1)) != int(gold["page"]):
        return False
    gnum = gold.get("figure_number")
    if gnum is None:
        return True
    cnum = cand.get("figure_number")
    if cnum is None:
        m = re.search(r"(\d+)", str(cand.get("figure") or ""))
        cnum = m.group(1) if m else None
    return cnum == str(gnum)


def _classify_baseline_failure(
    qid: str,
    gold: dict[str, Any] | None,
    visible_docs: set[str],
    buggy_pages: dict[str, set[int]],
    true_pages: dict[str, set[int]],
    old_cands: list[dict[str, Any]],
    inv_by_doc: dict[str, list[dict[str, Any]]],
    old_pdf_has_gold: bool,
) -> str:
    if gold is None:
        return "irrelevant_evidence_accepted" if old_cands else "correct_nonvisual_abstain"
    doc_id = gold["document_id"]
    if doc_id not in visible_docs:
        return "missing_relevant_document"
    if not old_pdf_has_gold:
        return "missing_figure_inventory_entry"
    hit_ranks = [i + 1 for i, c in enumerate(old_cands) if matches_gold_figure(c, gold)]
    if hit_ranks:
        top = old_cands[hit_ranks[0] - 1]
        if not (top.get("caption") or "").strip():
            return "incorrect_caption_association"
        if hit_ranks[0] == 1:
            return "hit_rank_1"
        return "relevant_figure_ranked_incorrectly"
    # Not in shortlist: check why
    if int(gold["page"]) not in buggy_pages.get(doc_id, set()):
        return "relevant_figure_absent_from_shortlist"
    return "relevant_figure_absent_from_shortlist"


def run_diagnosis(root: pathlib.Path = ROOT) -> dict[str, Any]:
    out_dir = root / "outputs/research/stage14_raster_visual_understanding/rafr_20261126"
    out_dir.mkdir(parents=True, exist_ok=True)
    inv_path = out_dir / "figure_inventory_v1.json"
    inventory = build_figure_inventory(root, cache_path=inv_path)

    inv_by_doc: dict[str, list[dict[str, Any]]] = {}
    for fig in inventory["figures"]:
        inv_by_doc.setdefault(fig["document_id"], []).append(fig)

    fts_db = root / "outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v13/authenticated_kohaku_nodes_fts5.sqlite"

    # 1. Check corpus-wide inventory coverage across all 17 Figure=1 questions
    import fitz
    from wattbot.figure_vector_extractor import figure_regions as old_figure_regions

    old_inv_hits = 0
    new_inv_hits = 0
    inventory_audit = []
    for qid, gold in sorted(EVAL_GOLD_FIGURES.items()):
        doc_id = gold["document_id"]
        page_no = gold["page"]
        new_matches = [f for f in inv_by_doc.get(doc_id, []) if matches_gold_figure(f, gold)]
        # Check old figure_regions + drawing_clusters + caption matching
        old_found = False
        old_caption_ok = False
        pdf_path = root / "data/papers" / f"{doc_id}.pdf"
        with fitz.open(pdf_path) as pdf:
            page = pdf[page_no - 1]
            blocks = page.get_text("blocks")
            for reg in old_figure_regions(page):
                if not reg["drawing_clusters"]:
                    continue
                cand = {"document_id": doc_id, "page": page_no, "figure": reg["label"]}
                if matches_gold_figure(cand, gold):
                    old_found = True
                    cap = next((b[4].strip() for b in blocks if b[4].strip().lower().startswith(reg["label"].lower())), "")
                    old_caption_ok = bool(cap)
        old_inv_hits += int(old_found)
        new_inv_hits += int(bool(new_matches))
        inventory_audit.append({
            "question_id": qid,
            "gold": gold,
            "old_detector_found": old_found,
            "old_caption_matched": old_caption_ok,
            "new_inventory_found": bool(new_matches),
            "new_inventory_id": new_matches[0]["figure_id"] if new_matches else None,
            "new_caption_len": len(new_matches[0]["source_evidence"]["caption"]) if new_matches else 0,
            "new_explicit_refs": len(new_matches[0]["source_evidence"]["explicit_reference_passages"]) if new_matches else 0,
        })

    # 2. Diagnose official_pair_v2 (6 questions)
    p2 = root / "outputs/research/stage14_raster_visual_understanding/final_validation_20261126/official_pair_v2"
    cohort_v2 = json.loads((p2 / "COHORT_INPUTS_FROZEN.json").read_text(encoding="utf-8"))
    v2_items = []
    for item in cohort_v2["questions"]:
        qid = item["id"]
        nat = json.loads((p2 / "native" / f"{qid}.json").read_text(encoding="utf-8"))
        body = nat["arm_A_body"]
        nodes = nat["nodes"]
        visible_docs = set(REF_ID.findall(body["messages"][1]["content"]))
        buggy_pages = visible_pages_from_node_ids(nodes)
        true_pages = resolve_visible_physical_pages(nodes, fts_db)
        old_cands = source_candidates(body, nodes, root, limit=5)
        gold = EVAL_GOLD_FIGURES.get(qid)
        old_has = next((x["old_detector_found"] for x in inventory_audit if x["question_id"] == qid), True)
        mode = _classify_baseline_failure(qid, gold, visible_docs, buggy_pages, true_pages, old_cands, inv_by_doc, old_has)
        ranks = [i + 1 for i, c in enumerate(old_cands) if gold and matches_gold_figure(c, gold)]
        v2_items.append({
            "question_id": qid,
            "is_figure_dependent": gold is not None,
            "gold_figure": gold,
            "gold_doc_visible": bool(gold and gold["document_id"] in visible_docs),
            "buggy_pages_for_gold_doc": sorted(buggy_pages.get(gold["document_id"], set())) if gold else [],
            "true_pages_for_gold_doc": sorted(true_pages.get(gold["document_id"], set())) if gold else [],
            "old_candidate_count": len(old_cands),
            "old_top1": (
                {"document_id": old_cands[0]["document_id"], "page": old_cands[0]["page"],
                 "figure": old_cands[0]["figure"], "score": old_cands[0]["score"]}
                if old_cands else None
            ),
            "gold_rank": ranks[0] if ranks else None,
            "failure_mode": mode,
        })

    # 3. Diagnose stage13 R0 (61 questions: 5 figure-dependent + 56 nonvisual controls)
    s13 = root / "outputs/research/stage13_table_raster_research/stage13_20261124"
    with gzip.open(s13 / "R_BODIES.jsonl.gz", "rt", encoding="utf-8") as fh:
        r0_bodies = {r["question_id"]: r["body"] for line in fh if (r := json.loads(line))["config"] == "R0"}
    r0_rows = {
        r["question_id"]: r
        for line in open(s13 / "R_RESULTS.jsonl", encoding="utf-8")
        if (r := json.loads(line))["config"] == "R0" and r["depth"] == 16
    }
    r0_items = []
    for qid in sorted(r0_bodies):
        body = r0_bodies[qid]
        nodes = r0_rows[qid].get("supplements", [])
        visible_docs = set(REF_ID.findall(body["messages"][1]["content"]))
        buggy_pages = visible_pages_from_node_ids(nodes)
        true_pages = resolve_visible_physical_pages(nodes, fts_db)
        old_cands = source_candidates(body, nodes, root, limit=5)
        gold = EVAL_GOLD_FIGURES.get(qid)
        old_has = next((x["old_detector_found"] for x in inventory_audit if x["question_id"] == qid), True)
        mode = _classify_baseline_failure(qid, gold, visible_docs, buggy_pages, true_pages, old_cands, inv_by_doc, old_has)
        ranks = [i + 1 for i, c in enumerate(old_cands) if gold and matches_gold_figure(c, gold)]
        r0_items.append({
            "question_id": qid,
            "is_figure_dependent": gold is not None,
            "gold_figure": gold,
            "gold_doc_visible": bool(gold and gold["document_id"] in visible_docs),
            "buggy_pages_for_gold_doc": sorted(buggy_pages.get(gold["document_id"], set())) if gold else [],
            "true_pages_for_gold_doc": sorted(true_pages.get(gold["document_id"], set())) if gold else [],
            "old_candidate_count": len(old_cands),
            "old_top1": (
                {"document_id": old_cands[0]["document_id"], "page": old_cands[0]["page"],
                 "figure": old_cands[0]["figure"], "score": old_cands[0]["score"]}
                if old_cands else None
            ),
            "gold_rank": ranks[0] if ranks else None,
            "failure_mode": mode,
        })

    def _summarize(items: list[dict[str, Any]]) -> dict[str, Any]:
        fig = [x for x in items if x["is_figure_dependent"]]
        non = [x for x in items if not x["is_figure_dependent"]]
        n_fig = len(fig)
        n_non = len(non)
        def _rate(k: int) -> float:
            return round(sum(1 for x in fig if x["gold_rank"] is not None and x["gold_rank"] <= k) / n_fig, 4) if n_fig else 0.0
        mode_counts: dict[str, int] = {}
        for x in items:
            mode_counts[x["failure_mode"]] = mode_counts.get(x["failure_mode"], 0) + 1
        return {
            "total": len(items),
            "figure_dependent_count": n_fig,
            "nonvisual_control_count": n_non,
            "gold_doc_visible_rate": round(sum(1 for x in fig if x["gold_doc_visible"]) / n_fig, 4) if n_fig else 0.0,
            "recall_at_1": _rate(1),
            "recall_at_3": _rate(3),
            "recall_at_5": _rate(5),
            "hit_at_1": _rate(1),
            "hit_at_3": _rate(3),
            "hit_at_5": _rate(5),
            "nonvisual_irrelevant_candidate_rate": round(sum(1 for x in non if x["old_candidate_count"] > 0) / n_non, 4) if n_non else 0.0,
            "nonvisual_irrelevant_count": sum(1 for x in non if x["old_candidate_count"] > 0),
            "failure_mode_breakdown": mode_counts,
        }

    report = {
        "schema": "wattbot-rafr-recall-diagnosis-v1",
        "inventory_summary": {
            "total_documents": inventory["document_count"],
            "total_figures": inventory["figure_count"],
            "captioned_figures": inventory["captioned_count"],
            "uncaptioned_raster_figures": inventory["uncaptioned_raster_count"],
            "cached_ocr_linked": inventory["cached_ocr_linked_count"],
            "old_detector_coverage_17_fig_questions": f"{old_inv_hits}/17",
            "new_inventory_coverage_17_fig_questions": f"{new_inv_hits}/17",
            "old_caption_matched_17_fig_questions": f"{sum(1 for x in inventory_audit if x['old_caption_matched'])}/17",
        },
        "inventory_audit_17": inventory_audit,
        "official_pair_v2_summary": _summarize(v2_items),
        "official_pair_v2_items": v2_items,
        "stage13_r0_summary": _summarize(r0_items),
        "stage13_r0_figure_items": [x for x in r0_items if x["is_figure_dependent"]],
        "stage13_r0_nonvisual_summary": {
            "total": sum(1 for x in r0_items if not x["is_figure_dependent"]),
            "triggered_irrelevant_candidates": sum(1 for x in r0_items if not x["is_figure_dependent"] and x["old_candidate_count"] > 0),
        },
    }
    (out_dir / "RECALL_DIAGNOSIS.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    rep = run_diagnosis(ROOT)
    print("INVENTORY:", json.dumps(rep["inventory_summary"], indent=2))
    print("OFFICIAL_PAIR_V2:", json.dumps(rep["official_pair_v2_summary"], indent=2))
    print("STAGE13_R0:", json.dumps(rep["stage13_r0_summary"], indent=2))
    print("STAGE13_R0 FIGURE ITEMS:")
    for item in rep["stage13_r0_figure_items"]:
        print(" ", item["question_id"], "mode=", item["failure_mode"], "rank=", item["gold_rank"],
              "buggy_pages=", item["buggy_pages_for_gold_doc"], "true_pages=", item["true_pages_for_gold_doc"],
              "top1=", item["old_top1"])
