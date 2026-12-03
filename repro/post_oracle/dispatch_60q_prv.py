"""Matched 60q A0 (B5+RAFR) vs PRV Evaluation ($0.05 Sequential Hard Cap).

- Follows frozen MATCHED_60Q_A0_VS_PRV_MANIFEST.json & BUDGET_AND_ACCEPTANCE_CRITERIA_60Q_PRV.json verbatim.
- Verifies exact-SHA reuse (60/60 A0 + 37/60 PRV from completed fresh Wafer runs) before dispatch.
- Dispatches 23 unique new fresh PRV M1 requests sequentially via Stage15BudgetLedger(hard_cap=$0.05), 0 retries.
- Evaluates H, A+RAFR, A0 (B5+RAFR), and PRV with exact Score.py + D1 + validate_and_ground_citations.
- Computes paired bootstrap 95% CI and sensitivity excluding the 8 reused screening responses.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import importlib.util
import json
import random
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
PO_DIR = ROOT / "outputs/research/post_oracle_dev_20261127"
PRV_DIR = ROOT / "outputs/research/post_oracle_prv_20261127"
G3_CKPT = ROOT / "outputs/research/stage17_finalization/stage17_20261126/gate3_ind_val_60q/checkpoint_validate.jsonl"


def _load_score():
    spec = importlib.util.spec_from_file_location("official_score", ROOT / "data/raw/Score.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _boot_ci(diffs: list[float], n_boot: int = 10000, seed: int = 42) -> tuple[float, float, float, float]:
    rng = random.Random(seed)
    n = len(diffs)
    means = sorted(sum(diffs[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    obs = sum(diffs) / n
    return round(obs, 4), round(means[int(0.025 * n_boot)], 4), round(means[int(0.975 * n_boot)], 4), round(sum(1 for x in means if x <= 0.0) / n_boot, 4)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget-cap", default="0.05")
    args = ap.parse_args()
    hard_cap = Decimal(args.budget_cap)

    manifest = json.loads((PRV_DIR / "MATCHED_60Q_A0_VS_PRV_MANIFEST.json").read_text(encoding="utf-8"))
    g3_qids = list(manifest["question_ids"])
    to_dispatch = list(manifest["requests_to_dispatch"])
    assert len(g3_qids) == 60 and len(to_dispatch) == 23

    # Load built A+RAFR, A0 (B5+RAFR), and PRV requests
    a_req_by_q: dict[str, dict[str, Any]] = {}
    a0_req_by_q: dict[str, dict[str, Any]] = {}
    with gzip.open(MAN60_DIR / "built_requests_60q_A_vs_B5.jsonl.gz", "rt", encoding="utf-8") as gz:
        for l in gz:
            r = json.loads(l)
            if r["arm"] == "A": a_req_by_q[r["question_id"]] = r["final_request"]
            elif r["arm"] == "B5": a0_req_by_q[r["question_id"]] = r["final_request"]
    with gzip.open(REC_DIR / "built_prod_rafr_triggered.jsonl.gz", "rt", encoding="utf-8") as gz:
        for l in gz:
            r = json.loads(l)
            if r["arm"] == "A": a_req_by_q[r["question_id"]] = r["final_request"]
            elif r["arm"] == "B5": a0_req_by_q[r["question_id"]] = r["final_request"]

    prv_req_by_q: dict[str, dict[str, Any]] = {}
    prv_by_sha: dict[str, dict[str, Any]] = {}
    with gzip.open(PRV_DIR / "built_60q_PRV_requests.jsonl.gz", "rt", encoding="utf-8") as gz:
        for l in gz:
            r = json.loads(l)
            prv_req_by_q[r["question_id"]] = r["final_request"]
            prv_by_sha[r["request_sha256"]] = r["final_request"]

    # Load exact-SHA reusable fresh Wafer responses
    resp_by_sha: dict[str, dict[str, Any]] = {}
    for src_tag, p in [
        ("reused_stage18f2_fresh", ROOT / "outputs/research/stage18f2_20261127/STAGE18F2_RESPONSES_12Q.jsonl"),
        ("reused_stage18_60q_text", ROOT / "outputs/research/stage18_60q_a_vs_b5_20261127/STAGE18_60Q_RESPONSES.jsonl"),
        ("reused_stage18_60q_rafr", ROOT / "outputs/research/stage18_60q_rafr_confirmation_20261127/STAGE18_60Q_RAFR_RESPONSES.jsonl"),
        ("reused_post_oracle_prv_screen", PO_DIR / "prv_matched_screening_20261127/PRV_SCREENING_RESPONSES.jsonl"),
    ]:
        for l in p.read_text(encoding="utf-8").splitlines():
            if l.strip():
                r = json.loads(l)
                resp_by_sha[r["request_sha256"]] = {**r, "reuse_source": src_tag}

    # Resume support
    resp_path = PRV_DIR / "PRV_60Q_NEW_RESPONSES.jsonl"
    if resp_path.exists():
        for l in resp_path.read_text(encoding="utf-8").splitlines():
            if l.strip():
                r = json.loads(l)
                resp_by_sha[r["request_sha256"]] = {**r, "reuse_source": "fresh_60q_prv_dispatch"}

    reused_a0 = sum(1 for q in g3_qids if digest(a0_req_by_q[q]) in resp_by_sha)
    reused_prv_screen_qids = [
        q for q in g3_qids
        if digest(prv_req_by_q[q]) != digest(a0_req_by_q[q])
        and resp_by_sha.get(digest(prv_req_by_q[q]), {}).get("reuse_source") == "reused_post_oracle_prv_screen"
    ]
    print(f"PRE-DISPATCH CHECK: A0 reusable={reused_a0}/60 | PRV reused from screening={len(reused_prv_screen_qids)} ({reused_prv_screen_qids}) | New PRV to dispatch={len(to_dispatch)} (cap=${hard_cap})", flush=True)
    assert reused_a0 == 60

    api_key = _load_openrouter_key()
    pricing = _load_model_pricing(MODEL_ID)
    ledger = Stage15BudgetLedger(path=PRV_DIR / "PRV_60Q_BUDGET_LEDGER.json", hard_cap=hard_cap)

    dispatched = 0
    total_n = len(to_dispatch)
    with resp_path.open("a", encoding="utf-8") as rfh:
        for spec in to_dispatch:
            sha = spec["request_sha256"]
            if sha in resp_by_sha:
                continue
            req_obj = prv_by_sha[sha]
            assert digest(req_obj) == sha
            wire = json.dumps(req_obj, ensure_ascii=False).encode("utf-8")
            res_usd = conservative_reservation_usd(len(wire), 8192, pricing)
            eno = ledger.reserve(
                arm_id=f"post_oracle_60q_prv_{spec['active_components']}",
                cohort="post_oracle_60q_prv_eval",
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
                    "X-Title": f"WattBot2026-PostOracle-60q-PRV-{spec['active_components']}",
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
                "active_components": spec["active_components"],
                "reuse_source": "fresh_60q_prv_dispatch",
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
            print(f"[{dispatched:02d}/{total_n}] {spec['question_id']} {spec['active_components']:5s} prov={provider} cost=${actual:.6f} cum=${ls['confirmed_spend_usd']} lat={elapsed}s", flush=True)

    # ---------------------------------------------------------
    # Official Score.py Evaluation (H, A_RAFR, A0 [B5+RAFR], PRV)
    # ---------------------------------------------------------
    sc = _load_score()
    train = {r["id"]: r for r in csv.DictReader((ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig"))}
    meta_idx = load_metadata_index(METADATA_CSV)
    hist_g3 = {json.loads(l)["question_id"]: json.loads(l) for l in G3_CKPT.read_text(encoding="utf-8").splitlines() if l.strip()}
    prop_by_q = {r["question_id"]: r for r in csv.DictReader((PRV_DIR / "PRV_60Q_PROPAGATION_AUDIT.csv").open())}
    ref_rx = re.compile(r"\[ref_id=([A-Za-z0-9_.-]+)\]")

    arms_eval = ("H", "A_RAFR", "A0_B5_RAFR", "PRV")
    per_arm: dict[str, dict[str, dict[str, Any]]] = {a: {} for a in arms_eval}
    scorecard = []

    for arm in arms_eval:
        w_sum = val_sum = f1_sum = p_sum = r_sum = na_sum = 0.0
        fa = non_na = f_ans_na = na_tot = 0
        lat_sum = 0.0
        provs: dict[str, int] = {}
        for qid in g3_qids:
            g = train[qid]
            if arm == "H":
                hr = hist_g3[qid]
                raw_c = hr["raw_content"]
                vis = set((hr.get("receipt") or {}).get("visible_ref_ids") or [])
                lat = float(hr.get("latency_seconds") or 0.0)
                prov = "historical_gate3"
            else:
                req_obj = a_req_by_q[qid] if arm == "A_RAFR" else (a0_req_by_q[qid] if arm == "A0_B5_RAFR" else prv_req_by_q[qid])
                rr = resp_by_sha[digest(req_obj)]
                raw_c = rr["raw_content"]
                vis = set(ref_rx.findall(req_obj["messages"][1]["content"]))
                lat = float(rr["latency_seconds"])
                prov = rr["provider"]
            try:
                parsed = parse_native_answer(raw_c, g["question"], g["answer_unit"], deterministic_v2=True)
            except ModelResponseError:
                parsed = {"answer": "is_blank", "answer_value": "is_blank", "answer_unit": g["answer_unit"], "ref_id": "is_blank", "ref_url": "is_blank", "supporting_materials": "is_blank", "explanation": ""}
            parsed, _ = validate_and_ground_citations(parsed, visible_refs=vis, metadata_index=meta_idx)
            bits = sc.row_bits(g, {**parsed, "answer_unit": g["answer_unit"]})
            pr, rc, f1 = sc.ref_prf(g["ref_id"], parsed["ref_id"])
            w = 0.75 * float(bits["val"]) + 0.20 * float(bits["ref"]) + 0.05 * float(bits["na"])
            w_sum += w; val_sum += float(bits["val"]); f1_sum += float(f1)
            p_sum += float(pr); r_sum += float(rc); na_sum += float(bits["na"])
            if sc.is_blank(g["answer_value"]):
                na_tot += 1
                if not sc.is_blank(parsed["answer_value"]): f_ans_na += 1
            else:
                non_na += 1
                if sc.is_blank(parsed["answer_value"]): fa += 1
            lat_sum += lat
            provs[prov] = provs.get(prov, 0) + 1
            per_arm[arm][qid] = {
                "score": round(w, 4), "val": bool(bits["val"]), "cit_f1": round(float(f1), 4),
                "pred": parsed["answer_value"], "ref": parsed["ref_id"], "prov": prov,
            }
        n = 60
        scorecard.append({
            "treatment": arm,
            "official_score": round(w_sum / n, 4),
            "answer_accuracy": round(val_sum / n, 4),
            "answer_correct": f"{int(round(val_sum))}/60",
            "citation_precision": round(p_sum / n, 4),
            "citation_recall": round(r_sum / n, 4),
            "citation_f1": round(f1_sum / n, 4),
            "na_accuracy": round(na_sum / n, 4),
            "false_abstentions": f"{fa}/{non_na}",
            "false_answers_on_na": f"{f_ans_na}/{na_tot}",
            "mean_latency_s": round(lat_sum / n, 2),
            "providers": json.dumps(provs, sort_keys=True),
        })

    paired = []
    for qid in g3_qids:
        g = train[qid]
        a0_, prv_ = per_arm["A0_B5_RAFR"][qid], per_arm["PRV"][qid]
        h_ = per_arm["H"][qid]
        reused_screen = qid in reused_prv_screen_qids
        paired.append({
            "question_id": qid,
            "active_components": prop_by_q[qid]["active_components"],
            "reused_from_prv_screening": reused_screen,
            "gold_val": g["answer_value"], "gold_ref": g["ref_id"],
            "H_score": h_["score"],
            "A0_score": a0_["score"], "A0_val": a0_["val"], "A0_f1": a0_["cit_f1"], "A0_pred": a0_["pred"],
            "PRV_score": prv_["score"], "PRV_val": prv_["val"], "PRV_f1": prv_["cit_f1"], "PRV_pred": prv_["pred"], "PRV_ref": prv_["ref"],
            "delta_PRV_vs_A0": round(prv_["score"] - a0_["score"], 4),
        })

    with (PRV_DIR / "PRV_60Q_OFFICIAL_SCORECARD.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(scorecard[0])); w.writeheader(); w.writerows(scorecard)
    with (PRV_DIR / "PRV_60Q_PAIRED_MATRIX.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(paired[0])); w.writeheader(); w.writerows(paired)

    # Stats & Acceptance Criteria
    sc_a0 = next(r for r in scorecard if r["treatment"] == "A0_B5_RAFR")
    sc_prv = next(r for r in scorecard if r["treatment"] == "PRV")
    diffs_all = [r["delta_PRV_vs_A0"] for r in paired]
    diffs_no_screen = [r["delta_PRV_vs_A0"] for r in paired if not r["reused_from_prv_screening"]]
    ci_all = _boot_ci(diffs_all)
    ci_no_screen = _boot_ci(diffs_no_screen)

    wins = [r for r in paired if r["delta_PRV_vs_A0"] > 0.001]
    losses = [r for r in paired if r["delta_PRV_vs_A0"] < -0.001]
    severe = [r for r in losses if r["delta_PRV_vs_A0"] < -0.50]
    rem_fail = [r for r in paired if not r["PRV_val"]]

    criteria = {
        "official_delta_PRV_vs_A0": round(sc_prv["official_score"] - sc_a0["official_score"], 4),
        "c1_official_gain_ge_0.0150": (sc_prv["official_score"] - sc_a0["official_score"]) >= 0.0150,
        "c2_answer_acc_gt_A0": sc_prv["answer_accuracy"] > sc_a0["answer_accuracy"],
        "c3_false_abs_le_A0": int(sc_prv["false_abstentions"].split("/")[0]) <= int(sc_a0["false_abstentions"].split("/")[0]),
        "c4_na_100pct": sc_prv["na_accuracy"] == 1.0 and sc_prv["false_answers_on_na"].startswith("0/"),
        "c5_zero_severe_and_wins_gt_losses": len(severe) == 0 and len(wins) > len(losses),
        "wins_count": len(wins), "losses_count": len(losses), "ties_count": 60 - len(wins) - len(losses),
        "severe_losses": [r["question_id"] for r in severe],
    }
    criteria["all_criteria_passed"] = all(criteria[k] for k in ("c1_official_gain_ge_0.0150", "c2_answer_acc_gt_A0", "c3_false_abs_le_A0", "c4_na_100pct", "c5_zero_severe_and_wins_gt_losses"))

    summary = {
        "schema": "wattbot-post-oracle-60q-prv-eval-summary-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "reused_prv_screening_qids": reused_prv_screen_qids,
        "paired_bootstrap_60q": {"delta": ci_all[0], "ci_95": [ci_all[1], ci_all[2]], "p_boot_le_0": ci_all[3]},
        "sensitivity_excl_reused_screening_n52": {"n": len(diffs_no_screen), "delta": ci_no_screen[0], "ci_95": [ci_no_screen[1], ci_no_screen[2]], "p_boot_le_0": ci_no_screen[3]},
        "acceptance_criteria": criteria,
        "remaining_answer_failures_count": len(rem_fail),
        "remaining_answer_failures": [r["question_id"] for r in rem_fail],
        "ledger": ledger.summary(),
    }
    (PRV_DIR / "PRV_60Q_EVAL_SUMMARY.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print("\n=== 60Q OFFICIAL SCORECARD (H, A+RAFR, A0 [B5+RAFR], PRV) ===")
    for r in scorecard:
        print(f"  {r['treatment']:10s} | Official={r['official_score']:.4f} Acc={r['answer_accuracy']:.4f} ({r['answer_correct']}) CitF1={r['citation_f1']:.4f} (P={r['citation_precision']:.4f} R={r['citation_recall']:.4f}) FA={r['false_abstentions']} NA={r['na_accuracy']} Lat={r['mean_latency_s']}s")
    print(f"\n=== PAIRED PRV vs A0 (60q) ===")
    print(f"  Bootstrap 60q: delta={ci_all[0]:+.4f}, 95% CI=[{ci_all[1]:+.4f}, {ci_all[2]:+.4f}], P(<=0)={ci_all[3]:.4f}")
    print(f"  Sensitivity excl {len(reused_prv_screen_qids)} reused screening Qs (n={len(diffs_no_screen)}): delta={ci_no_screen[0]:+.4f}, 95% CI=[{ci_no_screen[1]:+.4f}, {ci_no_screen[2]:+.4f}], P(<=0)={ci_no_screen[3]:.4f}")
    print(f"  WINS ({len(wins)}):", [(r["question_id"], r["active_components"], r["delta_PRV_vs_A0"], f"{r['A0_pred']}->{r['PRV_pred']}") for r in wins])
    print(f"  LOSSES ({len(losses)}):", [(r["question_id"], r["active_components"], r["delta_PRV_vs_A0"], f"{r['A0_pred']}->{r['PRV_pred']}") for r in losses])
    print(f"  REMAINING ANSWER FAILURES ({len(rem_fail)}):", [(r["question_id"], r["PRV_score"], r["PRV_pred"], r["gold_val"]) for r in rem_fail])
    print("\n=== ACCEPTANCE CRITERIA ===")
    print(json.dumps(criteria, indent=2))
    print("Ledger:", json.dumps(ledger.summary(), indent=2))


if __name__ == "__main__":
    main()
