"""Stage 17 Gate 3: Frozen 60-Question Independent Validation Runner.

Phase A (Strictly Blind):
  - Verifies STAGE17_GATE3_IND_VAL_MANIFEST_V2.json (config_sha256, cohort_ids_sha256,
    blind inputs_bundle_sha256) and fails closed on any mismatch.
  - Executes the exact unified submission pipeline (`repro/stage17/submit_pipeline.py`)
    under a dedicated fail-closed $0.3939 budget cap (60 planner + 60 M1 calls).
  - Never inspects gold labels until all 60 predictions are durably written to disk.

Phase B (Post-Recording Official Scoring):
  - Only runs after confirming 60/60 predictions exist in checkpoint_validate.jsonl.
  - Evaluates with official data/raw/Score.py, category breakdown, visual admission
    outcomes, token usage, latency, and reconciled ledger spend.
"""
from __future__ import annotations

import asyncio
import csv
from decimal import Decimal
import json
from pathlib import Path
import sys
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from repro.stage15.stage15_runner import _load_score_module
from repro.stage17.submit_pipeline import (
    SubmissionPipelineConfig,
    run_unified_pipeline,
)
from wattbot.common import digest

S17_DIR = ROOT / "outputs/research/stage17_finalization/stage17_20261126"
MANIFEST_PATH = S17_DIR / "STAGE17_GATE3_IND_VAL_MANIFEST_V2.json"
OUT_DIR = S17_DIR / "gate3_ind_val_60q"
HARD_CAP_USD = Decimal("0.3939")


def _verify_blind_manifest() -> tuple[dict[str, Any], SubmissionPipelineConfig, list[str]]:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    qids = sorted(manifest["question_ids"])
    assert len(qids) == 60 and len(set(qids)) == 60, "Expected 60 unique Gate 3 question IDs"
    assert digest(qids) == manifest["cohort_ids_sha256"], "Cohort ID hash mismatch!"

    cfg_dict = manifest["selected_configuration"]
    cfg = SubmissionPipelineConfig(
        model_id=cfg_dict["model_id"],
        reasoning_enabled=cfg_dict["reasoning_enabled"],
        reasoning_effort=cfg_dict["reasoning_effort"],
        max_tokens=cfg_dict["max_tokens"],
        temperature=cfg_dict["temperature"],
        deterministic_v2=cfg_dict["deterministic_v2"],
        use_fusion=cfg_dict["use_fusion"],
        use_packer_v2=cfg_dict["use_packer_v2"],
        use_dense_dedup=cfg_dict["use_dense_dedup"],
        use_vector_ties=cfg_dict["use_vector_ties"],
        enable_rafr_visual=cfg_dict["enable_rafr_visual"],
        enable_live_v6=cfg_dict["enable_live_v6"],
        visual_perception=cfg_dict["visual_perception"],
        enable_vl_reranker=cfg_dict["enable_vl_reranker"],
        vl_min_prob=cfg_dict["vl_min_prob"],
        enable_contract_v2=cfg_dict["enable_contract_v2"],
        supplemental_byte_budget=cfg_dict["supplemental_byte_budget"],
        max_supplemental_spans=cfg_dict["max_supplemental_spans"],
    )
    assert cfg.config_sha256() == manifest["config_sha256"], (
        f"Config hash mismatch: {cfg.config_sha256()} != {manifest['config_sha256']}"
    )

    # Blindly verify input hashes (ONLY id, question, answer_unit — zero gold fields read)
    qset = set(qids)
    inputs_only = []
    with (ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            if row["id"] in qset:
                inputs_only.append({
                    "question_id": row["id"],
                    "input_sha256": digest({
                        "id": row["id"],
                        "question": row["question"],
                        "answer_unit": row.get("answer_unit") or "is_blank",
                    }),
                })
    inputs_only.sort(key=lambda x: x["question_id"])
    assert digest(inputs_only) == manifest["inputs_bundle_sha256"], "Blind input bundle hash mismatch!"
    return manifest, cfg, qids


def _score_completed_gate3(qids: list[str], run_summary: dict[str, Any]) -> dict[str, Any]:
    ckpt_path = OUT_DIR / "checkpoint_validate.jsonl"
    sub_csv = OUT_DIR / "submission_validate.csv"
    ledger_path = OUT_DIR / "ledger_validate.json"

    recs_by_q: dict[str, dict[str, Any]] = {}
    for line in ckpt_path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            obj = json.loads(line)
            recs_by_q[obj["question_id"]] = obj
    assert set(recs_by_q.keys()) == set(qids), (
        f"Incomplete Gate 3 checkpoint: {len(recs_by_q)}/60 recorded; refusing to score"
    )

    score_mod = _load_score_module()
    sol_df = pd.read_csv(ROOT / "data/raw/train_QA.csv")
    sol_sub = sol_df[sol_df["id"].isin(qids)].copy()
    sub_df = pd.read_csv(sub_csv)
    overall = float(score_mod.score(sol_sub.copy(), sub_df.copy(), "id", verbose=False))

    sol_idx = sol_sub.set_index("id")
    sub_idx = sub_df.set_index("id")

    per_q: list[dict[str, Any]] = []
    vals, precs, recs, f1s, nas = [], [], [], [], []
    cat_buckets: dict[str, list[dict[str, float]]] = {
        "is_NA": [],
        "boolean": [],
        "multi_doc": [],
        "figure_flagged": [],
        "table_flagged": [],
        "math_flagged": [],
        "other_num_or_cat": [],
    }
    vis_stats = {
        "triggered": 0,
        "vl_reranker_executed": 0,
        "live_a1_e0_executed": 0,
        "enriched": 0,
        "fallback": 0,
        "byte_identical_fallbacks": 0,
    }

    for qid in qids:
        s = sol_idx.loc[qid].to_dict()
        u = sub_idx.loc[qid].to_dict()
        bits = score_mod.row_bits(s, u)
        p_c, r_c, f1_c = score_mod.ref_prf(s["ref_id"], u["ref_id"])
        rec = recs_by_q[qid]
        rcpt = rec.get("receipt") or {}
        rv = rcpt.get("rafr_visual") or {}
        if rv.get("triggered"):
            vis_stats["triggered"] += 1
        if (rv.get("vl_reranker_meta") or {}).get("executed"):
            vis_stats["vl_reranker_executed"] += 1
        if any(t.get("source") == "live_a1_e0_executed" for t in (rv.get("live_v6_trace") or [])):
            vis_stats["live_a1_e0_executed"] += 1
        if rv.get("status") == "enriched":
            vis_stats["enriched"] += 1
        else:
            vis_stats["fallback"] += 1
            if rv.get("byte_identical_fallback"):
                vis_stats["byte_identical_fallbacks"] += 1

        val_ok = float(bits["val"])
        na_ok = float(bits["na"])
        vals.append(val_ok)
        precs.append(float(p_c))
        recs.append(float(r_c))
        f1s.append(float(f1_c))
        nas.append(na_ok)

        row_m = {"val_ok": val_ok, "cit_f1": float(f1_c)}
        g_val = str(s.get("answer_value", "")).strip()
        is_na = g_val.lower() == "is_blank" or str(s.get("is_NA", "")).strip() == "1"
        is_bool = g_val in {"0", "1"} and str(s.get("answer_unit", "")).strip().lower() == "is_blank"
        g_refs = [x.strip(" '\"") for x in str(s.get("ref_id", "")).strip("[]").split(",") if x.strip(" '\"")]
        is_multi = len(g_refs) > 1
        if is_na:
            cat_buckets["is_NA"].append(row_m)
        elif is_bool:
            cat_buckets["boolean"].append(row_m)
        elif is_multi:
            cat_buckets["multi_doc"].append(row_m)
        else:
            cat_buckets["other_num_or_cat"].append(row_m)
        if str(s.get("Figure", "")).strip() == "1":
            cat_buckets["figure_flagged"].append(row_m)
        if str(s.get("Table", "")).strip() == "1":
            cat_buckets["table_flagged"].append(row_m)
        if str(s.get("Math", "")).strip() == "1":
            cat_buckets["math_flagged"].append(row_m)

        per_q.append({
            "question_id": qid,
            "gold_val": g_val,
            "pred_val": str(u.get("answer_value", "")),
            "val_ok": val_ok,
            "gold_ref": str(s.get("ref_id", "")),
            "pred_ref": str(u.get("ref_id", "")),
            "cit_prec": round(float(p_c), 4),
            "cit_rec": round(float(r_c), 4),
            "cit_f1": round(float(f1_c), 4),
            "na_ok": na_ok,
            "figure_flag": s.get("Figure"),
            "table_flag": s.get("Table"),
            "math_flag": s.get("Math"),
            "rafr_triggered": bool(rv.get("triggered")),
            "rafr_status": rv.get("status"),
            "selected_figure": rv.get("selected_figure"),
            "planner_mode": rcpt.get("planner_mode"),
            "prompt_tokens": rec.get("prompt_tokens", 0),
            "completion_tokens": rec.get("completion_tokens", 0),
            "reasoning_tokens": rec.get("reasoning_tokens", 0),
            "answer_cost_usd": rec.get("actual_cost_usd", "0"),
            "latency_seconds": rec.get("latency_seconds", 0),
        })

    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    entries = ledger.get("entries") or []
    planner_entries = [e for e in entries if e.get("arm_id") == "unified_stage17_planner"]
    answer_entries = [e for e in entries if e.get("arm_id") == "unified_stage17"]
    unresolved = [e for e in entries if e.get("status") not in ("completed", "cancelled")]

    total_planner_usd = sum(Decimal(str(e.get("actual_cost_usd") or "0")) for e in planner_entries)
    total_answer_usd = sum(Decimal(str(e.get("actual_cost_usd") or "0")) for e in answer_entries)
    total_usd = total_planner_usd + total_answer_usd

    n = len(qids)
    cat_summary = {
        k: {
            "n": len(v),
            "answer_accuracy": round(sum(x["val_ok"] for x in v) / len(v), 4) if v else None,
            "citation_f1": round(sum(x["cit_f1"] for x in v) / len(v), 4) if v else None,
        }
        for k, v in cat_buckets.items()
    }

    summary = {
        "schema": "wattbot-stage17-gate3-official-summary-v1",
        "cohort_size": n,
        "official_metrics": {
            "official_weighted": round(overall, 6),
            "answer_accuracy": round(sum(vals) / n, 6),
            "answer_correct_count": int(sum(vals)),
            "citation_precision": round(sum(precs) / n, 6),
            "citation_recall": round(sum(recs) / n, 6),
            "citation_f1": round(sum(f1s) / n, 6),
            "na_accuracy": round(sum(nas) / n, 6),
        },
        "by_category": cat_summary,
        "visual_outcomes": vis_stats,
        "tokens_latency_cost": {
            "answer_prompt_tokens": sum(int(recs_by_q[q].get("prompt_tokens") or 0) for q in qids),
            "answer_completion_tokens": sum(int(recs_by_q[q].get("completion_tokens") or 0) for q in qids),
            "answer_reasoning_tokens": sum(int(recs_by_q[q].get("reasoning_tokens") or 0) for q in qids),
            "planner_calls": len(planner_entries),
            "answer_calls": len(answer_entries),
            "total_calls": len(entries),
            "unresolved_entries": len(unresolved),
            "planner_spend_usd": f"{total_planner_usd:.6f}",
            "answer_spend_usd": f"{total_answer_usd:.6f}",
            "total_actual_spend_usd": f"{total_usd:.6f}",
            "authorized_cap_usd": f"{HARD_CAP_USD:.4f}",
            "mean_answer_latency_s": round(sum(float(recs_by_q[q].get("latency_seconds") or 0) for q in qids) / n, 2),
            "wall_seconds": run_summary.get("wall_seconds"),
        },
        "failures": [r for r in per_q if r["val_ok"] < 1.0],
        "partial_citations": [r for r in per_q if r["val_ok"] == 1.0 and r["cit_f1"] < 1.0],
    }

    (OUT_DIR / "GATE3_OFFICIAL_SUMMARY.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    with (OUT_DIR / "GATE3_PER_QUESTION.csv").open("w", encoding="utf-8", newline="") as cfh:
        w = csv.DictWriter(cfh, fieldnames=list(per_q[0].keys()))
        w.writeheader()
        w.writerows(per_q)
    return summary


def main() -> None:
    manifest, cfg, qids = _verify_blind_manifest()
    print(
        f"Gate 3 blind manifest verified: 60 Qs, config_sha256={cfg.config_sha256()[:12]}, cap=${HARD_CAP_USD}",
        flush=True,
    )
    run_summary = asyncio.run(
        run_unified_pipeline(
            mode="validate",
            out_dir=OUT_DIR,
            cfg=cfg,
            dry_run=False,
            budget_cap_usd=HARD_CAP_USD,
            qids_filter=set(qids),
        )
    )
    print("Phase A (blind inference) complete:", json.dumps(run_summary, indent=2), flush=True)
    summary = _score_completed_gate3(qids, run_summary)
    print("\n=== GATE 3 OFFICIAL INDEPENDENT VALIDATION SUMMARY ===")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("failures", "partial_citations")}, indent=2))
    print(f"\nAnswer failures ({len(summary['failures'])}):")
    for f in summary["failures"]:
        print(f"  {f['question_id']}: pred={f['pred_val']} vs gold={f['gold_val']} | ref={f['pred_ref']} vs {f['gold_ref']} | rafr={f['rafr_status']}({f['selected_figure']})")
    print(f"\nPartial citations ({len(summary['partial_citations'])}):")
    for p in summary["partial_citations"]:
        print(f"  {p['question_id']}: citF1={p['cit_f1']} pred={p['pred_ref']} vs gold={p['gold_ref']}")


if __name__ == "__main__":
    main()
