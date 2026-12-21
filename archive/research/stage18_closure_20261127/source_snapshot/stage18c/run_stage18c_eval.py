"""Stage 18C offline evaluation harness: 77q regression gate (incl. q469), Gate 3 R1 targets,
frozen P0 vs P1 query separation, R1-B stitching, R1-C C2 PUE/WUE, and ECLL Module 3 shadow packer comparison.

100% offline, $0.00 API spend, read-only against FTS5 index and historical artifacts.
"""
from __future__ import annotations

import ast
import csv
import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from repro.stage13 import lexical_ranking as lr  # noqa: E402
from repro.stage16.fusion_packer import RankTracker  # noqa: E402
from repro.stage16.fusion_packer_v2 import fusion_preserving_select_and_pack_v2  # noqa: E402
from repro.stage16.run_controlled_eval import N20_DIR, S13_DIR, _extract_c2_terms  # noqa: E402
from repro.stage18b.demand_manifest import build_demand_manifest  # noqa: E402
from repro.stage18c.c2_unit_recovery import evaluate_c2_unit_gate  # noqa: E402
from repro.stage18c.evidence_bundles import BundleWeights, select_relational_bundle_shadow  # noqa: E402
from repro.stage18c.retrieval_controls import (  # noqa: E402
    TREATMENTS,
    aggregate_cross_query_rrf,
    classify_node_kind,
    run_per_query_retrieval,
)
from repro.stage18c.sentence_stitching import stitch_same_paragraph_neighbors  # noqa: E402

G3_DIR = ROOT / "outputs/research/stage17_finalization/stage17_20261126/gate3_ind_val_60q"
B1_DIR = ROOT / "outputs/research/stage18b1_20261127"


def _parse_ref_set(raw: str) -> set[str]:
    s = (raw or "").strip()
    if not s or s.lower() == "is_blank":
        return set()
    try:
        v = ast.literal_eval(s)
        if isinstance(v, list):
            return {str(x).strip() for x in v if str(x).strip()}
    except Exception:
        pass
    return {s}


def _load_77q_cohort() -> list[dict[str, Any]]:
    train = {r["id"]: r for r in csv.DictReader((ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig"))}
    s13_man = json.loads((S13_DIR / "EVAL_MANIFEST.json").read_text(encoding="utf-8"))["questions"]
    n20_plan = json.loads((N20_DIR / "PLANNER_FREEZE.json").read_text(encoding="utf-8"))["plans"]
    workloads: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in s13_man:
        qid = item["question_id"]
        seen.add(qid)
        workloads.append({
            "question_id": qid,
            "cohort": "stage13_61q",
            "question": train[qid]["question"],
            "answer_unit": train[qid]["answer_unit"],
            "queries": list(item["planner"]["queries"]),
            "gold_docs": set(item.get("gold_documents") or _parse_ref_set(train[qid]["ref_id"])),
            "answer_node_groups": item.get("answer_node_groups") or [],
            "table_evidence": bool(item.get("table_evidence")),
        })
    for item in n20_plan:
        qid = item["question_id"]
        if qid in seen:
            continue
        seen.add(qid)
        workloads.append({
            "question_id": qid,
            "cohort": "native20c_extra_16q",
            "question": train[qid]["question"],
            "answer_unit": train[qid]["answer_unit"],
            "queries": list(item["queries"]),
            "gold_docs": _parse_ref_set(train[qid]["ref_id"]),
            "answer_node_groups": [],
            "table_evidence": bool(train[qid].get("Table") == "1"),
        })
    assert len(workloads) == 77, len(workloads)
    return workloads


def _load_gate3_r1_cohort() -> list[dict[str, Any]]:
    train = {r["id"]: r for r in csv.DictReader((ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig"))}
    traces = {json.loads(l)["qid"]: json.loads(l) for l in (G3_DIR / "failure_audit/EVIDENCE_TRACE.jsonl").read_text().splitlines() if l.strip()}
    handoff = json.loads((B1_DIR / "STAGE18B1_STAGE18C_HANDOFF.json").read_text(encoding="utf-8"))
    target_qids = ["q009", "q156", "q176", "q189", "q221", "q451", "q057", "q138"]
    out = []
    for qid in target_qids:
        tr = traces[qid]
        p0_qs = tr["stage_outputs"]["planner"]["queries"]
        p1_qs = (handoff["frozen_pilot_queries"]["P1"].get(qid) or {}).get("queries")
        gold_nodes = list((tr.get("evidence_spans") or {}).get("gold_corpus_node_ids") or [])
        out.append({
            "question_id": qid,
            "question": train[qid]["question"],
            "answer_unit": train[qid]["answer_unit"],
            "gold_docs": _parse_ref_set(train[qid]["ref_id"]),
            "gold_nodes": gold_nodes,
            "p0_queries": p0_qs,
            "p1_queries": p1_qs,
        })
    return out


def _group_recall(node_ids: set[str], groups: list[list[str]]) -> tuple[int, int]:
    if not groups:
        return 0, 0
    hit = sum(1 for g in groups if any(n in node_ids for n in g))
    return hit, len(groups)


def main(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(f"file:{lr.FTS.as_posix()}?mode=ro", uri=True)
    idx = lr.Index(db)

    # Load compact node metadata/text lookup for kind classification, stitching, and shadow packing
    rows_fts = db.execute("SELECT node_id, document_id, page, kind, text FROM node_fts").fetchall()
    node_lookup: dict[str, dict[str, Any]] = {}
    kind_of: dict[str, str] = {}
    for nid, doc_id, page, rk, txt in rows_fts:
        node_lookup[nid] = {"node_id": nid, "document_id": doc_id, "page": page, "kind": rk, "text": txt}
        kind_of[nid] = classify_node_kind(nid, rk, txt)

    # Cache per-query BM25 (SQLite FTS5) and BM25L rankings up to depth 192
    q_rank_cache: dict[str, tuple[list[str], list[str]]] = {}

    def get_rankings(query: str) -> tuple[list[str], list[str]]:
        if query not in q_rank_cache:
            bm25 = lr.sqlite_rank(db, query, depth=192)
            bm25l = idx.score(query, "BM25L_default")[0][:192]
            q_rank_cache[query] = (bm25, bm25l)
        return q_rank_cache[query]

    workloads_77 = _load_77q_cohort()
    g3_targets = _load_gate3_r1_cohort()

    # Pre-warm rankings for all 77q + Gate 3 P0/P1 queries
    all_queries: set[str] = set()
    for w in workloads_77:
        all_queries.update(w["queries"])
    for g in g3_targets:
        all_queries.update(g["p0_queries"])
        if g["p1_queries"]:
            all_queries.update(g["p1_queries"])
    for q in sorted(all_queries):
        get_rankings(q)
    db.close()

    # --------------------------------------------------------- 1. 77q Retrieval Ablations + q469 Guard
    ablation_rows: list[dict[str, Any]] = []
    baseline_by_q: dict[str, list[dict[str, Any]]] = {}
    q469_report: dict[str, Any] = {}
    agg_by_treatment_q: dict[tuple[str, str], list[dict[str, Any]]] = {}

    for tname, tcfg in TREATMENTS.items():
        gold_doc_hits = 0
        gold_doc_total = 0
        grp_hits = 0
        grp_total = 0
        full_grp_q = 0
        judged_q = 0
        total_cands = 0
        off_gold_cands = 0
        short_nodes_kept = 0
        table_nodes_kept = 0
        churn_vals = []
        rank_disp_vals = []
        q469_ok = True

        for w in workloads_77:
            qid = w["question_id"]
            pq_hits = [run_per_query_retrieval(*get_rankings(q), tcfg, kind_of=kind_of) for q in w["queries"]]
            agg = aggregate_cross_query_rrf(pq_hits, k=tcfg.rrf_k)
            agg_by_treatment_q[(tname, qid)] = agg
            if tname == "B0_baseline_F1":
                baseline_by_q[qid] = agg

            cand_ids = {x["node_id"] for x in agg}
            cand_docs = {node_lookup[n]["document_id"] for n in cand_ids if n in node_lookup}
            gdocs = w["gold_docs"]
            gold_doc_hits += len(gdocs & cand_docs)
            gold_doc_total += len(gdocs)
            gh, gt = _group_recall(cand_ids, w["answer_node_groups"])
            if gt:
                judged_q += 1
                grp_hits += gh
                grp_total += gt
                if gh == gt:
                    full_grp_q += 1
            total_cands += len(agg)
            off_gold_cands += sum(1 for x in agg if node_lookup.get(x["node_id"], {}).get("document_id") not in gdocs)
            short_nodes_kept += sum(1 for x in agg if x["node_kind"] == "sentence")
            table_nodes_kept += sum(1 for x in agg if x["node_kind"] == "table_structural")

            # Candidate churn & rank displacement vs B0
            b0_ids = {x["node_id"] for x in baseline_by_q[qid]}
            b0_rank = {x["node_id"]: x["agg_rank"] for x in baseline_by_q[qid]}
            t_rank = {x["node_id"]: x["agg_rank"] for x in agg}
            union = b0_ids | cand_ids
            churn_vals.append(1.0 - (len(b0_ids & cand_ids) / len(union)) if union else 0.0)
            for grp in w["answer_node_groups"]:
                b0_best = min((b0_rank[n] for n in grp if n in b0_rank), default=None)
                t_best = min((t_rank[n] for n in grp if n in t_rank), default=None)
                if b0_best is not None and t_best is not None:
                    rank_disp_vals.append(t_best - b0_best)

            if qid == "q469":
                q469_grps = w["answer_node_groups"]
                q469_ranks = {n: t_rank.get(n) for grp in q469_grps for n in grp}
                q469_ok = all(any(n in cand_ids for n in grp) for grp in q469_grps)
                q469_report[tname] = {
                    "all_gold_groups_present": q469_ok,
                    "gold_node_agg_ranks": q469_ranks,
                    "candidate_count": len(agg),
                    "sentence_count": sum(1 for x in agg if x["node_kind"] == "sentence"),
                    "paragraph_count": sum(1 for x in agg if x["node_kind"] == "paragraph"),
                    "table_count": sum(1 for x in agg if x["node_kind"] == "table_structural"),
                    "off_gold_candidates": sum(1 for x in agg if node_lookup.get(x["node_id"], {}).get("document_id") not in gdocs),
                }

        b0_off = ablation_rows[0]["off_gold_cands_mean"] if ablation_rows else round(off_gold_cands / 77.0, 2)
        ablation_rows.append({
            "treatment": tname,
            "mode": tcfg.mode,
            "fusion_list_depth": tcfg.fusion_list_depth,
            "handoff_limit": tcfg.handoff_limit,
            "kind_aware": tcfg.kind_aware,
            "gold_doc_recall_77q": round(gold_doc_hits / gold_doc_total, 4),
            "gold_group_recall_49q": round(grp_hits / grp_total, 4),
            "full_group_questions_49q": f"{full_grp_q}/{judged_q}",
            "mean_candidates": round(total_cands / 77.0, 2),
            "off_gold_cands_mean": round(off_gold_cands / 77.0, 2),
            "off_gold_delta_vs_B0": round((off_gold_cands / 77.0) - b0_off, 2),
            "mean_churn_vs_B0": round(sum(churn_vals) / len(churn_vals), 4),
            "mean_gold_rank_disp_vs_B0": round(sum(rank_disp_vals) / len(rank_disp_vals), 3) if rank_disp_vals else 0.0,
            "mean_sentence_nodes": round(short_nodes_kept / 77.0, 2),
            "mean_table_nodes": round(table_nodes_kept / 77.0, 2),
            "q469_pass": q469_ok,
        })

    with (out_dir / "STAGE18C_RETRIEVAL_ABLATION.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(ablation_rows[0]))
        w.writeheader()
        w.writerows(ablation_rows)

    # --------------------------------------------------------- 2. Gate 3 R1 + Frozen P0 vs P1 Comparison
    g3_results: list[dict[str, Any]] = []
    for g in g3_targets:
        qid = g["question_id"]
        for qset_name, qlist in (("P0_frozen", g["p0_queries"]), ("P1_frozen", g["p1_queries"])):
            if not qlist:
                continue
            per_t: dict[str, Any] = {}
            for tname in ("B0_baseline_F1", "T1_depth192", "T2_cutoff24", "T2_cutoff32", "T3_kind_aware_16", "T3b_kind_guard_tbl2", "T4_combined_kind24", "T4b_depth192_tbl2"):
                tcfg = TREATMENTS[tname]
                pq_hits = [run_per_query_retrieval(*get_rankings(q), tcfg, kind_of=kind_of) for q in qlist]
                agg = aggregate_cross_query_rrf(pq_hits, k=tcfg.rrf_k)
                rmap = {x["node_id"]: x["agg_rank"] for x in agg}
                docs = {node_lookup[x["node_id"]]["document_id"] for x in agg if x["node_id"] in node_lookup}
                per_t[tname] = {
                    "gold_nodes_found": {n: rmap.get(n) for n in g["gold_nodes"]},
                    "gold_docs_found": sorted(g["gold_docs"] & docs),
                    "gold_docs_missing": sorted(g["gold_docs"] - docs),
                    "cand_count": len(agg),
                }
            g3_results.append({"question_id": qid, "query_set": qset_name, "queries": qlist, "treatments": per_t})

    # --------------------------------------------------------- 3. R1-B Same-Paragraph Stitching Eval
    r1b_targets = ["ebert2024:sec6:p6:s245", "patterson2021:sec4:p10:s91", "gao2025:sec21:p44:s275"]
    r1b_examples = {nid: stitch_same_paragraph_neighbors(nid, node_lookup).to_dict() for nid in r1b_targets}
    # Measure byte growth across 77q top-16 B0 sentence nodes
    st_count = 0
    st_checked = 0
    st_growth_bytes = []
    for w in workloads_77:
        for item in baseline_by_q[w["question_id"]][:16]:
            nid = item["node_id"]
            if kind_of.get(nid) == "sentence":
                st_checked += 1
                st = stitch_same_paragraph_neighbors(nid, node_lookup)
                if st.was_stitched:
                    st_count += 1
                    st_growth_bytes.append(len(st.stitched_text.encode("utf-8")) - len(st.original_anchor_text.encode("utf-8")))
    r1b_summary = {
        "examples": r1b_examples,
        "cohort_77q_top16_sentence_nodes_checked": st_checked,
        "stitched_count": st_count,
        "stitched_rate": round(st_count / max(1, st_checked), 4),
        "mean_byte_growth_when_stitched": round(sum(st_growth_bytes) / max(1, len(st_growth_bytes)), 1),
    }

    # --------------------------------------------------------- 4. R1-C C2 PUE/WUE Unit Recovery Eval
    r1c_cases = [
        ("q189_pue_patterson2021_s91_s92", "What is the datacenter PUE reported for 2020?",
         node_lookup["patterson2021:sec4:p10:s91"]["text"] + " " + node_lookup["patterson2021:sec4:p10:s92"]["text"]
         + " " + node_lookup["patterson2021:sec4:p10:s90"]["text"]),
        ("q189_pue_patterson2021_s94", "What is the Iowa datacenter PUE?", node_lookup["patterson2021:sec4:p10:s94"]["text"]),
        ("q029_wue_amazon2023", "What is AWS data center WUE?", "AWS reports a water-use effectiveness (WUE) of 0.18 L/kWh."),
        ("q221_energy_gao2025", "What is the pre-training energy of BLOOM in MWh?", node_lookup["gao2025:sec21:p44:s275"]["text"][:400]),
        ("neg_cross_pue_on_wue", "What is the datacenter PUE?", "AWS reports a water-use effectiveness (WUE) of 0.18 L/kWh."),
        ("neg_cross_wue_on_pue", "What is the datacenter WUE?", "The Google Iowa datacenter PUE is 1.11."),
        ("neg_gpu_hours_not_pue", "What is the datacenter PUE?", "Training GPT-3 required 355 GPU-years and 1287 MWh."),
    ]
    r1c_results = [
        {"case_id": cid, "question": q, **evaluate_c2_unit_gate(q, txt)}
        for cid, q, txt in r1c_cases
    ]

    # --------------------------------------------------------- 5. ECLL Module 3 Bundle vs Packer V2 Shadow Comparison (77q)
    packer_rows: list[dict[str, Any]] = []
    weight_configs = [
        BundleWeights(0.35, 0.35, 0.25, 0.20, name="balanced_full"),
        BundleWeights(0.50, 0.50, 0.00, 0.00, name="ablation_no_K_no_D"),
        BundleWeights(0.35, 0.35, 0.25, 0.00, name="ablation_no_D"),
        BundleWeights(0.00, 1.00, 0.00, 0.00, name="ablation_relevance_only"),
    ]
    weight_agg: dict[str, dict[str, float]] = {}

    for wcfg in weight_configs:
        pv2_grp_hits = bdl_grp_hits = grp_tot = 0
        pv2_bytes_sum = bdl_bytes_sum = 0
        pv2_off_sum = bdl_off_sum = 0
        bdl_u_sum = bdl_c_sum = bdl_k_sum = bdl_d_sum = 0.0
        pv2_q469 = bdl_q469 = True

        for w in workloads_77:
            qid = w["question_id"]
            agg = agg_by_treatment_q[("T4b_depth192_tbl2", qid)]
            # Build snippet objects for canonical Packer V2 and dict records for shadow bundle selector
            cands_snip = []
            cands_dict = []
            tracker = RankTracker()
            for item in agg:
                nid = item["node_id"]
                info = node_lookup.get(nid)
                if not info:
                    continue
                sn = SimpleNamespace(
                    node_id=nid,
                    text=info["text"],
                    metadata={"document_id": info["document_id"], "page": info["page"]},
                )
                cands_snip.append(sn)
                cands_dict.append({**info, "agg_rank": item["agg_rank"]})
            tracker.record_aggregated(cands_snip)

            def _req_bytes(snips):
                return sum(len((getattr(s, "text", "") or "").encode("utf-8")) + 64 for s in snips)

            pv2_sel, pv2_rcpt = fusion_preserving_select_and_pack_v2(
                [], cands_snip, w["queries"],
                request_bytes=_req_bytes,
                supplemental_byte_budget=20_000,
                max_supplemental_spans=16,
                rank_tracker=tracker,
                c2_requirement_terms=_extract_c2_terms(w["question"]),
            )
            pv2_ids = {s.node_id for s in pv2_sel}
            pv2_bytes = pv2_rcpt["supplemental_request_bytes"]

            manifest = build_demand_manifest(
                qid=qid, question=w["question"], answer_unit=w["answer_unit"],
                planner_queries=w["queries"], planner_status="success", planner_provenance="stage18c_frozen_77q",
            )
            bdl = select_relational_bundle_shadow(
                dense_nodes=[], candidate_nodes=cands_dict, manifest=manifest,
                supplemental_byte_budget=20_000, max_supplemental_spans=16, weights=wcfg,
            )
            bdl_ids = set(bdl["selected_node_ids"])
            bdl_bytes = bdl["supplemental_bytes_used"]

            gdocs = w["gold_docs"]
            pv2_off = sum(1 for n in pv2_ids if node_lookup.get(n, {}).get("document_id") not in gdocs)
            bdl_off = sum(1 for n in bdl_ids if node_lookup.get(n, {}).get("document_id") not in gdocs)
            p_gh, gt = _group_recall(pv2_ids, w["answer_node_groups"])
            b_gh, _ = _group_recall(bdl_ids, w["answer_node_groups"])

            pv2_grp_hits += p_gh
            bdl_grp_hits += b_gh
            grp_tot += gt
            pv2_bytes_sum += pv2_bytes
            bdl_bytes_sum += bdl_bytes
            pv2_off_sum += pv2_off
            bdl_off_sum += bdl_off
            bdl_u_sum += bdl["objective"]["U"]
            bdl_c_sum += bdl["objective"]["C"]
            bdl_k_sum += bdl["objective"]["K"]
            bdl_d_sum += bdl["objective"]["D"]

            if qid == "q469":
                pv2_q469 = (p_gh == gt)
                bdl_q469 = (b_gh == gt)

            if wcfg.name == "balanced_full":
                packer_rows.append({
                    "question_id": qid,
                    "cohort": w["cohort"],
                    "pv2_selected_count": len(pv2_ids),
                    "pv2_bytes": pv2_bytes,
                    "pv2_gold_groups_hit": f"{p_gh}/{gt}",
                    "pv2_off_gold_spans": pv2_off,
                    "bundle_selected_count": bdl["selected_count"],
                    "bundle_bytes": bdl_bytes,
                    "bundle_gold_groups_hit": f"{b_gh}/{gt}",
                    "bundle_off_gold_spans": bdl_off,
                    "bundle_U": bdl["objective"]["U"],
                    "bundle_C": bdl["objective"]["C"],
                    "bundle_R": bdl["objective"]["R"],
                    "bundle_K": bdl["objective"]["K"],
                    "bundle_D": bdl["objective"]["D"],
                    "bundle_cross_doc": bdl["cross_document_bundle"],
                    "bundle_relations": "|".join(bdl["relations_preserved"]),
                    "overlap_ids_count": len(pv2_ids & bdl_ids),
                })

        weight_agg[wcfg.name] = {
            "weights": wcfg.to_dict(),
            "pv2_group_recall_49q": round(pv2_grp_hits / max(1, grp_tot), 4),
            "bundle_group_recall_49q": round(bdl_grp_hits / max(1, grp_tot), 4),
            "pv2_mean_bytes": round(pv2_bytes_sum / 77.0, 1),
            "bundle_mean_bytes": round(bdl_bytes_sum / 77.0, 1),
            "pv2_mean_off_gold": round(pv2_off_sum / 77.0, 2),
            "bundle_mean_off_gold": round(bdl_off_sum / 77.0, 2),
            "bundle_mean_U": round(bdl_u_sum / 77.0, 4),
            "bundle_mean_C": round(bdl_c_sum / 77.0, 4),
            "bundle_mean_K": round(bdl_k_sum / 77.0, 4),
            "bundle_mean_D": round(bdl_d_sum / 77.0, 4),
            "pv2_q469_pass": pv2_q469,
            "bundle_q469_pass": bdl_q469,
        }

    with (out_dir / "STAGE18C_PACKER_COMPARISON.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(packer_rows[0]))
        w.writeheader()
        w.writerows(packer_rows)

    summary = {
        "ablation_77q": ablation_rows,
        "q469_detail": q469_report,
        "gate3_r1_and_p0_vs_p1": g3_results,
        "r1b_stitching": r1b_summary,
        "r1c_c2_pue_wue": r1c_results,
        "bundle_weight_ablations_77q": weight_agg,
    }
    (out_dir / "eval_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    print("=== 77q RETRIEVAL ABLATIONS ===")
    for r in ablation_rows:
        print(f"  {r['treatment']:20s} | docRec={r['gold_doc_recall_77q']} grpRec={r['gold_group_recall_49q']} ({r['full_group_questions_49q']}) | cands={r['mean_candidates']} offGold={r['off_gold_cands_mean']} (d={r['off_gold_delta_vs_B0']:+}) | sent={r['mean_sentence_nodes']} tbl={r['mean_table_nodes']} | q469={r['q469_pass']}")
    print("\n=== BUNDLE WEIGHT ABLATIONS (77q) ===")
    for k, v in weight_agg.items():
        print(f"  {k:24s} | pv2Rec={v['pv2_group_recall_49q']} bdlRec={v['bundle_group_recall_49q']} | pv2B={v['pv2_mean_bytes']} bdlB={v['bundle_mean_bytes']} | pv2Off={v['pv2_mean_off_gold']} bdlOff={v['bundle_mean_off_gold']} | q469 pv2={v['pv2_q469_pass']} bdl={v['bundle_q469_pass']}")
    print("\n=== GATE 3 R1 + P0 vs P1 ===")
    for g in g3_results:
        b0 = g["treatments"]["B0_baseline_F1"]["gold_nodes_found"]
        t2 = g["treatments"]["T2_cutoff24"]["gold_nodes_found"]
        t3 = g["treatments"]["T3b_kind_guard_tbl2"]["gold_nodes_found"]
        t4 = g["treatments"]["T4b_depth192_tbl2"]["gold_nodes_found"]
        print(f"  {g['question_id']} [{g['query_set']:9s}] B0={b0} | T2_24={t2} | T3b_tbl2={t3} | T4b_192_tbl2={t4}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
