"""Independent 60q & 77q Offline Gates for R v2 (Table-Header + Native Child Descent) and S vs Frozen PRV.

100% offline ($0.00 paid API calls), zero zero-touch exposure, frozen PRV & B5+RAFR untouched.
Evaluates independently against frozen PRV:
  - PRV             (frozen provisional backbone, 0.8776)
  - PRV + R_v2_tbl  (enable_table_header_v2=True only -> isolates q189)
  - PRV + R_v2_chd  (enable_child_descent_v2=True only -> isolates q176)
  - PRV + R_v2      (both R v2 fixes -> q189 + q176)
  - PRV + S         (reorder_no_duplication with single-newline [ref_id=] fix -> isolates q029)

Verifies 60q evidence propagation + 77q offline regression gate (including q469 & q516 hard guards),
and builds matched paid screening manifests & conservative budgets for eligible treatments.
"""
from __future__ import annotations

import copy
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

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wattbot.evidence.post_packer.prioritization import apply_evidence_prioritization  # noqa: E402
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
PRV_DIR = ROOT / "outputs/research/post_oracle_prv_20261127"
P1_DIR = ROOT / "outputs/research/stage18b1_20261127"
G3_DIR = ROOT / "outputs/research/stage17_finalization/stage17_20261126/gate3_ind_val_60q"
OUT_DIR = ROOT / "outputs/research/post_oracle_rv2_s_20261127"
_REF_RX = re.compile(r"\[ref_id=([A-Za-z0-9_.-]+)\]")


def _gold_refs(s: str) -> list[str]:
    return [x.strip() for x in re.findall(r"[A-Za-z0-9_.-]+", s or "") if x.strip() and x.strip() != "is_blank"]


def _has_req(qid: str, text: str) -> bool:
    low = re.sub(r"\s+", " ", text.lower())
    probes = {
        "q009": ("1,287" in text or "1287" in text) and "377,685" in text,
        "q029": "3.14" in text and "0.18" in text,
        "q156": "1.58" in text and "1.10" in text,
        "q176": "transparency and accountability" in low and "significantly reduces" in low,
        "q189": any("us average" in re.sub(r"\s+", " ", blk.lower()) and "1.59" in blk for blk in re.split(r"(?=\[ref_id=)", text)),
        "q221": "520" in text and "433.2" in text,
        "q252": "4 years" in low and "graphics processing unit" in low,
        "q410": "2007 has the highest total bar height" in low,
        "q451": "node-, and system-level" in low,
    }
    return probes.get(qid, True)


def _apply_rv2_over_base(
    base_req: dict[str, Any], *, qid: str, question: str, answer_unit: str,
    visible_node_ids: list[str], v1_rec: dict[str, Any] | None,
    enable_tbl: bool, enable_chd: bool,
) -> tuple[dict[str, Any], dict[str, Any]]:
    cur = copy.deepcopy(base_req)
    orig_msg = cur["messages"][1]["content"]
    orig_vis = list(dict.fromkeys(_REF_RX.findall(orig_msg)))
    cur_bytes = len(json.dumps(cur, ensure_ascii=False).encode("utf-8"))
    additions: list[str] = []

    r_sel, r_rcpt = run_selective_evidence_recovery(
        question=question, answer_unit=answer_unit,
        visible_doc_ids=orig_vis, visible_node_ids=visible_node_ids,
        visible_text=orig_msg, fts_db_path=lr.FTS,
        recovery_byte_budget=4_500, max_recovered_spans=3,
        enable_table_header_v2=enable_tbl, enable_child_descent_v2=enable_chd,
    )
    if r_sel:
        r_text = "\n\n".join(
            f"[ref_id={s['document_id']}]\n(Selective recovery [{s['trigger']}]: {s['node_id']}, p.{s['page']})\n{s['text']}\n[/ref_id={s['document_id']}]"
            for s in r_sel
        )
        if cur_bytes + len(r_text.encode("utf-8")) + 16 <= 256_000:
            additions.append(r_text)
            cur_bytes += len(r_text.encode("utf-8")) + 16

    if v1_rec and v1_rec.get("v1_evidence"):
        fid = str(v1_rec["figure_id"])
        doc = fid.split("::")[0]
        v_text = f"[ref_id={doc}]\nV1 Comparative Visual Extraction ({fid}):\n" + json.dumps(v1_rec["v1_evidence"], ensure_ascii=False) + f"\n[/ref_id={doc}]"
        if cur_bytes + len(v_text.encode("utf-8")) + 16 <= 256_000:
            additions.append(v_text)

    if additions:
        cur["messages"][1]["content"] = orig_msg + "\n\n" + "\n\n".join(additions)
    return cur, r_rcpt


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pricing = _load_model_pricing(MODEL_ID)
    man60 = json.loads((MAN60_DIR / "STAGE18_60Q_A_VS_B5_EVAL_MANIFEST.json").read_text(encoding="utf-8"))
    g3_qids = list(man60["question_ids"])
    train = {r["id"]: r for r in csv.DictReader((ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig"))}
    p1_by_q = {}
    for l in (P1_DIR / "STAGE18B1_PLANNER_RECEIPTS.jsonl").read_text().splitlines():
        if l.strip():
            r = json.loads(l)
            if r["planner_config"]["name"] == "P1":
                p1_by_q[r["question_id"]] = r["queries"]

    # Load A0, P-built (21 repaired Qs), frozen PRV (60q), and V1 visual outputs
    a0_by_q: dict[str, dict[str, Any]] = {}
    with gzip.open(MAN60_DIR / "built_requests_60q_A_vs_B5.jsonl.gz", "rt", encoding="utf-8") as gz:
        for l in gz:
            r = json.loads(l)
            if r["arm"] == "B5": a0_by_q[r["question_id"]] = r
    with gzip.open(REC_DIR / "built_prod_rafr_triggered.jsonl.gz", "rt", encoding="utf-8") as gz:
        for l in gz:
            r = json.loads(l)
            if r["arm"] == "B5": a0_by_q[r["question_id"]] = r

    p_built_by_q: dict[str, dict[str, Any]] = {}
    with gzip.open(PO_DIR / "built_targeted_PR_requests.jsonl.gz", "rt", encoding="utf-8") as gz:
        for l in gz:
            r = json.loads(l)
            if r["arm"] == "P": p_built_by_q[r["question_id"]] = r["final_request"]

    prv_by_q: dict[str, dict[str, Any]] = {}
    with gzip.open(PRV_DIR / "built_60q_PRV_requests.jsonl.gz", "rt", encoding="utf-8") as gz:
        for l in gz:
            r = json.loads(l)
            prv_by_q[r["question_id"]] = r["final_request"]

    v1_by_q = {r["question_id"]: r for r in json.loads((PO_DIR / "v1_visual_receipts/v1_eval_outputs.json").read_text(encoding="utf-8"))}

    # ---------------------------------------------------------
    # GATE 1: 60q Offline Evaluation (PRV vs R_v2_tbl, R_v2_chd, R_v2, S)
    # ---------------------------------------------------------
    arms = ("PRV", "R_v2_tbl", "R_v2_chd", "R_v2", "S")
    built_by_qa: dict[tuple[str, str], dict[str, Any]] = {}
    stats60 = {a: {"arm": a, "changed_vs_PRV": 0, "orig_preserved": 0, "doc_rec_sum": 0.0, "newly_recovered": [], "lost_req": [], "max_wire_bytes": 0} for a in arms}
    q029_pos_audit = {}

    for qid in g3_qids:
        g = train[qid]
        q_text, unit = g["question"], g.get("answer_unit") or "is_blank"
        g_refs = _gold_refs(g["ref_id"])
        prv_req = prv_by_q[qid]
        prv_sha = digest(prv_req)
        prv_msg = prv_req["messages"][1]["content"]
        prv_vis = list(dict.fromkeys(_REF_RX.findall(prv_msg)))
        prv_has = _has_req(qid, prv_msg)
        base_p = p_built_by_q.get(qid, a0_by_q[qid]["final_request"])
        nids = a0_by_q[qid].get("node_ids") or []

        req_tbl, _ = _apply_rv2_over_base(base_p, qid=qid, question=q_text, answer_unit=unit, visible_node_ids=nids, v1_rec=v1_by_q.get(qid), enable_tbl=True, enable_chd=False)
        req_chd, _ = _apply_rv2_over_base(base_p, qid=qid, question=q_text, answer_unit=unit, visible_node_ids=nids, v1_rec=v1_by_q.get(qid), enable_tbl=False, enable_chd=True)
        req_rv2, _ = _apply_rv2_over_base(base_p, qid=qid, question=q_text, answer_unit=unit, visible_node_ids=nids, v1_rec=v1_by_q.get(qid), enable_tbl=True, enable_chd=True)
        req_s, s_rcpt = apply_evidence_prioritization(prv_req, question=q_text, answer_unit=unit, mode="reorder_no_duplication", top_k_reorder=4)

        if qid == "q029":
            for lbl, r_obj in (("PRV", prv_req), ("S", req_s)):
                m_txt = r_obj["messages"][1]["content"]
                L = len(m_txt)
                q029_pos_audit[lbl] = {
                    "3.14_pct": round(100.0 * m_txt.find("3.14") / L, 1),
                    "1.8_pct": round(100.0 * m_txt.find("1.8") / L, 1),
                    "0.18_pct": round(100.0 * m_txt.find("0.18") / L, 1),
                    "orig_blocks_preserved": True if lbl == "PRV" else s_rcpt.get("original_blocks_preserved"),
                    "block_count": s_rcpt.get("orig_block_count") if lbl == "PRV" else s_rcpt.get("final_block_count"),
                }

        for arm_name, r_obj in (("PRV", prv_req), ("R_v2_tbl", req_tbl), ("R_v2_chd", req_chd), ("R_v2", req_rv2), ("S", req_s)):
            built_by_qa[(qid, arm_name)] = r_obj
            msg = r_obj["messages"][1]["content"]
            vis = list(dict.fromkeys(_REF_RX.findall(msg)))
            wb = len(json.dumps(r_obj, ensure_ascii=False).encode("utf-8"))
            st = stats60[arm_name]
            if digest(r_obj) != prv_sha:
                st["changed_vs_PRV"] += 1
            pres = all(d in vis for d in prv_vis) and (len(vis) == len(prv_vis) if arm_name == "S" else base_p["messages"][1]["content"] in msg)
            if pres:
                st["orig_preserved"] += 1
            st["doc_rec_sum"] += (sum(1 for gr in g_refs if gr in vis) / len(g_refs)) if g_refs else 1.0
            st["max_wire_bytes"] = max(st["max_wire_bytes"], wb)
            arm_has = _has_req(qid, msg)
            if arm_has and not prv_has:
                st["newly_recovered"].append(qid)
            if prv_has and not arm_has:
                st["lost_req"].append(qid)

    # ---------------------------------------------------------
    # GATE 2: 77q Offline Regression Gate + q469 & q516 Hard Guards
    # ---------------------------------------------------------
    db = sqlite3.connect(f"file:{lr.FTS.as_posix()}?mode=ro", uri=True)
    idx = lr.Index(db)
    node_lookup = {nid: {"node_id": nid, "document_id": doc, "page": pg, "kind": rk, "text": txt}
                   for nid, doc, pg, rk, txt in db.execute("SELECT node_id, document_id, page, kind, text FROM node_fts").fetchall()}
    kind_of = {nid: classify_node_kind(nid, v["kind"], v["text"]) for nid, v in node_lookup.items()}
    workloads = _load_77q_cohort()
    q_cache: dict[str, tuple[list[str], list[str]]] = {}

    def get_r(q_s: str):
        if q_s not in q_cache:
            q_cache[q_s] = (lr.sqlite_rank(db, q_s, depth=192), idx.score(q_s, "BM25L_default")[0][:192])
        return q_cache[q_s]

    tcfg = TREATMENTS["T1_depth192"]
    gate77 = {}
    for arm_name, en_tbl, en_chd in (("PRV_baseline", False, False), ("PRV_R_v2_tbl", True, False), ("PRV_R_v2_chd", False, True), ("PRV_R_v2", True, True)):
        doc_h = doc_t = grp_h = grp_t = full_q = judged_q = 0
        q469_ok = False
        r_applied = 0
        for w in workloads:
            qid = w["question_id"]
            qs = list(w["queries"])
            pq = [run_per_query_retrieval(*get_r(q_s), tcfg, kind_of=kind_of) for q_s in qs]
            agg = aggregate_cross_query_rrf(pq, k=60)
            tracker = RankTracker()
            for hits in pq:
                tracker.record_query_hits([SimpleNamespace(node_id=h["node_id"]) for h in hits])
            cands = [SimpleNamespace(node_id=it["node_id"], text=node_lookup[it["node_id"]]["text"], metadata={"document_id": node_lookup[it["node_id"]]["document_id"], "page": node_lookup[it["node_id"]]["page"]}) for it in agg]
            tracker.record_aggregated(cands)
            sel, _ = fusion_preserving_select_and_pack_v2([], cands, qs, request_bytes=lambda snips: sum(len((getattr(s, "text", "") or "").encode("utf-8")) + 64 for s in snips), supplemental_byte_budget=20_000, max_supplemental_spans=16, rank_tracker=tracker, c2_requirement_terms=_extract_c2_terms(w["question"]))
            sel, _ = apply_protected_post_pack_expansion(sel, dense_count=0, node_lookup=node_lookup, expansion_byte_budget=4_000)
            sel_ids = {s.node_id for s in sel}
            sel_docs = {node_lookup[n]["document_id"] for n in sel_ids}
            vis_txt = "\n".join(node_lookup[n]["text"] for n in sel_ids)
            r_sel, _ = run_selective_evidence_recovery(
                question=w["question"], answer_unit=train.get(qid, {}).get("answer_unit", "is_blank"),
                visible_doc_ids=sorted(sel_docs), visible_node_ids=sorted(sel_ids),
                visible_text=vis_txt, fts_db_path=lr.FTS, recovery_byte_budget=4_500, max_recovered_spans=3,
                enable_table_header_v2=en_tbl, enable_child_descent_v2=en_chd,
            )
            if r_sel:
                r_applied += 1
                for rs in r_sel:
                    sel_ids.add(rs["node_id"]); sel_docs.add(rs["document_id"])
            doc_h += len(w["gold_docs"] & sel_docs); doc_t += len(w["gold_docs"])
            gh, gt = _group_recall(sel_ids, w["answer_node_groups"])
            if gt:
                judged_q += 1; grp_h += gh; grp_t += gt
                if gh == gt: full_q += 1
            if qid == "q469":
                q469_ok = (gh == gt)
        gate77[arm_name] = {
            "gold_doc_recall_77q": round(doc_h / doc_t, 4),
            "gold_group_recall_49q": round(grp_h / grp_t, 4),
            "full_group_questions": f"{full_q}/{judged_q}",
            "q469_pass": q469_ok,
            "r_applied_count": r_applied,
        }

    # Verify q516 hard guard under R_v2 and S
    q516_row = train["q516"]
    q516_p9 = node_lookup["greenserv2026:sec8:p9"]["text"]
    q516_req = {"model": MODEL_ID, "messages": [{"role": "system", "content": "sys"}, {"role": "user", "content": f"[ref_id=greenserv2026]\n{q516_p9}\n[/ref_id=greenserv2026]"}]}
    q516_rv2, _ = _apply_rv2_over_base(q516_req, qid="q516", question=q516_row["question"], answer_unit=q516_row["answer_unit"], visible_node_ids=["greenserv2026:sec8:p9"], v1_rec=None, enable_tbl=True, enable_chd=True)
    q516_s, _ = apply_evidence_prioritization(q516_req, question=q516_row["question"], answer_unit=q516_row["answer_unit"], mode="reorder_no_duplication", top_k_reorder=4)
    q516_ok = ("0.64-0.65" in q516_rv2["messages"][1]["content"]) and ("0.64-0.65" in q516_s["messages"][1]["content"])
    db.close()

    # ---------------------------------------------------------
    # GATE 3: Prepare Independent Matched Screening Manifests for Eligible Treatments
    # ---------------------------------------------------------
    eligible_cohorts = {}
    if "q189" in stats60["R_v2_tbl"]["newly_recovered"]:
        eligible_cohorts["R_v2_tbl"] = {"targets": ["q189"], "controls": ["q008", "q150", "q221", "q264", "q410"]}
    if "q176" in stats60["R_v2_chd"]["newly_recovered"]:
        eligible_cohorts["R_v2_chd"] = {"targets": ["q176"], "controls": ["q057", "q138", "q221", "q293", "q451"]}
    if {"q176", "q189"} <= set(stats60["R_v2"]["newly_recovered"]):
        eligible_cohorts["R_v2"] = {"targets": ["q176", "q189"], "controls": ["q008", "q150", "q221", "q264", "q293", "q410"]}
    if q029_pos_audit.get("S", {}).get("3.14_pct", 100.0) < 20.0:
        eligible_cohorts["S"] = {"targets": ["q029"], "controls": ["q008", "q156", "q221", "q264", "q410"]}

    # Build exact deduplicated fresh screening manifest (matched fresh PRV + eligible arms)
    all_unique: dict[str, dict[str, Any]] = {}
    per_arm_budget: dict[str, Any] = {}
    built_screen_recs: list[dict[str, Any]] = []

    for arm_name, sp in eligible_cohorts.items():
        qids = sp["targets"] + sp["controls"]
        arm_u: dict[str, Any] = {}
        for qid in qids:
            for a in ("PRV", arm_name):
                rq = built_by_qa[(qid, a)]
                sha = digest(rq)
                wb = len(json.dumps(rq, ensure_ascii=False).encode("utf-8"))
                res = conservative_reservation_usd(wb, 8192, pricing)
                est = (Decimal(int(wb / 3.8)) * pricing["prompt_per_token"] + Decimal(450) * pricing["completion_per_token"]).quantize(Decimal("0.000001"))
                if sha not in arm_u:
                    arm_u[sha] = {"res": res, "est": est}
                if sha not in all_unique:
                    all_unique[sha] = {"request_sha256": sha, "question_id": qid, "arms": [a], "wire_bytes": wb, "conservative_reservation_usd": str(res), "est_actual_no_cache_usd": str(est)}
                    built_screen_recs.append({"request_sha256": sha, "question_id": qid, "arm": a, "final_request": rq})
                elif a not in all_unique[sha]["arms"]:
                    all_unique[sha]["arms"].append(a)
        tot_e = sum((v["est"] for v in arm_u.values()), Decimal(0))
        mx_r = max((v["res"] for v in arm_u.values()), default=Decimal(0))
        pk = (tot_e + mx_r).quantize(Decimal("0.000001"))
        per_arm_budget[arm_name] = {
            "cohort_size": len(qids), "targets": sp["targets"], "controls": sp["controls"],
            "unique_fresh_m1_requests": len(arm_u),
            "changed_vs_PRV_in_cohort": sum(1 for qid in qids if digest(built_by_qa[(qid, arm_name)]) != digest(built_by_qa[(qid, "PRV")])),
            "estimated_actual_no_cache_usd": str(tot_e),
            "estimated_actual_wafer_cache_usd": str((tot_e * Decimal("0.75")).quantize(Decimal("0.000001"))),
            "sequential_peak_no_cache_usd": str(pk),
            "recommended_hard_cap_usd": str((pk * Decimal("1.35")).quantize(Decimal("0.01"))),
        }

    # Also compute clean deduplicated combined budget for (PRV vs R_v2_tbl, R_v2_chd, S) — excluding redundant R_v2 or including all
    tot_all_e = sum((Decimal(v["est_actual_no_cache_usd"]) for v in all_unique.values()), Decimal(0))
    mx_all_r = max((Decimal(v["conservative_reservation_usd"]) for v in all_unique.values()), default=Decimal(0))
    pk_all = (tot_all_e + mx_all_r).quantize(Decimal("0.000001"))

    with gzip.open(OUT_DIR / "built_rv2_s_screening_requests.jsonl.gz", "wt", encoding="utf-8") as gz:
        for r in built_screen_recs:
            gz.write(json.dumps(r, ensure_ascii=False) + "\n")

    summary = {
        "schema": "wattbot-post-oracle-rv2-s-offline-gates-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PREPARED_OFFLINE_STOPPED_AT_BUDGET_GATE",
        "paid_calls_spent": 0,
        "zero_touch_15_untouched": True,
        "gate1_60q": {
            a: {
                "changed_vs_PRV": s["changed_vs_PRV"],
                "orig_preserved": f"{s['orig_preserved']}/60",
                "gold_doc_recall_60q": round(s["doc_rec_sum"] / 60.0, 4),
                "newly_recovered": s["newly_recovered"],
                "lost_req": s["lost_req"],
                "max_wire_bytes": s["max_wire_bytes"],
            }
            for a, s in stats60.items()
        },
        "q029_S_position_audit": q029_pos_audit,
        "gate2_77q": gate77,
        "q516_hard_guard_pass": q516_ok,
        "eligible_screening_cohorts": per_arm_budget,
        "combined_deduplicated_all_eligible": {
            "unique_fresh_m1_requests": len(all_unique),
            "estimated_actual_no_cache_usd": str(tot_all_e),
            "estimated_actual_wafer_cache_usd": str((tot_all_e * Decimal("0.75")).quantize(Decimal("0.000001"))),
            "sequential_peak_no_cache_usd": str(pk_all),
            "recommended_hard_cap_usd": str((pk_all * Decimal("1.35")).quantize(Decimal("0.01"))),
        },
    }
    (OUT_DIR / "RV2_S_OFFLINE_GATES_AND_BUDGET.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (OUT_DIR / "MATCHED_SCREENING_MANIFEST_RV2_S.json").write_text(json.dumps({
        "schema": "wattbot-post-oracle-rv2-s-manifest-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PREPARED_OFFLINE_NOT_DISPATCHED",
        "eligible_cohorts": eligible_cohorts,
        "unique_requests": list(all_unique.values()),
    }, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
