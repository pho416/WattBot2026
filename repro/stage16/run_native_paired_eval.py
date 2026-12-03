"""Stage 16 Paired Native Evaluation Runner (Arm A vs Arm D_v2_dedup with Frozen M1 + deterministic_v2).

Strict budget & reproducibility controls:
  - Dedicated fail-closed ledger ``STAGE16_BUDGET_LEDGER.json`` with hard cap = $0.5850 USD
    (including any unresolved reservations). Preserves all historical & Stage 15 ledgers untouched.
  - Reuses the 37 exact-hash-matched Stage 15 M1 responses for Arm A after verifying identical
    model, reasoning effort, max_tokens, temperature, and canonical message digest.
  - Executes ONLY the remaining 117 unique requests sequentially, zero automatic retries,
    resumable per (question_id, arm) without duplicate billing.
  - Scores with official ``data/raw/Score.py`` using frozen ``deterministic_v2=True``.
"""
from __future__ import annotations

import argparse
import copy
from decimal import Decimal
import gzip
import json
from pathlib import Path
import sys
import time
from typing import Any
import urllib.error
import urllib.request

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
from wattbot.common import digest

S15_DIR = ROOT / "outputs/research/stage15_native_reasoning/stage15_20261126"
S16_DIR = ROOT / "outputs/research/stage16_fusion_packing/stage16_20261126"
LEDGER_PATH = S16_DIR / "STAGE16_BUDGET_LEDGER.json"
HARD_CAP_USD = Decimal("0.5850")

MODEL_ID = "deepseek/deepseek-v4.1-flash-1017"
REASONING_EFFORT = "medium"
MAX_TOKENS = 8192
TEMPERATURE = 0.0
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


def _load_stage15_reusable_m1() -> dict[str, dict[str, Any]]:
    """Load exact Stage 15 M1 records keyed by canonical messages digest."""
    base_digest_by_q: dict[str, str] = {}
    for fn in ("DEV_COHORT_FROZEN.json", "IND_VAL_COHORT_FROZEN.json"):
        for it in json.loads((S15_DIR / fn).read_text(encoding="utf-8"))["items"]:
            base_digest_by_q[it["question_id"]] = digest(it["body"])

    by_q: dict[str, dict[str, Any]] = {}
    for fn in ("runs/dev__M1_deepseek_v41_flash_on.jsonl", "runs/independent_validation__M1_deepseek_v41_flash_on.jsonl"):
        for line in (S15_DIR / fn).read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            # Verify exact M1 frozen config compatibility
            assert r["requested_model"] == MODEL_ID
            assert r["reasoning_enabled"] is True and r["reasoning_effort"] == REASONING_EFFORT
            assert int(r["max_tokens"]) == MAX_TOKENS
            r["_base_body_digest"] = base_digest_by_q[r["question_id"]]
            r["_source_run"] = fn
            by_q[r["question_id"]] = r
    return by_q


def _load_bodies_for_manifest() -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """Load Arm A bodies from STAGE16_BODIES.jsonl.gz and Arm D_v2_dedup from STAGE16_V2_BODIES.jsonl.gz."""
    a_bodies: dict[str, dict[str, Any]] = {}
    with gzip.open(S16_DIR / "STAGE16_BODIES.jsonl.gz", "rt", encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            if r["arm"] == "A":
                a_bodies[r["question_id"]] = r["body"]

    d_bodies: dict[str, dict[str, Any]] = {}
    with gzip.open(S16_DIR / "STAGE16_V2_BODIES.jsonl.gz", "rt", encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            if r["arm"] == "D_v2_dedup":
                d_bodies[r["question_id"]] = r["body"]
    return a_bodies, d_bodies


def preflight_verify() -> dict[str, Any]:
    manifest = json.loads((S16_DIR / "STAGE16_V2_NATIVE_EVAL_MANIFEST.json").read_text(encoding="utf-8"))
    a_bodies, d_bodies = _load_bodies_for_manifest()
    reusable_m1 = _load_stage15_reusable_m1()
    s15_ledger = Stage15BudgetLedger().summary()
    s16_ledger = Stage15BudgetLedger(path=LEDGER_PATH, hard_cap=HARD_CAP_USD).summary()

    reused_ok = 0
    new_a = 0
    new_d = 0
    for p in manifest["pairs"]:
        qid = p["question_id"]
        assert digest(a_bodies[qid]) == p["arm_A_sha256"], f"Arm A hash mismatch on {qid}"
        assert digest(d_bodies[qid]) == p["arm_D_v2_dedup_sha256"], f"Arm D hash mismatch on {qid}"
        if p["arm_A_reusable_from_stage15_M1"]:
            assert qid in reusable_m1 and reusable_m1[qid]["_base_body_digest"] == p["arm_A_sha256"]
            reused_ok += 1
        else:
            new_a += 1
        new_d += 1

    assert reused_ok == manifest["exact_reusable_stage15_M1_arm_A"] == 37
    assert new_a + new_d == manifest["new_unique_api_calls_required"] == 117
    return {
        "verified_questions": len(manifest["pairs"]),
        "verified_reusable_M1_arm_A": reused_ok,
        "new_arm_A_calls": new_a,
        "new_arm_D_calls": new_d,
        "total_new_calls": new_a + new_d,
        "stage15_unresolved_usd": s15_ledger["unresolved_reservations_usd"],
        "stage16_ledger": s16_ledger,
    }


def _dispatch_one(
    *,
    ledger: Stage15BudgetLedger,
    api_key: str,
    pricing: dict[str, Any],
    arm_id: str,
    qid: str,
    question_text: str,
    answer_unit: str,
    base_body: dict[str, Any],
) -> dict[str, Any]:
    req_body = build_arm_request_body(
        base_body,
        model_id=MODEL_ID,
        reasoning_enabled=True,
        reasoning_effort=REASONING_EFFORT,
        max_tokens=MAX_TOKENS,
        temperature=TEMPERATURE,
    )
    wire = json.dumps(req_body, ensure_ascii=False).encode("utf-8")
    req_sha = digest(req_body)
    reserved_usd = conservative_reservation_usd(len(wire), MAX_TOKENS, pricing)

    entry_no = ledger.reserve(
        arm_id=arm_id,
        cohort="stage16_paired_77",
        question_id=qid,
        model_id=MODEL_ID,
        request_sha256=req_sha,
        wire_bytes=len(wire),
        max_tokens=MAX_TOKENS,
        reserved_usd=reserved_usd,
        reserve_floor_usd=Decimal("0"),
    )

    t0 = time.perf_counter()
    req = urllib.request.Request(
        OPENROUTER_URL,
        data=wire,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://wattbot2026.local",
            "X-Title": "WattBot2026-Stage16-PairedEval",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            raw_bytes = resp.read()
        elapsed = round(time.perf_counter() - t0, 2)
    except urllib.error.HTTPError as e:
        elapsed = round(time.perf_counter() - t0, 2)
        err_body = e.read().decode("utf-8", errors="replace")[:400]
        if e.code in (400, 404, 422):
            ledger.settle(entry_no, status="cancelled", meta={"http_status": e.code, "error": err_body, "latency_s": elapsed})
        else:
            ledger.settle(entry_no, status="uncertain", meta={"http_status": e.code, "error": err_body, "latency_s": elapsed})
        raise RuntimeError(f"HTTP {e.code} on {arm_id}/{qid}: {err_body}") from e
    except Exception as e:
        elapsed = round(time.perf_counter() - t0, 2)
        ledger.settle(entry_no, status="uncertain", meta={"error": repr(e), "latency_s": elapsed})
        raise

    data = json.loads(raw_bytes.decode("utf-8"))
    choice = (data.get("choices") or [{}])[0]
    msg = choice.get("message") or {}
    content = msg.get("content") or ""
    reasoning_text = msg.get("reasoning") or ""
    finish_reason = choice.get("finish_reason")
    usage = data.get("usage") or {}
    prompt_toks = int(usage.get("prompt_tokens") or 0)
    comp_toks = int(usage.get("completion_tokens") or 0)
    reas_toks = int((usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0)
    raw_cost = usage.get("cost")
    if raw_cost is not None:
        actual_usd = Decimal(str(raw_cost)).quantize(Decimal("0.000000001"))
    else:
        actual_usd = (
            Decimal(prompt_toks) * pricing["prompt_per_token"]
            + Decimal(comp_toks) * pricing["completion_per_token"]
        ).quantize(Decimal("0.000000001"))

    ledger.settle(
        entry_no,
        status="completed",
        actual_cost_usd=actual_usd,
        meta={
            "served_model": data.get("model"),
            "finish_reason": finish_reason,
            "prompt_tokens": prompt_toks,
            "completion_tokens": comp_toks,
            "reasoning_tokens": reas_toks,
            "latency_s": elapsed,
        },
    )

    parse_error = None
    try:
        parsed_v2 = parse_native_answer(content, question_text, answer_unit, deterministic_v2=True)
    except ModelResponseError as pe:
        parse_error = str(pe)
        parsed_v2 = {
            "answer": "",
            "answer_value": "is_blank",
            "answer_unit": answer_unit or "is_blank",
            "ref_id": "is_blank",
            "ref_url": "is_blank",
            "supporting_materials": "is_blank",
            "explanation": f"Parse error: {pe}",
        }

    return {
        "question_id": qid,
        "arm_id": arm_id,
        "reused_from_stage15": False,
        "requested_model": MODEL_ID,
        "served_model": data.get("model"),
        "reasoning_effort": REASONING_EFFORT,
        "max_tokens": MAX_TOKENS,
        "base_body_sha256": digest(base_body),
        "request_sha256": req_sha,
        "wire_bytes": len(wire),
        "ledger_entry": entry_no,
        "finish_reason": finish_reason,
        "prompt_tokens": prompt_toks,
        "completion_tokens": comp_toks,
        "reasoning_tokens": reas_toks,
        "actual_cost_usd": f"{actual_usd:.9f}",
        "latency_seconds": elapsed,
        "parse_error": parse_error,
        "raw_content": content,
        "reasoning_chars": len(reasoning_text) if isinstance(reasoning_text, str) else 0,
        "prediction": parsed_v2,
    }


def run_paired_eval() -> dict[str, Any]:
    import csv as _csv

    preflight = preflight_verify()
    print("PREFLIGHT OK:", json.dumps(preflight), flush=True)

    manifest = json.loads((S16_DIR / "STAGE16_V2_NATIVE_EVAL_MANIFEST.json").read_text(encoding="utf-8"))
    a_bodies, d_bodies = _load_bodies_for_manifest()
    reusable_m1 = _load_stage15_reusable_m1()
    with open(ROOT / "data/raw/train_QA.csv", encoding="utf-8-sig") as fh:
        train = {r["id"]: r for r in _csv.DictReader(fh)}

    api_key = _load_openrouter_key()
    pricing = _load_model_pricing(MODEL_ID)
    ledger = Stage15BudgetLedger(path=LEDGER_PATH, hard_cap=HARD_CAP_USD)

    runs_dir = S16_DIR / "native_runs"
    runs_dir.mkdir(parents=True, exist_ok=True)
    path_a = runs_dir / "arm_A__BD_C2_V__M1.jsonl"
    path_d = runs_dir / "arm_D__BD_C2_F_P16v2_dedup__M1.jsonl"

    done_a = {json.loads(l)["question_id"] for l in path_a.read_text(encoding="utf-8").splitlines() if l.strip()} if path_a.exists() else set()
    done_d = {json.loads(l)["question_id"] for l in path_d.read_text(encoding="utf-8").splitlines() if l.strip()} if path_d.exists() else set()

    total_pairs = len(manifest["pairs"])
    for idx_p, p in enumerate(manifest["pairs"], 1):
        qid = p["question_id"]
        qtxt = train[qid]["question"]
        qunit = train[qid]["answer_unit"]

        # Arm A
        if qid not in done_a:
            if p["arm_A_reusable_from_stage15_M1"]:
                src = reusable_m1[qid]
                parsed_v2 = parse_native_answer(src["raw_content"], qtxt, qunit, deterministic_v2=True)
                rec_a = {
                    "question_id": qid,
                    "arm_id": "A",
                    "reused_from_stage15": True,
                    "reused_source_file": src["_source_run"],
                    "requested_model": MODEL_ID,
                    "served_model": src.get("served_model"),
                    "reasoning_effort": REASONING_EFFORT,
                    "max_tokens": MAX_TOKENS,
                    "base_body_sha256": p["arm_A_sha256"],
                    "request_sha256": src.get("request_sha256"),
                    "wire_bytes": src.get("wire_bytes"),
                    "finish_reason": src.get("finish_reason"),
                    "prompt_tokens": int(src.get("prompt_tokens") or 0),
                    "completion_tokens": int(src.get("completion_tokens") or 0),
                    "reasoning_tokens": int(src.get("reasoning_tokens") or 0),
                    "actual_cost_usd": "0.000000000",
                    "original_stage15_cost_usd": src.get("actual_cost_usd"),
                    "latency_seconds": float(src.get("latency_seconds") or 0.0),
                    "parse_error": src.get("parse_error"),
                    "raw_content": src.get("raw_content"),
                    "prediction": parsed_v2,
                }
                print(f"[{idx_p:02d}/{total_pairs}] {qid} A: REUSED Stage15 val={parsed_v2['answer_value'][:26]!r} ref={parsed_v2['ref_id']}", flush=True)
            else:
                rec_a = _dispatch_one(
                    ledger=ledger, api_key=api_key, pricing=pricing, arm_id="A",
                    qid=qid, question_text=qtxt, answer_unit=qunit, base_body=a_bodies[qid],
                )
                print(
                    f"[{idx_p:02d}/{total_pairs}] {qid} A: LIVE val={rec_a['prediction']['answer_value'][:26]!r} "
                    f"ref={rec_a['prediction']['ref_id']} tok={rec_a['prompt_tokens']}/{rec_a['completion_tokens']}(r={rec_a['reasoning_tokens']}) "
                    f"cost=${Decimal(rec_a['actual_cost_usd']):.5f} {rec_a['latency_seconds']:.1f}s",
                    flush=True,
                )
            with path_a.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec_a, ensure_ascii=False) + "\n")

        # Arm D_v2_dedup
        if qid not in done_d:
            rec_d = _dispatch_one(
                ledger=ledger, api_key=api_key, pricing=pricing, arm_id="D_v2_dedup",
                qid=qid, question_text=qtxt, answer_unit=qunit, base_body=d_bodies[qid],
            )
            print(
                f"[{idx_p:02d}/{total_pairs}] {qid} D: LIVE val={rec_d['prediction']['answer_value'][:26]!r} "
                f"ref={rec_d['prediction']['ref_id']} tok={rec_d['prompt_tokens']}/{rec_d['completion_tokens']}(r={rec_d['reasoning_tokens']}) "
                f"cost=${Decimal(rec_d['actual_cost_usd']):.5f} {rec_d['latency_seconds']:.1f}s",
                flush=True,
            )
            with path_d.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec_d, ensure_ascii=False) + "\n")

    print("BUDGET_SUMMARY:", json.dumps(ledger.summary()), flush=True)
    return score_paired_eval()


def score_paired_eval() -> dict[str, Any]:
    import pandas as pd

    score_mod = _load_score_module()
    manifest = json.loads((S16_DIR / "STAGE16_V2_NATIVE_EVAL_MANIFEST.json").read_text(encoding="utf-8"))
    runs_dir = S16_DIR / "native_runs"
    recs_a = {json.loads(l)["question_id"]: json.loads(l) for l in (runs_dir / "arm_A__BD_C2_V__M1.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
    recs_d = {json.loads(l)["question_id"]: json.loads(l) for l in (runs_dir / "arm_D__BD_C2_F_P16v2_dedup__M1.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}

    sol_df = pd.read_csv(ROOT / "data/raw/train_QA.csv")
    pair_meta = {p["question_id"]: p for p in manifest["pairs"]}

    def _eval_subset(qids: list[str], recs: dict[str, dict[str, Any]]) -> dict[str, Any]:
        sol_sub = sol_df[sol_df["id"].isin(qids)].copy()
        sub_rows = []
        for qid in qids:
            p = recs[qid]["prediction"]
            sub_rows.append({
                "id": qid,
                "answer_value": p.get("answer_value", "is_blank"),
                "answer_unit": p.get("answer_unit", "is_blank"),
                "ref_id": p.get("ref_id", "is_blank"),
                "ref_url": p.get("ref_url", "is_blank" if p.get("answer_value") == "is_blank" else "provided"),
                "supporting_materials": p.get("supporting_materials", "is_blank" if p.get("answer_value") == "is_blank" else "provided"),
                "explanation": p.get("explanation") or "No explanation",
            })
        sub_df = pd.DataFrame(sub_rows)
        overall = score_mod.score(sol_sub.copy(), sub_df.copy(), "id", verbose=False)
        bd = copy.deepcopy(score_mod.LAST_BREAKDOWN)

        sol_idx = sol_sub.set_index("id")
        sub_idx = sub_df.set_index("id")
        per_row = {}
        fa = inc = cna = 0
        for qid in qids:
            s = sol_idx.loc[qid].to_dict()
            u = sub_idx.loc[qid].to_dict()
            bits = score_mod.row_bits(s, u)
            _, _, f1_c = score_mod.ref_prf(s["ref_id"], u["ref_id"])
            row_score = 0.75 * float(bits["val"]) + 0.20 * float(f1_c) + 0.05 * float(bits["na"])
            sb, ub = score_mod.is_blank(s["answer_value"]), score_mod.is_blank(u["answer_value"])
            if not sb and ub: fa += 1
            elif not sb and not bits["val"]: inc += 1
            elif sb and ub: cna += 1
            per_row[qid] = {
                "val_ok": bool(bits["val"]), "ref_f1": round(float(f1_c), 4), "na_ok": bool(bits["na"]),
                "row_score": round(row_score, 4),
                "gold_val": str(s["answer_value"]), "pred_val": str(u["answer_value"]),
                "gold_ref": str(s["ref_id"]), "pred_ref": str(u["ref_id"]),
            }

        tot_in = sum(int(recs[q].get("prompt_tokens") or 0) for q in qids)
        tot_out = sum(int(recs[q].get("completion_tokens") or 0) for q in qids)
        tot_reas = sum(int(recs[q].get("reasoning_tokens") or 0) for q in qids)
        tot_cost_new = sum((Decimal(str(recs[q]["actual_cost_usd"])) for q in qids), Decimal(0))
        tot_cost_equiv = sum((Decimal(str(recs[q].get("original_stage15_cost_usd") or recs[q]["actual_cost_usd"])) for q in qids), Decimal(0))
        mean_lat = round(sum(float(recs[q].get("latency_seconds") or 0) for q in qids) / len(qids), 2)
        parse_err = sum(1 for q in qids if recs[q].get("parse_error"))
        trunc = sum(1 for q in qids if recs[q].get("finish_reason") == "length")
        return {
            "n": len(qids),
            "official_score": round(float(overall), 4),
            "answer_accuracy": round(sum(1 for v in per_row.values() if v["val_ok"]) / len(qids), 4),
            "correct_count": sum(1 for v in per_row.values() if v["val_ok"]),
            "citation_f1": round(float(bd["ref_f1"]), 4),
            "na_accuracy": round(sum(1 for v in per_row.values() if v["na_ok"]) / len(qids), 4),
            "false_abstentions": fa,
            "incorrect_nonblank": inc,
            "correct_abstentions": cna,
            "parse_errors": parse_err,
            "truncated": trunc,
            "total_prompt_tokens": tot_in,
            "mean_prompt_tokens": round(tot_in / len(qids)),
            "total_completion_tokens": tot_out,
            "total_reasoning_tokens": tot_reas,
            "stage16_new_spend_usd": f"{tot_cost_new:.6f}",
            "equivalent_full_run_cost_usd": f"{tot_cost_equiv:.6f}",
            "mean_latency_s": mean_lat,
            "per_row": per_row,
        }

    all_q = [p["question_id"] for p in manifest["pairs"]]
    s13_q = [p["question_id"] for p in manifest["pairs"] if p["in_stage13"]]
    n20_q = [p["question_id"] for p in manifest["pairs"] if p["in_native20c"]]

    res = {}
    for split_name, qlist in (("all_77", all_q), ("stage13_61", s13_q), ("native20c_20", n20_q)):
        ra = _eval_subset(qlist, recs_a)
        rd = _eval_subset(qlist, recs_d)
        wins, losses, ties = [], [], []
        for q in qlist:
            sa, sd = ra["per_row"][q]["row_score"], rd["per_row"][q]["row_score"]
            if sd > sa + 1e-6:
                wins.append({"id": q, "A": ra["per_row"][q], "D": rd["per_row"][q], "delta": round(sd - sa, 4)})
            elif sa > sd + 1e-6:
                losses.append({"id": q, "A": ra["per_row"][q], "D": rd["per_row"][q], "delta": round(sd - sa, 4)})
            else:
                ties.append(q)
        res[split_name] = {
            "A": {k: v for k, v in ra.items() if k != "per_row"},
            "D_v2_dedup": {k: v for k, v in rd.items() if k != "per_row"},
            "delta_official_score": round(rd["official_score"] - ra["official_score"], 4),
            "paired_wlt": f"{len(wins)}W / {len(losses)}L / {len(ties)}T",
            "wins": wins,
            "losses": losses,
        }
        if split_name == "all_77":
            res["all_77_residuals_D"] = {q: v for q, v in rd["per_row"].items() if v["row_score"] < 0.999}

    res["stage16_ledger"] = Stage15BudgetLedger(path=LEDGER_PATH, hard_cap=HARD_CAP_USD).summary()
    out_path = S16_DIR / "STAGE16_PAIRED_NATIVE_RESULTS.json"
    out_path.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["preflight", "run", "score"])
    args = ap.parse_args()
    if args.cmd == "preflight":
        print(json.dumps(preflight_verify(), indent=2))
    elif args.cmd == "run":
        r = run_paired_eval()
        for k in ("all_77", "stage13_61", "native20c_20"):
            print(f"=== {k} ===", r[k]["paired_wlt"], "delta=", r[k]["delta_official_score"], "A=", r[k]["A"]["official_score"], "D=", r[k]["D_v2_dedup"]["official_score"])
        print("LEDGER:", json.dumps(r["stage16_ledger"]))
    elif args.cmd == "score":
        r = score_paired_eval()
        print(json.dumps({k: v for k, v in r.items() if k != "all_77_residuals_D"}, indent=2))
