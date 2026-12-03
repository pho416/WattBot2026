"""Pre-Stage 19 Matched A+RAFR vs B5+RAFR Confirmation ($0.06 Sequential Hard Cap).

- Reads refreshed STAGE18_RAFR_RECONCILIATION_MANIFEST.json and built_prod_rafr_triggered.jsonl.gz.
- Reuses exact-SHA responses from completed 60q text-only evaluation (91/120) at $0.00.
- Dispatches only the unique changed RAFR-enriched M1 requests sequentially under Stage15BudgetLedger
  (hard_cap=$0.06, 0 retries, 0 new planner calls, 0 paid vision calls).
- Evaluates H (historical Gate 3), Text60 A, Text60 B5, Fresh A+RAFR, and Fresh B5+RAFR with exact
  official Score.py + parse_native_answer(deterministic_v2=True) + validate_and_ground_citations.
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
TEXT60_RESP = ROOT / "outputs/research/stage18_60q_a_vs_b5_20261127/STAGE18_60Q_RESPONSES.jsonl"
F2_RESP = ROOT / "outputs/research/stage18f2_20261127/STAGE18F2_RESPONSES_12Q.jsonl"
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
    ap.add_argument("--reconcile-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--budget-cap", default="0.06")
    args = ap.parse_args()

    rec_dir = Path(args.reconcile_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    hard_cap = Decimal(args.budget_cap)

    man60 = json.loads((MAN60_DIR / "STAGE18_60Q_A_VS_B5_EVAL_MANIFEST.json").read_text(encoding="utf-8"))
    g3_qids = list(man60["question_ids"])
    assert len(g3_qids) == 60

    rafr_man = json.loads((rec_dir / "STAGE18_RAFR_RECONCILIATION_MANIFEST.json").read_text(encoding="utf-8"))

    # Load text-only 60q built requests (all 60q x {A, B5})
    text_by_qa: dict[tuple[str, str], dict[str, Any]] = {}
    with gzip.open(MAN60_DIR / "built_requests_60q_A_vs_B5.jsonl.gz", "rt", encoding="utf-8") as gz:
        for line in gz:
            if line.strip():
                r = json.loads(line)
                text_by_qa[(r["question_id"], r["arm"])] = r

    # Load production RAFR triggered built requests (overrides text_by_qa for triggered questions)
    prod_by_qa: dict[tuple[str, str], dict[str, Any]] = dict(text_by_qa)
    prod_by_sha: dict[str, dict[str, Any]] = {}
    with gzip.open(rec_dir / "built_prod_rafr_triggered.jsonl.gz", "rt", encoding="utf-8") as gz:
        for line in gz:
            if line.strip():
                r = json.loads(line)
                prod_by_qa[(r["question_id"], r["arm"])] = r
                prod_by_sha[r["request_sha256"]] = r

    # Load exact-SHA reusable responses from completed 60q text-only run + 18F.2 fresh responses
    responses_by_sha: dict[str, dict[str, Any]] = {}
    for p, tag in ((F2_RESP, "reused_stage18f2_fresh_exact_sha"), (TEXT60_RESP, "reused_stage18_60q_text_exact_sha")):
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                responses_by_sha[r["request_sha256"]] = {
                    **r,
                    "source": tag,
                    "incremental_cost_usd": "0.000000000",
                }

    # Resume support if any RAFR responses already written
    resp_path = out_dir / "STAGE18_60Q_RAFR_RESPONSES.jsonl"
    if resp_path.exists():
        for line in resp_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                responses_by_sha[r["request_sha256"]] = r

    # Verify exact-SHA reuse count before dispatch
    reusable_count = sum(1 for qa, rec in prod_by_qa.items() if rec["request_sha256"] in responses_by_sha)
    changed_specs = list(rafr_man["changed_requests"])
    print(f"Pre-dispatch check: {reusable_count}/120 exact-SHA reusable; {len(changed_specs)} unique changed M1 requests to dispatch (cap=${hard_cap}).", flush=True)

    api_key = _load_openrouter_key()
    pricing = _load_model_pricing(MODEL_ID)
    ledger = Stage15BudgetLedger(path=out_dir / "STAGE18_60Q_RAFR_BUDGET_LEDGER.json", hard_cap=hard_cap)

    dispatched = 0
    total_to_send = len(changed_specs)
    with resp_path.open("a", encoding="utf-8") as rfh:
        for spec in changed_specs:
            sha = spec["request_sha256"]
            if sha in responses_by_sha:
                continue
            rec = prod_by_sha[sha]
            assert digest(rec["final_request"]) == sha, f"Request SHA mismatch for {spec['question_id']}"
            wire = json.dumps(rec["final_request"], ensure_ascii=False).encode("utf-8")
            res_usd = conservative_reservation_usd(len(wire), 8192, pricing)
            primary_arm = spec["arms"][0]
            eno = ledger.reserve(
                arm_id=f"stage18_60q_rafr_{primary_arm}",
                cohort="stage18_exposed_gate3_60q_rafr",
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
                    "X-Title": f"WattBot2026-Stage18-60q-RAFR-{primary_arm}",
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
                "primary_arm": primary_arm,
                "shared_by_arms": spec["arms"],
                "selected_figure": spec.get("selected_figure"),
                "source": "fresh_stage18_60q_rafr",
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
            ls = ledger.summary()
            print(f"[{dispatched:02d}/{total_to_send}] {spec['question_id']} {','.join(spec['arms']):4s} prov={provider} cost=${actual:.6f} cum=${ls['confirmed_spend_usd']} lat={elapsed}s", flush=True)

    # ------------------------------------------------- Official Score.py Evaluation
    sc = _load_score()
    train = {r["id"]: r for r in csv.DictReader((ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig"))}
    meta_idx = load_metadata_index(METADATA_CSV)
    hist_g3 = {json.loads(l)["question_id"]: json.loads(l) for l in G3_CKPT.read_text(encoding="utf-8").splitlines() if l.strip()}
    ref_rx = re.compile(r"\[ref_id=([A-Za-z0-9_.-]+)\]")

    arms_eval = ("H", "A_text", "B5_text", "A_RAFR", "B5_RAFR")
    per_arm: dict[str, dict[str, dict[str, Any]]] = {a: {} for a in arms_eval}
    scorecard_rows = []
    for arm in arms_eval:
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
                pt, ct = int(hr.get("prompt_tokens") or 0), int(hr.get("completion_tokens") or 0)
                cost = Decimal(str(hr.get("actual_cost_usd") or "0"))
                lat = float(hr.get("latency_seconds") or 0.0)
                prov = "historical_gate3"
            else:
                base_arm = "A" if arm.startswith("A_") else "B5"
                src_map = prod_by_qa if arm.endswith("_RAFR") else text_by_qa
                built_rec = src_map[(qid, base_arm)]
                rr = responses_by_sha[built_rec["request_sha256"]]
                raw_c = rr["raw_content"]
                vis_refs = set(ref_rx.findall(built_rec["final_request"]["messages"][1]["content"]))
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
            "arm_attributed_cost_usd": f"{cost_sum:.6f}",
            "mean_latency_s": round(lat_sum / n, 2),
            "providers": json.dumps(provs, sort_keys=True),
        })

    paired_rows = []
    for qid in g3_qids:
        g = train[qid]
        h_ = per_arm["H"][qid]
        at_, bt_ = per_arm["A_text"][qid], per_arm["B5_text"][qid]
        ar_, br_ = per_arm["A_RAFR"][qid], per_arm["B5_RAFR"][qid]
        paired_rows.append({
            "question_id": qid, "gold_val": g["answer_value"], "gold_ref": g["ref_id"],
            "A_rafr_changed": prod_by_qa[(qid, "A")]["request_sha256"] != text_by_qa[(qid, "A")]["request_sha256"],
            "B5_rafr_changed": prod_by_qa[(qid, "B5")]["request_sha256"] != text_by_qa[(qid, "B5")]["request_sha256"],
            "H_score": h_["score"], "H_pred": h_["pred"],
            "A_text_score": at_["score"], "B5_text_score": bt_["score"],
            "A_RAFR_score": ar_["score"], "A_RAFR_pred": ar_["pred"], "A_RAFR_f1": ar_["cit_f1"], "A_RAFR_prov": ar_["provider"],
            "B5_RAFR_score": br_["score"], "B5_RAFR_pred": br_["pred"], "B5_RAFR_f1": br_["cit_f1"], "B5_RAFR_prov": br_["provider"],
            "delta_B5R_vs_AR": round(br_["score"] - ar_["score"], 4),
            "delta_AR_vs_Atext": round(ar_["score"] - at_["score"], 4),
            "delta_B5R_vs_B5text": round(br_["score"] - bt_["score"], 4),
        })

    with (out_dir / "STAGE18_60Q_RAFR_OFFICIAL_SCORECARD.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(scorecard_rows[0])); w.writeheader(); w.writerows(scorecard_rows)
    with (out_dir / "STAGE18_60Q_RAFR_PAIRED_MATRIX.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(paired_rows[0])); w.writeheader(); w.writerows(paired_rows)

    sc_ar = next(r for r in scorecard_rows if r["treatment"] == "A_RAFR")
    sc_br = next(r for r in scorecard_rows if r["treatment"] == "B5_RAFR")
    wins = [r for r in paired_rows if r["delta_B5R_vs_AR"] > 0.001]
    losses = [r for r in paired_rows if r["delta_B5R_vs_AR"] < -0.001]
    severe = [r for r in losses if r["delta_B5R_vs_AR"] < -0.50]
    criteria = {
        "official_score_delta_B5R_vs_AR": round(sc_br["official_score"] - sc_ar["official_score"], 4),
        "c1_score_gain_ge_0.0050": (sc_br["official_score"] - sc_ar["official_score"]) >= 0.0050,
        "c2_answer_acc_ge_AR": sc_br["answer_accuracy"] >= sc_ar["answer_accuracy"],
        "c3_false_abs_le_AR": sc_br["false_abstention_rate"] <= sc_ar["false_abstention_rate"],
        "c4_na_100pct": sc_br["na_accuracy"] == 1.0 and sc_br["false_answers_on_na"].startswith("0/"),
        "c5_wins_gt_losses_and_no_severe": len(wins) > len(losses) and len(severe) == 0,
        "wins_count": len(wins), "losses_count": len(losses), "ties_count": 60 - len(wins) - len(losses),
        "severe_losses": [r["question_id"] for r in severe],
    }
    criteria["all_criteria_passed"] = all(criteria[k] for k in ("c1_score_gain_ge_0.0050", "c2_answer_acc_ge_AR", "c3_false_abs_le_AR", "c4_na_100pct", "c5_wins_gt_losses_and_no_severe"))

    budget_report = {
        "schema": "wattbot-stage18-60q-rafr-confirmation-v1",
        "created_utc": _utc_now(),
        "authorized_hard_cap_usd": str(hard_cap),
        "dispatched_new_requests": dispatched,
        "reusable_exact_sha_count": reusable_count,
        "acceptance_criteria_eval": criteria,
        "ledger_summary": ledger.summary(),
    }
    (out_dir / "STAGE18_60Q_RAFR_BUDGET_AND_GATE.json").write_text(json.dumps(budget_report, indent=2), encoding="utf-8")

    print("\n=== STAGE 18 60Q PRODUCTION RAFR OFFICIAL SCORECARD ===")
    for r in scorecard_rows:
        print(f"  {r['treatment']:8s} | Official={r['official_score']} Acc={r['answer_accuracy']} CitF1={r['citation_f1']} (P={r['citation_precision']} R={r['citation_recall']}) FalseAbs={r['false_abstentions']} NA={r['na_accuracy']} Lat={r['mean_latency_s']}s Prov={r['providers']}")
    print("\n=== PAIRED B5+RAFR vs A+RAFR ===")
    print(f"  WINS ({len(wins)}):", [(r["question_id"], r["delta_B5R_vs_AR"], f"{r['A_RAFR_pred']}->{r['B5_RAFR_pred']}") for r in wins])
    print(f"  LOSSES ({len(losses)}):", [(r["question_id"], r["delta_B5R_vs_AR"], f"{r['A_RAFR_pred']}->{r['B5_RAFR_pred']}") for r in losses])
    print("\n=== RAFR EFFECT ON CHANGED QUESTIONS ===")
    for r in paired_rows:
        if r["A_rafr_changed"] or r["B5_rafr_changed"]:
            if abs(r["delta_AR_vs_Atext"]) > 0.001 or abs(r["delta_B5R_vs_B5text"]) > 0.001 or abs(r["delta_B5R_vs_AR"]) > 0.001:
                print(f"  {r['question_id']}: H={r['H_score']} | A_txt={r['A_text_score']}->A_R={r['A_RAFR_score']} | B5_txt={r['B5_text_score']}->B5_R={r['B5_RAFR_score']}")
    print("\n=== ACCEPTANCE CRITERIA ===")
    print(json.dumps(criteria, indent=2))
    print("Ledger:", json.dumps(ledger.summary(), indent=2))


if __name__ == "__main__":
    main()
