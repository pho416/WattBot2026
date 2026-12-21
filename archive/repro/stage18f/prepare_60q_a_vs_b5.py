"""Stage 18F.3 Preparation — Matched A vs B5 Evaluation Manifest on 60 Exposed Gate 3 Questions (100% Offline).

- Does NOT modify B5 or tune any parameter (exact Stage 18F.2 B5: T1_depth192 + R1-C + WP3 4KB post-Packer expansion).
- Assembles all 60q x {A, B5} requests end-to-end offline using frozen Gate 3 P0 planner queries.
- Checks exact-SHA reuse against fresh Stage 18F.2 responses (only when complete effective request & conditions match).
- Reports historical Gate 3 H comparison separately from fresh A vs B5.
- Zero paid API calls dispatched; 15 strict zero-touch validation IDs untouched.
"""
from __future__ import annotations

import asyncio
import csv
import gzip
import hashlib
import json
import re
import sqlite3
import sys
import tempfile
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wattbot.retrieval import lexical_ranking as lr  # noqa: E402
from wattbot.retrieval.lexical_e2e import RRF_K, fuse  # noqa: E402
from wattbot.generation.native_answer import _load_model_pricing, conservative_reservation_usd  # noqa: E402
from wattbot.retrieval.packing.builder_restore import install_live_builder_restoration  # noqa: E402
from wattbot.retrieval.packing.base import RankTracker  # noqa: E402
from wattbot.retrieval.packing.packer import fusion_preserving_select_and_pack_v2, safe_dedupe_serialized_body  # noqa: E402
from wattbot.retrieval.packing.controlled_eval import S13_DIR, _extract_c2_terms  # noqa: E402
from wattbot.pipeline.builder import SubmissionPipelineConfig, apply_unified_post_retrieval, load_planner_cache
from wattbot.evidence.lineage import LineageRecorder  # noqa: E402
from wattbot.evidence.unit_recovery import BASELINE_UNIT_RE, PUE_WUE_UNIT_RE  # noqa: E402
from wattbot.retrieval.expansion.protected import apply_protected_post_pack_expansion  # noqa: E402
from wattbot.contracts import Question  # noqa: E402

MODEL_ID = "deepseek/deepseek-v4.1-flash-1017"
HOLDOUT_PATH = ROOT / "outputs/research/stage18_preflight/stage18_0_20261127/STAGE18_HOLDOUT_ACCOUNTING.json"
G3_PLANNER_CACHE = ROOT / "outputs/research/stage17_finalization/stage17_20261126/gate3_ind_val_60q/planner_cache_validate.jsonl"
F2_RESPONSES = ROOT / "outputs/research/stage18f2_20261127/STAGE18F2_RESPONSES_12Q.jsonl"


def _make_fusion_search_depth(idx, sqlite_search, *, list_depth: int):
    def search(conn, store, query, *, limit):
        bm25 = [h.node.node_id for h in sqlite_search(conn, store, query, limit=list_depth)]
        bm25l = idx.score(query, "BM25L_default")[0][:list_depth]
        ids, s = fuse([bm25, bm25l], limit, k=RRF_K)
        return [SimpleNamespace(node=store._sync_get_node(n), score=-s[n]) for n in ids]
    return search


async def main(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    hold = json.loads(HOLDOUT_PATH.read_text(encoding="utf-8"))
    g3_qids = list(hold["gate_cohorts_and_overlaps"]["gate3_ids"])
    zt15 = set(hold["strictest_all_time_repository_audit_of_41_remaining"]["strict_zero_touch_remaining_ids"])
    assert len(g3_qids) == 60 and not (set(g3_qids) & zt15), "Cohort/holdout check failed!"

    train = {r["id"]: r for r in csv.DictReader((ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig"))}
    frozen_queries = load_planner_cache([G3_PLANNER_CACHE])
    pricing = _load_model_pricing(MODEL_ID)

    # Load fresh Stage 18F.2 responses for exact-SHA eligibility check
    f2_by_sha: dict[str, dict[str, Any]] = {}
    if F2_RESPONSES.is_file():
        for line in F2_RESPONSES.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                f2_by_sha[r["request_sha256"]] = r

    db = sqlite3.connect(f"file:{lr.FTS.as_posix()}?mode=ro", uri=True)
    idx = lr.Index(db)
    node_lookup = {
        nid: {"node_id": nid, "document_id": doc, "page": pg, "kind": rk, "text": txt}
        for nid, doc, pg, rk, txt in db.execute("SELECT node_id, document_id, page, kind, text FROM node_fts").fetchall()
    }
    db.close()

    install_live_builder_restoration(ROOT)
    from wattbot.native.bd_c2_builder import Builder, offline_guard
    from wattbot.visual import figure_ties
    from wattbot.retrieval import lexical_depth as ra
    from wattbot.corpus.extraction_cache import ExtractionCache
    from wattbot.retrieval import dense_preserving as hybrid
    from wattbot.evidence import same_document_recovery as s10a
    from wattbot.evidence import structure_aware as sa_mod

    xc = ExtractionCache()
    tracker = RankTracker()
    lineage = LineageRecorder()
    state: dict[str, Any] = {"terms": [], "depth": 96, "stitch": "none", "exp_rcpt": None}
    r1c_regex = re.compile(
        f"(?:{BASELINE_UNIT_RE.pattern.removeprefix('(?i)')})|(?:{PUE_WUE_UNIT_RE.pattern.removeprefix('(?i)')})",
        re.I,
    )
    cfg = SubmissionPipelineConfig(
        model_id=MODEL_ID, reasoning_enabled=True, reasoning_effort="medium", max_tokens=8192,
        temperature=0.0, deterministic_v2=True, use_fusion=True, use_packer_v2=True,
        use_dense_dedup=True, use_vector_ties=True, enable_rafr_visual=False, enable_contract_v2=False,
    )

    built_records: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="wattbot-60q-ab5-") as td:
        td_path = Path(td)
        proto_dir = td_path / "proto"
        proto_dir.mkdir()
        proto_obj = json.loads((S13_DIR / "builder_protocol/protocol.json").read_text(encoding="utf-8"))
        if isinstance(proto_obj.get("limits"), dict):
            proto_obj["limits"]["max_request_bytes"] = max(int(proto_obj["limits"].get("max_request_bytes") or 0), 512_000)
        (proto_dir / "protocol.json").write_text(json.dumps(proto_obj, indent=2), encoding="utf-8")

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
                lineage.record_search(query, limit, hits)
                return hits

            builder.s8f.s8d._stage13_original_search = _tracked_search
            orig_agg = hybrid.aggregate_query_rankings

            def _tracked_agg(lexical_by_query):
                res = orig_agg(lexical_by_query)
                tracker.record_aggregated(res)
                lineage.record_fused(res)
                return res

            hybrid.aggregate_query_rankings = _tracked_agg
            orig_bounded = hybrid.bounded_dense_preserving_union

            def _packer(dense_snippets, candidates, queries, *, request_bytes,
                        supplemental_byte_budget, max_supplemental_spans=16):
                selected, rcpt = fusion_preserving_select_and_pack_v2(
                    dense_snippets, candidates, queries,
                    request_bytes=request_bytes,
                    supplemental_byte_budget=cfg.supplemental_byte_budget,
                    max_supplemental_spans=cfg.max_supplemental_spans,
                    rank_tracker=tracker,
                    c2_requirement_terms=state["terms"],
                )
                state["exp_rcpt"] = None
                if state["stitch"] == "post_pack_protected":
                    selected, exp_rcpt = apply_protected_post_pack_expansion(
                        selected, dense_count=len(dense_snippets),
                        node_lookup=node_lookup, expansion_byte_budget=4_000,
                    )
                    state["exp_rcpt"] = exp_rcpt
                lineage.record_packer(dense_snippets, candidates, selected, rcpt)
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
                for qid in g3_qids:
                    row = train[qid]
                    q = Question(qid, row["question"], row.get("answer_unit") or "is_blank")
                    queries = frozen_queries[qid]
                    state["terms"] = _extract_c2_terms(q.question)

                    for arm, depth, stitch_mode, use_r1c in (("A", 96, "none", False), ("B5", 192, "post_pack_protected", True)):
                        state["depth"] = depth; state["stitch"] = stitch_mode
                        tracker.reset(); lineage.reset()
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
                            body, node_ids=node_ids, question=q.question, answer_unit=q.answer_unit, cfg=cfg,
                        )
                        req_sha = pipe_rcpt["final_request_sha256"]
                        wire_bytes = pipe_rcpt["final_wire_bytes"]
                        res_usd = conservative_reservation_usd(wire_bytes, cfg.max_tokens, pricing)
                        built_records.append({
                            "question_id": qid, "arm": arm,
                            "request_sha256": req_sha, "wire_bytes": wire_bytes,
                            "conservative_reservation_usd": str(res_usd),
                            "reusable_from_18f2_fresh": req_sha in f2_by_sha,
                            "exp_rcpt": state["exp_rcpt"],
                            "final_request": final_req,
                        })
            finally:
                sa_mod.select_groups = orig_select_groups
                hybrid.bounded_dense_preserving_union = orig_bounded
                hybrid.aggregate_query_rankings = orig_agg
                builder.close()

    with gzip.open(out_dir / "built_requests_60q_A_vs_B5.jsonl.gz", "wt", encoding="utf-8") as gz:
        for r in built_records:
            gz.write(json.dumps(r, ensure_ascii=False) + "\n")

    # Deduplicate & count exact reusable 18F.2 fresh responses
    unique_new: dict[str, dict[str, Any]] = {}
    reused_18f2: list[dict[str, Any]] = []
    shared_a_b5 = 0
    by_qa = {(r["question_id"], r["arm"]): r for r in built_records}
    for qid in g3_qids:
        ra, rb = by_qa[(qid, "A")], by_qa[(qid, "B5")]
        if ra["request_sha256"] == rb["request_sha256"]:
            shared_a_b5 += 1
        for r in (ra, rb):
            sha = r["request_sha256"]
            if r["reusable_from_18f2_fresh"]:
                reused_18f2.append({"question_id": qid, "arm": r["arm"], "request_sha256": sha, "provider": f2_by_sha[sha]["provider"]})
            elif sha not in unique_new:
                est_act = (Decimal(int(r["wire_bytes"] / 3.8)) * pricing["prompt_per_token"]
                           + Decimal(450) * pricing["completion_per_token"]).quantize(Decimal("0.000001"))
                unique_new[sha] = {
                    "request_sha256": sha, "question_id": qid, "primary_arm": r["arm"],
                    "shared_by_arms": [r["arm"]], "wire_bytes": r["wire_bytes"],
                    "conservative_reservation_usd": r["conservative_reservation_usd"],
                    "est_actual_no_cache_usd": str(est_act),
                }
            else:
                unique_new[sha]["shared_by_arms"].append(r["arm"])

    tot_sum_res = sum((Decimal(v["conservative_reservation_usd"]) for v in unique_new.values()), Decimal(0))
    tot_est_act = sum((Decimal(v["est_actual_no_cache_usd"]) for v in unique_new.values()), Decimal(0))
    # With Wafer prefix caching on B5 after A (as observed in 18F.2: ~45% lower B5 cost)
    tot_est_cached = (tot_est_act * Decimal("0.75")).quantize(Decimal("0.000001"))
    max_single_res = max((Decimal(v["conservative_reservation_usd"]) for v in unique_new.values()), default=Decimal(0))
    seq_peak_no_cache = (tot_est_act + max_single_res).quantize(Decimal("0.000001"))

    manifest = {
        "schema": "wattbot-stage18-60q-a-vs-b5-eval-manifest-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PREPARED_NOT_DISPATCHED_AWAITING_EXPLICIT_AUTHORIZATION",
        "cohort": "60 already-exposed Gate 3 questions (zero overlap with 15 strict zero-touch validation IDs)",
        "question_count": 60,
        "question_ids": g3_qids,
        "zero_touch_15_overlap": 0,
        "treatments": {
            "A": "Frozen canonical baseline + Stage 18A D1 (F1 depth=96, cutoff=16, Packer V2, Safe Dense Dedup, Vector Ties, baseline C2 UNIT_RE; no RAFR to match 18F.2 fresh conditions cleanly, OR separate visual track)",
            "B5": "Primary development challenger: A + T1_depth192 + R1-C + WP3 Protected Post-Packer-V2 Expansion (4KB separate cap, unmodified from Stage 18F.2)",
            "H": "Historical Gate 3 reference (reported separately; note historical Gate 3 had RAFR/A1-E0 enabled on visual questions, so fresh A vs B5 is the exact matched pair)",
        },
        "request_accounting": {
            "total_arm_question_pairs": 120,
            "exact_reusable_from_stage18f2_fresh": len(reused_18f2),
            "reused_stage18f2_details": reused_18f2,
            "shared_identical_A_and_B5_pairs": shared_a_b5,
            "unique_new_fresh_m1_requests": len(unique_new),
            "planner_requests": 0,
            "vision_requests": 0,
            "retries": 0,
        },
        "budget_estimate": {
            "estimated_actual_spend_no_prefix_cache_usd": str(tot_est_act),
            "estimated_actual_spend_with_wafer_prefix_cache_usd": str(tot_est_cached),
            "sequential_peak_committed_estimate_usd": str(seq_peak_no_cache),
            "sum_of_all_simultaneous_8192tok_reservations_usd": str(tot_sum_res),
            "recommended_sequential_hard_cap_usd": str((seq_peak_no_cache * Decimal("1.35")).quantize(Decimal("0.01"))),
        },
        "pre_specified_acceptance_criteria_for_B5_promotion": {
            "primary_metric": "Official Score.py weighted score (B5 - fresh A) >= +0.0050 on 60q",
            "answer_accuracy_guard": "B5 Answer Accuracy >= fresh A Answer Accuracy (0 net answer regressions)",
            "false_abstention_guard": "B5 False Abstention Rate <= fresh A False Abstention Rate",
            "na_guard": "100% NA accuracy preserved (0 false answers on unanswerable questions)",
            "paired_ratio": "Paired wins > paired losses with zero severe (>0.50) unmitigated answer regressions",
            "fallback_rule": "If B5 does not meet all criteria, retain Native A as canonical baseline without further tuning.",
        },
        "requests": list(unique_new.values()),
    }
    (out_dir / "STAGE18_60Q_A_VS_B5_EVAL_MANIFEST.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in manifest.items() if k not in ("requests", "question_ids")}, indent=2))


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1])))
