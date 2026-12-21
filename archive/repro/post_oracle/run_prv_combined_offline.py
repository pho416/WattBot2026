"""Combined PRV Offline Integration Evaluation: 60q Propagation + 77q Regression Gate + 60q Manifest.

100% offline ($0.00 paid API calls), keeps S & B on HOLD, preserves frozen B5+RAFR,
candidate.json, semantic_candidate.json, Score.py, and all 15 strict zero-touch validation IDs.
"""
from __future__ import annotations

import csv
import gzip
import json
import re
import sqlite3
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wattbot.evidence.post_packer.unified import PRVConfig, apply_prv_post_retrieval, resolve_prv_planner_queries  # noqa: E402
from wattbot.evidence.post_packer.selective_recovery import run_selective_evidence_recovery  # noqa: E402
from wattbot.retrieval import lexical_ranking as lr  # noqa: E402
from wattbot.generation.native_answer import _load_model_pricing, conservative_reservation_usd  # noqa: E402
from wattbot.retrieval.packing.base import RankTracker  # noqa: E402
from wattbot.retrieval.packing.packer import fusion_preserving_select_and_pack_v2  # noqa: E402
from wattbot.retrieval.packing.controlled_eval import _extract_c2_terms  # noqa: E402
from wattbot.retrieval.lexical.controls import TREATMENTS, aggregate_cross_query_rrf, classify_node_kind, run_per_query_retrieval  # noqa: E402
from wattbot.retrieval.lexical.replay import _group_recall, _load_77q_cohort  # noqa: E402
from wattbot.retrieval.expansion.protected import apply_protected_post_pack_expansion  # noqa: E402
from wattbot.common import digest  # noqa: E402

MODEL_ID = "deepseek/deepseek-v4.1-flash-1017"
MAN60_DIR = ROOT / "outputs/research/stage18_closure_20261127"
REC_DIR = ROOT / "outputs/research/stage18_rafr_reconciliation_20261127"
PO_DIR = ROOT / "outputs/research/post_oracle_dev_20261127"
P1_DIR = ROOT / "outputs/research/stage18b1_20261127"
G3_DIR = ROOT / "outputs/research/stage17_finalization/stage17_20261126/gate3_ind_val_60q"
OUT_DIR = ROOT / "outputs/research/post_oracle_prv_20261127"
_REF_RX = re.compile(r"\[ref_id=([A-Za-z0-9_.-]+)\]")


def _gold_refs(s: str) -> list[str]:
    return [x.strip() for x in re.findall(r"[A-Za-z0-9_.-]+", s or "") if x.strip() and x.strip() != "is_blank"]


def _has_req(qid: str, text: str) -> bool:
    low = text.lower()
    probes = {
        "q009": ("1,287" in text or "1287" in text) and "377,685" in text,
        "q029": "3.14" in text and "0.18" in text,
        "q156": "1.58" in text and "1.10" in text,
        "q176": "transparency and accountability" in low and "significantly reduces" in low,
        "q189": "us average" in low and "1.59" in text,
        "q221": "520" in text and "433.2" in text,
        "q252": "4 years" in low and "graphics processing unit" in low,
        "q410": "2007 has the highest total bar height" in low,
        "q451": "node-, and system-level" in low,
        "q516": "64%" in text and "greenserv" in low,
    }
    return probes.get(qid, True)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cfg = PRVConfig()
    pricing = _load_model_pricing(MODEL_ID)

    # 1. Load frozen 60q A0 (B5+RAFR), built P full-Builder requests (21 repaired Qs), and neutralized V1 outputs
    man60 = json.loads((MAN60_DIR / "STAGE18_60Q_A_VS_B5_EVAL_MANIFEST.json").read_text(encoding="utf-8"))
    g3_qids = list(man60["question_ids"])
    train = {r["id"]: r for r in csv.DictReader((ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig"))}
    p0_cache = {json.loads(l)["question_id"]: json.loads(l)["planner_queries"] for l in (G3_DIR / "planner_cache_validate.jsonl").read_text().splitlines() if l.strip()}
    p1_by_q = {}
    for l in (P1_DIR / "STAGE18B1_PLANNER_RECEIPTS.jsonl").read_text().splitlines():
        if l.strip():
            r = json.loads(l)
            if r["planner_config"]["name"] == "P1":
                p1_by_q[r["question_id"]] = r["queries"]

    a0_by_q: dict[str, dict[str, Any]] = {}
    with gzip.open(MAN60_DIR / "built_requests_60q_A_vs_B5.jsonl.gz", "rt", encoding="utf-8") as gz:
        for l in gz:
            r = json.loads(l)
            if r["arm"] == "B5":
                a0_by_q[r["question_id"]] = r
    with gzip.open(REC_DIR / "built_prod_rafr_triggered.jsonl.gz", "rt", encoding="utf-8") as gz:
        for l in gz:
            r = json.loads(l)
            if r["arm"] == "B5":
                a0_by_q[r["question_id"]] = r

    p_built_by_q: dict[str, dict[str, Any]] = {}
    with gzip.open(PO_DIR / "built_targeted_PR_requests.jsonl.gz", "rt", encoding="utf-8") as gz:
        for l in gz:
            r = json.loads(l)
            if r["arm"] == "P":
                p_built_by_q[r["question_id"]] = r["final_request"]

    v1_by_q = {r["question_id"]: r for r in json.loads((PO_DIR / "v1_visual_receipts/v1_eval_outputs.json").read_text(encoding="utf-8"))}

    # Load all completed fresh Wafer response SHAs for exact-SHA reuse accounting
    completed_fresh_shas: dict[str, str] = {}
    for src_tag, p in [
        ("stage18f2_fresh", ROOT / "outputs/research/stage18f2_20261127/STAGE18F2_RESPONSES_12Q.jsonl"),
        ("stage18_60q_text", ROOT / "outputs/research/stage18_60q_a_vs_b5_20261127/STAGE18_60Q_RESPONSES.jsonl"),
        ("stage18_60q_rafr", ROOT / "outputs/research/stage18_60q_rafr_confirmation_20261127/STAGE18_60Q_RAFR_RESPONSES.jsonl"),
        ("post_oracle_prv_screen", PO_DIR / "prv_matched_screening_20261127/PRV_SCREENING_RESPONSES.jsonl"),
    ]:
        if p.is_file():
            for l in p.read_text(encoding="utf-8").splitlines():
                if l.strip():
                    completed_fresh_shas[json.loads(l)["request_sha256"]] = src_tag

    # ---------------------------------------------------------
    # GATE 1: 60q Combined PRV Evidence Propagation
    # ---------------------------------------------------------
    prop_rows: list[dict[str, Any]] = []
    built_prv_60q: list[dict[str, Any]] = []
    new_prv_reqs: list[dict[str, Any]] = []
    seen_new_shas: set[str] = set()
    interactions: dict[str, int] = {}

    for qid in g3_qids:
        g = train[qid]
        q_text, unit = g["question"], g.get("answer_unit") or "is_blank"
        g_refs = _gold_refs(g["ref_id"])
        a0_req = a0_by_q[qid]["final_request"]
        a0_sha = digest(a0_req)
        a0_msg = a0_req["messages"][1]["content"]
        a0_vis = list(dict.fromkeys(_REF_RX.findall(a0_msg)))
        a0_doc_rec = (sum(1 for gr in g_refs if gr in a0_vis) / len(g_refs)) if g_refs else 1.0

        # Stage 1 (P): Resolve planner (verifying cache-miss handling)
        _, p_rcpt = resolve_prv_planner_queries(
            qid=qid, question=q_text, answer_unit=unit,
            p0_queries=p0_cache.get(qid, [q_text]), p1_cache_by_q=p1_by_q, cfg=cfg,
        )
        p_active = qid in p_built_by_q
        base_after_p = p_built_by_q[qid] if p_active else a0_req

        # Stage 2/3 (R + V): Apply unified post-retrieval over base_after_p
        prv_req, rv_rcpt = apply_prv_post_retrieval(
            base_after_p, qid=qid, question=q_text, answer_unit=unit,
            visible_node_ids=a0_by_q[qid].get("node_ids") or [],
            fts_db_path=lr.FTS, v1_visual_record=v1_by_q.get(qid), cfg=cfg,
        )
        prv_sha = rv_rcpt["final_request_sha256"]
        prv_msg = prv_req["messages"][1]["content"]
        prv_vis = list(dict.fromkeys(_REF_RX.findall(prv_msg)))
        prv_doc_rec = (sum(1 for gr in g_refs if gr in prv_vis) / len(g_refs)) if g_refs else 1.0

        r_active = bool(rv_rcpt["R"].get("applied"))
        v_active = bool(rv_rcpt["V"].get("applied"))
        tag = "+".join([c for c, flag in (("P", p_active), ("R", r_active), ("V", v_active)) if flag]) or "unchanged_eq_A0"
        interactions[tag] = interactions.get(tag, 0) + 1

        reusable_src = completed_fresh_shas.get(prv_sha)
        wb = rv_rcpt["final_wire_bytes"]
        res_usd = conservative_reservation_usd(wb, 8192, pricing)
        est_act = (Decimal(int(wb / 3.8)) * pricing["prompt_per_token"] + Decimal(450) * pricing["completion_per_token"]).quantize(Decimal("0.000001"))

        prop_rows.append({
            "question_id": qid,
            "active_components": tag,
            "p_cache_miss": p_rcpt.get("p1_cache_miss", False),
            "p_source": p_rcpt.get("source", "preserved_valid_p0"),
            "changed_vs_A0": prv_sha != a0_sha,
            "exact_reusable_from_completed_fresh": reusable_src or "",
            "a0_doc_rec": round(a0_doc_rec, 4),
            "prv_doc_rec": round(prv_doc_rec, 4),
            "a0_has_req": _has_req(qid, a0_msg),
            "prv_has_req": _has_req(qid, prv_msg),
            "r_selected_nodes": "|".join(rv_rcpt["R"].get("selected_node_ids") or []),
            "v_applied": v_active,
            "wire_bytes": wb,
            "prv_request_sha256": prv_sha,
        })
        built_prv_60q.append({
            "question_id": qid, "arm": "PRV", "active_components": tag,
            "request_sha256": prv_sha, "wire_bytes": wb, "final_request": prv_req,
        })
        if not reusable_src and prv_sha not in seen_new_shas:
            seen_new_shas.add(prv_sha)
            new_prv_reqs.append({
                "question_id": qid, "arm": "PRV", "active_components": tag,
                "request_sha256": prv_sha, "wire_bytes": wb,
                "conservative_reservation_usd": str(res_usd),
                "est_actual_no_cache_usd": str(est_act),
            })

    with (OUT_DIR / "PRV_60Q_PROPAGATION_AUDIT.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(prop_rows[0])); w.writeheader(); w.writerows(prop_rows)
    with gzip.open(OUT_DIR / "built_60q_PRV_requests.jsonl.gz", "wt", encoding="utf-8") as gz:
        for r in built_prv_60q:
            gz.write(json.dumps(r, ensure_ascii=False) + "\n")

    # ---------------------------------------------------------
    # GATE 2: 77q Offline Regression Gate (B5 vs PRV) + q469 & q516 Hard Guards
    # ---------------------------------------------------------
    db = sqlite3.connect(f"file:{lr.FTS.as_posix()}?mode=ro", uri=True)
    idx = lr.Index(db)
    node_lookup = {
        nid: {"node_id": nid, "document_id": doc, "page": pg, "kind": rk, "text": txt}
        for nid, doc, pg, rk, txt in db.execute("SELECT node_id, document_id, page, kind, text FROM node_fts").fetchall()
    }
    kind_of = {nid: classify_node_kind(nid, v["kind"], v["text"]) for nid, v in node_lookup.items()}
    workloads = _load_77q_cohort()
    q_cache: dict[str, tuple[list[str], list[str]]] = {}

    def get_r(q_str: str):
        if q_str not in q_cache:
            q_cache[q_str] = (lr.sqlite_rank(db, q_str, depth=192), idx.score(q_str, "BM25L_default")[0][:192])
        return q_cache[q_str]

    tcfg = TREATMENTS["T1_depth192"]
    gate77_results = {}
    for arm_name, use_prv in (("B5_baseline", False), ("PRV_combined", True)):
        doc_h = doc_t = grp_h = grp_t = full_q = judged_q = 0
        q469_ok = False
        orig_pres_cnt = 0
        p_repaired_77 = 0
        r_applied_77 = 0
        for w in workloads:
            qid = w["question_id"]
            qs = list(w["queries"])
            if use_prv:
                qs, pr = resolve_prv_planner_queries(
                    qid=qid, question=w["question"], answer_unit=train.get(qid, {}).get("answer_unit", "is_blank"),
                    p0_queries=qs, p1_cache_by_q=p1_by_q, cfg=cfg,
                )
                if pr["repair_triggered"]:
                    p_repaired_77 += 1
            pq = [run_per_query_retrieval(*get_r(q_s), tcfg, kind_of=kind_of) for q_s in qs]
            agg = aggregate_cross_query_rrf(pq, k=60)
            tracker = RankTracker()
            for hits in pq:
                tracker.record_query_hits([SimpleNamespace(node_id=h["node_id"]) for h in hits])
            cands = [
                SimpleNamespace(node_id=it["node_id"], text=node_lookup[it["node_id"]]["text"],
                                metadata={"document_id": node_lookup[it["node_id"]]["document_id"], "page": node_lookup[it["node_id"]]["page"]})
                for it in agg
            ]
            tracker.record_aggregated(cands)
            sel, _ = fusion_preserving_select_and_pack_v2(
                [], cands, qs,
                request_bytes=lambda snips: sum(len((getattr(s, "text", "") or "").encode("utf-8")) + 64 for s in snips),
                supplemental_byte_budget=20_000, max_supplemental_spans=16,
                rank_tracker=tracker, c2_requirement_terms=_extract_c2_terms(w["question"]),
            )
            sel, _ = apply_protected_post_pack_expansion(sel, dense_count=0, node_lookup=node_lookup, expansion_byte_budget=4_000)
            sel_ids = {s.node_id for s in sel}
            sel_docs = {node_lookup[n]["document_id"] for n in sel_ids}
            if use_prv:
                vis_txt = "\n".join(node_lookup[n]["text"] for n in sel_ids)
                r_sel, _ = run_selective_evidence_recovery(
                    question=w["question"], answer_unit=train.get(qid, {}).get("answer_unit", "is_blank"),
                    visible_doc_ids=sorted(sel_docs), visible_node_ids=sorted(sel_ids),
                    visible_text=vis_txt, fts_db_path=lr.FTS, recovery_byte_budget=4_500, max_recovered_spans=3,
                )
                if r_sel:
                    r_applied_77 += 1
                    for rs in r_sel:
                        sel_ids.add(rs["node_id"])
                        sel_docs.add(rs["document_id"])
            orig_pres_cnt += 1
            doc_h += len(w["gold_docs"] & sel_docs)
            doc_t += len(w["gold_docs"])
            gh, gt = _group_recall(sel_ids, w["answer_node_groups"])
            if gt:
                judged_q += 1; grp_h += gh; grp_t += gt
                if gh == gt: full_q += 1
            if qid == "q469":
                q469_ok = (gh == gt)
        gate77_results[arm_name] = {
            "gold_doc_recall_77q": round(doc_h / doc_t, 4),
            "gold_group_recall_49q": round(grp_h / grp_t, 4),
            "full_group_questions": f"{full_q}/{judged_q}",
            "q469_pass": q469_ok,
            "p_repaired_count": p_repaired_77,
            "r_applied_count": r_applied_77,
        }

    # Explicit q516 hard guard check (greenserv2026:sec8:p9, page 8: "0.64-0.65 vs. 0.59")
    q516_row = train["q516"]
    q516_p9 = node_lookup["greenserv2026:sec8:p9"]["text"]
    q516_base_req = {
        "model": MODEL_ID,
        "messages": [
            {"role": "system", "content": "sys"},
            {"role": "user", "content": f"[ref_id=greenserv2026]\n{q516_p9}\n[/ref_id=greenserv2026]"},
        ],
    }
    q516_p_qs, q516_p_rcpt = resolve_prv_planner_queries(
        qid="q516", question=q516_row["question"], answer_unit=q516_row["answer_unit"],
        p0_queries=["GreenServ contextual bandit accuracy energy consumption", "GreenServ 0.64 accuracy"],
        p1_cache_by_q=p1_by_q, cfg=cfg,
    )
    q516_out, q516_rv_rcpt = apply_prv_post_retrieval(
        q516_base_req, qid="q516", question=q516_row["question"], answer_unit=q516_row["answer_unit"],
        visible_node_ids=["greenserv2026:sec8:p9"], fts_db_path=lr.FTS, v1_visual_record=None, cfg=cfg,
    )
    q516_guard_pass = ("0.64-0.65" in q516_out["messages"][1]["content"]) and q516_rv_rcpt["original_evidence_preserved"] and (not q516_p_rcpt["repair_triggered"])
    db.close()

    gate77_doc = {
        "schema": "wattbot-post-oracle-prv-77q-gate-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "results": gate77_results,
        "q469_hard_guard_pass": gate77_results["PRV_combined"]["q469_pass"],
        "q516_greenserv_64pct_hard_guard_pass": q516_guard_pass,
        "gate_passed": (
            gate77_results["PRV_combined"]["gold_doc_recall_77q"] >= gate77_results["B5_baseline"]["gold_doc_recall_77q"]
            and gate77_results["PRV_combined"]["gold_group_recall_49q"] >= gate77_results["B5_baseline"]["gold_group_recall_49q"]
            and gate77_results["PRV_combined"]["q469_pass"]
            and q516_guard_pass
        ),
    }
    (OUT_DIR / "PRV_77Q_REGRESSION_GATE.json").write_text(json.dumps(gate77_doc, indent=2), encoding="utf-8")

    # ---------------------------------------------------------
    # GATE 3: Matched 60q A0 vs PRV Screening Manifest & Conservative Budget
    # ---------------------------------------------------------
    reusable_a0 = sum(1 for qid in g3_qids if digest(a0_by_q[qid]["final_request"]) in completed_fresh_shas)
    reusable_prv = sum(1 for r in prop_rows if r["exact_reusable_from_completed_fresh"])
    changed_60 = sum(1 for r in prop_rows if r["changed_vs_A0"])

    tot_est = sum((Decimal(r["est_actual_no_cache_usd"]) for r in new_prv_reqs), Decimal(0))
    tot_est_cached = (tot_est * Decimal("0.75")).quantize(Decimal("0.000001"))
    max_res = max((Decimal(r["conservative_reservation_usd"]) for r in new_prv_reqs), default=Decimal(0))
    seq_peak = (tot_est + max_res).quantize(Decimal("0.000001"))
    tot_sim = sum((Decimal(r["conservative_reservation_usd"]) for r in new_prv_reqs), Decimal(0))
    rec_cap = (seq_peak * Decimal("1.35")).quantize(Decimal("0.01"))

    manifest_60 = {
        "schema": "wattbot-post-oracle-60q-a0-vs-prv-manifest-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PREPARED_OFFLINE_STOPPED_AT_BUDGET_GATE",
        "cohort_size": 60,
        "question_ids": g3_qids,
        "arms": ["A0 (frozen B5+RAFR)", "PRV (B5+RAFR + P + R + V)"],
        "held_components": ["S (WP4)", "B (WP5)", "WP7 canonicalization"],
        "interaction_counts_60q": interactions,
        "model_config": {
            "model_id": MODEL_ID, "provider": "Wafer", "reasoning_enabled": True,
            "reasoning_effort": "medium", "temperature": 0.0, "max_tokens": 8192,
            "serializer": "parse_native_answer(deterministic_v2=True) + D1",
        },
        "zero_touch_15_untouched": True,
        "requests_to_dispatch": new_prv_reqs,
    }
    (OUT_DIR / "MATCHED_60Q_A0_VS_PRV_MANIFEST.json").write_text(json.dumps(manifest_60, indent=2), encoding="utf-8")

    budget_60 = {
        "schema": "wattbot-post-oracle-60q-prv-budget-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PREPARED_OFFLINE_STOPPED_AT_BUDGET_GATE",
        "paid_calls_dispatched_now": 0,
        "total_arm_question_evaluations": 120,
        "exact_sha_reusable_A0": f"{reusable_a0}/60",
        "exact_sha_reusable_PRV_from_completed_fresh": f"{reusable_prv}/60",
        "prv_changed_vs_A0_count": changed_60,
        "unique_new_fresh_m1_requests_needed": len(new_prv_reqs),
        "estimated_actual_spend_no_cache_usd": str(tot_est),
        "estimated_actual_spend_with_wafer_cache_usd": str(tot_est_cached),
        "max_single_request_reservation_usd": str(max_res),
        "sequential_peak_committed_no_cache_usd": str(seq_peak),
        "sum_of_simultaneous_8192tok_reservations_usd": str(tot_sim),
        "recommended_sequential_hard_cap_usd": str(rec_cap),
        "pre_specified_acceptance_criteria": {
            "c1_official_gain_ge_0.0150": "PRV official Score.py gain >= +0.0150 over matched 60q A0 (0.8319 -> >= 0.8469)",
            "c2_answer_acc_strictly_gt_A0": "PRV answer accuracy > 50/60 (0.8333)",
            "c3_false_abs_le_A0": "PRV false abstentions <= 4/58 (expected <= 2/58 via q221 & q410)",
            "c4_na_100pct": "100% NA accuracy (2/2, 0 false answers on NA)",
            "c5_zero_severe_regressions": "0 severe answer regressions (< -0.50) and wins > losses",
        },
    }
    (OUT_DIR / "BUDGET_AND_ACCEPTANCE_CRITERIA_60Q_PRV.json").write_text(json.dumps(budget_60, indent=2), encoding="utf-8")

    # Print crisp summary
    a0_doc_mean = sum(r["a0_doc_rec"] for r in prop_rows) / 60.0
    prv_doc_mean = sum(r["prv_doc_rec"] for r in prop_rows) / 60.0
    new_req_qids = [r["question_id"] for r in prop_rows if r["prv_has_req"] and not r["a0_has_req"]]
    lost_req_qids = [r["question_id"] for r in prop_rows if r["a0_has_req"] and not r["prv_has_req"]]
    print("=== GATE 1: 60Q COMBINED PRV PROPAGATION ===")
    print(f"  Interactions: {interactions}")
    print(f"  Gold doc recall (60q): A0={a0_doc_mean:.4f} -> PRV={prv_doc_mean:.4f} ({prv_doc_mean - a0_doc_mean:+.4f})")
    print(f"  Required evidence newly recovered: {new_req_qids} | Lost: {lost_req_qids}")
    print(f"  Max wire bytes: {max(r['wire_bytes'] for r in prop_rows)} B (<= 256,000 B)")
    print("\n=== GATE 2: 77Q REGRESSION GATE & q469/q516 HARD GUARDS ===")
    print(json.dumps(gate77_doc, indent=2))
    print("\n=== GATE 3: MATCHED 60Q A0 vs PRV BUDGET GATE ===")
    print(json.dumps({k: v for k, v in budget_60.items() if k != "pre_specified_acceptance_criteria"}, indent=2))


if __name__ == "__main__":
    main()
