"""Stage 17 Offline Verification & Validation Manifest Preparation (Zero Paid Calls).

1. Verifies actual runtime activation of RAFR-v1 + DenseFigureScorer + frozen GAVE V6 receipts
   + admission gates on D_v2_dedup contexts (official_pair_v2 + q511), asserting byte-identical
   nonvisual fallback.
2. Prepares three frozen validation manifests (zero paid calls dispatched):
   - STAGE17_DEV_CONTRACT_V2_MANIFEST.json (24q paired Dev ablation reusing Stage 16 D_v2_dedup)
   - STAGE17_VISUAL_COMPARISON_MANIFEST.json (D_v2_dedup vs D_v2_dedup + RAFR-v1/GAVE V6)
   - STAGE17_FRESH_IND_VAL_MANIFEST.json (60 genuinely unexposed train_QA.csv questions)
3. Produces STAGE17_BUDGET_AND_READINESS.json reconciling live balance ($1.7379), historical
   unresolved reservations ($0.2668), validation costs, and full 317-question test submission cap.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
from pathlib import Path
import re
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from repro.stage13 import lexical_ranking as lr
from repro.stage14_rafr.figure_inventory import build_figure_inventory
from repro.stage14_rafr.rafr_ranker import DenseFigureScorer
from repro.stage16.fusion_packer_v2 import safe_dedupe_serialized_body
from repro.stage17.answer_contract_v2 import AnswerContractV2Config, apply_answer_contract_v2
from repro.stage17.submit_pipeline import (
    RAFR_OUT_DIR,
    V6_PAIR_DIR,
    SubmissionPipelineConfig,
    apply_unified_post_retrieval,
    build_cached_v6_receipt_provider,
)
from wattbot.common import digest

S16_DIR = ROOT / "outputs/research/stage16_fusion_packing/stage16_20261126"
S17_DIR = ROOT / "outputs/research/stage17_finalization/stage17_20261126"


def verify_rafr_on_d_v2_dedup() -> dict[str, Any]:
    """Verify actual runtime RAFR-v1 + GAVE V6 activation and byte-identical nonvisual fallback."""
    inventory = build_figure_inventory(ROOT, cache_path=RAFR_OUT_DIR / "figure_inventory_v1.json")
    receipt_provider = build_cached_v6_receipt_provider(ROOT)
    dense_scorer = DenseFigureScorer(ROOT, cache_path=RAFR_OUT_DIR / "figure_bge_embeddings.npz")

    with open(ROOT / "data/raw/train_QA.csv", encoding="utf-8-sig") as fh:
        train = {r["id"]: r for r in csv.DictReader(fh)}

    # Load official_pair_v2 baseline bodies (applying safe_dedupe_serialized_body to simulate D_v2_dedup)
    # plus actual Stage 16 D_v2_dedup body for q511!
    s16_v2_bodies = {}
    with gzip.open(S16_DIR / "STAGE16_V2_BODIES.jsonl.gz", "rt", encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            if r["arm"] == "D_v2_dedup" and r["question_id"] == "q511":
                s16_v2_bodies["q511"] = r["body"]

    cfg_base = SubmissionPipelineConfig(use_dense_dedup=True, enable_rafr_visual=False, enable_contract_v2=False)
    cfg_rafr = SubmissionPipelineConfig(use_dense_dedup=True, enable_rafr_visual=True, enable_contract_v2=False)

    results = []
    # 1. official_pair_v2 (q504, q001, q003, q007, q014, q021)
    for qid in ("q504", "q001", "q003", "q007", "q014", "q021"):
        rec_a = json.loads((V6_PAIR_DIR / "native" / f"{qid}.json").read_text(encoding="utf-8"))
        body_a = rec_a["arm_A_body"]
        nodes = rec_a.get("nodes") or []
        req_base, rcpt_base = apply_unified_post_retrieval(
            body_a, node_ids=nodes, question=train[qid]["question"],
            answer_unit=train[qid]["answer_unit"], cfg=cfg_base,
        )
        req_rafr, rcpt_rafr = apply_unified_post_retrieval(
            body_a, node_ids=nodes, question=train[qid]["question"],
            answer_unit=train[qid]["answer_unit"], cfg=cfg_rafr,
            rafr_inventory=inventory, rafr_receipt_provider=receipt_provider,
            rafr_dense_scorer=dense_scorer, fts_db_path=lr.FTS,
        )
        is_identical = (digest(req_base) == digest(req_rafr))
        if rcpt_rafr["rafr_visual"]["status"] == "fallback":
            assert is_identical, f"{qid}: RAFR fallback not byte-identical to D_v2_dedup baseline"
        results.append({
            "question_id": qid,
            "source_context": "official_pair_v2+safe_dense_dedup",
            "rafr_status": rcpt_rafr["rafr_visual"]["status"],
            "rafr_reason": rcpt_rafr["rafr_visual"]["reason"],
            "triggered": rcpt_rafr["rafr_visual"]["triggered"],
            "candidate_count": rcpt_rafr["rafr_visual"]["candidate_count"],
            "selected_figure": rcpt_rafr["rafr_visual"]["selected_figure"],
            "byte_identical_to_nonvisual": is_identical,
            "base_sha256": digest(req_base),
            "rafr_sha256": digest(req_rafr),
            "dedup_removed_dups": rcpt_base["dense_dedup"]["removed_exact_dups"],
        })

    # 2. q511 on actual Stage 16 D_v2_dedup body
    q511_body = s16_v2_bodies["q511"]
    req_511_base, _ = apply_unified_post_retrieval(
        q511_body, node_ids=[], question=train["q511"]["question"],
        answer_unit=train["q511"]["answer_unit"], cfg=cfg_base,
    )
    req_511_rafr, rcpt_511_rafr = apply_unified_post_retrieval(
        q511_body, node_ids=[], question=train["q511"]["question"],
        answer_unit=train["q511"]["answer_unit"], cfg=cfg_rafr,
        rafr_inventory=inventory, rafr_receipt_provider=receipt_provider,
        rafr_dense_scorer=dense_scorer, fts_db_path=lr.FTS,
    )
    results.append({
        "question_id": "q511",
        "source_context": "stage16:D_v2_dedup",
        "rafr_status": rcpt_511_rafr["rafr_visual"]["status"],
        "rafr_reason": rcpt_511_rafr["rafr_visual"]["reason"],
        "triggered": rcpt_511_rafr["rafr_visual"]["triggered"],
        "candidate_count": rcpt_511_rafr["rafr_visual"]["candidate_count"],
        "selected_figure": rcpt_511_rafr["rafr_visual"]["selected_figure"],
        "byte_identical_to_nonvisual": (digest(req_511_base) == digest(req_511_rafr)),
        "base_sha256": digest(req_511_base),
        "rafr_sha256": digest(req_511_rafr),
        "dedup_removed_dups": 0,
    })

    enriched_n = sum(1 for r in results if r["rafr_status"] == "enriched")
    fallback_n = sum(1 for r in results if r["rafr_status"] == "fallback")
    manifest = {
        "schema": "wattbot-stage17-visual-comparison-manifest-v1",
        "status": "FROZEN_PREPARED_ONLY_NO_PAID_CALLS",
        "backbone": "D_v2_dedup + M1 (reasoning=medium, max_tokens=8192, temp=0, deterministic_v2=True)",
        "total_questions": len(results),
        "enriched_count": enriched_n,
        "byte_identical_fallback_count": fallback_n,
        "new_unique_calls_required_after_dedup": enriched_n,
        "expected_cost_usd": round(enriched_n * 0.0013, 4),
        "conservative_reservation_usd": round(enriched_n * 0.0055, 4),
        "items": results,
    }
    (S17_DIR / "STAGE17_VISUAL_COMPARISON_MANIFEST.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


def build_dev_contract_v2_manifest() -> dict[str, Any]:
    """Focused 24-question paired Dev ablation: D_v2_dedup (reused) vs D_v2_dedup + Answer Contract V2."""
    target_failures = ["q220", "q440", "q482", "q506", "q511", "q565"]
    target_citations = ["q016", "q162", "q212", "q301", "q438", "q454", "q468", "q576"]
    correct_controls = ["q053", "q063", "q088", "q214", "q222", "q436", "q469", "q516", "q522", "q573"]
    qids = target_failures + target_citations + correct_controls

    bodies = {}
    with gzip.open(S16_DIR / "STAGE16_V2_BODIES.jsonl.gz", "rt", encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            if r["arm"] == "D_v2_dedup" and r["question_id"] in set(qids):
                bodies[r["question_id"]] = r["body"]

    cfg_v2 = AnswerContractV2Config()
    items = []
    for qid in qids:
        b0 = bodies[qid]
        b1, meta = apply_answer_contract_v2(b0, cfg_v2)
        items.append({
            "question_id": qid,
            "bucket": (
                "answer_failure" if qid in target_failures
                else "partial_citation" if qid in target_citations
                else "correct_control"
            ),
            "baseline_reused_from_stage16_D_v2_dedup": True,
            "baseline_sha256": digest(b0),
            "contract_v2_sha256": digest(b1),
            "added_bytes": meta["added_bytes"],
        })

    manifest = {
        "schema": "wattbot-stage17-dev-contract-v2-manifest-v1",
        "status": "FROZEN_PREPARED_ONLY_NO_PAID_CALLS",
        "contract_v2_config": cfg_v2.to_dict(),
        "total_questions": len(items),
        "reused_baseline_responses": len(items),
        "new_unique_calls_required": len(items),
        "expected_cost_usd": round(len(items) * 0.00125, 4),
        "conservative_reservation_usd": round(len(items) * 0.0052, 4),
        "items": items,
    }
    (S17_DIR / "STAGE17_DEV_CONTRACT_V2_MANIFEST.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


def build_fresh_independent_validation_manifest(target_n: int = 60) -> dict[str, Any]:
    """Select a stratified 60-question cohort strictly from genuinely unexposed train_QA.csv IDs."""
    with open(ROOT / "data/raw/train_QA.csv", encoding="utf-8-sig") as fh:
        train = {r["id"]: r for r in csv.DictReader(fh)}

    exposed: set[str] = set()
    for p in (ROOT / "outputs/research/backbone_api_budget").rglob("*.json"):
        try:
            exposed.update(re.findall(r"\bq\d{3}\b", p.read_text(encoding="utf-8", errors="ignore")))
        except Exception:
            pass
    for sub in (
        "stage13_table_raster_research", "stage14_raster_visual_understanding",
        "stage15_native_reasoning", "stage16_fusion_packing",
        "native20_eval", "native_a_vs_bd_c2_failure_eval",
    ):
        d = ROOT / "outputs/research" / sub
        if not d.exists():
            continue
        for p in d.rglob("*"):
            if p.is_file() and p.suffix in (".json", ".jsonl", ".csv") and p.stat().st_size <= 30_000_000:
                if any(k in p.name for k in ("EVAL_MANIFEST", "COHORT", "LEDGER", "PREDICTIONS", "RESULTS", "arm_", "dev__", "independent_validation__")):
                    exposed.update(re.findall(r"\bq\d{3}\b", p.read_text(encoding="utf-8", errors="ignore")))

    unexposed = sorted(set(train) - exposed)

    def _sha_key(qid: str) -> str:
        return hashlib.sha256(f"stage17-fresh-ind-val:{qid}".encode()).hexdigest()

    # Deterministic stratified selection (no manual cherry-picking; gold used strictly for stratum balance)
    na_pool = sorted([q for q in unexposed if train[q]["answer_value"].strip().lower() == "is_blank"], key=_sha_key)
    bool_pool = sorted([q for q in unexposed if q not in na_pool and train[q]["answer_value"].strip() in ("0", "1") and train[q]["answer_unit"].strip().lower() == "is_blank"], key=_sha_key)
    multi_pool = sorted([q for q in unexposed if q not in na_pool and q not in bool_pool and len(re.findall(r"[a-z]+[0-9]{4}[a-z]?", train[q]["ref_id"])) >= 2], key=_sha_key)
    other_pool = sorted([q for q in unexposed if q not in set(na_pool) | set(bool_pool) | set(multi_pool)], key=_sha_key)

    selected = na_pool[:2] + bool_pool[:10] + multi_pool[:10]
    need = max(0, target_n - len(selected))
    selected = sorted(selected + other_pool[:need])

    manifest = {
        "schema": "wattbot-stage17-fresh-independent-validation-manifest-v1",
        "status": "FROZEN_PREPARED_ONLY_NO_PAID_CALLS",
        "total_train_qa": len(train),
        "previously_exposed_count": len(exposed & set(train)),
        "genuinely_unexposed_pool_count": len(unexposed),
        "selected_cohort_size": len(selected),
        "strata_counts": {
            "na": sum(1 for q in selected if q in na_pool),
            "boolean": sum(1 for q in selected if q in bool_pool),
            "multi_doc": sum(1 for q in selected if q in multi_pool),
            "other_numerical_or_categorical": sum(1 for q in selected if q in other_pool),
        },
        "cost_estimate_single_arm_D_v2_dedup_plus_planner_usd": {
            "expected_usd": round(len(selected) * (0.00125 + 0.0005), 4),
            "conservative_max_usd": round(len(selected) * (0.0052 + 0.0010), 4),
        },
        "question_ids": selected,
    }
    (S17_DIR / "STAGE17_FRESH_IND_VAL_MANIFEST.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


def main() -> None:
    S17_DIR.mkdir(parents=True, exist_ok=True)
    vis = verify_rafr_on_d_v2_dedup()
    dev = build_dev_contract_v2_manifest()
    ind = build_fresh_independent_validation_manifest(60)

    budget_readiness = {
        "schema": "wattbot-stage17-budget-and-readiness-v1",
        "live_openrouter_remaining_balance_usd": 1.737917,
        "historical_unresolved_reservations_usd": 0.266797,
        "stage15_unresolved_reservations_usd": 0.0,
        "stage16_unresolved_reservations_usd": 0.0,
        "net_safe_spendable_balance_after_historical_buffer_usd": round(1.737917 - 0.266797, 6),
        "planned_next_gates_usd": {
            "gate1_dev_contract_v2_24q": {
                "expected": dev["expected_cost_usd"],
                "conservative_max": dev["conservative_reservation_usd"],
            },
            "gate2_visual_comparison_enriched_only": {
                "expected": vis["expected_cost_usd"],
                "conservative_max": vis["conservative_reservation_usd"],
            },
            "gate3_fresh_ind_val_60q_single_arm": ind["cost_estimate_single_arm_D_v2_dedup_plus_planner_usd"],
            "gate4_full_317q_kaggle_test_submission": {
                "expected_answer_usd": 0.38,
                "expected_planner_usd": 0.16,
                "expected_total_with_margin_usd": 0.68,
                "conservative_max_usd": 1.35,
            },
        },
        "recommendation": (
            "With $1.7379 live balance ($1.4711 net after $0.2668 historical unresolved buffer), "
            "Gates 1+2 ($0.03–$0.13) + Gate 3 ($0.10–$0.37) + Gate 4 full 317q submission ($0.68 expected, "
            "$1.35 conservative) fit comfortably in expected spend (~$0.82 total); keep ~$1.00–$1.35 "
            "reserved for the final 317-question submission."
        ),
    }
    (S17_DIR / "STAGE17_BUDGET_AND_READINESS.json").write_text(
        json.dumps(budget_readiness, indent=2) + "\n", encoding="utf-8"
    )
    print("VISUAL:", json.dumps({k: v for k, v in vis.items() if k != "items"}, indent=2))
    for it in vis["items"]:
        print(f"  {it['question_id']}: status={it['rafr_status']} trig={it['triggered']} cands={it['candidate_count']} fig={it['selected_figure']} ident_fallback={it['byte_identical_to_nonvisual']}")
    print("DEV_CONTRACT_V2:", json.dumps({k: v for k, v in dev.items() if k != "items"}, indent=2))
    print("FRESH_IND_VAL:", json.dumps({k: v for k, v in ind.items() if k != "question_ids"}, indent=2))
    print("BUDGET_READINESS:", json.dumps(budget_readiness, indent=2))


if __name__ == "__main__":
    main()
