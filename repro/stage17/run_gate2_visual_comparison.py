"""Stage 17 Gate 2: Three-Arm Visual Comparison (A: D_v2_dedup vs B: +RAFR+A1-E0 vs C: +RAFR+GAVE V6).

Executes ONLY the 10 unique new API calls in STAGE17_VISUAL_COMPARISON_MANIFEST.json
under a dedicated fail-closed $0.0524 budget ledger, reusing all 4 exact historical
Stage 16 M1 responses (q511:A, q576:A=B=C) and deduplicating identical control twins.
Scores all 3 arms with official data/raw/Score.py.
"""
from __future__ import annotations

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

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from repro.stage13 import lexical_ranking as lr
from repro.stage14_rafr.figure_inventory import build_figure_inventory
from repro.stage14_rafr.rafr_ranker import DenseFigureScorer
from repro.stage15.stage15_runner import (
    ModelResponseError,
    Stage15BudgetLedger,
    _load_model_pricing,
    _load_openrouter_key,
    _load_score_module,
    conservative_reservation_usd,
    parse_native_answer,
)
from repro.stage17.submit_pipeline import (
    METADATA_CSV,
    OPENROUTER_URL,
    RAFR_OUT_DIR,
    V6_PAIR_DIR,
    SubmissionPipelineConfig,
    apply_unified_post_retrieval,
    build_cached_v6_receipt_provider,
    extract_visible_ref_ids,
    load_metadata_index,
    validate_and_ground_citations,
)

S16_DIR = ROOT / "outputs/research/stage16_fusion_packing/stage16_20261126"
S17_DIR = ROOT / "outputs/research/stage17_finalization/stage17_20261126"
OUT_DIR = S17_DIR / "gate2_visual_eval"
HARD_CAP_USD = Decimal("0.0524")
MODEL_ID = "deepseek/deepseek-v4.1-flash-1017"


def _score_arm_official(
    preds_by_q: dict[str, dict[str, Any]],
    qids: list[str],
    train: dict[str, dict[str, str]],
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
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
    vals, precs, recs, f1s, nas = [], [], [], [], []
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
    return {
        "n": n,
        "official_weighted": round(overall, 6),
        "answer_accuracy": round(sum(vals) / n, 6),
        "citation_precision": round(sum(precs) / n, 6),
        "citation_recall": round(sum(recs) / n, 6),
        "citation_f1": round(sum(f1s) / n, 6),
        "na_accuracy": round(sum(nas) / n, 6),
    }, per_row


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((S17_DIR / "STAGE17_VISUAL_COMPARISON_MANIFEST.json").read_text(encoding="utf-8"))
    items = manifest["items"]
    qids = [x["question_id"] for x in items]
    meta_idx = load_metadata_index(METADATA_CSV)

    with (ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig") as fh:
        train = {r["id"]: r for r in csv.DictReader(fh)}

    # Load historical Stage 16 M1 responses keyed by request_sha256
    s16_by_sha: dict[str, dict[str, Any]] = {}
    for p in sorted(S16_DIR.rglob("*.jsonl")):
        for line in p.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            obj = json.loads(line)
            if obj.get("request_sha256") and obj.get("prediction"):
                s16_by_sha[obj["request_sha256"]] = obj

    # Load exact D_v2_dedup bodies for Stage 16 questions
    s16_bodies: dict[str, dict[str, Any]] = {}
    with gzip.open(S16_DIR / "STAGE16_V2_BODIES.jsonl.gz", "rt", encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            if r["arm"] == "D_v2_dedup" and r["question_id"] in qids:
                s16_bodies[r["question_id"]] = r["body"]

    inv = build_figure_inventory(ROOT, cache_path=RAFR_OUT_DIR / "figure_inventory_v1.json")
    dense = DenseFigureScorer(ROOT, cache_path=RAFR_OUT_DIR / "figure_bge_embeddings.npz")

    # A1-E0 provider (official_pair_v2/a1_receipts + live_a1_q511.json)
    a1_by_dp: dict[tuple[str, int], tuple[dict[str, Any], Path, dict[str, Any]]] = {}
    for p in sorted((V6_PAIR_DIR / "a1_receipts").glob("*.json")):
        rec = json.loads(p.read_text(encoding="utf-8"))
        src = rec.get("source") or {}
        img = V6_PAIR_DIR / "images" / f"{p.stem}.png"
        if src.get("document_id") and src.get("page") is not None and img.is_file():
            ec = {"model_revision": rec["model_revision"], "prompt_sha256": rec["prompt_sha256"], **(rec.get("settings") or {})}
            rec["extraction_config"] = ec
            a1_by_dp[(str(src["document_id"]), int(src["page"]))] = (rec, img, ec)
    a1_q511 = json.loads((S17_DIR / "live_a1_q511.json").read_text(encoding="utf-8"))
    img_q511 = S17_DIR / "live_v6_cache_miss_q511/v6_live_cache/images/365a72f032378e5367b0de3aa86521867b405cbed98f3727929fcdc8fcb74a2d.png"
    a1_by_dp[("patterson2021", 9)] = (a1_q511, img_q511, a1_q511["extraction_config"])
    a1_prov = lambda c: a1_by_dp.get((str(c.get("document_id") or ""), int(c.get("page", -1))))

    # GAVE V6 provider (official_pair_v2/v6_receipts + live_v6_cache_miss_q511 + live_control_q576)
    v6_prov = build_cached_v6_receipt_provider(
        ROOT,
        extra_receipt_dirs=[
            S17_DIR / "live_v6_cache_miss_q511/v6_live_cache/v6_receipts",
            S17_DIR / "live_control_q576/v6_live_cache/v6_receipts",
        ],
    )

    cfg_A = SubmissionPipelineConfig(use_dense_dedup=True, enable_rafr_visual=False, enable_live_v6=False, enable_vl_reranker=False, vl_min_prob=0.0, enable_contract_v2=False)
    cfg_BC = SubmissionPipelineConfig(use_dense_dedup=True, enable_rafr_visual=True, enable_live_v6=False, enable_vl_reranker=False, vl_min_prob=0.0, enable_contract_v2=False)

    # Reconstruct & hash-verify all 24 logical requests before dispatching anything
    logical_reqs: dict[tuple[str, str], tuple[dict[str, Any], dict[str, Any]]] = {}
    unique_to_dispatch: dict[str, tuple[str, str, dict[str, Any], dict[str, Any]]] = {}

    for it in items:
        qid = it["question_id"]
        q = train[qid]
        if qid in s16_bodies:
            base_body, nodes = s16_bodies[qid], []
        else:
            nat = json.loads((V6_PAIR_DIR / "native" / f"{qid}.json").read_text(encoding="utf-8"))
            base_body, nodes = nat["arm_A_body"], nat["nodes"]

        req_A, rA = apply_unified_post_retrieval(base_body, node_ids=nodes, question=q["question"], answer_unit=q["answer_unit"], cfg=cfg_A)
        req_B, rB = apply_unified_post_retrieval(base_body, node_ids=nodes, question=q["question"], answer_unit=q["answer_unit"], cfg=cfg_BC, rafr_inventory=inv, rafr_receipt_provider=a1_prov, rafr_dense_scorer=dense, fts_db_path=lr.FTS)
        req_C, rC = apply_unified_post_retrieval(base_body, node_ids=nodes, question=q["question"], answer_unit=q["answer_unit"], cfg=cfg_BC, rafr_inventory=inv, rafr_receipt_provider=v6_prov, rafr_dense_scorer=dense, fts_db_path=lr.FTS)

        for arm_id, (req, rcpt) in (("A", (req_A, rA)), ("B", (req_B, rB)), ("C", (req_C, rC))):
            sha = rcpt["final_request_sha256"]
            exp_sha = it["arms"][arm_id]["request_sha256"]
            assert sha == exp_sha, f"Manifest hash mismatch on {qid}:{arm_id}: {sha} != {exp_sha}"
            logical_reqs[(qid, arm_id)] = (req, rcpt)
            if sha not in s16_by_sha and sha not in unique_to_dispatch:
                unique_to_dispatch[sha] = (qid, arm_id, req, rcpt)

    assert len(unique_to_dispatch) == manifest["new_unique_calls_required_after_dedup"] == 10, (
        f"Expected 10 unique new calls, found {len(unique_to_dispatch)}"
    )
    print(f"Preflight verified: 24/24 exact hashes, {len(unique_to_dispatch)} unique new calls to dispatch.", flush=True)

    # Load existing Gate 2 responses if resuming
    resp_jsonl = OUT_DIR / "GATE2_RESPONSES.jsonl"
    done_by_sha: dict[str, dict[str, Any]] = {}
    if resp_jsonl.exists():
        for line in resp_jsonl.read_text(encoding="utf-8").splitlines():
            if line.strip():
                obj = json.loads(line)
                done_by_sha[obj["request_sha256"]] = obj

    ledger = Stage15BudgetLedger(path=OUT_DIR / "BUDGET_LEDGER.json", hard_cap=HARD_CAP_USD)
    api_key = _load_openrouter_key()
    pricing = _load_model_pricing(MODEL_ID)

    with resp_jsonl.open("a", encoding="utf-8") as fh:
        for idx, (sha, (qid, arm_id, req_body, rcpt)) in enumerate(unique_to_dispatch.items(), start=1):
            if sha in done_by_sha:
                continue
            q = train[qid]
            wire = json.dumps(req_body, ensure_ascii=False).encode("utf-8")
            res_usd = conservative_reservation_usd(len(wire), 8192, pricing)
            eno = ledger.reserve(
                arm_id=f"gate2_arm_{arm_id}",
                cohort="stage17_gate2_visual8q",
                question_id=qid,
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
                    "X-Title": "WattBot2026-Stage17-Gate2-Visual",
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
                "representative_arm": arm_id,
                "request_sha256": sha,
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
            done_by_sha[sha] = rec
            print(
                f"[{idx:2d}/10] {qid}:{arm_id} val={grounded['answer_value']} ref={grounded['ref_id']} cost=${actual:.6f} ({elapsed}s)",
                flush=True,
            )

    # Assemble grounded predictions for all 3 arms across all 8 questions
    arm_preds: dict[str, dict[str, dict[str, Any]]] = {"A": {}, "B": {}, "C": {}}
    for qid in qids:
        q = train[qid]
        for arm_id in ("A", "B", "C"):
            req_body, rcpt = logical_reqs[(qid, arm_id)]
            sha = rcpt["final_request_sha256"]
            vis_refs = extract_visible_ref_ids(req_body)
            if sha in done_by_sha:
                pred = done_by_sha[sha]["prediction"]
            else:
                hist = s16_by_sha[sha]
                raw_p = hist["prediction"]
                pred, _ = validate_and_ground_citations(raw_p, visible_refs=vis_refs, metadata_index=meta_idx)
            arm_preds[arm_id][qid] = pred

    agg = {}
    rows_by_arm = {}
    for arm_id in ("A", "B", "C"):
        agg[arm_id], rows_by_arm[arm_id] = _score_arm_official(arm_preds[arm_id], qids, train)

    per_q = []
    for it in items:
        qid = it["question_id"]
        q = train[qid]
        rA, rB, rC = rows_by_arm["A"][qid], rows_by_arm["B"][qid], rows_by_arm["C"][qid]
        per_q.append({
            "question_id": qid,
            "source": it["source"],
            "gold_val": q["answer_value"],
            "gold_ref": q["ref_id"],
            "A_val": rA["pred_val"], "A_ok": rA["val_ok"], "A_cit_f1": round(rA["cit_f1"], 4), "A_rafr": it["arms"]["A"]["rafr_status"],
            "B_val": rB["pred_val"], "B_ok": rB["val_ok"], "B_cit_f1": round(rB["cit_f1"], 4), "B_rafr": it["arms"]["B"]["rafr_status"],
            "C_val": rC["pred_val"], "C_ok": rC["val_ok"], "C_cit_f1": round(rC["cit_f1"], 4), "C_rafr": it["arms"]["C"]["rafr_status"],
        })

    new_recs = list(done_by_sha.values())
    summary = {
        "schema": "wattbot-stage17-gate2-paired-summary-v1",
        "total_questions": len(qids),
        "logical_requests": 24,
        "reused_stage16_M1_logical": 4,
        "unique_new_calls_dispatched": len(new_recs),
        "arms": agg,
        "deltas_vs_A": {
            arm_id: {
                k: round(agg[arm_id][k] - agg["A"][k], 6)
                for k in ("official_weighted", "answer_accuracy", "citation_f1", "na_accuracy")
            }
            for arm_id in ("B", "C")
        },
        "tokens_cost_latency": {
            "total_prompt_tokens": sum(r["prompt_tokens"] for r in new_recs),
            "total_completion_tokens": sum(r["completion_tokens"] for r in new_recs),
            "total_reasoning_tokens": sum(r["reasoning_tokens"] for r in new_recs),
            "total_actual_cost_usd": f"{sum(Decimal(r['actual_cost_usd']) for r in new_recs):.6f}",
            "mean_latency_seconds": round(sum(r["latency_seconds"] for r in new_recs) / len(new_recs), 2),
            "total_latency_seconds": round(sum(r["latency_seconds"] for r in new_recs), 2),
            "budget_ledger": ledger.summary(),
        },
        "per_question": per_q,
    }
    (OUT_DIR / "GATE2_PAIRED_SUMMARY.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    with (OUT_DIR / "GATE2_PER_QUESTION.csv").open("w", encoding="utf-8", newline="") as cfh:
        w = csv.DictWriter(cfh, fieldnames=list(per_q[0].keys()))
        w.writeheader()
        w.writerows(per_q)

    print("\n=== GATE 2 THREE-ARM SUMMARY ===")
    print(json.dumps({k: v for k, v in summary.items() if k != "per_question"}, indent=2))
    print("\n=== PER-QUESTION COMPARISON ===")
    for r in per_q:
        print(
            f"  {r['question_id']:5s} (gold={r['gold_val']} {r['gold_ref']}): "
            f"A={r['A_val']}({r['A_ok']}/{r['A_cit_f1']}) | "
            f"B[A1-E0]={r['B_val']}({r['B_ok']}/{r['B_cit_f1']},{r['B_rafr']}) | "
            f"C[V6]={r['C_val']}({r['C_ok']}/{r['C_cit_f1']},{r['C_rafr']})"
        )


if __name__ == "__main__":
    main()
