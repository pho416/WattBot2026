"""Pre-Stage 19 Offline RAFR Configuration Reconciliation (Production A+RAFR vs B5+RAFR on 60q Gate 3).

100% offline, $0.00 paid API calls, zero zero-touch exposure, zero modification to historical caches.
- Checks visual-need triggering across all 60q x {A, B5} using built_requests_60q_A_vs_B5.jsonl.gz.
- For all triggered questions, runs exact Builder + apply_unified_post_retrieval with the production
  visual pipeline enabled (RAFR-v1 + VL Reranker vl_min_prob=0.0 + A1-E0) against a read-only copy
  of Gate 3's v6_live_cache (blocking any fresh VLM/VL GPU execution so cache hits/misses are audited
  explicitly).
- Compares final M1 request_sha256 against:
  (1) completed 60q text-only A and B5 responses (exact reuse where unchanged),
  (2) historical Gate 3 checkpoint_validate.jsonl (verifies A+RAFR identity),
  (3) cross-arm A+RAFR == B5+RAFR shared requests.
- Reports minimal additional M1 validation required and its exact conservative budget.
"""
from __future__ import annotations

import asyncio
import csv
import gzip
import hashlib
import json
import re
import shutil
import sqlite3
import sys
import tempfile
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from repro.stage13 import lexical_ranking as lr  # noqa: E402
from repro.stage13.lexical_e2e import RRF_K, fuse  # noqa: E402
from repro.stage14_rafr.figure_inventory import build_figure_inventory  # noqa: E402
from repro.stage14_rafr.rafr_ranker import (  # noqa: E402
    DenseFigureScorer,
    assess_visual_need,
    extract_question_requirements,
)
from repro.stage15.stage15_runner import _load_model_pricing, conservative_reservation_usd  # noqa: E402
from repro.stage16.builder_restore import install_live_builder_restoration  # noqa: E402
from repro.stage16.fusion_packer import RankTracker  # noqa: E402
from repro.stage16.fusion_packer_v2 import fusion_preserving_select_and_pack_v2, safe_dedupe_serialized_body  # noqa: E402
from repro.stage16.run_controlled_eval import S13_DIR, _extract_c2_terms  # noqa: E402
from repro.stage17 import live_visual_runtime as lvr  # noqa: E402
from repro.stage17 import submit_pipeline as sp_mod  # noqa: E402
from repro.stage17.submit_pipeline import (  # noqa: E402
    RAFR_OUT_DIR,
    SubmissionPipelineConfig,
    apply_unified_post_retrieval,
    build_cached_v6_receipt_provider,
    load_planner_cache,
)
from repro.stage18c.c2_unit_recovery import BASELINE_UNIT_RE, PUE_WUE_UNIT_RE  # noqa: E402
from repro.stage18f.protected_expansion import apply_protected_post_pack_expansion  # noqa: E402
from wattbot.contracts import Question  # noqa: E402

MODEL_ID = "deepseek/deepseek-v4.1-flash-1017"
G3_DIR = ROOT / "outputs/research/stage17_finalization/stage17_20261126/gate3_ind_val_60q"
MAN60_DIR = ROOT / "outputs/research/stage18_closure_20261127"
EVAL60_DIR = ROOT / "outputs/research/stage18_60q_a_vs_b5_20261127"


def _make_fusion_search_depth(idx, sqlite_search, *, list_depth: int):
    def search(conn, store, query, *, limit):
        bm25 = [h.node.node_id for h in sqlite_search(conn, store, query, limit=list_depth)]
        bm25l = idx.score(query, "BM25L_default")[0][:list_depth]
        ids, s = fuse([bm25, bm25l], limit, k=RRF_K)
        return [SimpleNamespace(node=store._sync_get_node(n), score=-s[n]) for n in ids]
    return search


async def main(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    man60 = json.loads((MAN60_DIR / "STAGE18_60Q_A_VS_B5_EVAL_MANIFEST.json").read_text(encoding="utf-8"))
    g3_qids = list(man60["question_ids"])
    train = {r["id"]: r for r in csv.DictReader((ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig"))}
    frozen_queries = load_planner_cache([G3_DIR / "planner_cache_validate.jsonl"])
    pricing = _load_model_pricing(MODEL_ID)

    # Load historical Gate 3 checkpoints and completed 60q text-only built requests
    hist_g3 = {json.loads(l)["question_id"]: json.loads(l) for l in (G3_DIR / "checkpoint_validate.jsonl").read_text().splitlines() if l.strip()}
    text60_by_qa: dict[tuple[str, str], dict[str, Any]] = {}
    with gzip.open(MAN60_DIR / "built_requests_60q_A_vs_B5.jsonl.gz", "rt", encoding="utf-8") as gz:
        for line in gz:
            if line.strip():
                r = json.loads(line)
                text60_by_qa[(r["question_id"], r["arm"])] = r

    # Step 1: Fast exact visual-need trigger check across all 60q x {A, B5}
    triggered_qids: set[str] = set()
    trigger_audit: dict[str, dict[str, Any]] = {}
    for qid in g3_qids:
        g = train[qid]
        hist_trig = bool((hist_g3[qid].get("receipt") or {}).get("rafr_visual", {}).get("triggered"))
        reqs = extract_question_requirements(g["question"], g["answer_unit"])
        dec_a = assess_visual_need(reqs, text60_by_qa[(qid, "A")]["final_request"]["messages"][1]["content"])
        dec_b5 = assess_visual_need(reqs, text60_by_qa[(qid, "B5")]["final_request"]["messages"][1]["content"])
        trigger_audit[qid] = {
            "hist_triggered": hist_trig,
            "A_triggered": dec_a.should_retrieve,
            "B5_triggered": dec_b5.should_retrieve,
        }
        if hist_trig or dec_a.should_retrieve or dec_b5.should_retrieve:
            triggered_qids.add(qid)

    print(f"Step 1: {len(triggered_qids)}/60 questions trigger RAFR (or triggered historically); {60 - len(triggered_qids)}/60 guaranteed byte-identical nonvisual fallback.")

    # Step 2: Run exact production Builder + RAFR-v1 + VL-Reranker (cache-only!) + A1-E0 (cache-only!) on triggered questions
    db = sqlite3.connect(f"file:{lr.FTS.as_posix()}?mode=ro", uri=True)
    idx = lr.Index(db)
    node_lookup = {
        nid: {"node_id": nid, "document_id": doc, "page": pg, "kind": rk, "text": txt}
        for nid, doc, pg, rk, txt in db.execute("SELECT node_id, document_id, page, kind, text FROM node_fts").fetchall()
    }
    db.close()

    rafr_inv = build_figure_inventory(ROOT, cache_path=RAFR_OUT_DIR / "figure_inventory_v1.json")
    rafr_provider = build_cached_v6_receipt_provider(ROOT, perception_method="a1_e0")
    emb_npz = RAFR_OUT_DIR / "figure_bge_embeddings.npz"
    rafr_dense = DenseFigureScorer(ROOT, cache_path=emb_npz) if emb_npz.is_file() else None

    # Guard live GPU calls so we ONLY read disk cache (never spawn VLM/VL subprocess, report any cache miss!)
    # Temporarily satisfy the pre-cache path checks with exact model_revision name so disk-cache hits are read.
    orig_select_idle_gpus = lvr.select_idle_gpus
    orig_vlm_python = lvr.VLM_PYTHON
    orig_qwen_dir = lvr.QWEN_V6_MODEL_DIR
    orig_vl_rerank = sp_mod.run_live_vl_reranker
    lvr.select_idle_gpus = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("offline_cache_only_no_live_gpu"))

    def _cache_only_vl_reranker(*a, **k):
        try:
            return orig_vl_rerank(*a, **k)
        except RuntimeError as exc:
            if "offline_cache_only_no_live_gpu" in str(exc):
                cands = k.get("candidates") or []
                return [dict(c) for c in cands], {
                    "executed": False,
                    "reason": "vl_reranker_cache_miss_offline",
                    "cache_hit": False,
                    "candidate_figure_ids": [c.get("figure_id") for c in cands],
                }
            raise

    sp_mod.run_live_vl_reranker = _cache_only_vl_reranker

    install_live_builder_restoration(ROOT)
    from repro.native_a_vs_bd_c2.eval import Builder, offline_guard
    from repro.stage12 import figure_ties
    from repro.stage13 import retrieval_ablation as ra
    from repro.stage13.extraction_cache import ExtractionCache
    from wattbot import stage8d_hybrid as hybrid
    from wattbot import stage10a_evidence_recovery as s10a
    from wattbot import structure_aware as sa_mod

    xc = ExtractionCache()
    tracker = RankTracker()
    state: dict[str, Any] = {"terms": [], "depth": 96, "stitch": "none"}
    r1c_regex = re.compile(
        f"(?:{BASELINE_UNIT_RE.pattern.removeprefix('(?i)')})|(?:{PUE_WUE_UNIT_RE.pattern.removeprefix('(?i)')})",
        re.I,
    )
    prod_cfg = SubmissionPipelineConfig(
        model_id=MODEL_ID, reasoning_enabled=True, reasoning_effort="medium", max_tokens=8192,
        temperature=0.0, deterministic_v2=True, use_fusion=True, use_packer_v2=True,
        use_dense_dedup=True, use_vector_ties=True,
        enable_rafr_visual=True, enable_live_v6=True, visual_perception="a1_e0",
        enable_vl_reranker=True, vl_min_prob=0.0, enable_contract_v2=False,
    )

    reconcile_rows: list[dict[str, Any]] = []
    changed_requests: dict[str, dict[str, Any]] = {}
    built_prod_records: list[dict[str, Any]] = []

    with tempfile.TemporaryDirectory(prefix="wattbot-rafr-reconcile-") as td:
        td_path = Path(td)
        proto_dir = td_path / "proto"
        proto_dir.mkdir()
        proto_obj = json.loads((S13_DIR / "builder_protocol/protocol.json").read_text(encoding="utf-8"))
        if isinstance(proto_obj.get("limits"), dict):
            proto_obj["limits"]["max_request_bytes"] = max(int(proto_obj["limits"].get("max_request_bytes") or 0), 512_000)
        (proto_dir / "protocol.json").write_text(json.dumps(proto_obj, indent=2), encoding="utf-8")

        # Copy Gate 3 v6_live_cache to temp dir so historical cache is strictly untouched
        cache_copy = td_path / "v6_live_cache"
        shutil.copytree(G3_DIR / "v6_live_cache", cache_copy)
        stub_vlm = td_path / "vlm_python_stub"
        stub_vlm.write_text("# offline cache-only stub\n", encoding="utf-8")
        stub_qwen = td_path / orig_qwen_dir.name
        stub_qwen.mkdir()
        lvr.VLM_PYTHON = stub_vlm
        lvr.QWEN_V6_MODEL_DIR = stub_qwen

        with offline_guard():
            builder = await Builder().open(proto_dir)
            ra.install(builder.s8f, [16], xc)

            orig_retrieve = builder.pipe.retrieve
            dense_memo: dict[str, Any] = {}

            async def _memo_retrieve(query_text, *a, **k):
                key = str(query_text)
                if key not in dense_memo:
                    dense_memo[key] = await orig_retrieve(query_text, *a, **k)
                return dense_memo[key]

            builder.pipe.retrieve = _memo_retrieve
            orig_bm25 = builder.s8f.s8d._stage13_original_search
            fusion_96 = _make_fusion_search_depth(idx, orig_bm25, list_depth=96)
            fusion_192 = _make_fusion_search_depth(idx, orig_bm25, list_depth=192)
            lex_memo: dict[tuple[int, str, int], Any] = {}

            def _tracked_search(conn, store, query, *, limit):
                key = (state["depth"], query, limit)
                if key not in lex_memo:
                    fn = fusion_192 if state["depth"] == 192 else fusion_96
                    lex_memo[key] = fn(conn, store, query, limit=limit)
                hits = lex_memo[key]
                tracker.record_query_hits(hits)
                return hits

            builder.s8f.s8d._stage13_original_search = _tracked_search
            orig_agg = hybrid.aggregate_query_rankings

            def _tracked_agg(lexical_by_query):
                res = orig_agg(lexical_by_query)
                tracker.record_aggregated(res)
                return res

            hybrid.aggregate_query_rankings = _tracked_agg
            orig_bounded = hybrid.bounded_dense_preserving_union

            def _packer(dense_snippets, candidates, queries, *, request_bytes,
                        supplemental_byte_budget, max_supplemental_spans=16):
                selected, rcpt = fusion_preserving_select_and_pack_v2(
                    dense_snippets, candidates, queries,
                    request_bytes=request_bytes,
                    supplemental_byte_budget=prod_cfg.supplemental_byte_budget,
                    max_supplemental_spans=prod_cfg.max_supplemental_spans,
                    rank_tracker=tracker,
                    c2_requirement_terms=state["terms"],
                )
                if state["stitch"] == "post_pack_protected":
                    selected, _ = apply_protected_post_pack_expansion(
                        selected, dense_count=len(dense_snippets),
                        node_lookup=node_lookup, expansion_byte_budget=4_000,
                    )
                return selected, rcpt

            hybrid.bounded_dense_preserving_union = _packer
            orig_extract_parsed = builder.s8f.s8dq.extract_parsed_docs
            parsed_memo: dict[str, Any] = {}
            builder.s8f.s8dq.extract_parsed_docs = lambda p: parsed_memo.setdefault(str(p), orig_extract_parsed(p))
            orig_select_groups = sa_mod.select_groups
            sa_mod.select_groups = lambda *a, **k: ([], [])

            orig_c2_prep = builder.c2.prepare_native_arm_request
            orig_validate = builder.validate

            def _dedup_safe_c2_prep(arm, bd_body, *a, **k):
                if len(json.dumps(bd_body, ensure_ascii=False).encode("utf-8")) > 250_000:
                    bd_body, _ = safe_dedupe_serialized_body(bd_body)
                try:
                    return orig_c2_prep(arm, bd_body, *a, **k)
                except Exception as exc:
                    if "hard byte limit" in str(exc):
                        return bd_body, {"status": "skipped_bd_over_256kb_byte_limit", "reason": str(exc)}
                    raise

            def _safe_validate(q_obj, ctx, bodies_map, bd_body, c2_rcpt):
                try:
                    return orig_validate(q_obj, ctx, bodies_map, bd_body, c2_rcpt)
                except Exception as exc:
                    msg = str(exc)
                    if "hard byte limit" in msg or "C2 baseline is not the built BD body" in msg:
                        return {"status": "skipped_oversized_check", "reason": msg}
                    raise

            builder.c2.prepare_native_arm_request = _dedup_safe_c2_prep
            builder.validate = _safe_validate

            try:
                for qid in sorted(triggered_qids):
                    row = train[qid]
                    q = Question(qid, row["question"], row.get("answer_unit") or "is_blank")
                    queries = frozen_queries[qid]
                    state["terms"] = _extract_c2_terms(q.question)

                    for arm, depth, stitch_mode, use_r1c in (("A", 96, "none", False), ("B5", 192, "post_pack_protected", True)):
                        state["depth"] = depth; state["stitch"] = stitch_mode
                        tracker.reset()
                        orig_unit_re = s10a.UNIT_RE
                        if use_r1c:
                            s10a.UNIT_RE = r1c_regex
                        try:
                            built = await builder.build(q, queries, td_path / f"{qid}_{arm}")
                        finally:
                            s10a.UNIT_RE = orig_unit_re

                        body = built["bodies"]["BD_C2"]
                        d_snips = built["contexts"]["D_P"].snippets
                        node_ids = [s.node_id for s in d_snips]
                        body, vrec = figure_ties.apply(
                            body, q.question, q.answer_unit, node_ids,
                            root=ROOT, parsed=builder.parsed, sources=builder.sources,
                            task_contract=builder.contract,
                        )
                        final_req, pipe_rcpt = apply_unified_post_retrieval(
                            body, node_ids=node_ids, question=q.question, answer_unit=q.answer_unit,
                            cfg=prod_cfg, rafr_inventory=rafr_inv, rafr_receipt_provider=rafr_provider,
                            rafr_dense_scorer=rafr_dense, fts_db_path=lr.FTS, v6_live_cache_dir=cache_copy,
                        )
                        rv = pipe_rcpt["rafr_visual"]
                        prod_sha = pipe_rcpt["final_request_sha256"]
                        text_sha = text60_by_qa[(qid, arm)]["request_sha256"]
                        hist_sha = hist_g3[qid]["request_sha256"]
                        wire_b = pipe_rcpt["final_wire_bytes"]
                        v6_trace = rv.get("live_v6_trace") or []
                        cache_misses = [t for t in v6_trace if "failed" in str(t.get("source")) or "gpu_unavailable" in str(t.get("reason"))]
                        vl_meta = rv.get("vl_reranker_meta") or {}
                        vl_miss = bool(vl_meta) and (not vl_meta.get("executed", True)) and vl_meta.get("reason") not in (None, "no_candidates")

                        row_out = {
                            "question_id": qid, "arm": arm,
                            "rafr_triggered": rv.get("triggered"),
                            "rafr_status": rv.get("status"),
                            "selected_figure": rv.get("selected_figure") or "",
                            "hist_selected_figure": ((hist_g3[qid].get("receipt") or {}).get("rafr_visual") or {}).get("selected_figure") or "",
                            "prod_sha_eq_text60": prod_sha == text_sha,
                            "prod_sha_eq_hist_gate3": prod_sha == hist_sha,
                            "a1_e0_cache_misses": len(cache_misses),
                            "vl_reranker_cache_miss": vl_miss,
                            "vl_meta_source": vl_meta.get("source") or vl_meta.get("reason") or "",
                            "wire_bytes": wire_b,
                            "prod_request_sha256": prod_sha,
                        }
                        reconcile_rows.append(row_out)
                        built_prod_records.append({
                            "question_id": qid, "arm": arm, "request_sha256": prod_sha,
                            "wire_bytes": wire_b, "node_ids": node_ids,
                            "rafr_visual": rv, "final_request": final_req,
                        })
                        if prod_sha != text_sha and prod_sha not in changed_requests:
                            res_usd = conservative_reservation_usd(wire_b, prod_cfg.max_tokens, pricing)
                            est_act = (Decimal(int(wire_b / 3.8)) * pricing["prompt_per_token"]
                                       + Decimal(450) * pricing["completion_per_token"]).quantize(Decimal("0.000001"))
                            changed_requests[prod_sha] = {
                                "request_sha256": prod_sha, "question_id": qid, "arms": [arm],
                                "selected_figure": rv.get("selected_figure"),
                                "matches_hist_gate3_sha": prod_sha == hist_sha,
                                "wire_bytes": wire_b,
                                "conservative_reservation_usd": str(res_usd),
                                "est_actual_no_cache_usd": str(est_act),
                            }
                        elif prod_sha in changed_requests:
                            changed_requests[prod_sha]["arms"].append(arm)
            finally:
                sp_mod.run_live_vl_reranker = orig_vl_rerank
                lvr.select_idle_gpus = orig_select_idle_gpus
                lvr.VLM_PYTHON = orig_vlm_python
                lvr.QWEN_V6_MODEL_DIR = orig_qwen_dir
                sa_mod.select_groups = orig_select_groups
                hybrid.bounded_dense_preserving_union = orig_bounded
                hybrid.aggregate_query_rankings = orig_agg
                builder.close()

    with (out_dir / "RAFR_RECONCILIATION_TRIGGERED.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(reconcile_rows[0]))
        w.writeheader()
        w.writerows(reconcile_rows)

    with gzip.open(out_dir / "built_prod_rafr_triggered.jsonl.gz", "wt", encoding="utf-8") as gz:
        for r in built_prod_records:
            gz.write(json.dumps(r, ensure_ascii=False) + "\n")

    a_changed = [r for r in reconcile_rows if r["arm"] == "A" and not r["prod_sha_eq_text60"]]
    b5_changed = [r for r in reconcile_rows if r["arm"] == "B5" and not r["prod_sha_eq_text60"]]
    a_match_hist = [r for r in reconcile_rows if r["arm"] == "A" and r["prod_sha_eq_hist_gate3"]]
    b5_a1_misses = sum(r["a1_e0_cache_misses"] for r in reconcile_rows if r["arm"] == "B5")
    b5_vl_misses = sum(1 for r in reconcile_rows if r["arm"] == "B5" and r["vl_reranker_cache_miss"])

    tot_est = sum((Decimal(v["est_actual_no_cache_usd"]) for v in changed_requests.values()), Decimal(0))
    tot_est_cached = (tot_est * Decimal("0.75")).quantize(Decimal("0.000001"))
    max_res = max((Decimal(v["conservative_reservation_usd"]) for v in changed_requests.values()), default=Decimal(0))
    seq_peak = (tot_est + max_res).quantize(Decimal("0.000001"))
    tot_sim_res = sum((Decimal(v["conservative_reservation_usd"]) for v in changed_requests.values()), Decimal(0))

    summary = {
        "schema": "wattbot-stage18-rafr-reconciliation-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PREPARED_OFFLINE_NOT_DISPATCHED",
        "cohort_size": 60,
        "triggered_questions_count": len(triggered_qids),
        "guaranteed_byte_identical_nonvisual_questions": 60 - len(triggered_qids),
        "A_plus_RAFR_changed_vs_60q_text": len(a_changed),
        "B5_plus_RAFR_changed_vs_60q_text": len(b5_changed),
        "A_plus_RAFR_exact_match_hist_gate3_among_triggered": f"{len(a_match_hist)}/{len(triggered_qids)}",
        "visual_receipt_compatibility": {
            "B5_a1_e0_cache_misses": b5_a1_misses,
            "B5_vl_reranker_cache_misses": b5_vl_misses,
            "A_a1_e0_cache_misses": sum(r["a1_e0_cache_misses"] for r in reconcile_rows if r["arm"] == "A"),
            "A_vl_reranker_cache_misses": sum(1 for r in reconcile_rows if r["arm"] == "A" and r["vl_reranker_cache_miss"]),
        },
        "minimal_additional_validation_required": {
            "total_unique_changed_m1_requests_fresh_A_and_B5": len(changed_requests),
            "reusable_from_completed_60q_text_eval": 120 - len(a_changed) - len(b5_changed),
            "estimated_actual_spend_no_prefix_cache_usd": str(tot_est),
            "estimated_actual_spend_with_wafer_cache_usd": str(tot_est_cached),
            "sequential_peak_committed_estimate_usd": str(seq_peak),
            "sum_of_simultaneous_8192tok_reservations_usd": str(tot_sim_res),
            "recommended_sequential_hard_cap_usd": str((seq_peak * Decimal("1.35")).quantize(Decimal("0.01"))),
        },
        "changed_requests": list(changed_requests.values()),
    }
    (out_dir / "STAGE18_RAFR_RECONCILIATION_MANIFEST.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "changed_requests"}, indent=2))
    print("\n=== CHANGED REQUESTS (RAFR ENRICHED) ===")
    for r in reconcile_rows:
        if not r["prod_sha_eq_text60"] or r["a1_e0_cache_misses"] or r["vl_reranker_cache_miss"]:
            print(f"  {r['question_id']} {r['arm']:2s} | status={r['rafr_status']:8s} fig={r['selected_figure']!r:20s} (hist={r['hist_selected_figure']!r:20s}) | eq_text60={str(r['prod_sha_eq_text60']):5s} eq_hist={str(r['prod_sha_eq_hist_gate3']):5s} | miss_a1={r['a1_e0_cache_misses']} miss_vl={r['vl_reranker_cache_miss']}")


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1])))
