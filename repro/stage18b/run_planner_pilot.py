"""Stage 18B.1 — Bounded Planner-Only Pilot Runner (max 20 requests, hard cap $0.011, zero retries).

Never invokes M1 answer generation, RAFR, or vision models. Never reuses historical P0 planner caches
for P1/P2 requests. All requests are reserved and settled through ``Stage15BudgetLedger``.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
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
    Stage15BudgetLedger,
    _load_model_pricing,
    _load_openrouter_key,
    conservative_reservation_usd,
)
from repro.stage18b.planner_controls import (  # noqa: E402
    PLANNER_PRESETS,
    build_planner_request,
    run_planner,
)
from wattbot.common import digest  # noqa: E402

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL_ID = "deepseek/deepseek-v4.1-flash-1017"
HARD_CAP_USD = Decimal("0.011")
MAX_REQUESTS = 20

COHORT: list[tuple[str, str]] = [
    # Group A — Verified token-budget-related targets
    ("q451", "group_a_token_budget_target"),
    ("q057", "group_a_token_budget_target"),
    ("q138", "group_a_token_budget_target"),
    # Group B — Historical sub-budget unresolved fallbacks
    ("q149", "group_b_sub256_unresolved_fallback"),
    ("q156", "group_b_sub256_unresolved_fallback"),
    ("q515", "group_b_sub256_unresolved_fallback"),
    # Group C — Historical successful planner controls
    ("q008", "group_c_successful_control"),
    ("q015", "group_c_successful_control"),
    ("q025", "group_c_successful_control"),
    # Group D — Retrieval-depth diagnostic (distinct from primary R2 targets)
    ("q009", "group_d_retrieval_depth_diagnostic"),
]


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_questions() -> dict[str, dict[str, str]]:
    with (ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig") as fh:
        return {r["id"]: r for r in csv.DictReader(fh)}


def _load_historical_p0() -> dict[str, dict[str, Any]]:
    p = ROOT / "outputs/research/stage18b_20261127/STAGE18B_PLANNER_RECEIPTS.csv"
    plan_p = ROOT / "outputs/research/stage17_finalization/stage17_20261126/gate3_ind_val_60q/planner_cache_validate.jsonl"
    plans = {json.loads(l)["question_id"]: json.loads(l)["planner_queries"] for l in plan_p.read_text(encoding="utf-8").splitlines() if l.strip()}
    out: dict[str, dict[str, Any]] = {}
    with p.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            qid = r["question_id"]
            out[qid] = {**r, "planner_queries": plans[qid]}
    return out


def prepare_manifest(out_dir: Path) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    qs = _load_questions()
    hist = _load_historical_p0()
    pricing = _load_model_pricing(MODEL_ID)

    # Verify distinct effective config hashes across P0, P1, P2
    cfg_hashes = {name: PLANNER_PRESETS[name].config_sha256() for name in ("P0", "P1", "P2")}
    assert len(set(cfg_hashes.values())) == 3, f"Planner config hashes collided: {cfg_hashes}"

    requests: list[dict[str, Any]] = []
    tot_res = {"P1": Decimal(0), "P2": Decimal(0)}
    tot_exp_upper = {"P1": Decimal(0), "P2": Decimal(0)}
    p0_ref: dict[str, Any] = {}

    for qid, group in COHORT:
        q_text = qs[qid]["question"]
        h0 = hist[qid]
        p0_body = build_planner_request(MODEL_ID, q_text, PLANNER_PRESETS["P0"])
        p0_sha = digest(p0_body)
        assert p0_sha == h0["request_sha256"], f"P0 request_sha256 mismatch for {qid}"
        p0_ref[qid] = {
            "group": group,
            "classification": h0["classification"],
            "query_count": int(h0["query_count"]),
            "prompt_tokens": int(h0["prompt_tokens"]),
            "completion_tokens": int(h0["completion_tokens"]),
            "actual_cost_usd": h0["actual_cost_usd"],
            "request_sha256": p0_sha,
            "queries": h0["planner_queries"],
        }

        per_q_shas = {"P0": p0_sha}
        for name in ("P1", "P2"):
            pcfg = PLANNER_PRESETS[name]
            body = build_planner_request(MODEL_ID, q_text, pcfg)
            assert body.get("reasoning") == {"enabled": False}, f"{name} missing explicit reasoning disabled"
            assert body.get("max_tokens") == pcfg.max_tokens
            req_sha = digest(body)
            per_q_shas[name] = req_sha
            wire_bytes = len(json.dumps(body, ensure_ascii=False).encode("utf-8"))
            res_usd = conservative_reservation_usd(wire_bytes, pcfg.max_tokens, pricing)
            exp_upper = (
                Decimal(h0["prompt_tokens"]) * pricing["prompt_per_token"]
                + Decimal(pcfg.max_tokens) * pricing["completion_per_token"]
            ).quantize(Decimal("0.000000001"))
            tot_res[name] += res_usd
            tot_exp_upper[name] += exp_upper
            requests.append({
                "index": len(requests) + 1,
                "question_id": qid,
                "group": group,
                "planner_config_name": name,
                "planner_config_sha256": pcfg.config_sha256(),
                "cache_key": f"{qid}::{name}::{pcfg.config_sha256()[:12]}::{req_sha[:12]}",
                "request_sha256": req_sha,
                "wire_bytes": wire_bytes,
                "max_tokens": pcfg.max_tokens,
                "reasoning": body["reasoning"],
                "conservative_reservation_usd": str(res_usd),
                "upper_bound_expected_usd_full_max_tokens": str(exp_upper),
                "request_body": body,
            })
        assert len(set(per_q_shas.values())) == 3, f"P0/P1/P2 request hashes collided for {qid}: {per_q_shas}"

    total_res = tot_res["P1"] + tot_res["P2"]
    assert len(requests) <= MAX_REQUESTS, f"Too many requests: {len(requests)}"
    assert total_res <= HARD_CAP_USD, f"Reservation {total_res} exceeds hard cap {HARD_CAP_USD}"

    manifest = {
        "schema": "wattbot-stage18b1-planner-pilot-manifest-v1",
        "created_utc": _utc_now(),
        "status": "FROZEN_READY_FOR_DISPATCH",
        "authorized_hard_cap_usd": str(HARD_CAP_USD),
        "max_requests": MAX_REQUESTS,
        "request_count": len(requests),
        "model_id": MODEL_ID,
        "provider_endpoint": OPENROUTER_URL,
        "provider_supports_reasoning_param": True,
        "force_fresh_generation": True,
        "historical_p0_cache_reused_for_p1_p2": False,
        "automatic_retries": 0,
        "m1_requests": 0,
        "vision_requests": 0,
        "planner_config_hashes": cfg_hashes,
        "planner_configs": {name: PLANNER_PRESETS[name].to_dict() for name in ("P0", "P1", "P2")},
        "cohort": [{"question_id": q, "group": g} for q, g in COHORT],
        "historical_p0_reference": p0_ref,
        "pricing_per_token": {
            "prompt": str(pricing["prompt_per_token"]),
            "completion": str(pricing["completion_per_token"]),
        },
        "conservative_reservation_usd": {
            "P1": str(tot_res["P1"]),
            "P2": str(tot_res["P2"]),
            "total": str(total_res),
            "within_hard_cap": total_res <= HARD_CAP_USD,
        },
        "upper_bound_expected_usd_full_max_tokens": {
            "P1": str(tot_exp_upper["P1"]),
            "P2": str(tot_exp_upper["P2"]),
            "total": str(tot_exp_upper["P1"] + tot_exp_upper["P2"]),
        },
        "requests": requests,
    }
    manifest_path = out_dir / "STAGE18B1_PILOT_MANIFEST.json"
    raw = json.dumps(manifest, indent=2, ensure_ascii=False)
    manifest_path.write_text(raw, encoding="utf-8")
    manifest_sha = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    print(f"FROZEN {manifest_path} sha256={manifest_sha} requests={len(requests)} reservation=${total_res} cap=${HARD_CAP_USD}")
    return manifest


def dispatch_pilot(out_dir: Path) -> None:
    manifest_path = out_dir / "STAGE18B1_PILOT_MANIFEST.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Frozen manifest not found: {manifest_path}")
    raw_manifest = manifest_path.read_text(encoding="utf-8")
    manifest_sha = hashlib.sha256(raw_manifest.encode("utf-8")).hexdigest()
    manifest = json.loads(raw_manifest)

    total_res = Decimal(manifest["conservative_reservation_usd"]["total"])
    if total_res > HARD_CAP_USD:
        raise RuntimeError(f"Total conservative reservation ${total_res} exceeds hard cap ${HARD_CAP_USD}")
    if len(manifest["requests"]) > MAX_REQUESTS:
        raise RuntimeError(f"Request count {len(manifest['requests'])} exceeds max {MAX_REQUESTS}")

    api_key = _load_openrouter_key()
    pricing = _load_model_pricing(MODEL_ID)
    ledger = Stage15BudgetLedger(path=out_dir / "STAGE18B1_BUDGET_LEDGER.json", hard_cap=HARD_CAP_USD)
    receipts_path = out_dir / "STAGE18B1_PLANNER_RECEIPTS.jsonl"

    # Resume safety: skip any (question_id, planner_config_name, request_sha256) already recorded
    done_keys: set[tuple[str, str, str]] = set()
    if receipts_path.exists():
        for line in receipts_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                done_keys.add((r["question_id"], r["planner_config"]["name"], r["request"]["request_sha256"]))

    dispatched = 0
    total_actual = Decimal(0)
    with receipts_path.open("a", encoding="utf-8") as rfh:
        for req_spec in manifest["requests"]:
            qid = req_spec["question_id"]
            cfg_name = req_spec["planner_config_name"]
            req_sha = req_spec["request_sha256"]
            if (qid, cfg_name, req_sha) in done_keys:
                continue

            pcfg = PLANNER_PRESETS[cfg_name]
            q_text = req_spec["request_body"]["messages"][1]["content"]
            wire_bytes = int(req_spec["wire_bytes"])
            res_usd = Decimal(req_spec["conservative_reservation_usd"])

            eno = ledger.reserve(
                arm_id=f"stage18b1_planner_{cfg_name}",
                cohort="stage18b1_pilot_10q",
                question_id=qid,
                model_id=MODEL_ID,
                request_sha256=req_sha,
                wire_bytes=wire_bytes,
                max_tokens=pcfg.max_tokens,
                reserved_usd=res_usd,
            )

            settled_on_error = {"flag": False}

            def _send(body: dict[str, Any]) -> tuple[int | None, str]:
                assert digest(body) == req_sha, "Rebuilt request_sha256 diverged from frozen manifest"
                data_b = json.dumps(body, ensure_ascii=False).encode("utf-8")
                req = urllib.request.Request(
                    OPENROUTER_URL,
                    data=data_b,
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                        "HTTP-Referer": "https://wattbot2026.local",
                        "X-Title": f"WattBot2026-Stage18B1-Planner-{cfg_name}",
                    },
                    method="POST",
                )
                try:
                    with urllib.request.urlopen(req, timeout=90) as resp:
                        raw_b = resp.read()
                        status = getattr(resp, "status", 200)
                except urllib.error.HTTPError as e:
                    err_b = e.read().decode("utf-8", errors="replace")[:400]
                    st = "cancelled" if e.code in (400, 404, 422) else "uncertain"
                    ledger.settle(eno, status=st, meta={"http_status": e.code, "error": err_b})
                    settled_on_error["flag"] = True
                    raise
                except Exception as e:
                    ledger.settle(eno, status="uncertain", meta={"error": repr(e)})
                    settled_on_error["flag"] = True
                    raise
                return status, raw_b.decode("utf-8")

            receipt = run_planner(qid=qid, question=q_text, model_id=MODEL_ID, cfg=pcfg, send=_send)
            receipt["group"] = req_spec["group"]
            receipt["cache_key"] = req_spec["cache_key"]
            receipt["manifest_sha256"] = manifest_sha
            receipt["ledger_entry_number"] = eno
            receipt["reserved_usd"] = str(res_usd)
            receipt["dispatched_utc"] = _utc_now()

            if not settled_on_error["flag"]:
                usage = receipt.get("usage") or {}
                pt = int(usage.get("prompt_tokens") or 0)
                ct = int(usage.get("completion_tokens") or 0)
                rt = usage.get("reasoning_tokens")
                actual = (
                    Decimal(str(usage["cost"])).quantize(Decimal("0.000000001"))
                    if usage.get("cost") is not None
                    else (Decimal(pt) * pricing["prompt_per_token"] + Decimal(ct) * pricing["completion_per_token"]).quantize(Decimal("0.000000001"))
                )
                ledger.settle(
                    eno,
                    status="completed",
                    actual_cost_usd=actual,
                    meta={
                        "prompt_tokens": pt,
                        "completion_tokens": ct,
                        "reasoning_tokens": rt,
                        "finish_reason": receipt.get("finish_reason"),
                        "planner_status": receipt.get("planner_status"),
                        "latency_seconds": receipt.get("latency_seconds"),
                    },
                )
                receipt["actual_cost_usd"] = f"{actual:.9f}"
                total_actual += actual
            else:
                receipt["actual_cost_usd"] = None

            rfh.write(json.dumps(receipt, ensure_ascii=False) + "\n")
            rfh.flush()
            dispatched += 1
            print(
                f"[{dispatched:02d}/{len(manifest['requests'])}] {qid} {cfg_name} "
                f"status={receipt['planner_status']} finish={receipt.get('finish_reason')} "
                f"ct={(receipt.get('usage') or {}).get('completion_tokens')} "
                f"rt={(receipt.get('usage') or {}).get('reasoning_tokens')} "
                f"cost=${receipt.get('actual_cost_usd')} lat={receipt.get('latency_seconds')}s "
                f"qs={len(receipt.get('queries') or [])}"
            )

    # Summarize budget from all recorded receipts
    all_receipts = [json.loads(l) for l in receipts_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    by_cfg: dict[str, dict[str, Any]] = {}
    for name in ("P1", "P2"):
        sub = [r for r in all_receipts if r["planner_config"]["name"] == name]
        costs = [Decimal(r["actual_cost_usd"]) for r in sub if r.get("actual_cost_usd") is not None]
        lats = [float(r["latency_seconds"]) for r in sub if r.get("latency_seconds") is not None]
        by_cfg[name] = {
            "requests": len(sub),
            "success_count": sum(1 for r in sub if r["planner_status"] == "success"),
            "fallback_count": sum(1 for r in sub if r["fallback_used"]),
            "actual_spend_usd": f"{sum(costs, Decimal(0)):.9f}",
            "reserved_usd": manifest["conservative_reservation_usd"][name],
            "total_prompt_tokens": sum(int((r.get("usage") or {}).get("prompt_tokens") or 0) for r in sub),
            "total_completion_tokens": sum(int((r.get("usage") or {}).get("completion_tokens") or 0) for r in sub),
            "total_reasoning_tokens": sum(int((r.get("usage") or {}).get("reasoning_tokens") or 0) for r in sub),
            "mean_latency_seconds": round(sum(lats) / len(lats), 3) if lats else None,
        }
    total_spend = sum((Decimal(r["actual_cost_usd"]) for r in all_receipts if r.get("actual_cost_usd") is not None), Decimal(0))
    budget_report = {
        "schema": "wattbot-stage18b1-budget-report-v1",
        "created_utc": _utc_now(),
        "manifest_sha256": manifest_sha,
        "authorized_hard_cap_usd": str(HARD_CAP_USD),
        "dispatched_new_requests": dispatched,
        "total_recorded_requests": len(all_receipts),
        "m1_requests": 0,
        "vision_requests": 0,
        "retries": 0,
        "total_actual_spend_usd": f"{total_spend:.9f}",
        "remaining_budget_usd": f"{(HARD_CAP_USD - total_spend):.9f}",
        "within_hard_cap": total_spend <= HARD_CAP_USD,
        "by_config": by_cfg,
        "ledger_summary": ledger.summary(),
    }
    (out_dir / "STAGE18B1_BUDGET_REPORT.json").write_text(json.dumps(budget_report, indent=2), encoding="utf-8")
    print(f"DONE dispatched={dispatched} total_spend=${total_spend:.9f} cap=${HARD_CAP_USD}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Stage 18B.1 Bounded Planner-Only Pilot Runner")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--prepare-only", action="store_true")
    ap.add_argument("--dispatch", action="store_true")
    args = ap.parse_args()
    out_dir = Path(args.out_dir)
    if args.prepare_only:
        prepare_manifest(out_dir)
    elif args.dispatch:
        dispatch_pilot(out_dir)
    else:
        ap.error("Specify --prepare-only or --dispatch")


if __name__ == "__main__":
    main()
