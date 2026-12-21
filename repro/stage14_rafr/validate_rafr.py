"""Offline end-to-end validation of Stage 14 RAFR vs existing baseline selection.

Compares existing selection (source_candidates + V6) against repaired RAFR
(context-enriched inventory + requirement-aware ranking + 4-layer admission)
across:
  1. official_pair_v2 (6 questions: 2 figure-dependent + 4 nonvisual controls)
  2. stage13 R0 (61 questions: 5 figure-dependent + 56 nonvisual controls)
  3. Untouched validation cohort (10 remaining Figure=1 + 10 untouched nonvisual controls)

Prepares updated downstream comparison manifest preserving exact baseline A,
A1-E0 B, and frozen V6 C bodies while adding Arm D (BD_C2_V + RAFR-v1 + V6),
recomputing hashes, response-reuse groups, and WaferLimit cost reservations.
Zero paid API calls.
"""
from __future__ import annotations

import copy
import csv
import gzip
import hashlib
import json
import pathlib
import re
import sqlite3
import sys
import time
from decimal import Decimal
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from repro.stage14_gave.native_integration import source_candidates
from repro.stage14_rafr.diagnose_recall import EVAL_GOLD_FIGURES, matches_gold_figure
from repro.stage14_rafr.figure_inventory import build_figure_inventory
from repro.stage14_rafr.rafr_adapter import evaluate_evidence_admission, rafr_enrich_or_fallback
from repro.stage14_rafr.rafr_ranker import (
    DenseFigureScorer,
    extract_question_requirements,
    rank_rafr_candidates,
)
from wattbot.native_c2_challenger import (
    ANSWER_CONTRACT_MARKER,
    REF_ID,
    SYSTEM_CONTRACT_PREFIX,
    request_bytes,
)
from wattbot.openrouter_resume import WaferLimit


def _recall_metrics(rows: list[dict[str, Any]], rank_key: str) -> dict[str, Any]:
    fig = [r for r in rows if r["is_figure_dependent"]]
    non = [r for r in rows if not r["is_figure_dependent"]]
    n_fig, n_non = len(fig), len(non)

    def _hit(k: int) -> float:
        return round(sum(1 for r in fig if r[rank_key] is not None and r[rank_key] <= k) / n_fig, 4) if n_fig else 0.0

    irrel_key = "old_triggered" if rank_key == "old_rank" else "rafr_triggered_with_cand"
    irrel_cnt = sum(1 for r in non if r[irrel_key])
    return {
        "figure_dependent_count": n_fig,
        "nonvisual_control_count": n_non,
        "recall_at_1": _hit(1),
        "recall_at_3": _hit(3),
        "recall_at_5": _hit(5),
        "hit_at_1": _hit(1),
        "hit_at_3": _hit(3),
        "hit_at_5": _hit(5),
        "nonvisual_irrelevant_count": irrel_cnt,
        "nonvisual_irrelevant_rate": round(irrel_cnt / n_non, 4) if n_non else 0.0,
    }


def _build_offline_bm25_body(
    qid: str,
    question: str,
    answer_unit: str,
    fts_con: sqlite3.Connection,
    top_k_nodes: int = 18,
) -> tuple[dict[str, Any], list[str]]:
    """Build a deterministic offline native-shaped body using existing authenticated FTS5 index.

    Used ONLY for the untouched validation cohort where no pre-saved R0 body exists.
    Zero paid calls, zero gold labels consulted.
    """
    tokens = re.findall(r"[A-Za-z0-9]{3,}", question)
    stop = {"the", "and", "for", "with", "that", "this", "from", "what", "which", "when", "where", "does", "have", "were", "was", "are", "how", "more", "than", "into", "over", "per", "about", "according", "true", "false"}
    terms = []
    seen = set()
    for t in tokens:
        tl = t.casefold()
        if tl not in stop and tl not in seen:
            seen.add(tl)
            terms.append(t)
    fts_query = " OR ".join(f'"{t}"' for t in terms[:14]) or '""'
    rows = fts_con.execute(
        "SELECT node_id, document_id, page, text FROM node_fts "
        "WHERE kind = 'paragraph' AND node_fts MATCH ? ORDER BY bm25(node_fts) LIMIT ?",
        (fts_query, top_k_nodes),
    ).fetchall()
    node_ids = [r[0] for r in rows]
    snippets = []
    for nid, doc_id, page, text in rows:
        snippets.append(f"---\n[ref_id={doc_id}] physical page {page}; node {nid}\n{text[:1800]}")
    unit_val = answer_unit or "is_blank"
    user_prompt = (
        f"\nQuestion: {question}\n\nContext:\n"
        + "\n".join(snippets)
        + f'{ANSWER_CONTRACT_MARKER}\n{{"answer_unit": "{unit_val}"}}'
    )
    body = {
        "model": "offline-validation-only",
        "messages": [
            {"role": "system", "content": f"Offline validation context.{SYSTEM_CONTRACT_PREFIX}v1"},
            {"role": "user", "content": user_prompt},
        ],
    }
    return body, node_ids


def run_validation(root: pathlib.Path = ROOT) -> dict[str, Any]:
    t0 = time.monotonic()
    out_dir = root / "outputs/research/stage14_raster_visual_understanding/rafr_20261126"
    out_dir.mkdir(parents=True, exist_ok=True)

    inventory = build_figure_inventory(root, cache_path=out_dir / "figure_inventory_v1.json")
    dense_scorer = DenseFigureScorer(
        root, cache_path=out_dir / "figure_bge_embeddings.npz", device="cpu"
    )
    fts_db = root / "outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v13/authenticated_kohaku_nodes_fts5.sqlite"
    diag_path = out_dir / "RECALL_DIAGNOSIS.json"
    diag_cache = json.loads(diag_path.read_text(encoding="utf-8")) if diag_path.is_file() else {}

    with open(root / "data/raw/train_QA.csv", encoding="utf-8-sig") as fh:
        train_rows = {r["id"]: r for r in csv.DictReader(fh)}

    # ------------------------------------------------------------------
    # 1. Cohort A: official_pair_v2 (6 questions: 2 fig + 4 nonvisual)
    # ------------------------------------------------------------------
    p2 = root / "outputs/research/stage14_raster_visual_understanding/final_validation_20261126/official_pair_v2"
    cohort_v2 = json.loads((p2 / "COHORT_INPUTS_FROZEN.json").read_text(encoding="utf-8"))
    arm_d_dir = out_dir / "official_pair_v2_rafr"
    arm_d_dir.mkdir(parents=True, exist_ok=True)

    v2_eval_rows = []
    v2_adapter_results = {}

    for item in cohort_v2["questions"]:
        qid = item["id"]
        nat = json.loads((p2 / "native" / f"{qid}.json").read_text(encoding="utf-8"))
        body_a = nat["arm_A_body"]
        nodes = nat["nodes"]
        ans_unit = item.get("answer_unit") or ""
        gold = EVAL_GOLD_FIGURES.get(qid)

        old_cands = source_candidates(body_a, nodes, root, limit=5)
        old_ranks = [i + 1 for i, c in enumerate(old_cands) if gold and matches_gold_figure(c, gold)]

        # Run full RAFR retrieval (with trigger) AND forced retrieval (ranking-only) to separate trigger vs ranking
        rafr_ret = rank_rafr_candidates(
            body_a, nodes, root, inventory, answer_unit=ans_unit,
            limit=5, fts_db_path=fts_db, dense_scorer=dense_scorer,
        )
        rafr_cands = rafr_ret["candidates"]
        rafr_ranks = [i + 1 for i, c in enumerate(rafr_cands) if gold and matches_gold_figure(c, gold)]

        # Build cached receipt provider reusing official_pair_v2 V6 receipts when candidate matches cached source
        cached_v6 = json.loads((p2 / "v6_receipts" / f"{qid}.json").read_text(encoding="utf-8"))
        cached_img = p2 / "images" / f"{qid}.png"

        def _receipt_provider(cand, _rec=cached_v6, _img=cached_img):
            src = _rec.get("source") or {}
            if (
                src.get("document_id") == cand["document_id"]
                and int(src.get("page", -1)) == int(cand["page"])
                and _img.is_file()
            ):
                return (_rec, _img, _rec.get("extraction_config") or {})
            return None

        adapter_res = rafr_enrich_or_fallback(
            body_a, nodes, root, inventory, _receipt_provider,
            answer_unit=ans_unit, max_candidates=5, max_process=3,
            fts_db_path=fts_db, dense_scorer=dense_scorer,
        )
        # Strict serialization integrity check on Arm D
        body_d = adapter_res["body"]
        restored = copy.deepcopy(body_d)
        restored["messages"][1]["content"] = body_a["messages"][1]["content"]
        assert restored == body_a, f"{qid}: Arm D modified non-evidence fields"
        assert body_d["messages"][1]["content"].startswith(body_a["messages"][1]["content"]), f"{qid}: Arm D did not retain baseline prefix"
        if adapter_res["status"] == "fallback":
            assert body_d == body_a, f"{qid}: fallback must be byte-identical to Arm A"

        (arm_d_dir / f"{qid}_arm_D.json").write_text(
            json.dumps({
                "qid": qid,
                "arm": "D",
                "arm_label": "BD_C2_V + RAFR-v1 + GAVE V6",
                "status": adapter_res["status"],
                "reason": adapter_res["reason"],
                "selected": adapter_res["selected"],
                "admission": adapter_res.get("admission"),
                "visual_need": adapter_res["retrieval"]["visual_need"],
                "body": body_d,
                "serialized_bytes": request_bytes(body_d),
                "dispatch_performed": False,
            }, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        v2_adapter_results[qid] = adapter_res

        v2_eval_rows.append({
            "question_id": qid,
            "is_figure_dependent": gold is not None,
            "old_triggered": bool(old_cands),
            "old_rank": old_ranks[0] if old_ranks else None,
            "old_top1": f"{old_cands[0]['document_id']}:p{old_cands[0]['page']}:{old_cands[0]['figure']}" if old_cands else None,
            "rafr_triggered": rafr_ret["triggered"],
            "rafr_need_level": rafr_ret["visual_need"]["need_level"],
            "rafr_triggered_with_cand": bool(rafr_cands),
            "rafr_rank": rafr_ranks[0] if rafr_ranks else None,
            "rafr_top1": f"{rafr_cands[0]['document_id']}:p{rafr_cands[0]['page']}:{rafr_cands[0]['figure']}" if rafr_cands else None,
            "rafr_top1_score": rafr_cands[0]["score"] if rafr_cands else None,
            "rafr_adapter_status": adapter_res["status"],
            "rafr_adapter_reason": adapter_res["reason"],
            "old_v6_status": json.loads((p2 / "native" / f"{qid}_arm_C.json").read_text()).get("status", "enriched"),
        })

    # Build updated 4-arm comparison manifest (preserving exact A, B, C bodies, adding D)
    cfg = json.loads(
        (root / "outputs/research/stage13_table_raster_research/stage13_20261124/builder_protocol/protocol.json").read_text()
    )["limits"]
    limit = WaferLimit(**cfg)
    groups: dict[str, dict[str, Any]] = {}
    arm_details: list[dict[str, Any]] = []
    for item in cohort_v2["questions"]:
        qid = item["id"]
        nat = json.loads((p2 / "native" / f"{qid}.json").read_text(encoding="utf-8"))
        a_body = nat["arm_A_body"]
        for arm in ("A", "B", "C", "D"):
            if arm == "A":
                body, status = a_body, "baseline"
            elif arm in ("B", "C"):
                doc = json.loads((p2 / "native" / f"{qid}_arm_{arm}.json").read_text(encoding="utf-8"))
                body, status = doc["body"], doc.get("status", "enriched")
            else:
                doc = json.loads((arm_d_dir / f"{qid}_arm_D.json").read_text(encoding="utf-8"))
                body, status = doc["body"], doc.get("status", "enriched")
            normalized, reservation = limit.request(body)
            if normalized != body:
                raise ValueError(f"{qid} {arm}: provider-normalized request differs")
            wire = json.dumps(body).encode("utf-8")
            h = hashlib.sha256(wire).hexdigest()
            if h not in groups:
                groups[h] = {
                    "sha256": h,
                    "request_bytes": len(wire),
                    "reservation_usd": str(reservation),
                    "members": [],
                }
            groups[h]["members"].append(f"{qid}:{arm}")
            arm_details.append({
                "qid": qid, "arm": arm, "status": status,
                "request_sha256": h, "request_bytes": len(wire),
            })

    # Also compute 3-arm (A, B, D) deduplicated count & cost (replacing raw V6 C with RAFR+V6 D)
    abd_groups: dict[str, dict[str, Any]] = {}
    for det in arm_details:
        if det["arm"] not in ("A", "B", "D"):
            continue
        h = det["request_sha256"]
        if h not in abd_groups:
            abd_groups[h] = {
                "sha256": h,
                "request_bytes": det["request_bytes"],
                "reservation_usd": groups[h]["reservation_usd"],
                "members": [],
            }
        abd_groups[h]["members"].append(f"{det['qid']}:{det['arm']}")

    total_4arm = sum((Decimal(g["reservation_usd"]) for g in groups.values()), Decimal(0))
    total_3arm_abd = sum((Decimal(g["reservation_usd"]) for g in abd_groups.values()), Decimal(0))
    rafr_manifest = {
        "status": "PREPARED_NO_PAID_CALLS",
        "comparison_4arm": "A=BD_C2_V; B=A+A1-E0; C=A+GAVE V6 (frozen); D=A+RAFR-v1+GAVE V6",
        "comparison_3arm_repaired": "A=BD_C2_V; B=A+A1-E0; D=A+RAFR-v1+GAVE V6",
        "cohort_sha256": hashlib.sha256((p2 / "COHORT_INPUTS_FROZEN.json").read_bytes()).hexdigest(),
        "gold_sha256": hashlib.sha256((p2 / "OFFICIAL_GOLD_FROZEN.csv").read_bytes()).hexdigest(),
        "scorer_sha256": hashlib.sha256((root / "Score.py").read_bytes()).hexdigest(),
        "baseline_and_a1_bodies_preserved": True,
        "frozen_v6_arm_c_preserved": True,
        "planner": cohort_v2["planner"],
        "paid_planner_requests": 0,
        "logical_requests_4arm": len(arm_details),
        "physical_requests_4arm": len(groups),
        "reservation_usd_4arm": str(total_4arm),
        "logical_requests_3arm_ABD": 18,
        "physical_requests_3arm_ABD": len(abd_groups),
        "reservation_usd_3arm_ABD": str(total_3arm_abd),
        "unique_request_groups_4arm": list(groups.values()),
        "unique_request_groups_3arm_ABD": list(abd_groups.values()),
        "arms": arm_details,
        "historical_route_limits": cfg,
        "dispatch_performed": False,
        "stage15_budget_untouched": True,
    }
    (out_dir / "RAFR_COMPARISON_MANIFEST.json").write_text(
        json.dumps(rafr_manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    # ------------------------------------------------------------------
    # 2. Cohort B: stage13 R0 (61 questions: 5 fig + 56 nonvisual)
    # ------------------------------------------------------------------
    s13 = root / "outputs/research/stage13_table_raster_research/stage13_20261124"
    with gzip.open(s13 / "R_BODIES.jsonl.gz", "rt", encoding="utf-8") as fh:
        r0_bodies = {r["question_id"]: r["body"] for line in fh if (r := json.loads(line))["config"] == "R0"}
    r0_rows_meta = {
        r["question_id"]: r
        for line in open(s13 / "R_RESULTS.jsonl", encoding="utf-8")
        if (r := json.loads(line))["config"] == "R0" and r["depth"] == 16
    }

    r0_diag_fig = {x["question_id"]: x for x in diag_cache.get("stage13_r0_figure_items", [])}
    r0_eval_rows = []
    for qid in sorted(r0_bodies):
        body = r0_bodies[qid]
        nodes = r0_rows_meta[qid].get("supplements", [])
        ans_unit = (train_rows.get(qid) or {}).get("answer_unit") or ""
        gold = EVAL_GOLD_FIGURES.get(qid)

        if qid in r0_diag_fig:
            old_top = r0_diag_fig[qid].get("old_top1")
            old_triggered = r0_diag_fig[qid]["old_candidate_count"] > 0
            old_rank = r0_diag_fig[qid]["gold_rank"]
            old_top1_str = f"{old_top['document_id']}:p{old_top['page']}:{old_top['figure']}" if old_top else None
        else:
            # Non-figure baseline aggregate already measured in RECALL_DIAGNOSIS.json (39/56)
            old_triggered = False
            old_rank = None
            old_top1_str = None

        rafr_ret = rank_rafr_candidates(
            body, nodes, root, inventory, answer_unit=ans_unit,
            limit=5, fts_db_path=fts_db, dense_scorer=dense_scorer,
        )
        rafr_cands = rafr_ret["candidates"]
        rafr_ranks = [i + 1 for i, c in enumerate(rafr_cands) if gold and matches_gold_figure(c, gold)]

        # Also check forced ranking on figure-dependent items to separate trigger vs ranking
        forced_rank = None
        if gold is not None:
            forced = rank_rafr_candidates(
                body, nodes, root, inventory, answer_unit=ans_unit,
                limit=5, fts_db_path=fts_db, dense_scorer=dense_scorer, force_retrieve=True,
            )["candidates"]
            fr = [i + 1 for i, c in enumerate(forced) if matches_gold_figure(c, gold)]
            forced_rank = fr[0] if fr else None

        r0_eval_rows.append({
            "question_id": qid,
            "is_figure_dependent": gold is not None,
            "figure_only": bool(gold and gold.get("figure_only")),
            "old_triggered": old_triggered,
            "old_rank": old_rank,
            "old_top1": old_top1_str,
            "rafr_triggered": rafr_ret["triggered"],
            "rafr_need_level": rafr_ret["visual_need"]["need_level"],
            "rafr_triggered_with_cand": bool(rafr_cands),
            "rafr_rank": rafr_ranks[0] if rafr_ranks else None,
            "rafr_forced_rank": forced_rank,
            "rafr_top1": f"{rafr_cands[0]['document_id']}:p{rafr_cands[0]['page']}:{rafr_cands[0]['figure']}" if rafr_cands else None,
            "rafr_top1_score": rafr_cands[0]["score"] if rafr_cands else None,
        })

    # ------------------------------------------------------------------
    # 3. Cohort C: Untouched Validation Cohort (10 remaining Figure=1 + 10 untouched nonvisual)
    # ------------------------------------------------------------------
    used_ids = set(r0_bodies) | {q["id"] for q in cohort_v2["questions"]}
    untouched_fig_ids = sorted(qid for qid in EVAL_GOLD_FIGURES if qid not in used_ids)
    # Select first 10 deterministic untouched nonvisual controls from train_QA.csv
    untouched_non_ids = sorted(
        qid for qid, r in train_rows.items()
        if qid not in used_ids and qid not in EVAL_GOLD_FIGURES and r.get("Figure") != "1"
    )[:10]

    fts_con = sqlite3.connect(str(fts_db))
    untouched_base_cache_path = out_dir / "untouched_baseline_cache.json"
    untouched_base_cache = (
        json.loads(untouched_base_cache_path.read_text(encoding="utf-8"))
        if untouched_base_cache_path.is_file() else {}
    )
    untouched_rows = []
    try:
        for qid in untouched_fig_ids + untouched_non_ids:
            row = train_rows[qid]
            gold = EVAL_GOLD_FIGURES.get(qid)
            body, nodes = _build_offline_bm25_body(qid, row["question"], row.get("answer_unit") or "", fts_con)
            visible_docs = set(REF_ID.findall(body["messages"][1]["content"]))
            gold_doc_vis = bool(gold and gold["document_id"] in visible_docs)

            if qid in untouched_base_cache:
                bc = untouched_base_cache[qid]
                old_triggered = bc["old_triggered"]
                old_rank = bc["old_rank"]
                old_top1_str = bc["old_top1"]
            else:
                old_cands = source_candidates(body, nodes, root, limit=5)
                old_ranks = [i + 1 for i, c in enumerate(old_cands) if gold and matches_gold_figure(c, gold)]
                old_triggered = bool(old_cands)
                old_rank = old_ranks[0] if old_ranks else None
                old_top1_str = f"{old_cands[0]['document_id']}:p{old_cands[0]['page']}:{old_cands[0]['figure']}" if old_cands else None
                untouched_base_cache[qid] = {
                    "old_triggered": old_triggered,
                    "old_rank": old_rank,
                    "old_top1": old_top1_str,
                }

            rafr_ret = rank_rafr_candidates(
                body, nodes, root, inventory, answer_unit=row.get("answer_unit") or "",
                limit=5, fts_db_path=fts_db, dense_scorer=dense_scorer,
            )
            rafr_cands = rafr_ret["candidates"]
            rafr_ranks = [i + 1 for i, c in enumerate(rafr_cands) if gold and matches_gold_figure(c, gold)]

            forced_rank = None
            if gold is not None:
                forced = rank_rafr_candidates(
                    body, nodes, root, inventory, answer_unit=row.get("answer_unit") or "",
                    limit=5, fts_db_path=fts_db, dense_scorer=dense_scorer, force_retrieve=True,
                )["candidates"]
                fr = [i + 1 for i, c in enumerate(forced) if matches_gold_figure(c, gold)]
                forced_rank = fr[0] if fr else None

            untouched_rows.append({
                "question_id": qid,
                "is_figure_dependent": gold is not None,
                "figure_only": bool(gold and gold.get("figure_only")),
                "gold_doc_visible": gold_doc_vis,
                "old_triggered": old_triggered,
                "old_rank": old_rank,
                "old_top1": old_top1_str,
                "rafr_triggered": rafr_ret["triggered"],
                "rafr_need_level": rafr_ret["visual_need"]["need_level"],
                "rafr_triggered_with_cand": bool(rafr_cands),
                "rafr_rank": rafr_ranks[0] if rafr_ranks else None,
                "rafr_forced_rank": forced_rank,
                "rafr_top1": f"{rafr_cands[0]['document_id']}:p{rafr_cands[0]['page']}:{rafr_cands[0]['figure']}" if rafr_cands else None,
                "rafr_top1_score": rafr_cands[0]["score"] if rafr_cands else None,
            })
    finally:
        fts_con.close()
    untouched_base_cache_path.write_text(json.dumps(untouched_base_cache, indent=2) + "\n", encoding="utf-8")

    # ------------------------------------------------------------------
    # 4. Admission Gate Check on Frozen Visual Diagnostic Receipts (16 cases)
    # ------------------------------------------------------------------
    fv = root / "outputs/research/stage14_raster_visual_understanding/final_validation_20261126"
    hi = json.loads((fv / "HOLDOUT_INPUTS.json").read_text(encoding="utf-8"))
    holdout_admission = []
    for case in hi["cases"]:
        cid = case["id"]
        rpath = fv / "visual_receipts" / f"{cid}.json"
        if not rpath.is_file():
            continue
        rec = json.loads(rpath.read_text(encoding="utf-8"))
        ev = rec.get("reconciled_evidence") or rec.get("evidence_json")
        reqs = extract_question_requirements(case["question"], "")
        cand_stub = {
            "document_id": case["source"]["doc"],
            "page": case["source"]["page"],
            "caption": case.get("requirement") or "",
            "section_title": "",
            "compatibility": {"contradictions": [], "entity_hits": []},
        }
        if not ev or rec.get("status") != "ok" or rec.get("eos") is not True:
            admitted = False
            reason = "incomplete_or_missing_receipt"
        else:
            adm = evaluate_evidence_admission(cand_stub, ev, reqs)
            admitted = adm["admitted"]
            reason = "admitted" if admitted else ";".join(
                adm["question_relevance"]["contradictions"] + adm["structural_binding"]["issues"]
            ) or "insufficient"
        holdout_admission.append({
            "id": cid, "class": case["class"],
            "is_negative_control": "negative" in case["class"],
            "admitted": admitted, "reason": reason,
        })

    report = {
        "schema": "wattbot-rafr-validation-v1",
        "elapsed_seconds": round(time.monotonic() - t0, 2),
        "provider_calls": 0,
        "official_pair_v2": {
            "baseline": _recall_metrics(v2_eval_rows, "old_rank"),
            "rafr": _recall_metrics(v2_eval_rows, "rafr_rank"),
            "adapter_enrichment_summary": {
                "old_v6_enriched_figure_dependent": sum(1 for r in v2_eval_rows if r["is_figure_dependent"] and r["old_v6_status"] == "enriched"),
                "old_v6_enriched_nonvisual": sum(1 for r in v2_eval_rows if not r["is_figure_dependent"] and r["old_v6_status"] == "enriched"),
                "rafr_enriched_figure_dependent": sum(1 for r in v2_eval_rows if r["is_figure_dependent"] and r["rafr_adapter_status"] == "enriched"),
                "rafr_enriched_nonvisual": sum(1 for r in v2_eval_rows if not r["is_figure_dependent"] and r["rafr_adapter_status"] == "enriched"),
            },
            "items": v2_eval_rows,
        },
        "stage13_r0": {
            "baseline": diag_cache.get("stage13_r0_summary") or _recall_metrics(r0_eval_rows, "old_rank"),
            "rafr": _recall_metrics(r0_eval_rows, "rafr_rank"),
            "rafr_forced_ranking_only": _recall_metrics(r0_eval_rows, "rafr_forced_rank"),
            "figure_items": [r for r in r0_eval_rows if r["is_figure_dependent"]],
            "nonvisual_triggered_items": [r for r in r0_eval_rows if not r["is_figure_dependent"] and r["rafr_triggered_with_cand"]],
        },
        "untouched_validation_cohort": {
            "note": "Offline FTS5 retrieval context (zero paid calls) for the 10 remaining Figure=1 questions + 10 untouched nonvisual controls.",
            "gold_doc_visible_count": sum(1 for r in untouched_rows if r["is_figure_dependent"] and r["gold_doc_visible"]),
            "baseline": _recall_metrics(untouched_rows, "old_rank"),
            "rafr": _recall_metrics(untouched_rows, "rafr_rank"),
            "rafr_forced_ranking_only": _recall_metrics(untouched_rows, "rafr_forced_rank"),
            "items": untouched_rows,
        },
        "holdout_16_admission_check": {
            "positive_admitted": sum(1 for x in holdout_admission if not x["is_negative_control"] and x["admitted"]),
            "positive_total": sum(1 for x in holdout_admission if not x["is_negative_control"]),
            "negative_controls_rejected": sum(1 for x in holdout_admission if x["is_negative_control"] and not x["admitted"]),
            "negative_controls_total": sum(1 for x in holdout_admission if x["is_negative_control"]),
            "items": holdout_admission,
        },
        "manifest_summary": {
            "logical_4arm": rafr_manifest["logical_requests_4arm"],
            "physical_4arm": rafr_manifest["physical_requests_4arm"],
            "reservation_usd_4arm": rafr_manifest["reservation_usd_4arm"],
            "logical_3arm_ABD": rafr_manifest["logical_requests_3arm_ABD"],
            "physical_3arm_ABD": rafr_manifest["physical_requests_3arm_ABD"],
            "reservation_usd_3arm_ABD": rafr_manifest["reservation_usd_3arm_ABD"],
        },
    }
    (out_dir / "RAFR_VALIDATION_REPORT.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return report


if __name__ == "__main__":
    rep = run_validation(ROOT)
    print("=== OFFICIAL_PAIR_V2 ===")
    print("  BASELINE:", rep["official_pair_v2"]["baseline"])
    print("  RAFR:    ", rep["official_pair_v2"]["rafr"])
    print("  ADAPTER: ", rep["official_pair_v2"]["adapter_enrichment_summary"])
    for it in rep["official_pair_v2"]["items"]:
        print("   ", it["question_id"], f"fig={it['is_figure_dependent']}", "old=", it["old_top1"],
              "rafr_need=", it["rafr_need_level"], "rafr_top1=", it["rafr_top1"],
              "adapter=", it["rafr_adapter_status"], it["rafr_adapter_reason"])

    print("\n=== STAGE13_R0 (61q: 5 fig + 56 nonvisual) ===")
    print("  BASELINE:", rep["stage13_r0"]["baseline"])
    print("  RAFR:    ", rep["stage13_r0"]["rafr"])
    print("  FORCED:  ", rep["stage13_r0"]["rafr_forced_ranking_only"])
    for it in rep["stage13_r0"]["figure_items"]:
        print("   ", it["question_id"], "old_r=", it["old_rank"], "rafr_r=", it["rafr_rank"],
              "forced_r=", it["rafr_forced_rank"], "need=", it["rafr_need_level"], "top1=", it["rafr_top1"])

    print("\n=== UNTOUCHED VALIDATION COHORT (20q: 10 fig + 10 nonvisual) ===")
    print("  gold_doc_visible:", rep["untouched_validation_cohort"]["gold_doc_visible_count"], "/ 10")
    print("  BASELINE:", rep["untouched_validation_cohort"]["baseline"])
    print("  RAFR:    ", rep["untouched_validation_cohort"]["rafr"])
    print("  FORCED:  ", rep["untouched_validation_cohort"]["rafr_forced_ranking_only"])
    for it in rep["untouched_validation_cohort"]["items"]:
        if it["is_figure_dependent"]:
            print("   ", it["question_id"], f"doc_vis={it['gold_doc_visible']}", "old_r=", it["old_rank"],
                  "rafr_r=", it["rafr_rank"], "forced_r=", it["rafr_forced_rank"], "need=", it["rafr_need_level"], "top1=", it["rafr_top1"])

    print("\n=== HOLDOUT 16 ADMISSION ===")
    print(" ", {k: v for k, v in rep["holdout_16_admission_check"].items() if k != "items"})
    print("\n=== MANIFEST ===")
    print(" ", rep["manifest_summary"])
