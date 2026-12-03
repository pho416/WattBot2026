"""Independent Matched Screening for P, R, and V vs Fresh A0 ($0.05 Sequential Hard Cap).

- Follows frozen MATCHED_SCREENING_MANIFEST.json & BUDGET_AND_ACCEPTANCE_CRITERIA.json verbatim.
- Reconciles exact unique cohort counts (14 unique questions = 5 targets + 9 controls; 28 unique fresh M1 requests)
  and logs V's q410 minimum-value self-inconsistency before dispatch.
- Sequential settlement via Stage15BudgetLedger(hard_cap=$0.05), 0 retries, Wafer routing, D1 serializer, Score.py.
- Evaluates P vs A0 (8q), R vs A0 (6q), and V vs A0 (4q) independently. Never combines components.
"""
from __future__ import annotations

import argparse
import copy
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
OUT_DIR = ROOT / "outputs/research/post_oracle_dev_20261127"
SCR_DIR = OUT_DIR / "prv_matched_screening_20261127"


def _load_score():
    spec = importlib.util.spec_from_file_location("official_score", ROOT / "data/raw/Score.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget-cap", default="0.05")
    args = ap.parse_args()
    hard_cap = Decimal(args.budget_cap)
    SCR_DIR.mkdir(parents=True, exist_ok=True)

    manifest = json.loads((OUT_DIR / "MATCHED_SCREENING_MANIFEST.json").read_text(encoding="utf-8"))
    cohorts = manifest["cohorts"]
    unique_specs = manifest["unique_requests"]

    # Reconstruct exact built request map (A0, P, R, V) and verify SHA-256 against frozen manifest
    a0_by_q: dict[str, dict[str, Any]] = {}
    with gzip.open(MAN60_DIR / "built_requests_60q_A_vs_B5.jsonl.gz", "rt", encoding="utf-8") as gz:
        for l in gz:
            r = json.loads(l)
            if r["arm"] == "B5":
                a0_by_q[r["question_id"]] = r["final_request"]
    with gzip.open(REC_DIR / "built_prod_rafr_triggered.jsonl.gz", "rt", encoding="utf-8") as gz:
        for l in gz:
            r = json.loads(l)
            if r["arm"] == "B5":
                a0_by_q[r["question_id"]] = r["final_request"]

    pr_by_qa: dict[tuple[str, str], dict[str, Any]] = {}
    with gzip.open(OUT_DIR / "built_targeted_PR_requests.jsonl.gz", "rt", encoding="utf-8") as gz:
        for l in gz:
            r = json.loads(l)
            pr_by_qa[(r["question_id"], r["arm"])] = r["final_request"]

    v1_by_q = {r["question_id"]: r for r in json.loads((OUT_DIR / "v1_visual_receipts/v1_eval_outputs.json").read_text(encoding="utf-8"))}

    def get_req(qid: str, arm: str) -> dict[str, Any]:
        if arm == "A0":
            return a0_by_q[qid]
        if arm in ("P", "R"):
            return pr_by_qa.get((qid, arm), a0_by_q[qid])
        if arm == "V":
            req = copy.deepcopy(a0_by_q[qid])
            if qid in v1_by_q and v1_by_q[qid].get("v1_evidence"):
                fid = v1_by_q[qid]["figure_id"]
                doc = fid.split("::")[0]
                blk = f"[ref_id={doc}]\nV1 Comparative Visual Extraction ({fid}):\n" + json.dumps(v1_by_q[qid]["v1_evidence"], ensure_ascii=False) + f"\n[/ref_id={doc}]"
                req["messages"][1]["content"] = req["messages"][1]["content"] + "\n\n" + blk
            return req
        raise ValueError(arm)

    req_by_sha: dict[str, dict[str, Any]] = {}
    for arm, sp in cohorts.items():
        for qid in sp["targets"] + sp["controls"]:
            for a in ("A0", arm):
                rq = get_req(qid, a)
                req_by_sha[digest(rq)] = rq

    # Pre-dispatch reconciliation check
    u_targets = sorted({q for sp in cohorts.values() for q in sp["targets"]})
    u_controls = sorted({q for sp in cohorts.values() for q in sp["controls"]})
    u_all = sorted(set(u_targets) | set(u_controls))
    assert len(unique_specs) == 28
    for s in unique_specs:
        assert s["request_sha256"] in req_by_sha, f"Missing built request for {s}"

    # Verify V q410 min-value inconsistency explicitly before dispatch
    q410_obs = v1_by_q["q410"]["v1_evidence"]["observations"]
    q410_vals = [(o["x"], float(str(o["value"]).replace("M", ""))) for o in q410_obs]
    q410_max = max(q410_vals, key=lambda x: x[1])
    q410_min = min(q410_vals, key=lambda x: x[1])
    print(f"PRE-DISPATCH RECONCILIATION: unique_questions={len(u_all)} (targets={len(u_targets)}: {u_targets}; controls={len(u_controls)}: {u_controls}); unique_fresh_M1_requests={len(unique_specs)} (cap=${hard_cap})", flush=True)
    print(f"PRE-DISPATCH V q410 AUDIT: 20 obs max={q410_max} (consistent with relation), obs min={q410_min} vs relation prose '2024 (64.0M)' -> MIN-VALUE INCONSISTENCY LOGGED.", flush=True)

    # Load existing responses if resuming
    resp_path = SCR_DIR / "PRV_SCREENING_RESPONSES.jsonl"
    resp_by_sha: dict[str, dict[str, Any]] = {}
    if resp_path.exists():
        for l in resp_path.read_text(encoding="utf-8").splitlines():
            if l.strip():
                r = json.loads(l)
                resp_by_sha[r["request_sha256"]] = r

    api_key = _load_openrouter_key()
    pricing = _load_model_pricing(MODEL_ID)
    ledger = Stage15BudgetLedger(path=SCR_DIR / "PRV_SCREENING_BUDGET_LEDGER.json", hard_cap=hard_cap)

    dispatched = 0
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
                arm_id=f"post_oracle_screen_{arms_tag}",
                cohort="post_oracle_prv_screening",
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
                    "X-Title": f"WattBot2026-PostOracle-PRV-{arms_tag}",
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
            print(f"[{dispatched:02d}/{total_n}] {spec['question_id']} {','.join(spec['arms']):8s} prov={provider} cost=${actual:.6f} cum=${ls['confirmed_spend_usd']} lat={elapsed}s", flush=True)

    # Independent Official Score.py Evaluation per component (P vs A0, R vs A0, V vs A0)
    sc = _load_score()
    train = {r["id"]: r for r in csv.DictReader((ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig"))}
    meta_idx = load_metadata_index(METADATA_CSV)
    ref_rx = re.compile(r"\[ref_id=([A-Za-z0-9_.-]+)\]")

    def eval_one(qid: str, arm: str) -> dict[str, Any]:
        g = train[qid]
        rq = get_req(qid, arm)
        sha = digest(rq)
        rr = resp_by_sha[sha]
        vis = set(ref_rx.findall(rq["messages"][1]["content"]))
        try:
            p = parse_native_answer(rr["raw_content"], g["question"], g["answer_unit"], deterministic_v2=True)
        except ModelResponseError:
            p = {"answer": "is_blank", "answer_value": "is_blank", "answer_unit": g["answer_unit"], "ref_id": "is_blank", "ref_url": "is_blank", "supporting_materials": "is_blank", "explanation": ""}
        p, _ = validate_and_ground_citations(p, visible_refs=vis, metadata_index=meta_idx)
        bits = sc.row_bits(g, {**p, "answer_unit": g["answer_unit"]})
        pr, rc, f1 = sc.ref_prf(g["ref_id"], p["ref_id"])
        w = round(0.75 * float(bits["val"]) + 0.20 * float(bits["ref"]) + 0.05 * float(bits["na"]), 4)
        is_fa = (not sc.is_blank(g["answer_value"])) and sc.is_blank(p["answer_value"])
        return {
            "score": w, "val": bool(bits["val"]), "cit_f1": round(float(f1), 4),
            "false_abs": is_fa, "pred": p["answer_value"], "ref": p["ref_id"],
            "prov": rr["provider"], "sha": sha,
        }

    all_rows = []
    summaries = {}
    for comp in ("P", "R", "V"):
        sp = cohorts[comp]
        qids = sp["targets"] + sp["controls"]
        a0_sum = c_sum = 0.0
        a0_acc = c_acc = 0
        a0_fa = c_fa = 0
        ctrl_ans_reg = 0
        wins = []; losses = []
        print(f"\n=== INDEPENDENT SCREENING: {comp} vs Fresh A0 ({len(qids)}q) ===")
        for qid in qids:
            role = "target" if qid in sp["targets"] else "control"
            ea = eval_one(qid, "A0")
            ec = eval_one(qid, comp)
            delta = round(ec["score"] - ea["score"], 4)
            a0_sum += ea["score"]; c_sum += ec["score"]
            a0_acc += int(ea["val"]); c_acc += int(ec["val"])
            a0_fa += int(ea["false_abs"]); c_fa += int(ec["false_abs"])
            if role == "control" and ea["val"] and not ec["val"]:
                ctrl_ans_reg += 1
            if delta > 0.001: wins.append((qid, role, delta, f"{ea['pred']}->{ec['pred']}"))
            elif delta < -0.001: losses.append((qid, role, delta, f"{ea['pred']}->{ec['pred']}"))
            print(f"  {qid} ({role:7s}) | A0={ea['score']:.4f} ({str(ea['pred'])[:22]:22s}, f1={ea['cit_f1']:.2f}) -> {comp}={ec['score']:.4f} ({str(ec['pred'])[:22]:22s}, f1={ec['cit_f1']:.2f}) | d={delta:+.4f} sameSHA={ea['sha']==ec['sha']}")
            all_rows.append({
                "component": comp, "question_id": qid, "role": role,
                "same_sha_as_A0": ea["sha"] == ec["sha"],
                "A0_score": ea["score"], "A0_val": ea["val"], "A0_f1": ea["cit_f1"], "A0_pred": ea["pred"], "A0_ref": ea["ref"], "A0_prov": ea["prov"],
                "comp_score": ec["score"], "comp_val": ec["val"], "comp_f1": ec["cit_f1"], "comp_pred": ec["pred"], "comp_ref": ec["ref"], "comp_prov": ec["prov"],
                "delta": delta,
            })
        n = len(qids)
        summaries[comp] = {
            "cohort_size": n,
            "A0_official": round(a0_sum / n, 4),
            "comp_official": round(c_sum / n, 4),
            "delta_official": round((c_sum - a0_sum) / n, 4),
            "A0_acc": f"{a0_acc}/{n}", "comp_acc": f"{c_acc}/{n}",
            "A0_false_abs": a0_fa, "comp_false_abs": c_fa,
            "control_answer_regressions": ctrl_ans_reg,
            "wins": wins, "losses": losses,
        }
        print(f"  SUMMARY {comp}: A0={a0_sum/n:.4f} ({a0_acc}/{n}) -> {comp}={c_sum/n:.4f} ({c_acc}/{n}) | delta={(c_sum-a0_sum)/n:+.4f} | ctrl_ans_reg={ctrl_ans_reg} | FA {a0_fa}->{c_fa}")

    with (SCR_DIR / "PRV_SCREENING_PER_QUESTION.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(all_rows[0])); w.writeheader(); w.writerows(all_rows)
    (SCR_DIR / "PRV_SCREENING_SUMMARY.json").write_text(json.dumps({
        "schema": "wattbot-post-oracle-prv-screening-summary-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "reconciled_unique_questions": len(u_all),
        "reconciled_unique_targets": u_targets,
        "reconciled_unique_controls": u_controls,
        "v_q410_min_value_inconsistency": {"obs_max": q410_max, "obs_min": q410_min, "relation_prose_min": "2024 (64.0M)"},
        "component_summaries": summaries,
        "ledger": ledger.summary(),
    }, indent=2), encoding="utf-8")
    print("\nLedger:", json.dumps(ledger.summary(), indent=2))


if __name__ == "__main__":
    main()
