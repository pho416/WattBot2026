"""Dispatch Revised Oracle Diagnostic Experiment ($0.05 Sequential Hard Cap).

- Sequential settlement via Stage15BudgetLedger(hard_cap=$0.05), 0 retries, 0 planner/vision calls.
- Same M1 model (deepseek/deepseek-v4.1-flash-1017), Wafer routing, D1 serializer, exact Score.py.
- Compares O0_hist (completed 60q B5+RAFR) vs O0_fresh vs O1 vs O2 vs O3 per question.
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
OUT_DIR = ROOT / "outputs/research/post_stage18_b5_rafr_20261127"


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

    budget_doc = json.loads((OUT_DIR / "B5_RAFR_DIAGNOSTIC_BUDGET.json").read_text(encoding="utf-8"))
    assert budget_doc["fits_sequential_hard_cap_no_cache"], "Manifest does not fit sequential hard cap!"

    built_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    with gzip.open(OUT_DIR / "built_oracle_diagnostic_requests.jsonl.gz", "rt", encoding="utf-8") as gz:
        for l in gz:
            if l.strip():
                r = json.loads(l)
                built_by_key[(r["question_id"], r["condition"])] = r

    resp_path = OUT_DIR / "ORACLE_DIAGNOSTIC_RESPONSES.jsonl"
    done_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    if resp_path.exists():
        for l in resp_path.read_text(encoding="utf-8").splitlines():
            if l.strip():
                r = json.loads(l)
                done_by_key[(r["question_id"], r["condition"])] = r

    api_key = _load_openrouter_key()
    pricing = _load_model_pricing(MODEL_ID)
    ledger = Stage15BudgetLedger(path=OUT_DIR / "ORACLE_DIAGNOSTIC_BUDGET_LEDGER.json", hard_cap=hard_cap)

    specs = list(budget_doc["requests"])
    total_n = len(specs)
    dispatched = 0

    with resp_path.open("a", encoding="utf-8") as rfh:
        for spec in specs:
            key = (spec["question_id"], spec["condition"])
            if key in done_by_key:
                continue
            rec = built_by_key[key]
            sha = rec["request_sha256"]
            assert digest(rec["final_request"]) == sha
            wire = json.dumps(rec["final_request"], ensure_ascii=False).encode("utf-8")
            res_usd = conservative_reservation_usd(len(wire), 8192, pricing)
            eno = ledger.reserve(
                arm_id=f"post18_oracle_{spec['condition']}",
                cohort="post18_oracle_diagnostic",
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
                    "X-Title": f"WattBot2026-Post18-Oracle-{spec['condition']}",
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
                "question_id": spec["question_id"],
                "role": spec["role"],
                "condition": spec["condition"],
                "request_sha256": sha,
                "provider": provider,
                "finish_reason": ch.get("finish_reason"),
                "prompt_tokens": pt, "completion_tokens": ct, "reasoning_tokens": rt,
                "actual_cost_usd": f"{actual:.9f}",
                "latency_seconds": elapsed,
                "raw_content": content,
            }
            done_by_key[key] = out_rec
            rfh.write(json.dumps(out_rec, ensure_ascii=False) + "\n")
            rfh.flush()
            dispatched += 1
            ls = ledger.summary()
            print(f"[{dispatched:02d}/{total_n}] {spec['question_id']} {spec['condition']:8s} prov={provider} cost=${actual:.6f} cum=${ls['confirmed_spend_usd']} lat={elapsed}s", flush=True)

    # Exact Score.py evaluation
    sc = _load_score()
    train = {r["id"]: r for r in csv.DictReader((ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig"))}
    meta_idx = load_metadata_index(METADATA_CSV)
    ref_rx = re.compile(r"\[ref_id=([A-Za-z0-9_.-]+)\]")
    hist_60 = {r["question_id"]: r for r in csv.DictReader((ROOT / "outputs/research/stage18_60q_rafr_confirmation_20261127/STAGE18_60Q_RAFR_PAIRED_MATRIX.csv").open())}

    rows = []
    for spec in specs:
        qid, cond = spec["question_id"], spec["condition"]
        g = train[qid]
        rr = done_by_key[(qid, cond)]
        vis = set(ref_rx.findall(built_by_key[(qid, cond)]["final_request"]["messages"][1]["content"]))
        try:
            p = parse_native_answer(rr["raw_content"], g["question"], g["answer_unit"], deterministic_v2=True)
        except ModelResponseError:
            p = {"answer": "is_blank", "answer_value": "is_blank", "answer_unit": g["answer_unit"], "ref_id": "is_blank", "ref_url": "is_blank", "supporting_materials": "is_blank", "explanation": ""}
        p, _ = validate_and_ground_citations(p, visible_refs=vis, metadata_index=meta_idx)
        bits = sc.row_bits(g, {**p, "answer_unit": g["answer_unit"]})
        pr, rc, f1 = sc.ref_prf(g["ref_id"], p["ref_id"])
        w = round(0.75 * float(bits["val"]) + 0.20 * float(bits["ref"]) + 0.05 * float(bits["na"]), 4)
        rows.append({
            "question_id": qid, "role": spec["role"], "condition": cond,
            "hist_O0_score": hist_60[qid]["B5_RAFR_score"],
            "score": w, "val_exact": bool(bits["val"]), "cit_f1": round(float(f1), 4),
            "gold_val": g["answer_value"], "pred_val": p["answer_value"],
            "gold_ref": g["ref_id"], "pred_ref": p["ref_id"],
            "provider": rr["provider"], "cost_usd": rr["actual_cost_usd"], "lat_s": rr["latency_seconds"],
        })

    with (OUT_DIR / "ORACLE_DIAGNOSTIC_RESULTS.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

    print("\n=== PER-QUESTION ORACLE DIAGNOSTIC RESULTS ===")
    for r in rows:
        print(f"  {r['question_id']} {r['condition']:8s} | histO0={r['hist_O0_score']} -> score={r['score']:.4f} val={str(r['val_exact']):5s} f1={r['cit_f1']:.4f} | pred={str(r['pred_val'])[:32]:32s} (gold={str(r['gold_val'])[:24]}) | ref={r['pred_ref']}")
    print("\nLedger:", json.dumps(ledger.summary(), indent=2))


if __name__ == "__main__":
    main()
