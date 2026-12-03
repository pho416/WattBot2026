"""Stage 17 Gate 1: Paired 24-Question Dev Evaluation of Answer Contract V2.

Reuses all 24 exact historical Stage 16 D_v2_dedup M1 responses and dispatches ONLY
the 24 paired Answer Contract V2 requests under a dedicated fail-closed $0.1248 budget ledger.
Raster enrichment is strictly disabled across both arms; retrieval, packing, reasoning,
and deterministic_v2 are held identical.
"""
from __future__ import annotations

import ast
import csv
from decimal import Decimal
import gzip
import json
from pathlib import Path
import sys
import time
import urllib.error
import urllib.request
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from repro.stage15.stage15_runner import (
    ModelResponseError,
    Stage15BudgetLedger,
    _load_model_pricing,
    _load_openrouter_key,
    _load_score_module,
    build_arm_request_body,
    conservative_reservation_usd,
    parse_native_answer,
)
from repro.stage17.answer_contract_v2 import AnswerContractV2Config, apply_answer_contract_v2
from repro.stage17.submit_pipeline import (
    METADATA_CSV,
    OPENROUTER_URL,
    extract_visible_ref_ids,
    load_metadata_index,
    validate_and_ground_citations,
)
from wattbot.common import digest
import pandas as pd

S16_DIR = ROOT / "outputs/research/stage16_fusion_packing/stage16_20261126"
S17_DIR = ROOT / "outputs/research/stage17_finalization/stage17_20261126"
OUT_DIR = S17_DIR / "gate1_contract_v2_eval"
HARD_CAP_USD = Decimal("0.1248")
MODEL_ID = "deepseek/deepseek-v4.1-flash-1017"


def _score_arm_official(preds_by_q: dict[str, dict[str, Any]], qids: list[str], train: dict[str, dict[str, str]]) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    score_mod = _load_score_module()
    sol_df = pd.read_csv(ROOT / "data/raw/train_QA.csv")
    sol_sub = sol_df[sol_df["id"].isin(qids)].copy()
    sub_rows = []
    for qid in qids:
        p = preds_by_q[qid]
        sub_rows.append({
            "id": qid,
            "answer_value": p.get("answer_value", "is_blank"),
            "answer_unit": p.get("answer_unit", train[qid]["answer_unit"] or "is_blank"),
            "ref_id": p.get("ref_id", "is_blank"),
            "ref_url": p.get("ref_url", "is_blank"),
            "supporting_materials": p.get("supporting_materials", "is_blank"),
            "explanation": p.get("explanation") or "No explanation",
        })
    sub_df = pd.DataFrame(sub_rows)
    overall = float(score_mod.score(sol_sub.copy(), sub_df.copy(), "id", verbose=False))
    sol_idx = sol_sub.set_index("id")
    sub_idx = sub_df.set_index("id")
    per_row: dict[str, dict[str, Any]] = {}
    precs, recs, f1s, vals, nas = [], [], [], [], []
    for qid in qids:
        s = sol_idx.loc[qid].to_dict()
        u = sub_idx.loc[qid].to_dict()
        bits = score_mod.row_bits(s, u)
        p_c, r_c, f1_c = score_mod.ref_prf(s["ref_id"], u["ref_id"])
        vals.append(float(bits["val"]))
        precs.append(float(p_c))
        recs.append(float(r_c))
        f1s.append(float(f1_c))
        nas.append(float(bits["na"]))
        per_row[qid] = {
            "val_ok": float(bits["val"]),
            "cit_prec": float(p_c),
            "cit_rec": float(r_c),
            "cit_f1": float(f1_c),
            "na_ok": float(bits["na"]),
            "pred_val": str(u["answer_value"]),
            "pred_ref": str(u["ref_id"]),
        }
    n = len(qids)
    agg = {
        "n": n,
        "official_weighted": round(overall, 6),
        "answer_accuracy": round(sum(vals) / n, 6),
        "citation_precision": round(sum(precs) / n, 6),
        "citation_recall": round(sum(recs) / n, 6),
        "citation_f1": round(sum(f1s) / n, 6),
        "na_accuracy": round(sum(nas) / n, 6),
    }
    return agg, per_row


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((S17_DIR / "STAGE17_DEV_CONTRACT_V2_MANIFEST.json").read_text(encoding="utf-8"))
    items = manifest["items"]
    qids = [x["question_id"] for x in items]
    meta_idx = load_metadata_index(METADATA_CSV)

    with (ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig") as fh:
        train = {r["id"]: r for r in csv.DictReader(fh)}

    # Load exact D_v2_dedup bodies
    bodies: dict[str, dict[str, Any]] = {}
    with gzip.open(S16_DIR / "STAGE16_V2_BODIES.jsonl.gz", "rt", encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            if r["arm"] == "D_v2_dedup" and r["question_id"] in qids:
                bodies[r["question_id"]] = r["body"]

    # Load exact historical Stage 16 D_v2_dedup M1 responses
    s16_base: dict[str, dict[str, Any]] = {}
    for p in sorted(S16_DIR.rglob("*.jsonl")):
        for line in p.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            obj = json.loads(line)
            if obj.get("arm_id") == "D_v2_dedup" or "D_v2_dedup" in str(obj.get("arm") or ""):
                s16_base[obj["question_id"]] = obj

    for it in items:
        qid = it["question_id"]
        assert digest(bodies[qid]) == it["baseline_sha256"], f"{qid} body sha mismatch"
        assert qid in s16_base and s16_base[qid].get("request_sha256") == it["baseline_sha256"], (
            f"{qid} historical response hash mismatch"
        )

    # Load existing Gate 1 checkpoint if resuming
    resp_jsonl = OUT_DIR / "CONTRACT_V2_RESPONSES.jsonl"
    done_c2: dict[str, dict[str, Any]] = {}
    if resp_jsonl.exists():
        for line in resp_jsonl.read_text(encoding="utf-8").splitlines():
            if line.strip():
                obj = json.loads(line)
                done_c2[obj["question_id"]] = obj

    ledger = Stage15BudgetLedger(path=OUT_DIR / "BUDGET_LEDGER.json", hard_cap=HARD_CAP_USD)
    api_key = _load_openrouter_key()
    pricing = _load_model_pricing(MODEL_ID)
    c2_cfg = AnswerContractV2Config(**manifest["contract_v2_config"])

    with resp_jsonl.open("a", encoding="utf-8") as fh:
        for it in items:
            qid = it["question_id"]
            if qid in done_c2:
                continue
            q = train[qid]
            c2_body, c2_meta = apply_answer_contract_v2(bodies[qid], c2_cfg)
            assert digest(c2_body) == it["contract_v2_sha256"], f"{qid} contract_v2 sha mismatch"
            req_body = build_arm_request_body(
                c2_body,
                model_id=MODEL_ID,
                reasoning_enabled=True,
                reasoning_effort="medium",
                max_tokens=8192,
                temperature=0.0,
            )
            wire = json.dumps(req_body, ensure_ascii=False).encode("utf-8")
            res_usd = conservative_reservation_usd(len(wire), 8192, pricing)
            eno = ledger.reserve(
                arm_id="D_v2_dedup_contract_v2",
                cohort="stage17_gate1_dev24",
                question_id=qid,
                model_id=MODEL_ID,
                request_sha256=it["contract_v2_sha256"],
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
                    "X-Title": "WattBot2026-Stage17-Gate1-ContractV2",
                },
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=180) as resp:
                    raw_bytes = resp.read()
                elapsed = round(time.perf_counter() - t0, 2)
            except urllib.error.HTTPError as e:
                err_b = e.read().decode("utf-8", errors="replace")[:400]
                st = "cancelled" if e.code in (400, 404, 422) else "uncertain"
                ledger.settle(eno, status=st, meta={"http_status": e.code, "error": err_b})
                raise
            except Exception as e:
                ledger.settle(eno, status="uncertain", meta={"error": repr(e)})
                raise

            data = json.loads(raw_bytes.decode("utf-8"))
            ch = (data.get("choices") or [{}])[0]
            content = (ch.get("message") or {}).get("content") or ""
            usage = data.get("usage") or {}
            pt = int(usage.get("prompt_tokens") or 0)
            ct = int(usage.get("completion_tokens") or 0)
            rt = int((usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0)
            actual = (
                Decimal(str(usage["cost"])).quantize(Decimal("0.000000001"))
                if usage.get("cost") is not None
                else (
                    Decimal(pt) * pricing["prompt_per_token"]
                    + Decimal(ct) * pricing["completion_per_token"]
                ).quantize(Decimal("0.000000001"))
            )
            ledger.settle(
                eno,
                status="completed",
                actual_cost_usd=actual,
                meta={"prompt_tokens": pt, "completion_tokens": ct, "reasoning_tokens": rt, "latency_s": elapsed},
            )
            try:
                parsed = parse_native_answer(content, q["question"], q["answer_unit"], deterministic_v2=True)
            except ModelResponseError as pe:
                parsed = {
                    "answer": "is_blank", "answer_value": "is_blank", "answer_unit": q["answer_unit"],
                    "ref_id": "is_blank", "ref_url": "is_blank", "supporting_materials": "is_blank",
                    "explanation": f"Parse error: {pe}",
                }
            vis_refs = extract_visible_ref_ids(req_body)
            grounded, cit_audit = validate_and_ground_citations(parsed, visible_refs=vis_refs, metadata_index=meta_idx)
            rec = {
                "question_id": qid,
                "bucket": it["bucket"],
                "request_sha256": it["contract_v2_sha256"],
                "prompt_tokens": pt,
                "completion_tokens": ct,
                "reasoning_tokens": rt,
                "actual_cost_usd": f"{actual:.9f}",
                "latency_seconds": elapsed,
                "raw_content": content,
                "prediction": grounded,
                "citation_audit": cit_audit,
            }
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            done_c2[qid] = rec
            print(
                f"[{len(done_c2):2d}/24] {qid} ({it['bucket']}): val={grounded['answer_value']} ref={grounded['ref_id']} cost=${actual:.6f} ({elapsed}s)",
                flush=True,
            )

    # Paired official Score.py scoring (apply identical citation grounding to historical baseline too)
    base_preds: dict[str, dict[str, Any]] = {}
    c2_preds: dict[str, dict[str, Any]] = {}
    for it in items:
        qid = it["question_id"]
        q = train[qid]
        vis_refs = extract_visible_ref_ids(bodies[qid])
        b_raw_pred = s16_base[qid].get("prediction") or parse_native_answer(
            s16_base[qid].get("raw_content") or "", q["question"], q["answer_unit"], deterministic_v2=True
        )
        b_pred, _ = validate_and_ground_citations(b_raw_pred, visible_refs=vis_refs, metadata_index=meta_idx)
        base_preds[qid] = b_pred
        c2_preds[qid] = done_c2[qid]["prediction"]

    agg_base, base_per_row = _score_arm_official(base_preds, qids, train)
    agg_c2, c2_per_row = _score_arm_official(c2_preds, qids, train)
    per_q_rows = []
    for it in items:
        qid = it["question_id"]
        q = train[qid]
        sb = base_per_row[qid]
        sc = c2_per_row[qid]
        per_q_rows.append({
            "question_id": qid,
            "bucket": it["bucket"],
            "gold_val": q["answer_value"],
            "gold_ref": q["ref_id"],
            "base_val": sb["pred_val"],
            "c2_val": sc["pred_val"],
            "base_val_ok": sb["val_ok"],
            "c2_val_ok": sc["val_ok"],
            "base_ref": sb["pred_ref"],
            "c2_ref": sc["pred_ref"],
            "base_cit_f1": round(sb["cit_f1"], 4),
            "c2_cit_f1": round(sc["cit_f1"], 4),
            "delta_val": sc["val_ok"] - sb["val_ok"],
            "delta_cit_f1": round(sc["cit_f1"] - sb["cit_f1"], 4),
            "prompt_tokens": done_c2[qid]["prompt_tokens"],
            "completion_tokens": done_c2[qid]["completion_tokens"],
            "reasoning_tokens": done_c2[qid]["reasoning_tokens"],
            "cost_usd": done_c2[qid]["actual_cost_usd"],
        })
    summary = {
        "schema": "wattbot-stage17-gate1-paired-summary-v1",
        "total_questions": len(items),
        "baseline_D_v2_dedup": agg_base,
        "treatment_D_v2_dedup_contract_v2": agg_c2,
        "deltas": {
            "official_weighted": round(agg_c2["official_weighted"] - agg_base["official_weighted"], 6),
            "answer_accuracy": round(agg_c2["answer_accuracy"] - agg_base["answer_accuracy"], 6),
            "citation_precision": round(agg_c2["citation_precision"] - agg_base["citation_precision"], 6),
            "citation_recall": round(agg_c2["citation_recall"] - agg_base["citation_recall"], 6),
            "citation_f1": round(agg_c2["citation_f1"] - agg_base["citation_f1"], 6),
        },
        "tokens_and_cost": {
            "total_prompt_tokens": sum(done_c2[q]["prompt_tokens"] for q in qids),
            "total_completion_tokens": sum(done_c2[q]["completion_tokens"] for q in qids),
            "total_reasoning_tokens": sum(done_c2[q]["reasoning_tokens"] for q in qids),
            "total_actual_cost_usd": f"{sum(Decimal(done_c2[q]['actual_cost_usd']) for q in qids):.6f}",
            "budget_ledger": ledger.summary(),
        },
        "per_question": per_q_rows,
    }
    (OUT_DIR / "GATE1_PAIRED_SUMMARY.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    with (OUT_DIR / "GATE1_PER_QUESTION.csv").open("w", encoding="utf-8", newline="") as cfh:
        w = csv.DictWriter(cfh, fieldnames=list(per_q_rows[0].keys()))
        w.writeheader()
        w.writerows(per_q_rows)
    print("\n=== GATE 1 SUMMARY ===")
    print(json.dumps({k: v for k, v in summary.items() if k != "per_question"}, indent=2))


if __name__ == "__main__":
    main()
