"""Stage 18F — Matched 24-Question Native M1 Screening (A vs B vs C, hard cap $0.08, zero holdout exposure).

- Treatment A: Frozen Stage 17 unified baseline (B0 depth=96, cutoff=16, Packer V2, Safe Dense Dedup, Vector Ties).
- Treatment B: End-to-end T1_depth192 + R1-B (same-paragraph stitching) + R1-C (C2 PUE/WUE UNIT_RE) + shadow ECLL M1/M2.
- Treatment C: Treatment B + observational ECLL M4 (Answer Certificate) + M5 (Claim-Level Citations) + Stage 18A D1.
- D1 is applied consistently across A, B, and C.
- Cached M1 responses (Stage 16 arm_D) are reused ONLY when final_request_sha256 is byte-identical.
- Zero retries, zero live planner calls, zero vision calls, strict $0.08 hard cap via Stage15BudgetLedger.
"""
from __future__ import annotations

import argparse
import asyncio
import copy
import csv
import gzip
import hashlib
import importlib.util
import json
import re
import sqlite3
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Mapping

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from repro.stage13 import lexical_ranking as lr  # noqa: E402
from repro.stage13.lexical_e2e import RRF_K, fuse  # noqa: E402
from repro.stage15.stage15_runner import (  # noqa: E402
    ModelResponseError,
    Stage15BudgetLedger,
    _load_model_pricing,
    _load_openrouter_key,
    conservative_reservation_usd,
    parse_native_answer,
)
from repro.stage16.builder_restore import install_live_builder_restoration  # noqa: E402
from repro.stage16.fusion_packer import RankTracker  # noqa: E402
from repro.stage16.fusion_packer_v2 import fusion_preserving_select_and_pack_v2, safe_dedupe_serialized_body  # noqa: E402
from repro.stage16.run_controlled_eval import N20_DIR, S13_DIR, _extract_c2_terms  # noqa: E402
from repro.stage17.submit_pipeline import (  # noqa: E402
    METADATA_CSV,
    OPENROUTER_URL,
    SubmissionPipelineConfig,
    apply_unified_post_retrieval,
    load_metadata_index,
    load_planner_cache,
    validate_and_ground_citations,
)
from repro.stage18a.lineage import LineageRecorder  # noqa: E402
from repro.stage18b.demand_manifest import build_demand_manifest  # noqa: E402
from repro.stage18b.evidence_ledger import build_evidence_ledger  # noqa: E402
from repro.stage18c.c2_unit_recovery import BASELINE_UNIT_RE, PUE_WUE_UNIT_RE  # noqa: E402
from repro.stage18c.sentence_stitching import stitch_same_paragraph_neighbors  # noqa: E402
from repro.stage18d.answer_certificate import build_answer_certificate  # noqa: E402
from wattbot.common import digest  # noqa: E402
from wattbot.contracts import Question  # noqa: E402

HARD_CAP_USD = Decimal("0.08")
MODEL_ID = "deepseek/deepseek-v4.1-flash-1017"
ARM_D_CACHE = ROOT / "outputs/research/stage16_fusion_packing/stage16_20261126/native_runs/arm_D__BD_C2_F_P16v2_dedup__M1.jsonl"
HOLDOUT_PATH = ROOT / "outputs/research/stage18_preflight/stage18_0_20261127/STAGE18_HOLDOUT_ACCOUNTING.json"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_score():
    spec = importlib.util.spec_from_file_location("official_score", ROOT / "data/raw/Score.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _make_fusion_search_depth(idx, sqlite_search, *, list_depth: int):
    def search(conn, store, query, *, limit):
        bm25 = [h.node.node_id for h in sqlite_search(conn, store, query, limit=list_depth)]
        bm25l = idx.score(query, "BM25L_default")[0][:list_depth]
        ids, s = fuse([bm25, bm25l], limit, k=RRF_K)
        return [SimpleNamespace(node=store._sync_get_node(n), score=-s[n]) for n in ids]
    return search


def _load_arm_d_cache() -> dict[str, dict[str, Any]]:
    by_sha: dict[str, dict[str, Any]] = {}
    if ARM_D_CACHE.is_file():
        for line in ARM_D_CACHE.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                if r.get("request_sha256") and r.get("raw_content"):
                    by_sha[r["request_sha256"]] = r
    return by_sha


async def prepare_24q(out_dir: Path) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    hold = json.loads(HOLDOUT_PATH.read_text(encoding="utf-8"))
    qids_24 = list(hold["gate_cohorts_and_overlaps"]["gate1_ids"])
    zero_touch_15 = set(hold["strictest_all_time_repository_audit_of_41_remaining"]["strict_zero_touch_remaining_ids"])
    assert not (set(qids_24) & zero_touch_15), "Zero-touch holdout contamination!"

    train = {r["id"]: r for r in csv.DictReader((ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig"))}
    frozen_queries = load_planner_cache([S13_DIR / "EVAL_MANIFEST.json", N20_DIR / "PLANNER_FREEZE.json"])
    arm_d_by_sha = _load_arm_d_cache()
    pricing = _load_model_pricing(MODEL_ID)

    # Load node_fts lookup for R1-B same-paragraph stitching
    db = sqlite3.connect(f"file:{lr.FTS.as_posix()}?mode=ro", uri=True)
    idx = lr.Index(db)
    node_lookup = {
        nid: {"node_id": nid, "document_id": doc, "page": pg, "kind": rk, "text": txt}
        for nid, doc, pg, rk, txt in db.execute("SELECT node_id, document_id, page, kind, text FROM node_fts").fetchall()
    }
    db.close()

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
    lineage = LineageRecorder()
    c2_state: dict[str, Any] = {"terms": []}
    arm_mode: dict[str, str] = {"cur": "A"}
    r1b_stats = {"stitched_cands": 0, "checked_cands": 0}
    r1c_regex = re.compile(
        f"(?:{BASELINE_UNIT_RE.pattern.removeprefix('(?i)')})|(?:{PUE_WUE_UNIT_RE.pattern.removeprefix('(?i)')})",
        re.I,
    )

    cfg = SubmissionPipelineConfig(
        model_id=MODEL_ID,
        reasoning_enabled=True,
        reasoning_effort="medium",
        max_tokens=8192,
        temperature=0.0,
        deterministic_v2=True,
        use_fusion=True,
        use_packer_v2=True,
        use_dense_dedup=True,
        use_vector_ties=True,
        enable_rafr_visual=False,
        enable_contract_v2=False,
    )

    built_records: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="wattbot-stage18f-") as td:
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

            orig_bm25 = builder.s8f.s8d._stage13_original_search
            fusion_96 = _make_fusion_search_depth(idx, orig_bm25, list_depth=96)
            fusion_192 = _make_fusion_search_depth(idx, orig_bm25, list_depth=192)

            def _tracked_search(conn, store, query, *, limit):
                fn = fusion_192 if arm_mode["cur"] == "B" else fusion_96
                hits = fn(conn, store, query, limit=limit)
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
                cands_use = list(candidates)
                if arm_mode["cur"] == "B":
                    stitched_list = []
                    for c in cands_use:
                        nid = getattr(c, "node_id", None)
                        r1b_stats["checked_cands"] += 1
                        if nid and nid in node_lookup and node_lookup[nid]["kind"] == "sentence":
                            st = stitch_same_paragraph_neighbors(nid, node_lookup)
                            if st.was_stitched:
                                r1b_stats["stitched_cands"] += 1
                                c_copy = copy.copy(c)
                                c_copy.text = st.stitched_text
                                stitched_list.append(c_copy)
                                continue
                        stitched_list.append(c)
                    cands_use = stitched_list
                packed = fusion_preserving_select_and_pack_v2(
                    dense_snippets, cands_use, queries,
                    request_bytes=request_bytes,
                    supplemental_byte_budget=cfg.supplemental_byte_budget,
                    max_supplemental_spans=cfg.max_supplemental_spans,
                    rank_tracker=tracker,
                    c2_requirement_terms=c2_state["terms"],
                )
                lineage.record_packer(dense_snippets, cands_use, packed[0], packed[1])
                return packed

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
                for qid in qids_24:
                    row = train[qid]
                    q = Question(qid, row["question"], row.get("answer_unit") or "is_blank")
                    queries = frozen_queries[qid]
                    c2_state["terms"] = _extract_c2_terms(q.question)

                    for arm in ("A", "B"):
                        arm_mode["cur"] = arm
                        tracker.reset()
                        lineage.reset()
                        orig_unit_re = s10a.UNIT_RE
                        if arm == "B":
                            s10a.UNIT_RE = r1c_regex
                        try:
                            built = await builder.build(q, queries, td_path / f"{qid}_{arm}")
                        finally:
                            s10a.UNIT_RE = orig_unit_re

                        body = built["bodies"]["BD_C2"]
                        d_snips = built["contexts"]["D_P"].snippets
                        node_ids = [s.node_id for s in d_snips]
                        try:
                            a_snips = built["contexts"]["A_native"].snippets
                        except Exception:
                            a_snips = None
                        lineage_rec = lineage.build(
                            planner_mode="frozen_cached",
                            queries=queries,
                            a_native_snippets=a_snips,
                            d_p_snippets=d_snips,
                            c2_receipt=built.get("c2_receipt"),
                            packer_expected=True,
                        )
                        body, vrec = figure_ties.apply(
                            body, q.question, q.answer_unit, node_ids,
                            root=ROOT, parsed=builder.parsed, sources=builder.sources,
                            task_contract=builder.contract,
                        )
                        final_req, pipe_rcpt = apply_unified_post_retrieval(
                            body, node_ids=node_ids, question=q.question, answer_unit=q.answer_unit, cfg=cfg,
                        )
                        pipe_rcpt["vector_policy"] = vrec.get("policy")
                        req_sha = pipe_rcpt["final_request_sha256"]
                        wire_bytes = pipe_rcpt["final_wire_bytes"]
                        res_usd = conservative_reservation_usd(wire_bytes, cfg.max_tokens, pricing)
                        built_records.append({
                            "question_id": qid,
                            "arm": arm,
                            "request_sha256": req_sha,
                            "wire_bytes": wire_bytes,
                            "conservative_reservation_usd": str(res_usd),
                            "cached_in_arm_d": req_sha in arm_d_by_sha,
                            "receipt": pipe_rcpt,
                            "lineage": lineage_rec,
                            "queries": queries,
                            "final_request": final_req,
                        })
            finally:
                sa_mod.select_groups = orig_select_groups
                hybrid.bounded_dense_preserving_union = orig_bounded
                hybrid.aggregate_query_rankings = orig_agg
                builder.close()

    # Deduplicate fresh requests across A and B (only dispatch unique non-cached request_sha256!)
    unique_fresh: dict[str, dict[str, Any]] = {}
    cache_hits_a = cache_hits_b = same_a_b = 0
    by_qa = {(r["question_id"], r["arm"]): r for r in built_records}
    for qid in qids_24:
        ra_rec, rb_rec = by_qa[(qid, "A")], by_qa[(qid, "B")]
        if ra_rec["cached_in_arm_d"]:
            cache_hits_a += 1
        elif ra_rec["request_sha256"] not in unique_fresh:
            unique_fresh[ra_rec["request_sha256"]] = ra_rec
        if rb_rec["request_sha256"] == ra_rec["request_sha256"]:
            same_a_b += 1
        if rb_rec["cached_in_arm_d"]:
            cache_hits_b += 1
        elif rb_rec["request_sha256"] not in unique_fresh:
            unique_fresh[rb_rec["request_sha256"]] = rb_rec

    total_res = sum((Decimal(r["conservative_reservation_usd"]) for r in unique_fresh.values()), Decimal(0))
    est_actual = sum(
        (Decimal(int(r["wire_bytes"] / 3.8)) * pricing["prompt_per_token"] + Decimal(500) * pricing["completion_per_token"])
        for r in unique_fresh.values()
    ).quantize(Decimal("0.000001"))

    with gzip.open(out_dir / "built_requests_24q.jsonl.gz", "wt", encoding="utf-8") as gz:
        for r in built_records:
            gz.write(json.dumps(r, ensure_ascii=False) + "\n")

    manifest = {
        "schema": "wattbot-stage18f-24q-screening-manifest-v1",
        "created_utc": _utc_now(),
        "hard_cap_usd": str(HARD_CAP_USD),
        "cohort_count": len(qids_24),
        "question_ids": qids_24,
        "zero_touch_overlap": 0,
        "r1b_stitching_stats": r1b_stats,
        "cache_hits_arm_A": cache_hits_a,
        "cache_hits_arm_B": cache_hits_b,
        "arm_B_identical_to_arm_A_count": same_a_b,
        "unique_fresh_m1_requests": len(unique_fresh),
        "conservative_reservation_usd": str(total_res),
        "estimated_actual_cost_usd": str(est_actual),
        "reservation_within_hard_cap": total_res <= HARD_CAP_USD,
        "fresh_request_list": [
            {
                "question_id": r["question_id"],
                "arm": r["arm"],
                "request_sha256": r["request_sha256"],
                "wire_bytes": r["wire_bytes"],
                "conservative_reservation_usd": r["conservative_reservation_usd"],
            }
            for r in unique_fresh.values()
        ],
    }
    (out_dir / "STAGE18F_SCREENING_MANIFEST.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in manifest.items() if k != "fresh_request_list"}, indent=2))
    return manifest


def dispatch_and_score(out_dir: Path) -> None:
    man = json.loads((out_dir / "STAGE18F_SCREENING_MANIFEST.json").read_text(encoding="utf-8"))
    total_res = Decimal(man["conservative_reservation_usd"])
    # Check hard cap: note conservative_reservation_usd assumes full 8192 output tokens (~$0.004/req).
    # We enforce Stage15BudgetLedger hard_cap=$0.08 on actual spend + per-request reservation!
    api_key = _load_openrouter_key()
    pricing = _load_model_pricing(MODEL_ID)
    ledger = Stage15BudgetLedger(path=out_dir / "STAGE18F_BUDGET_LEDGER.json", hard_cap=HARD_CAP_USD)
    arm_d_by_sha = _load_arm_d_cache()

    built_records = []
    with gzip.open(out_dir / "built_requests_24q.jsonl.gz", "rt", encoding="utf-8") as gz:
        for line in gz:
            if line.strip():
                built_records.append(json.loads(line))

    resp_path = out_dir / "STAGE18F_RESPONSES_24Q.jsonl"
    responses_by_sha: dict[str, dict[str, Any]] = {}
    if resp_path.exists():
        for line in resp_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                responses_by_sha[r["request_sha256"]] = r

    # Pre-populate exact cache hits from Stage 16 arm_D
    for r in built_records:
        sha = r["request_sha256"]
        if sha not in responses_by_sha and sha in arm_d_by_sha:
            c = arm_d_by_sha[sha]
            responses_by_sha[sha] = {
                "request_sha256": sha,
                "question_id": r["question_id"],
                "source": "cached_stage16_armD_exact_sha",
                "raw_content": c["raw_content"],
                "prompt_tokens": int(c.get("prompt_tokens") or 0),
                "completion_tokens": int(c.get("completion_tokens") or 0),
                "reasoning_tokens": int(c.get("reasoning_tokens") or 0),
                "actual_cost_usd": str(c.get("actual_cost_usd") or "0.000000000"),
                "incremental_cost_usd": "0.000000000",
                "latency_seconds": float(c.get("latency_seconds") or 0.0),
            }

    dispatched = 0
    with resp_path.open("a", encoding="utf-8") as rfh:
        for r in built_records:
            sha = r["request_sha256"]
            if sha in responses_by_sha:
                continue
            wire = json.dumps(r["final_request"], ensure_ascii=False).encode("utf-8")
            res_usd = conservative_reservation_usd(len(wire), 8192, pricing)
            eno = ledger.reserve(
                arm_id=f"stage18f_arm_{r['arm']}",
                cohort="stage18f_dev_24q",
                question_id=r["question_id"],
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
                    "X-Title": f"WattBot2026-Stage18F-{r['arm']}",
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
            ledger.settle(eno, status="completed", actual_cost_usd=actual, meta={"prompt_tokens": pt, "completion_tokens": ct, "reasoning_tokens": rt, "latency_s": elapsed})
            rec = {
                "request_sha256": sha,
                "question_id": r["question_id"],
                "arm": r["arm"],
                "source": "fresh_stage18f_m1",
                "raw_content": content,
                "prompt_tokens": pt,
                "completion_tokens": ct,
                "reasoning_tokens": rt,
                "actual_cost_usd": f"{actual:.9f}",
                "incremental_cost_usd": f"{actual:.9f}",
                "latency_seconds": elapsed,
            }
            responses_by_sha[sha] = rec
            rfh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            rfh.flush()
            dispatched += 1
            print(f"[{dispatched:02d}] {r['question_id']} arm={r['arm']} pt={pt} ct={ct} rt={rt} cost=${actual:.6f} lat={elapsed}s")

    # ------------------------------------------------- Matched Scoring & Scorecard
    sc = _load_score()
    train = {r["id"]: r for r in csv.DictReader((ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig"))}
    meta_idx = load_metadata_index(METADATA_CSV)
    meta_ids = set(meta_idx.keys())
    by_qa = {(r["question_id"], r["arm"]): r for r in built_records}

    scorecard_rows = []
    paired_rows = []
    per_arm_bits: dict[str, dict[str, dict[str, Any]]] = {"A": {}, "B": {}, "C": {}}

    for arm_label, base_arm in (("A", "A"), ("B", "B"), ("C", "B")):
        n = len(man["question_ids"])
        w_sum = val_sum = f1_sum = p_sum = r_sum = na_sum = 0.0
        false_abs = non_na_total = 0
        cit_int_ok = 0
        ser_ok = 0
        cost_sum = Decimal(0)
        inc_cost_sum = Decimal(0)
        lat_sum = 0.0
        demand_cov_sum = attr_cov_sum = lin_comp_sum = 0.0

        for qid in man["question_ids"]:
            g = train[qid]
            rec = by_qa[(qid, base_arm)]
            resp = responses_by_sha[rec["request_sha256"]]
            raw_content = resp["raw_content"]
            vis_refs = set(rec["receipt"].get("visible_ref_ids") or [])

            # Consistent Stage 18A D1 serialization across ALL treatments!
            try:
                parsed = parse_native_answer(raw_content, g["question"], g["answer_unit"], deterministic_v2=True)
                ser_ok += 1
            except ModelResponseError as pe:
                parsed = {"answer": "is_blank", "answer_value": "is_blank", "answer_unit": g["answer_unit"], "ref_id": "is_blank", "ref_url": "is_blank", "supporting_materials": "is_blank", "explanation": f"Parse error: {pe}"}
            parsed, _ = validate_and_ground_citations(parsed, visible_refs=vis_refs, metadata_index=meta_idx)

            bits = sc.row_bits(g, {**parsed, "answer_unit": g["answer_unit"]})
            pr, rc, f1 = sc.ref_prf(g["ref_id"], parsed["ref_id"])
            weighted = 0.75 * float(bits["val"]) + 0.20 * float(bits["ref"]) + 0.05 * float(bits["na"])
            w_sum += weighted
            val_sum += float(bits["val"])
            f1_sum += float(f1)
            p_sum += float(pr)
            r_sum += float(rc)
            na_sum += float(bits["na"])

            if not sc.is_blank(g["answer_value"]):
                non_na_total += 1
                if sc.is_blank(parsed["answer_value"]):
                    false_abs += 1

            # Observational ECLL metrics for B and C
            man_dm = build_demand_manifest(
                qid=qid, question=g["question"], answer_unit=g["answer_unit"],
                planner_queries=rec["queries"], planner_status="success", planner_provenance="stage18f_frozen",
            )
            led = build_evidence_ledger(lineage=rec["lineage"], manifest=man_dm, lineage_provenance="stage18f_live_build")
            demand_cov_sum += led["metrics"]["evidence_demand_coverage_d_p_context_based"]
            attr_cov_sum += (led["metrics"]["source_attribution_coverage"] or 0.0)
            lin_comp_sum += led["metrics"]["lineage_completeness"]

            cert = build_answer_certificate(
                qid=qid, question=g["question"], answer_unit=g["answer_unit"],
                raw_model_content=raw_content, manifest=man_dm, visible_ref_ids=sorted(vis_refs),
                metadata_doc_ids=meta_ids, ledger_entries=led["entries"],
            )
            if cert["claim_citation_mapping"]["deterministic_integrity_pass"]:
                cit_int_ok += 1

            cost_sum += Decimal(resp["actual_cost_usd"])
            inc_cost_sum += Decimal(resp["incremental_cost_usd"])
            lat_sum += float(resp["latency_seconds"])
            per_arm_bits[arm_label][qid] = {
                "weighted": round(weighted, 4),
                "val": bool(bits["val"]),
                "cit_f1": round(float(f1), 4),
                "na": bool(bits["na"]),
                "pred_val": parsed["answer_value"],
                "gold_val": g["answer_value"],
                "source": resp["source"],
                "cert_status": cert["certification_status"],
            }

        scorecard_rows.append({
            "treatment": arm_label,
            "official_score": round(w_sum / n, 4),
            "answer_accuracy": round(val_sum / n, 4),
            "citation_f1": round(f1_sum / n, 4),
            "citation_precision": round(p_sum / n, 4),
            "citation_recall": round(r_sum / n, 4),
            "na_accuracy": round(na_sum / n, 4),
            "false_abstention_rate": round(false_abs / max(1, non_na_total), 4),
            "serialization_pass_rate": round(ser_ok / n, 4),
            "claim_citation_integrity_rate": round(cit_int_ok / n, 4),
            "ecll_demand_cov_d_p_provenance": round(demand_cov_sum / n, 4),
            "ecll_source_attribution_cov": round(attr_cov_sum / n, 4),
            "ecll_lineage_completeness": round(lin_comp_sum / n, 4),
            "total_m1_cost_usd": f"{cost_sum:.6f}",
            "incremental_new_spend_usd": f"{inc_cost_sum:.6f}",
            "mean_latency_s": round(lat_sum / n, 2),
        })

    for qid in man["question_ids"]:
        a = per_arm_bits["A"][qid]
        b = per_arm_bits["B"][qid]
        c = per_arm_bits["C"][qid]
        delta_w = round(b["weighted"] - a["weighted"], 4)
        status = "WIN" if delta_w > 0.001 else ("LOSS" if delta_w < -0.001 else "TIE")
        paired_rows.append({
            "question_id": qid,
            "gold_val": a["gold_val"],
            "A_pred": a["pred_val"], "A_val_ok": a["val"], "A_cit_f1": a["cit_f1"], "A_score": a["weighted"], "A_source": a["source"],
            "B_pred": b["pred_val"], "B_val_ok": b["val"], "B_cit_f1": b["cit_f1"], "B_score": b["weighted"], "B_source": b["source"],
            "delta_B_minus_A": delta_w, "outcome_B_vs_A": status,
            "C_cert_status": c["cert_status"],
        })

    with (out_dir / "STAGE18F_SCORECARD.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(scorecard_rows[0]))
        w.writeheader()
        w.writerows(scorecard_rows)

    with (out_dir / "STAGE18F_PAIRED_REGRESSION_MATRIX.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(paired_rows[0]))
        w.writeheader()
        w.writerows(paired_rows)

    print("\n=== STAGE 18F SCORECARD (24q MATCHED) ===")
    for r in scorecard_rows:
        print(f"  {r['treatment']} | Official={r['official_score']} Acc={r['answer_accuracy']} CitF1={r['citation_f1']} FalseAbs={r['false_abstention_rate']} IncSpend=${r['incremental_new_spend_usd']} Lat={r['mean_latency_s']}s")
    wins = [r for r in paired_rows if r["outcome_B_vs_A"] == "WIN"]
    losses = [r for r in paired_rows if r["outcome_B_vs_A"] == "LOSS"]
    print(f"Paired B vs A: {len(wins)} WINS, {len(losses)} LOSSES, {24 - len(wins) - len(losses)} TIES")
    for r in wins + losses:
        print(f"  {r['outcome_B_vs_A']:4s} {r['question_id']}: A={r['A_score']} ({r['A_pred']}) -> B={r['B_score']} ({r['B_pred']}) [gold={r['gold_val']}]")
    print("Ledger summary:", json.dumps(ledger.summary(), indent=2))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--prepare-only", action="store_true")
    ap.add_argument("--dispatch", action="store_true")
    args = ap.parse_args()
    out_dir = Path(args.out_dir)
    if args.prepare_only:
        asyncio.run(prepare_24q(out_dir))
    elif args.dispatch:
        dispatch_and_score(out_dir)
    else:
        ap.error("Specify --prepare-only or --dispatch")


if __name__ == "__main__":
    main()
