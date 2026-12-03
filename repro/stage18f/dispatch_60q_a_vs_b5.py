"""Stage 18F.3 Dispatch — 114-Request Matched 60q A vs B5 Evaluation ($0.21 Sequential Hard Cap).

- Reads frozen STAGE18_60Q_A_VS_B5_EVAL_MANIFEST.json and built_requests_60q_A_vs_B5.jsonl.gz verbatim.
- Reuses 4 exact-SHA fresh Stage 18F.2 Wafer responses (q176 A/B5, q189 A/B5) + 2 shared A==B5 pairs.
- Dispatches 114 unique fresh M1 requests sequentially via Stage15BudgetLedger (hard_cap=$0.21, 0 retries).
- Evaluates H (historical reference, separate), fresh A, and fresh B5 with exact official Score.py + D1.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import importlib.util
import json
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
F2_RESPONSES = ROOT / "outputs/research/stage18f2_20261127/STAGE18F2_RESPONSES_12Q.jsonl"
G3_CKPT = ROOT / "outputs/research/stage17_finalization/stage17_20261126/gate3_ind_val_60q/checkpoint_validate.jsonl"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_score():
    spec = importlib.util.spec_from_file_location("official_score", ROOT / "data/raw/Score.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--budget-cap", default="0.21")
    args = ap.parse_args()

    man_dir = Path(args.manifest_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    hard_cap = Decimal(args.budget_cap)

    manifest = json.loads((man_dir / "STAGE18_60Q_A_VS_B5_EVAL_MANIFEST.json").read_text(encoding="utf-8"))
    g3_qids = list(manifest["question_ids"])
    assert len(g3_qids) == 60

    built_by_sha: dict[str, dict[str, Any]] = {}
    built_by_qa: dict[tuple[str, str], dict[str, Any]] = {}
    with gzip.open(man_dir / "built_requests_60q_A_vs_B5.jsonl.gz", "rt", encoding="utf-8") as gz:
        for line in gz:
            if line.strip():
                r = json.loads(line)
                built_by_sha[r["request_sha256"]] = r
                built_by_qa[(r["question_id"], r["arm"])] = r

    # Load verified exact-SHA Stage 18F.2 fresh responses (4 pairs: q176 A/B5, q189 A/B5)
    responses_by_sha: dict[str, dict[str, Any]] = {}
    f2_by_sha = {
        json.loads(l)["request_sha256"]: json.loads(l)
        for l in F2_RESPONSES.read_text(encoding="utf-8").splitlines()
        if l.strip()
    }
    for item in manifest["request_accounting"]["reused_stage18f2_details"]:
        sha = item["request_sha256"]
        assert sha in f2_by_sha, f"Missing 18F.2 response for {item}"
        responses_by_sha[sha] = {**f2_by_sha[sha], "source": "reused_stage18f2_fresh_exact_sha", "incremental_cost_usd": "0.000000000"}

    # Resume support if any responses already written
    resp_path = out_dir / "STAGE18_60Q_RESPONSES.jsonl"
    if resp_path.exists():
        for line in resp_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                responses_by_sha[r["request_sha256"]] = r

    api_key = _load_openrouter_key()
    pricing = _load_model_pricing(MODEL_ID)
    ledger = Stage15BudgetLedger(path=out_dir / "STAGE18_60Q_BUDGET_LEDGER.json", hard_cap=hard_cap)

    dispatched = 0
    total_to_send = len(manifest["requests"])
    with resp_path.open("a", encoding="utf-8") as rfh:
        for idx_r, spec in enumerate(manifest["requests"], 1):
            sha = spec["request_sha256"]
            if sha in responses_by_sha:
                continue
            rec = built_by_sha[sha]
            assert digest(rec["final_request"]) == sha, f"Request SHA mismatch for {spec['question_id']}"
            wire = json.dumps(rec["final_request"], ensure_ascii=False).encode("utf-8")
            res_usd = conservative_reservation_usd(len(wire), 8192, pricing)
            eno = ledger.reserve(
                arm_id=f"stage18_60q_{spec['primary_arm']}",
                cohort="stage18_exposed_gate3_60q",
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
                    "X-Title": f"WattBot2026-Stage18-60q-{spec['primary_arm']}",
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
                "primary_arm": spec["primary_arm"],
                "shared_by_arms": spec["shared_by_arms"],
                "source": "fresh_stage18_60q",
                "response_id": data.get("id"),
                "provider": provider,
                "finish_reason": ch.get("finish_reason"),
                "prompt_tokens": pt, "completion_tokens": ct, "reasoning_tokens": rt,
                "actual_cost_usd": f"{actual:.9f}",
                "incremental_cost_usd": f"{actual:.9f}",
                "latency_seconds": elapsed,
                "raw_content": content,
            }
            responses_by_sha[sha] = out_rec
            rfh.write(json.dumps(out_rec, ensure_ascii=False) + "\n")
            rfh.flush()
            dispatched += 1
            if dispatched % 10 == 0 or dispatched == total_to_send:
                ls = ledger.summary()
                print(f"[{dispatched:03d}/{total_to_send}] {spec['question_id']} {spec['primary_arm']:2s} prov={provider} cost=${actual:.6f} cum=${ls['confirmed_spend_usd']} lat={elapsed}s", flush=True)

    # ------------------------------------------------- Official Score.py Evaluation (H, A, B5)
    sc = _load_score()
    train = {r["id"]: r for r in csv.DictReader((ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig"))}
    meta_idx = load_metadata_index(METADATA_CSV)
    hist_g3 = {json.loads(l)["question_id"]: json.loads(l) for l in G3_CKPT.read_text(encoding="utf-8").splitlines() if l.strip()}

    # Extract visible_ref_ids from built final_request messages
    import re
    ref_rx = re.compile(r"\[ref_id=([A-Za-z0-9_.-]+)\]")
    vis_by_qa = {
        k: set(ref_rx.findall(v["final_request"]["messages"][1]["content"]))
        for k, v in built_by_qa.items()
    }

    per_arm: dict[str, dict[str, dict[str, Any]]] = {a: {} for a in ("H", "A", "B5")}
    scorecard_rows = []
    for arm in ("H", "A", "B5"):
        w_sum = val_sum = f1_sum = p_sum = r_sum = na_sum = 0.0
        false_abs = non_na_tot = false_ans_on_na = na_tot = 0
        pt_sum = ct_sum = 0
        cost_sum = Decimal(0)
        lat_sum = 0.0
        provs: dict[str, int] = {}

        for qid in g3_qids:
            g = train[qid]
            if arm == "H":
                hr = hist_g3[qid]
                raw_c = hr["raw_content"]
                vis_refs = set((hr.get("receipt") or {}).get("visible_ref_ids") or [])
                pt = int(hr.get("prompt_tokens") or 0)
                ct = int(hr.get("completion_tokens") or 0)
                cost = Decimal(str(hr.get("actual_cost_usd") or "0"))
                lat = float(hr.get("latency_seconds") or 0.0)
                prov = "historical_gate3"
            else:
                sha = built_by_qa[(qid, arm)]["request_sha256"]
                rr = responses_by_sha[sha]
                raw_c = rr["raw_content"]
                vis_refs = vis_by_qa[(qid, arm)]
                pt, ct = rr["prompt_tokens"], rr["completion_tokens"]
                cost = Decimal(rr["actual_cost_usd"])
                lat = float(rr["latency_seconds"])
                prov = rr["provider"]

            try:
                parsed = parse_native_answer(raw_c, g["question"], g["answer_unit"], deterministic_v2=True)
            except ModelResponseError as pe:
                parsed = {"answer": "is_blank", "answer_value": "is_blank", "answer_unit": g["answer_unit"],
                          "ref_id": "is_blank", "ref_url": "is_blank", "supporting_materials": "is_blank", "explanation": f"Parse error: {pe}"}
            parsed, _ = validate_and_ground_citations(parsed, visible_refs=vis_refs, metadata_index=meta_idx)
            bits = sc.row_bits(g, {**parsed, "answer_unit": g["answer_unit"]})
            pr, rc, f1 = sc.ref_prf(g["ref_id"], parsed["ref_id"])
            weighted = 0.75 * float(bits["val"]) + 0.20 * float(bits["ref"]) + 0.05 * float(bits["na"])
            w_sum += weighted; val_sum += float(bits["val"]); f1_sum += float(f1)
            p_sum += float(pr); r_sum += float(rc); na_sum += float(bits["na"])
            if sc.is_blank(g["answer_value"]):
                na_tot += 1
                if not sc.is_blank(parsed["answer_value"]):
                    false_ans_on_na += 1
            else:
                non_na_tot += 1
                if sc.is_blank(parsed["answer_value"]):
                    false_abs += 1
            pt_sum += pt; ct_sum += ct; cost_sum += cost; lat_sum += lat
            provs[prov] = provs.get(prov, 0) + 1
            per_arm[arm][qid] = {
                "score": round(weighted, 4), "val": bool(bits["val"]), "cit_f1": round(float(f1), 4),
                "na": bool(bits["na"]), "pred": parsed["answer_value"], "ref_id": parsed["ref_id"],
                "provider": prov, "pt": pt, "ct": ct, "cost": str(cost), "lat": lat,
            }

        n = len(g3_qids)
        scorecard_rows.append({
            "treatment": arm,
            "official_score": round(w_sum / n, 4),
            "answer_accuracy": round(val_sum / n, 4),
            "citation_precision": round(p_sum / n, 4),
            "citation_recall": round(r_sum / n, 4),
            "citation_f1": round(f1_sum / n, 4),
            "na_accuracy": round(na_sum / n, 4),
            "false_abstentions": f"{false_abs}/{non_na_tot}",
            "false_abstention_rate": round(false_abs / max(1, non_na_tot), 4),
            "false_answers_on_na": f"{false_ans_on_na}/{na_tot}",
            "total_prompt_tokens": pt_sum,
            "total_completion_tokens": ct_sum,
            "arm_attributed_cost_usd": f"{cost_sum:.6f}",
            "mean_latency_s": round(lat_sum / n, 2),
            "providers": json.dumps(provs, sort_keys=True),
        })

    paired_rows = []
    for qid in g3_qids:
        g = train[qid]
        h_, a_, b5_ = per_arm["H"][qid], per_arm["A"][qid], per_arm["B5"][qid]
        paired_rows.append({
            "question_id": qid, "gold_val": g["answer_value"], "gold_ref": g["ref_id"],
            "H_pred": h_["pred"], "H_score": h_["score"], "H_val": h_["val"], "H_f1": h_["cit_f1"],
            "A_pred": a_["pred"], "A_score": a_["score"], "A_val": a_["val"], "A_f1": a_["cit_f1"], "A_prov": a_["provider"],
            "B5_pred": b5_["pred"], "B5_score": b5_["score"], "B5_val": b5_["val"], "B5_f1": b5_["cit_f1"], "B5_prov": b5_["provider"],
            "A_eq_B5": built_by_qa[(qid, "A")]["request_sha256"] == built_by_qa[(qid, "B5")]["request_sha256"],
            "delta_B5_vs_A": round(b5_["score"] - a_["score"], 4),
            "delta_A_vs_H": round(a_["score"] - h_["score"], 4),
            "delta_B5_vs_H": round(b5_["score"] - h_["score"], 4),
        })

    with (out_dir / "STAGE18_60Q_OFFICIAL_SCORECARD.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(scorecard_rows[0])); w.writeheader(); w.writerows(scorecard_rows)
    with (out_dir / "STAGE18_60Q_PAIRED_REGRESSION_MATRIX.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(paired_rows[0])); w.writeheader(); w.writerows(paired_rows)

    # Check pre-specified acceptance criteria for B5 promotion
    sc_a = next(r for r in scorecard_rows if r["treatment"] == "A")
    sc_b5 = next(r for r in scorecard_rows if r["treatment"] == "B5")
    wins = [r for r in paired_rows if r["delta_B5_vs_A"] > 0.001]
    losses = [r for r in paired_rows if r["delta_B5_vs_A"] < -0.001]
    severe_losses = [r for r in losses if r["delta_B5_vs_A"] < -0.50]
    criteria = {
        "official_score_delta": round(sc_b5["official_score"] - sc_a["official_score"], 4),
        "c1_score_gain_ge_0.0050": (sc_b5["official_score"] - sc_a["official_score"]) >= 0.0050,
        "c2_answer_acc_ge_A": sc_b5["answer_accuracy"] >= sc_a["answer_accuracy"],
        "c3_false_abs_le_A": sc_b5["false_abstention_rate"] <= sc_a["false_abstention_rate"],
        "c4_na_100pct": sc_b5["na_accuracy"] == 1.0 and sc_b5["false_answers_on_na"].startswith("0/"),
        "c5_wins_gt_losses_and_no_severe": len(wins) > len(losses) and len(severe_losses) == 0,
        "wins_count": len(wins), "losses_count": len(losses), "ties_count": 60 - len(wins) - len(losses),
        "severe_losses": [r["question_id"] for r in severe_losses],
        "all_criteria_passed": False,
    }
    criteria["all_criteria_passed"] = all(criteria[k] for k in ("c1_score_gain_ge_0.0050", "c2_answer_acc_ge_A", "c3_false_abs_le_A", "c4_na_100pct", "c5_wins_gt_losses_and_no_severe"))

    budget_report = {
        "schema": "wattbot-stage18-60q-budget-report-v1",
        "created_utc": _utc_now(),
        "authorized_hard_cap_usd": str(hard_cap),
        "dispatched_new_requests": dispatched,
        "reused_stage18f2_requests": len(manifest["request_accounting"]["reused_stage18f2_details"]),
        "acceptance_criteria_eval": criteria,
        "ledger_summary": ledger.summary(),
    }
    (out_dir / "STAGE18_60Q_BUDGET_AND_GATE.json").write_text(json.dumps(budget_report, indent=2), encoding="utf-8")

    print("\n=== STAGE 18 60Q MATCHED OFFICIAL SCORECARD (H, A, B5) ===")
    for r in scorecard_rows:
        print(f"  {r['treatment']:3s} | Official={r['official_score']} Acc={r['answer_accuracy']} CitF1={r['citation_f1']} (P={r['citation_precision']} R={r['citation_recall']}) FalseAbs={r['false_abstentions']} NA={r['na_accuracy']} Lat={r['mean_latency_s']}s Prov={r['providers']}")
    print("\n=== PAIRED B5 vs FRESH A ===")
    print(f"  WINS ({len(wins)}):", [(r["question_id"], r["delta_B5_vs_A"], f"{r['A_pred']}->{r['B5_pred']}") for r in wins])
    print(f"  LOSSES ({len(losses)}):", [(r["question_id"], r["delta_B5_vs_A"], f"{r['A_pred']}->{r['B5_pred']}") for r in losses])
    print("\n=== ACCEPTANCE CRITERIA ===")
    print(json.dumps(criteria, indent=2))
    print("Ledger:", json.dumps(ledger.summary(), indent=2))


if __name__ == "__main__":
    main()
