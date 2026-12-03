"""Matched Paid Screening for R_v2_tbl, R_v2_chd, and Combined R_v2 vs Fresh PRV ($0.04 Hard Cap).

- Selects genuinely changed PRV-passing controls (especially for child descent) rather than
  relying primarily on exact-SHA ties.
- Deduplicates exact request_sha256 across PRV, R_v2_tbl, R_v2_chd, and R_v2.
- Enforces strict sequential settlement via Stage15BudgetLedger(hard_cap=$0.04), 0 retries,
  Wafer routing, D1 serializer, and official Score.py evaluation.
- Keeps S and B on HOLD. No promotion, no zero-touch exposure, no Stage 19.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import importlib.util
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from repro.post_oracle.run_rv2_s_offline_gates import _apply_rv2_over_base  # noqa: E402
from repro.stage15.stage15_runner import (  # noqa: E402
    ModelResponseError,
    Stage15BudgetLedger,
    _load_model_pricing,
    _load_openrouter_key,
    conservative_reservation_usd,
    parse_native_answer,
)
from repro.stage17.submit_pipeline import (  # noqa: E402
    METADATA_CSV,
    OPENROUTER_URL,
    load_metadata_index,
    validate_and_ground_citations,
)
from wattbot.common import digest  # noqa: E402

MODEL_ID = "deepseek/deepseek-v4.1-flash-1017"
MAN60_DIR = ROOT / "outputs/research/stage18_closure_20261127"
REC_DIR = ROOT / "outputs/research/stage18_rafr_reconciliation_20261127"
PO_DIR = ROOT / "outputs/research/post_oracle_dev_20261127"
PRV_DIR = ROOT / "outputs/research/post_oracle_prv_20261127"
OUT_DIR = ROOT / "outputs/research/post_oracle_rv2_s_20261127"
SCR_DIR = OUT_DIR / "rv2_matched_screening_20261127"


def _load_score():
    spec = importlib.util.spec_from_file_location("official_score", ROOT / "data/raw/Score.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _build_all_60q_requests() -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]], dict[tuple[str, str], dict[str, Any]], dict[str, dict[str, Any]]]:
    train = {r["id"]: r for r in csv.DictReader((ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig"))}
    prv_matrix = {r["question_id"]: r for r in csv.DictReader((PRV_DIR / "PRV_60Q_PAIRED_MATRIX.csv").open(encoding="utf-8"))}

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

    prv_by_q: dict[str, dict[str, Any]] = {}
    with gzip.open(PRV_DIR / "built_60q_PRV_requests.jsonl.gz", "rt", encoding="utf-8") as gz:
        for l in gz:
            r = json.loads(l)
            prv_by_q[r["question_id"]] = r["final_request"]

    v1_by_q = {r["question_id"]: r for r in json.loads((PO_DIR / "v1_visual_receipts/v1_eval_outputs.json").read_text(encoding="utf-8"))}

    built_by_qa: dict[tuple[str, str], dict[str, Any]] = {}
    rcpts_by_qa: dict[tuple[str, str], dict[str, Any]] = {}
    for qid in sorted(prv_by_q):
        g = train[qid]
        q_text, unit = g["question"], g.get("answer_unit") or "is_blank"
        base_p = p_built_by_q.get(qid, a0_by_q[qid]["final_request"])
        nids = a0_by_q[qid].get("node_ids") or []
        built_by_qa[(qid, "PRV")] = prv_by_q[qid]
        for arm, et, ec in (("R_v2_tbl", True, False), ("R_v2_chd", False, True), ("R_v2", True, True)):
            r_obj, rcpt = _apply_rv2_over_base(
                base_p, qid=qid, question=q_text, answer_unit=unit,
                visible_node_ids=nids, v1_rec=v1_by_q.get(qid),
                enable_tbl=et, enable_chd=ec,
            )
            built_by_qa[(qid, arm)] = r_obj
            rcpts_by_qa[(qid, arm)] = rcpt
    return train, prv_matrix, built_by_qa, rcpts_by_qa


def _select_changed_cohorts(
    prv_matrix: dict[str, dict[str, Any]],
    built_by_qa: dict[tuple[str, str], dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Build cohorts prioritizing genuinely changed PRV-passing controls (not exact-SHA ties)."""
    changed_pass: dict[str, list[str]] = {}
    changed_all: dict[str, list[str]] = {}
    for arm in ("R_v2_tbl", "R_v2_chd", "R_v2"):
        ch_all = []
        ch_pass = []
        for qid in sorted(prv_matrix):
            if digest(built_by_qa[(qid, arm)]) != digest(built_by_qa[(qid, "PRV")]):
                ch_all.append(qid)
                if prv_matrix[qid]["PRV_val"] == "True":
                    ch_pass.append(qid)
        changed_all[arm] = ch_all
        changed_pass[arm] = ch_pass

    # 1) R_v2_tbl: target q189 + ALL genuinely changed PRV-passing controls + q221 (R-active guard) + q410 (V-active guard)
    tbl_changed_ctrls = [q for q in changed_pass["R_v2_tbl"] if q != "q189"]
    tbl_ctrls = list(tbl_changed_ctrls)
    for fallback in ("q221", "q410", "q150", "q008"):
        if len(tbl_ctrls) >= 3:
            break
        if fallback not in tbl_ctrls:
            tbl_ctrls.append(fallback)

    # 2) R_v2_chd: target q176 + 5 genuinely changed PRV-passing controls (prioritizing diverse & R/P-active controls)
    # Prefer controls that also overlap with R_v2_tbl changed controls if any, plus q221 (if changed) + deterministic spread
    chd_pool = [q for q in changed_pass["R_v2_chd"] if q != "q176"]
    chd_ctrls: list[str] = []
    # Include any changed PRV-passing controls that are also changed in R_v2_tbl first for deduplication efficiency
    for q in tbl_changed_ctrls:
        if q in chd_pool and q not in chd_ctrls:
            chd_ctrls.append(q)
    # Include R/P-active changed controls (e.g. q221, q134, q149, q156, q171, q334, q471, q499) + diverse unchanged-eq-A0 changed controls
    preferred_chd = [q for q in chd_pool if prv_matrix[q]["active_components"] not in ("unchanged_eq_A0",)]
    other_chd = [q for q in chd_pool if q not in preferred_chd]
    for q in preferred_chd[:3] + other_chd[:3] + chd_pool:
        if len(chd_ctrls) >= 4:
            break
        if q not in chd_ctrls:
            chd_ctrls.append(q)

    # 3) R_v2 (combined): targets q176, q189 + union of all genuinely changed controls from tbl & chd (plus q221)
    comb_ctrls = list(dict.fromkeys(tbl_ctrls + chd_ctrls))

    return {
        "R_v2_tbl": {"targets": ["q189"], "controls": tbl_ctrls, "all_changed_60q": changed_all["R_v2_tbl"], "changed_pass_60q": changed_pass["R_v2_tbl"]},
        "R_v2_chd": {"targets": ["q176"], "controls": chd_ctrls, "all_changed_60q": changed_all["R_v2_chd"], "changed_pass_60q": changed_pass["R_v2_chd"]},
        "R_v2": {"targets": ["q176", "q189"], "controls": comb_ctrls, "all_changed_60q": changed_all["R_v2"], "changed_pass_60q": changed_pass["R_v2"]},
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget-cap", default="0.04")
    ap.add_argument("--prepare-only", action="store_true")
    args = ap.parse_args()
    hard_cap = Decimal(args.budget_cap)
    SCR_DIR.mkdir(parents=True, exist_ok=True)

    pricing = _load_model_pricing(MODEL_ID)
    train, prv_matrix, built_by_qa, _ = _build_all_60q_requests()
    cohorts = _select_changed_cohorts(prv_matrix, built_by_qa)

    # Deduplicate exact request_sha256 across PRV, R_v2_tbl, R_v2_chd, R_v2
    unique_map: dict[str, dict[str, Any]] = {}
    req_by_sha: dict[str, dict[str, Any]] = {}
    for arm in ("R_v2_tbl", "R_v2_chd", "R_v2"):
        sp = cohorts[arm]
        for qid in sp["targets"] + sp["controls"]:
            for a in ("PRV", arm):
                rq = built_by_qa[(qid, a)]
                sha = digest(rq)
                req_by_sha[sha] = rq
                if sha not in unique_map:
                    wb = len(json.dumps(rq, ensure_ascii=False).encode("utf-8"))
                    res_usd = conservative_reservation_usd(wb, 8192, pricing)
                    est_pt = int(wb / 4)
                    est_act = (Decimal(est_pt) * pricing["prompt_per_token"] + Decimal(1200) * pricing["completion_per_token"]).quantize(Decimal("0.000001"))
                    unique_map[sha] = {
                        "request_sha256": sha,
                        "question_id": qid,
                        "arms": [a],
                        "wire_bytes": wb,
                        "conservative_reservation_usd": f"{res_usd:.9f}",
                        "est_actual_no_cache_usd": f"{est_act:.6f}",
                    }
                elif a not in unique_map[sha]["arms"]:
                    unique_map[sha]["arms"].append(a)

    unique_specs = list(unique_map.values())
    est_total = sum(Decimal(u["est_actual_no_cache_usd"]) for u in unique_specs)
    max_res = max(Decimal(u["conservative_reservation_usd"]) for u in unique_specs)
    seq_peak = (est_total + max_res).quantize(Decimal("0.000001"))

    arm_meta = {}
    for arm in ("R_v2_tbl", "R_v2_chd", "R_v2"):
        sp = cohorts[arm]
        qids = sp["targets"] + sp["controls"]
        changed_ctrls = [q for q in sp["controls"] if digest(built_by_qa[(q, arm)]) != digest(built_by_qa[(q, "PRV")])]
        arm_meta[arm] = {
            "targets": sp["targets"],
            "controls": sp["controls"],
            "genuinely_changed_controls": changed_ctrls,
            "changed_control_count": f"{len(changed_ctrls)}/{len(sp['controls'])}",
            "all_changed_60q_count": len(sp["all_changed_60q"]),
            "changed_pass_60q_count": len(sp["changed_pass_60q"]),
        }

    manifest = {
        "schema": "wattbot-post-oracle-rv2-revised-screening-manifest-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "hard_cap_usd": str(hard_cap),
        "arms": arm_meta,
        "unique_fresh_m1_requests": len(unique_specs),
        "estimated_actual_no_cache_usd": f"{est_total:.6f}",
        "estimated_actual_wafer_cache_usd": f"{(est_total * Decimal('0.75')):.6f}",
        "sequential_peak_no_cache_usd": f"{seq_peak:.6f}",
        "fits_under_hard_cap": bool(seq_peak <= hard_cap),
        "unique_requests": unique_specs,
    }
    (SCR_DIR / "REVISED_RV2_SCREENING_MANIFEST.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in manifest.items() if k != "unique_requests"}, indent=2), flush=True)

    if seq_peak > hard_cap:
        raise RuntimeError(f"Sequential peak ${seq_peak} exceeds hard cap ${hard_cap}! Aborting before dispatch.")
    if args.prepare_only:
        return

    # Sequential paid dispatch with 0 retries
    resp_path = SCR_DIR / "RV2_SCREENING_RESPONSES.jsonl"
    resp_by_sha: dict[str, dict[str, Any]] = {}
    if resp_path.exists():
        for l in resp_path.read_text(encoding="utf-8").splitlines():
            if l.strip():
                r = json.loads(l)
                resp_by_sha[r["request_sha256"]] = r

    api_key = _load_openrouter_key()
    ledger = Stage15BudgetLedger(path=SCR_DIR / "RV2_SCREENING_BUDGET_LEDGER.json", hard_cap=hard_cap)

    dispatched = len(resp_by_sha)
    total_n = len(unique_specs)
    with resp_path.open("a", encoding="utf-8") as rfh:
        for spec in unique_specs:
            sha = spec["request_sha256"]
            if sha in resp_by_sha:
                continue
            req_obj = req_by_sha[sha]
            assert digest(req_obj) == sha
            wire = json.dumps(req_obj, ensure_ascii=False).encode("utf-8")
            res_usd = conservative_reservation_usd(len(wire), 8192, pricing)
            arms_tag = "_".join(spec["arms"])
            eno = ledger.reserve(
                arm_id=f"post_oracle_rv2_{arms_tag}",
                cohort="post_oracle_rv2_screening",
                question_id=spec["question_id"],
                model_id=MODEL_ID,
                request_sha256=sha,
                wire_bytes=len(wire),
                max_tokens=8192,
                reserved_usd=res_usd,
            )
            t0 = time.perf_counter()
            req = urllib.request.Request(
                OPENROUTER_URL,
                data=wire,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://wattbot2026.local",
                    "X-Title": f"WattBot2026-PostOracle-Rv2-{arms_tag}",
                },
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=180) as resp:
                    raw_b = resp.read()
                elapsed = round(time.perf_counter() - t0, 2)
            except urllib.error.HTTPError as e:
                err_b = e.read().decode("utf-8", errors="replace")[:400]
                st = "cancelled" if e.code in (400, 404, 422) else "uncertain"
                ledger.settle(eno, status=st, meta={"http_status": e.code, "error": err_b})
                raise
            except Exception as e:
                ledger.settle(eno, status="uncertain", meta={"error": repr(e)})
                raise

            data = json.loads(raw_b.decode("utf-8"))
            ch = (data.get("choices") or [{}])[0]
            content = (ch.get("message") or {}).get("content") or ""
            usage = data.get("usage") or {}
            pt = int(usage.get("prompt_tokens") or 0)
            ct = int(usage.get("completion_tokens") or 0)
            rt = int((usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0)
            actual = (
                Decimal(str(usage["cost"])).quantize(Decimal("0.000000001"))
                if usage.get("cost") is not None
                else (Decimal(pt) * pricing["prompt_per_token"] + Decimal(ct) * pricing["completion_per_token"]).quantize(Decimal("0.000000001"))
            )
            provider = data.get("provider") or "unknown"
            ledger.settle(
                eno, status="completed", actual_cost_usd=actual,
                meta={"prompt_tokens": pt, "completion_tokens": ct, "reasoning_tokens": rt,
                      "provider": provider, "finish_reason": ch.get("finish_reason"), "latency_s": elapsed},
            )
            out_rec = {
                "request_sha256": sha,
                "question_id": spec["question_id"],
                "arms": spec["arms"],
                "provider": provider,
                "finish_reason": ch.get("finish_reason"),
                "prompt_tokens": pt, "completion_tokens": ct, "reasoning_tokens": rt,
                "actual_cost_usd": f"{actual:.9f}",
                "latency_seconds": elapsed,
                "raw_content": content,
            }
            resp_by_sha[sha] = out_rec
            rfh.write(json.dumps(out_rec, ensure_ascii=False) + "\n")
            rfh.flush()
            dispatched += 1
            ls = ledger.summary()
            print(f"[{dispatched:02d}/{total_n}] {spec['question_id']} {','.join(spec['arms']):20s} prov={provider} cost=${actual:.6f} cum=${ls['confirmed_spend_usd']} lat={elapsed}s", flush=True)

    # Official Score.py Evaluation (Independent + Combined)
    sc = _load_score()
    meta_idx = load_metadata_index(METADATA_CSV)
    ref_rx = re.compile(r"\[ref_id=([A-Za-z0-9_.-]+)\]")

    def eval_one(qid: str, arm: str) -> dict[str, Any]:
        g = train[qid]
        rq = built_by_qa[(qid, arm)]
        sha = digest(rq)
        rr = resp_by_sha[sha]
        vis = set(ref_rx.findall(rq["messages"][1]["content"]))
        try:
            p = parse_native_answer(rr["raw_content"], g["question"], g["answer_unit"], deterministic_v2=True)
        except ModelResponseError:
            p = {"answer": "is_blank", "answer_value": "is_blank", "answer_unit": g["answer_unit"], "ref_id": "is_blank", "ref_url": "is_blank", "supporting_materials": "is_blank", "explanation": ""}
        p, _ = validate_and_ground_citations(p, visible_refs=vis, metadata_index=meta_idx)
        bits = sc.row_bits(g, {**p, "answer_unit": g["answer_unit"]})
        _, _, f1 = sc.ref_prf(g["ref_id"], p["ref_id"])
        w = round(0.75 * float(bits["val"]) + 0.20 * float(bits["ref"]) + 0.05 * float(bits["na"]), 4)
        is_fa = (not sc.is_blank(g["answer_value"])) and sc.is_blank(p["answer_value"])
        return {
            "score": w, "val": bool(bits["val"]), "cit_f1": round(float(f1), 4),
            "false_abs": is_fa, "pred": p["answer_value"], "ref": p["ref_id"],
            "prov": rr["provider"], "sha": sha,
        }

    all_rows = []
    summaries = {}
    for arm in ("R_v2_tbl", "R_v2_chd", "R_v2"):
        sp = cohorts[arm]
        qids = sp["targets"] + sp["controls"]
        p_sum = c_sum = 0.0
        p_acc = c_acc = 0
        p_fa = c_fa = 0
        ctrl_ans_reg = 0
        changed_ctrl_ans_reg = 0
        changed_ctrl_total = 0
        wins = []
        losses = []
        print(f"\n=== MATCHED SCREENING: {arm} vs Fresh PRV ({len(qids)}q) ===", flush=True)
        for qid in qids:
            role = "target" if qid in sp["targets"] else "control"
            ep = eval_one(qid, "PRV")
            ec = eval_one(qid, arm)
            same_sha = (ep["sha"] == ec["sha"])
            delta = round(ec["score"] - ep["score"], 4)
            p_sum += ep["score"]; c_sum += ec["score"]
            p_acc += int(ep["val"]); c_acc += int(ec["val"])
            p_fa += int(ep["false_abs"]); c_fa += int(ec["false_abs"])
            if role == "control":
                if not same_sha:
                    changed_ctrl_total += 1
                if ep["val"] and not ec["val"]:
                    ctrl_ans_reg += 1
                    if not same_sha:
                        changed_ctrl_ans_reg += 1
            if delta > 0.001:
                wins.append((qid, role, delta, f"{ep['pred']}->{ec['pred']}"))
            elif delta < -0.001:
                losses.append((qid, role, delta, f"{ep['pred']}->{ec['pred']}"))
            print(f"  {qid} ({role:7s}) | PRV={ep['score']:.4f} ({str(ep['pred'])[:22]:22s}, f1={ep['cit_f1']:.2f}) -> {arm}={ec['score']:.4f} ({str(ec['pred'])[:22]:22s}, f1={ec['cit_f1']:.2f}) | d={delta:+.4f} sameSHA={same_sha}", flush=True)
            all_rows.append({
                "arm": arm, "question_id": qid, "role": role, "same_sha_as_PRV": same_sha,
                "PRV_score": ep["score"], "PRV_val": ep["val"], "PRV_f1": ep["cit_f1"], "PRV_pred": ep["pred"], "PRV_ref": ep["ref"], "PRV_prov": ep["prov"],
                "arm_score": ec["score"], "arm_val": ec["val"], "arm_f1": ec["cit_f1"], "arm_pred": ec["pred"], "arm_ref": ec["ref"], "arm_prov": ec["prov"],
                "delta": delta,
            })
        n = len(qids)
        target_flips = sum(1 for q in sp["targets"] if not eval_one(q, "PRV")["val"] and eval_one(q, arm)["val"])
        # Frozen acceptance criteria:
        # C1: delta_official > 0
        # C2: >= 1 target flipped from wrong -> right
        # C3: 0 control answer regressions (overall and on genuinely changed controls)
        # C4: false abstentions <= fresh PRV
        c1 = (c_sum - p_sum) > 0.0001
        c2 = target_flips >= 1
        c3 = ctrl_ans_reg == 0
        c4 = c_fa <= p_fa
        summaries[arm] = {
            "cohort_size": n,
            "targets": sp["targets"],
            "controls": sp["controls"],
            "changed_controls_tested": f"{changed_ctrl_total}/{len(sp['controls'])}",
            "PRV_official": round(p_sum / n, 4),
            "arm_official": round(c_sum / n, 4),
            "delta_official": round((c_sum - p_sum) / n, 4),
            "PRV_acc": f"{p_acc}/{n}", "arm_acc": f"{c_acc}/{n}",
            "target_flips": f"{target_flips}/{len(sp['targets'])}",
            "PRV_false_abs": p_fa, "arm_false_abs": c_fa,
            "control_answer_regressions": ctrl_ans_reg,
            "changed_control_answer_regressions": changed_ctrl_ans_reg,
            "acceptance_criteria": {"C1_net_gain": c1, "C2_target_flip": c2, "C3_zero_ctrl_reg": c3, "C4_no_fa_increase": c4, "all_passed": bool(c1 and c2 and c3 and c4)},
            "wins": wins, "losses": losses,
        }
        print(f"  SUMMARY {arm}: PRV={p_sum/n:.4f} ({p_acc}/{n}) -> {arm}={c_sum/n:.4f} ({c_acc}/{n}) | delta={(c_sum-p_sum)/n:+.4f} | changed_ctrls={changed_ctrl_total}/{len(sp['controls'])} | ctrl_ans_reg={ctrl_ans_reg} | FA {p_fa}->{c_fa} | ALL_PASS={c1 and c2 and c3 and c4}", flush=True)

    with (SCR_DIR / "RV2_SCREENING_PER_QUESTION.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(all_rows[0])); w.writeheader(); w.writerows(all_rows)
    (SCR_DIR / "RV2_SCREENING_SUMMARY.json").write_text(json.dumps({
        "schema": "wattbot-post-oracle-rv2-screening-summary-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "arm_summaries": summaries,
        "ledger": ledger.summary(),
    }, indent=2), encoding="utf-8")
    print("\nLedger:", json.dumps(ledger.summary(), indent=2), flush=True)


if __name__ == "__main__":
    main()
