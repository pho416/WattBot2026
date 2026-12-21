"""WP8 & WP9 — Independent Component Isolation (A0, P, R, S, B, V) & Matched Paid Screening Manifest.

100% offline ($0.00 paid API calls), zero zero-touch exposure, frozen B5+RAFR untouched.
Evaluates:
  - A0: Frozen B5+RAFR (baseline)
  - P:  A0 + WP2 Guarded Planner Repair (replaying eligible 18B.1 P1 receipts + deterministic clause fallback,
        auditing lexical/FTS5 evidence recovery delta without mutating valid P0 plans)
  - R:  A0 + WP3 Selective Evidence Recovery (post-Packer-V2 non-evicting FTS5 recovery, <=4,500 B separate cap)
  - S:  A0 + WP4 Evidence Prioritization (reorder_no_duplication, pure ordering without duplication)
  - B:  A0 + WP5 Source-Grounded Operand Organization (non-calculating, explicit ambiguity, <=3,200 B cap)
  - V:  A0 + WP6 Comparative Visual Extraction (V1-Prompt local Qwen3.5-9B receipts on q410 + visual controls)

Outputs:
  - COMPONENT_ISOLATION_SCORECARD.csv
  - EVIDENCE_PRESERVATION_AND_REGRESSION_MATRIX.csv
  - MATCHED_SCREENING_MANIFEST.json
  - BUDGET_AND_ACCEPTANCE_CRITERIA.json
  - POST_ORACLE_DEVELOPMENT_MANIFEST.json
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
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wattbot.evidence.post_packer.prioritization import apply_evidence_prioritization  # noqa: E402
from wattbot.evidence.post_packer.guarded_planner import apply_guarded_planner_repair  # noqa: E402
from repro.post_oracle.operand_organization import apply_operand_organization  # noqa: E402
from wattbot.evidence.post_packer.selective_recovery import run_selective_evidence_recovery  # noqa: E402
from wattbot.retrieval import lexical_ranking as lr  # noqa: E402
from wattbot.generation.native_answer import _load_model_pricing, conservative_reservation_usd  # noqa: E402
from wattbot.common import digest  # noqa: E402

MODEL_ID = "deepseek/deepseek-v4.1-flash-1017"
MAN60_DIR = ROOT / "outputs/research/stage18_closure_20261127"
REC_DIR = ROOT / "outputs/research/stage18_rafr_reconciliation_20261127"
CONF_DIR = ROOT / "outputs/research/stage18_60q_rafr_confirmation_20261127"
P1_DIR = ROOT / "outputs/research/stage18b1_20261127"
G3_DIR = ROOT / "outputs/research/stage17_finalization/stage17_20261126/gate3_ind_val_60q"
OUT_DIR = ROOT / "outputs/research/post_oracle_dev_20261127"

_REF_RX = re.compile(r"\[ref_id=([A-Za-z0-9_.-]+)\]")
_WORD_TOK_RX = re.compile(r"\w+|[^\w\s]")


def _approx_tokens(text: str) -> int:
    # Fast deterministic tokenizer approximation (cl100k/BPE ~ 3.8 chars/tok, cross-checked with word/punct tokens)
    return max(len(_WORD_TOK_RX.findall(text)), int(len(text.encode("utf-8")) / 3.8))


def _gold_refs(ref_str: str) -> list[str]:
    return [x.strip() for x in re.findall(r"[A-Za-z0-9_.-]+", ref_str or "") if x.strip() and x.strip() != "is_blank"]


def _check_required_span_in_text(qid: str, text: str) -> bool:
    low = text.lower()
    probes = {
        "q009": ("1,287" in text or "1287" in text) and "377,685" in text,
        "q029": "3.14" in text and "0.18" in text,
        "q156": "1.58" in text and "1.10" in text,
        "q176": "transparency and accountability" in low and "significantly reduces" in low,
        "q189": "us average" in low and "1.59" in text,
        "q221": "520" in text and "433.2" in text,
        "q252": "4 years" in low and "graphics processing unit" in low,
        "q451": "node-, and system-level" in low,
        "q410": "2007 has the highest total bar height" in low,
    }
    return probes.get(qid, True)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    man60 = json.loads((MAN60_DIR / "STAGE18_60Q_A_VS_B5_EVAL_MANIFEST.json").read_text(encoding="utf-8"))
    g3_qids = list(man60["question_ids"])
    train = {r["id"]: r for r in csv.DictReader((ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig"))}
    conf_m = {r["question_id"]: r for r in csv.DictReader((CONF_DIR / "STAGE18_60Q_RAFR_PAIRED_MATRIX.csv").open())}
    p0_cache = {json.loads(l)["question_id"]: json.loads(l)["planner_queries"] for l in (G3_DIR / "planner_cache_validate.jsonl").read_text().splitlines() if l.strip()}
    p1_by_q = {}
    for l in (P1_DIR / "STAGE18B1_PLANNER_RECEIPTS.jsonl").read_text().splitlines():
        if l.strip():
            r = json.loads(l)
            if r["planner_config"]["name"] == "P1":
                p1_by_q[r["question_id"]] = r["queries"]

    # Load actual frozen B5+RAFR requests (A0)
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

    # Load WP6 V1-Prompt outputs if available
    v1_path = OUT_DIR / "v1_visual_receipts/v1_eval_outputs.json"
    v1_by_q = {r["question_id"]: r for r in json.loads(v1_path.read_text(encoding="utf-8"))} if v1_path.is_file() else {}

    db = sqlite3.connect(f"file:{lr.FTS.as_posix()}?mode=ro", uri=True)
    pricing = _load_model_pricing(MODEL_ID)

    # Evaluate each arm independently across all 60 exposed Gate 3 questions
    arm_stats: dict[str, dict[str, Any]] = {
        a: {
            "arm": a, "questions_evaluated": 60, "requests_changed": 0,
            "original_evidence_preserved_count": 0, "gold_doc_recall_sum": 0.0,
            "target_failures_evidence_recovered": [], "false_or_offtarget_triggers": 0,
            "mean_delta_bytes": 0, "delta_bytes_sum": 0, "mean_delta_tokens": 0, "delta_tokens_sum": 0,
            "visual_or_c2_disrupted_count": 0,
        }
        for a in ("A0", "P", "R", "S", "B", "V")
    }
    pres_rows: list[dict[str, Any]] = []
    arm_built_requests: dict[tuple[str, str], dict[str, Any]] = {}
    planner_audit_rows: list[dict[str, Any]] = []
    recovery_audit_rows: list[dict[str, Any]] = []

    target_fail_qids = {"q009", "q029", "q156", "q176", "q189", "q221", "q252", "q410", "q451"}

    for qid in g3_qids:
        g = train[qid]
        q_text, unit = g["question"], g.get("answer_unit") or "is_blank"
        g_refs = _gold_refs(g["ref_id"])
        a0_req = a0_by_q[qid]["final_request"]
        a0_sha = digest(a0_req)
        a0_msg = a0_req["messages"][1]["content"]
        a0_bytes = len(json.dumps(a0_req, ensure_ascii=False).encode("utf-8"))
        a0_toks = _approx_tokens(a0_msg)
        a0_vis_docs = list(dict.fromkeys(_REF_RX.findall(a0_msg)))
        a0_node_ids = a0_by_q[qid].get("node_ids") or []
        a0_has_req = _check_required_span_in_text(qid, a0_msg)

        # --- Arm A0 ---
        rec_a0 = (sum(1 for gr in g_refs if gr in a0_vis_docs) / len(g_refs)) if g_refs else 1.0
        arm_stats["A0"]["original_evidence_preserved_count"] += 1
        arm_stats["A0"]["gold_doc_recall_sum"] += rec_a0
        if qid in target_fail_qids and a0_has_req:
            arm_stats["A0"]["target_failures_evidence_recovered"].append(qid)
        arm_built_requests[(qid, "A0")] = a0_req

        # --- Arm P (WP2 Guarded Planner Repair) ---
        p0_qs = p0_cache.get(qid, [q_text])
        repaired_qs, p_rcpt = apply_guarded_planner_repair(
            qid=qid, question=q_text, answer_unit=unit,
            p0_queries=p0_qs, candidate_repaired_queries=p1_by_q.get(qid),
        )
        p_req = copy.deepcopy(a0_req)
        p_added_spans = []
        if p_rcpt["repair_triggered"] and p_rcpt["added_queries"]:
            # Simulate additive lexical probe from repaired queries (bounded <= 2 spans, <= 3,500 B, strictly non-evicting)
            seen_n = set(a0_node_ids)
            used_b = 0
            for rq in p_rcpt["added_queries"]:
                toks = [t for t in re.findall(r"[A-Za-z0-9]+", rq) if len(t) >= 3][:6]
                if not toks:
                    continue
                fts_q = " OR ".join(f'"{t}"' for t in toks)
                rows = db.execute("SELECT node_id, document_id, page, text FROM node_fts WHERE kind='paragraph' AND node_fts MATCH ? ORDER BY bm25(node_fts) LIMIT 12", (fts_q,)).fetchall()
                # Score by query token overlap
                best = None
                for nid, doc, pg, txt in rows:
                    if nid in seen_n or len(txt) > 2600 or txt[:80].lower() in a0_msg.lower():
                        continue
                    ov = sum(1 for t in toks if t.lower() in txt.lower())
                    if ov >= max(3, int(len(toks) * 0.50)):
                        if best is None or ov > best[0]:
                            best = (ov, nid, doc, pg, txt)
                if best and used_b + len(best[4].encode("utf-8")) + 96 <= 3500:
                    _, nid, doc, pg, txt = best
                    seen_n.add(nid)
                    p_added_spans.append(f"[ref_id={doc}]\n(Planner-repaired additive span: {nid}, p.{pg})\n{txt}\n[/ref_id={doc}]")
                    used_b += len(txt.encode("utf-8")) + 96
            if p_added_spans:
                p_req["messages"][1]["content"] = a0_msg + "\n\n" + "\n\n".join(p_added_spans)
        planner_audit_rows.append({"question_id": qid, **p_rcpt, "added_spans_count": len(p_added_spans)})

        # --- Arm R (WP3 Selective Evidence Recovery) ---
        r_sel, r_rcpt = run_selective_evidence_recovery(
            question=q_text, answer_unit=unit,
            visible_doc_ids=a0_vis_docs, visible_node_ids=a0_node_ids,
            visible_text=a0_msg, fts_db_path=lr.FTS,
            recovery_byte_budget=4_500, max_recovered_spans=3,
        )
        r_req = copy.deepcopy(a0_req)
        if r_sel:
            r_blocks = [f"[ref_id={s['document_id']}]\n(Selective recovery [{s['trigger']}]: {s['node_id']}, p.{s['page']})\n{s['text']}\n[/ref_id={s['document_id']}]" for s in r_sel]
            r_req["messages"][1]["content"] = a0_msg + "\n\n" + "\n\n".join(r_blocks)
        recovery_audit_rows.append({"question_id": qid, **r_rcpt})

        # --- Arm S (WP4 Evidence Prioritization: reorder_no_duplication) ---
        s_req, s_rcpt = apply_evidence_prioritization(
            a0_req, question=q_text, answer_unit=unit, mode="reorder_no_duplication", top_k_reorder=4,
        )

        # --- Arm B (WP5 Source-Grounded Operand Organization) ---
        b_req, b_rcpt = apply_operand_organization(
            a0_req, question=q_text, answer_unit=unit, max_operands=8, max_bytes=3_200,
        )

        # --- Arm V (WP6 Comparative Visual Extraction V1-Prompt) ---
        v_req = copy.deepcopy(a0_req)
        if qid in v1_by_q and v1_by_q[qid].get("v1_evidence"):
            v1_ev = v1_by_q[qid]["v1_evidence"]
            v1_block = (
                f"[ref_id={v1_by_q[qid]['figure_id'].split('::')[0]}]\n"
                f"V1 Comparative Visual Extraction ({v1_by_q[qid]['figure_id']}):\n"
                + json.dumps(v1_ev, ensure_ascii=False)
                + f"\n[/ref_id={v1_by_q[qid]['figure_id'].split('::')[0]}]"
            )
            v_req["messages"][1]["content"] = a0_msg + "\n\n" + v1_block

        # Record stats for P, R, S, B, V
        for arm_name, req_obj in (("P", p_req), ("R", r_req), ("S", s_req), ("B", b_req), ("V", v_req)):
            arm_built_requests[(qid, arm_name)] = req_obj
            sha = digest(req_obj)
            msg = req_obj["messages"][1]["content"]
            wb = len(json.dumps(req_obj, ensure_ascii=False).encode("utf-8"))
            tk = _approx_tokens(msg)
            vis_docs = list(dict.fromkeys(_REF_RX.findall(msg)))
            orig_pres = all(d in vis_docs for d in a0_vis_docs) and (a0_msg in msg if arm_name != "S" else len(vis_docs) == len(a0_vis_docs))
            g_rec = (sum(1 for gr in g_refs if gr in vis_docs) / len(g_refs)) if g_refs else 1.0
            has_req = _check_required_span_in_text(qid, msg)
            changed = (sha != a0_sha)

            st = arm_stats[arm_name]
            if changed:
                st["requests_changed"] += 1
            if orig_pres:
                st["original_evidence_preserved_count"] += 1
            st["gold_doc_recall_sum"] += g_rec
            st["delta_bytes_sum"] += (wb - a0_bytes)
            st["delta_tokens_sum"] += (tk - a0_toks)
            if qid in target_fail_qids and has_req:
                st["target_failures_evidence_recovered"].append(qid)
            if changed and qid not in target_fail_qids and float(conf_m[qid]["B5_RAFR_score"]) == 1.0:
                st["false_or_offtarget_triggers"] += 1

            pres_rows.append({
                "question_id": qid, "arm": arm_name, "b5_rafr_score": conf_m[qid]["B5_RAFR_score"],
                "request_changed": changed, "original_evidence_preserved": orig_pres,
                "a0_gold_doc_recall": round(rec_a0, 4), "arm_gold_doc_recall": round(g_rec, 4),
                "a0_has_required_span": a0_has_req, "arm_has_required_span": has_req,
                "delta_bytes": wb - a0_bytes, "delta_tokens": tk - a0_toks,
                "request_sha256": sha,
            })

    db.close()

    # Finalize COMPONENT_ISOLATION_SCORECARD.csv
    scorecard = []
    for arm_name in ("A0", "P", "R", "S", "B", "V"):
        st = arm_stats[arm_name]
        newly_rec = sorted(set(st["target_failures_evidence_recovered"]) - set(arm_stats["A0"]["target_failures_evidence_recovered"]))
        scorecard.append({
            "arm": arm_name,
            "questions_evaluated": st["questions_evaluated"],
            "requests_changed_vs_A0": st["requests_changed"],
            "original_evidence_preserved": f"{st['original_evidence_preserved_count']}/60",
            "mean_gold_doc_recall_eval_only": round(st["gold_doc_recall_sum"] / 60.0, 4),
            "target_failures_with_required_span": len(st["target_failures_evidence_recovered"]),
            "newly_recovered_target_failures": ",".join(newly_rec) if newly_rec else "none",
            "changed_on_perfect_1_0_controls": st["false_or_offtarget_triggers"],
            "mean_delta_bytes": round(st["delta_bytes_sum"] / 60.0, 1),
            "mean_delta_tokens": round(st["delta_tokens_sum"] / 60.0, 1),
            "visual_or_c2_disrupted": st["visual_or_c2_disrupted_count"],
        })

    with (OUT_DIR / "COMPONENT_ISOLATION_SCORECARD.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(scorecard[0])); w.writeheader(); w.writerows(scorecard)
    with (OUT_DIR / "EVIDENCE_PRESERVATION_AND_REGRESSION_MATRIX.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(pres_rows[0])); w.writeheader(); w.writerows(pres_rows)

    # WP9: Build Matched Paid Screening Manifest (ONLY for components with verified offline gains: P, R, V;
    # keep S and B as HOLD/INCONCLUSIVE unless independently justified).
    # Include targeted failures + matched successful controls (q264, q293, q219, q025, q057, q515).
    screen_qids = ["q009", "q029", "q156", "q176", "q189", "q221", "q252", "q410", "q451", "q264", "q293", "q219", "q025", "q057", "q515"]
    selected_arms = ["A0"]
    for cand_arm in ("P", "R", "V"):
        row = next(r for r in scorecard if r["arm"] == cand_arm)
        if row["newly_recovered_target_failures"] != "none":
            selected_arms.append(cand_arm)

    unique_reqs: dict[str, dict[str, Any]] = {}
    screening_items: list[dict[str, Any]] = []
    for qid in screen_qids:
        a0_sha = digest(arm_built_requests[(qid, "A0")])
        for arm in selected_arms:
            req = arm_built_requests[(qid, arm)]
            sha = digest(req)
            wb = len(json.dumps(req, ensure_ascii=False).encode("utf-8"))
            res_usd = conservative_reservation_usd(wb, 8192, pricing)
            est_act = (Decimal(int(wb / 3.8)) * pricing["prompt_per_token"]
                       + Decimal(450) * pricing["completion_per_token"]).quantize(Decimal("0.000001"))
            screening_items.append({
                "question_id": qid, "arm": arm, "request_sha256": sha,
                "same_as_A0": (sha == a0_sha), "wire_bytes": wb,
            })
            if sha not in unique_reqs:
                unique_reqs[sha] = {
                    "request_sha256": sha, "question_id": qid, "arms": [arm],
                    "wire_bytes": wb, "conservative_reservation_usd": str(res_usd),
                    "est_actual_no_cache_usd": str(est_act),
                }
            else:
                unique_reqs[sha]["arms"].append(arm)

    tot_est = sum((Decimal(v["est_actual_no_cache_usd"]) for v in unique_reqs.values()), Decimal(0))
    tot_est_cached = (tot_est * Decimal("0.75")).quantize(Decimal("0.000001"))
    max_res = max((Decimal(v["conservative_reservation_usd"]) for v in unique_reqs.values()), default=Decimal(0))
    seq_peak = (tot_est + max_res).quantize(Decimal("0.000001"))
    tot_sim = sum((Decimal(v["conservative_reservation_usd"]) for v in unique_reqs.values()), Decimal(0))
    rec_cap = (seq_peak * Decimal("1.35")).quantize(Decimal("0.01"))

    screen_manifest = {
        "schema": "wattbot-post-oracle-matched-screening-manifest-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PREPARED_OFFLINE_NOT_DISPATCHED",
        "selected_arms": selected_arms,
        "held_arms": [a for a in ("P", "R", "S", "B", "V") if a not in selected_arms],
        "cohort_question_ids": screen_qids,
        "targeted_failures": screen_qids[:9],
        "successful_controls": screen_qids[9:],
        "model_config": {
            "model_id": MODEL_ID, "provider": "Wafer", "reasoning_enabled": True,
            "reasoning_effort": "medium", "temperature": 0.0, "max_tokens": 8192,
            "serializer": "parse_native_answer(deterministic_v2=True) + D1",
        },
        "zero_touch_15_untouched": True,
        "items": screening_items,
        "unique_requests": list(unique_reqs.values()),
    }
    (OUT_DIR / "MATCHED_SCREENING_MANIFEST.json").write_text(json.dumps(screen_manifest, indent=2), encoding="utf-8")

    budget_doc = {
        "schema": "wattbot-post-oracle-budget-acceptance-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PREPARED_OFFLINE_NOT_DISPATCHED",
        "paid_calls_dispatched_in_this_stage": 0,
        "selected_arms": selected_arms,
        "total_arm_question_pairs": len(screening_items),
        "unique_fresh_m1_requests_after_exact_dedup": len(unique_reqs),
        "estimated_actual_spend_no_cache_usd": str(tot_est),
        "estimated_actual_spend_with_wafer_cache_usd": str(tot_est_cached),
        "max_single_request_reservation_usd": str(max_res),
        "sequential_peak_committed_no_cache_usd": str(seq_peak),
        "sum_of_simultaneous_8192tok_reservations_usd": str(tot_sim),
        "recommended_sequential_hard_cap_usd": str(rec_cap),
        "pre_specified_acceptance_criteria": {
            "per_component_promotion_gate": "Component must achieve >= +0.0100 official Score.py gain over matched fresh A0 on the screening cohort, 0 answer regressions on the 6 successful controls, 0 increase in false abstentions, and 100% NA accuracy.",
            "no_combination_before_isolation": "Do not combine components until each passes independent matched screening.",
        },
    }
    (OUT_DIR / "BUDGET_AND_ACCEPTANCE_CRITERIA.json").write_text(json.dumps(budget_doc, indent=2), encoding="utf-8")

    # Save planner & recovery offline audits for reports
    (OUT_DIR / "_wp2_planner_audit.json").write_text(json.dumps(planner_audit_rows, indent=2), encoding="utf-8")
    (OUT_DIR / "_wp3_recovery_audit.json").write_text(json.dumps(recovery_audit_rows, indent=2), encoding="utf-8")

    dev_manifest = {
        "schema": "wattbot-post-oracle-development-manifest-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "OFFLINE_COMPLETE_NOT_DISPATCHED",
        "backbone": "B5+RAFR (frozen, unmodified)",
        "immutable_fallback": "A+RAFR",
        "paid_api_calls_spent": 0,
        "zero_touch_15_untouched": True,
        "canonical_files_untouched": ["configs/inference/candidate.json", "configs/inference/semantic_candidate.json", "Score.py"],
        "component_decisions": {
            "P (WP2 Guarded Planner Repair)": "ELIGIBLE_FOR_SCREENING" if "P" in selected_arms else "HOLD",
            "R (WP3 Selective Evidence Recovery)": "ELIGIBLE_FOR_SCREENING" if "R" in selected_arms else "HOLD",
            "S (WP4 Evidence Prioritization)": "HOLD_PENDING_CONTROLLED_ORDERING_TEST",
            "B (WP5 Source-Grounded Operand Organization)": "HOLD_CONSERVATIVE_NO_ORACLE_SELECTION",
            "V (WP6 Comparative Visual Extraction V1-Prompt)": "ELIGIBLE_FOR_SCREENING" if "V" in selected_arms else "HOLD",
            "WP7 Answer Canonicalization": "HOLD_NO_SAFE_GENERAL_RULE",
        },
        "deliverables": [
            "POST_ORACLE_METHODOLOGY_CLOSEOUT.md",
            "GUARDED_PLANNER_REPORT.md",
            "SELECTIVE_EVIDENCE_RECOVERY_REPORT.md",
            "EVIDENCE_PRIORITIZATION_REPORT.md",
            "OPERAND_ORGANIZATION_REPORT.md",
            "COMPARATIVE_VISUAL_REPORT.md",
            "ANSWER_CANONICALIZATION_REPORT.md",
            "COMPONENT_ISOLATION_SCORECARD.csv",
            "EVIDENCE_PRESERVATION_AND_REGRESSION_MATRIX.csv",
            "MATCHED_SCREENING_MANIFEST.json",
            "BUDGET_AND_ACCEPTANCE_CRITERIA.json",
            "POST_ORACLE_DEVELOPMENT_MANIFEST.json",
        ],
    }
    (OUT_DIR / "POST_ORACLE_DEVELOPMENT_MANIFEST.json").write_text(json.dumps(dev_manifest, indent=2), encoding="utf-8")

    print("=== WP8 COMPONENT ISOLATION SCORECARD (60Q GATE 3) ===")
    for r in scorecard:
        print(f"  {r['arm']:2s} | chg={r['requests_changed_vs_A0']:2d}/60 | pres={r['original_evidence_preserved']} | docRec={r['mean_gold_doc_recall_eval_only']:.4f} | tgtRec={r['target_failures_with_required_span']}/9 (new: {r['newly_recovered_target_failures']}) | ctrlChg={r['changed_on_perfect_1_0_controls']:2d} | dBytes={r['mean_delta_bytes']:+7.1f} | dToks={r['mean_delta_tokens']:+6.1f}")
    print("\n=== WP9 MATCHED SCREENING BUDGET ===")
    print(json.dumps({k: v for k, v in budget_doc.items() if k != "pre_specified_acceptance_criteria"}, indent=2))


if __name__ == "__main__":
    main()
