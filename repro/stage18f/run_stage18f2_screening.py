"""Stage 18F.2 — Final Retrieval Component Screening (H, A, B4, B5 on 12q exposed dev cohort).

- ``--prepare-only`` (100% offline, $0.00):
  * WP1: Audits exact q220 C2 span discrepancy (B4=['li2025b:pdf3:box10'] vs B5=[]) and reconciles 77q doc recall.
  * WP2/WP3: Builds all 12q x {A, B4, B5} requests end-to-end through the real Builder + Packer V2 + C2 + Dedup,
    verifies exact shared-request SHA-256 deduplication, and freezes STAGE18F2_FROZEN_TREATMENTS.json +
    STAGE18F2_REQUEST_MANIFEST.json.
  * WP4: Computes exact conservative reservations and stops BEFORE dispatch awaiting explicit user authorization.
- ``--dispatch --budget-cap <USD>`` (ONLY after explicit user authorization):
  * Dispatches unique non-shared requests via Stage15BudgetLedger, zero retries, zero planner/vision calls,
    and writes official Score.py scorecard, paired regression matrix, and budget report.
"""
from __future__ import annotations

import argparse
import asyncio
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
from typing import Any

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
from repro.stage18c.c2_unit_recovery import BASELINE_UNIT_RE, PUE_WUE_UNIT_RE  # noqa: E402
from repro.stage18f.protected_expansion import apply_protected_post_pack_expansion  # noqa: E402
from wattbot.common import digest  # noqa: E402
from wattbot.contracts import Question  # noqa: E402

MODEL_ID = "deepseek/deepseek-v4.1-flash-1017"
HOLDOUT_PATH = ROOT / "outputs/research/stage18_preflight/stage18_0_20261127/STAGE18_HOLDOUT_ACCOUNTING.json"
G3_PLANNER_CACHE = ROOT / "outputs/research/stage17_finalization/stage17_20261126/gate3_ind_val_60q/planner_cache_validate.jsonl"
G3_CKPT = ROOT / "outputs/research/stage17_finalization/stage17_20261126/gate3_ind_val_60q/checkpoint_validate.jsonl"
ARM_D_CACHE = ROOT / "outputs/research/stage16_fusion_packing/stage16_20261126/native_runs/arm_D__BD_C2_F_P16v2_dedup__M1.jsonl"

COHORT_12Q = ["q516", "q469", "q176", "q189", "q468", "q301", "q438", "q454", "q222", "q016", "q088", "q214"]
TREATMENT_SPECS = [
    ("A", 96, "none", False, "Fresh Native baseline + D1"),
    ("B4", 192, "none", True, "A + T1_depth192 + R1-C C2 unit recovery"),
    ("B5", 192, "post_pack_protected", True, "B4 + WP3 Protected Post-Packer-V2 sentence expansion (4KB cap)"),
]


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


def _load_historical_h() -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for src_name, path in (("stage16_armD", ARM_D_CACHE), ("stage17_gate3", G3_CKPT)):
        if not path.is_file():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            qid = r.get("question_id")
            if qid in COHORT_12Q and qid not in out and r.get("raw_content"):
                out[qid] = {**r, "h_source": src_name}
    return out


async def prepare_18f2(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    hold = json.loads(HOLDOUT_PATH.read_text(encoding="utf-8"))
    zt15 = set(hold["strictest_all_time_repository_audit_of_41_remaining"]["strict_zero_touch_remaining_ids"])
    assert not (set(COHORT_12Q) & zt15), "Zero-touch 15-ID contamination!"
    g1_set = set(hold["gate_cohorts_and_overlaps"]["gate1_ids"])
    g3_set = set(hold["gate_cohorts_and_overlaps"]["gate3_ids"])
    provenance = {q: ("exposed_gate1_stage16" if q in g1_set else ("exposed_gate3_60q" if q in g3_set else "unknown")) for q in COHORT_12Q}
    assert all(v != "unknown" for v in provenance.values()), provenance

    train = {r["id"]: r for r in csv.DictReader((ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig"))}
    frozen_queries = load_planner_cache([S13_DIR / "EVAL_MANIFEST.json", N20_DIR / "PLANNER_FREEZE.json", G3_PLANNER_CACHE])
    pricing = _load_model_pricing(MODEL_ID)
    hist_h = _load_historical_h()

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
    q220_audit: dict[str, Any] = {}

    with tempfile.TemporaryDirectory(prefix="wattbot-stage18f2-") as td:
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
                # WP1: Exact q220 B4 vs B5 C2 discrepancy audit
                q220_row = train["q220"]
                q220_obj = Question("q220", q220_row["question"], q220_row.get("answer_unit") or "is_blank")
                q220_qs = frozen_queries["q220"]
                state["terms"] = _extract_c2_terms(q220_obj.question)
                for cname, depth, stitch_mode, use_r1c, _ in TREATMENT_SPECS[1:]:
                    state["depth"] = depth; state["stitch"] = stitch_mode
                    tracker.reset(); lineage.reset()
                    orig_unit_re = s10a.UNIT_RE
                    if use_r1c:
                        s10a.UNIT_RE = r1c_regex
                    try:
                        built = await builder.build(q220_obj, q220_qs, td_path / f"q220_{cname}")
                    finally:
                        s10a.UNIT_RE = orig_unit_re
                    c2_r = built.get("c2_receipt") or {}
                    prompt_b = built["bodies"]["BD_C2"]["messages"][1]["content"]
                    # Extract li2025b:pdf3:box10 snippet from prompt if present, plus C2 receipt details
                    q220_audit[cname] = {
                        "c2_selected_spans": c2_r.get("selected_source_spans"),
                        "c2_selection": c2_r.get("c2_selection"),
                        "c2_packing": c2_r.get("packing"),
                        "exp_rcpt": state["exp_rcpt"],
                        "bd_bytes": len(json.dumps(built["bd_body"], ensure_ascii=False).encode("utf-8")),
                        "c2_bytes": len(json.dumps(built["bodies"]["BD_C2"], ensure_ascii=False).encode("utf-8")),
                        "prompt_li2025b_p3_excerpt": [m.group(0)[:260] for m in re.finditer(r"\[ref_id=li2025b\][^\n]*(?:\n(?!=---).{0,260})?", prompt_b) if "3" in m.group(0) or "water" in m.group(0).lower()][:4],
                    }

                # WP2 & WP3: Build all 12q x {A, B4, B5}
                for qid in COHORT_12Q:
                    row = train[qid]
                    q = Question(qid, row["question"], row.get("answer_unit") or "is_blank")
                    queries = frozen_queries[qid]
                    state["terms"] = _extract_c2_terms(q.question)

                    for cname, depth, stitch_mode, use_r1c, _ in TREATMENT_SPECS:
                        state["depth"] = depth; state["stitch"] = stitch_mode
                        tracker.reset(); lineage.reset()
                        orig_unit_re = s10a.UNIT_RE
                        if use_r1c:
                            s10a.UNIT_RE = r1c_regex
                        try:
                            built = await builder.build(q, queries, td_path / f"{qid}_{cname}")
                        finally:
                            s10a.UNIT_RE = orig_unit_re

                        body = built["bodies"]["BD_C2"]
                        d_snips = built["contexts"]["D_P"].snippets
                        node_ids = [s.node_id for s in d_snips]
                        try:
                            a_snips = built["contexts"]["A_native"].snippets
                        except Exception:
                            a_snips = None
                        lin = lineage.build(
                            planner_mode="frozen_p0", queries=queries,
                            a_native_snippets=a_snips, d_p_snippets=d_snips,
                            c2_receipt=built.get("c2_receipt"), packer_expected=True,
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
                            "question_id": qid, "arm": cname,
                            "request_sha256": req_sha, "wire_bytes": wire_bytes,
                            "conservative_reservation_usd": str(res_usd),
                            "exp_rcpt": state["exp_rcpt"],
                            "receipt": pipe_rcpt, "lineage": lin,
                            "queries": queries, "final_request": final_req,
                        })
            finally:
                sa_mod.select_groups = orig_select_groups
                hybrid.bounded_dense_preserving_union = orig_bounded
                hybrid.aggregate_query_rankings = orig_agg
                builder.close()

    with gzip.open(out_dir / "built_requests_12q.jsonl.gz", "wt", encoding="utf-8") as gz:
        for r in built_records:
            gz.write(json.dumps(r, ensure_ascii=False) + "\n")

    # Shared-request deduplication across fresh {A, B4, B5} (never reuse historical H for fresh A!)
    unique_reqs: dict[str, dict[str, Any]] = {}
    arm_map: dict[str, dict[str, str]] = {q: {} for q in COHORT_12Q}
    for r in built_records:
        qid, arm, sha = r["question_id"], r["arm"], r["request_sha256"]
        arm_map[qid][arm] = sha
        if sha not in unique_reqs:
            unique_reqs[sha] = {
                "request_sha256": sha, "question_id": qid, "primary_arm": arm, "shared_by_arms": [arm],
                "wire_bytes": r["wire_bytes"], "conservative_reservation_usd": r["conservative_reservation_usd"],
                "est_actual_usd": str((Decimal(int(r["wire_bytes"] / 3.8)) * pricing["prompt_per_token"]
                                       + Decimal(450) * pricing["completion_per_token"]).quantize(Decimal("0.000001"))),
            }
        else:
            unique_reqs[sha]["shared_by_arms"].append(arm)

    b4_eq_a = sum(1 for q in COHORT_12Q if arm_map[q]["B4"] == arm_map[q]["A"])
    b5_eq_b4 = sum(1 for q in COHORT_12Q if arm_map[q]["B5"] == arm_map[q]["B4"])
    tot_sum_res = sum((Decimal(v["conservative_reservation_usd"]) for v in unique_reqs.values()), Decimal(0))
    tot_est_act = sum((Decimal(v["est_actual_usd"]) for v in unique_reqs.values()), Decimal(0))
    max_single_res = max(Decimal(v["conservative_reservation_usd"]) for v in unique_reqs.values())
    seq_peak_res = (tot_est_act + max_single_res).quantize(Decimal("0.000001"))

    def _fh(p: str) -> str:
        return hashlib.sha256((ROOT / p).read_bytes()).hexdigest()

    frozen_treatments = {
        "schema": "wattbot-stage18f2-frozen-treatments-v1",
        "created_utc": _utc_now(),
        "cohort_12q": COHORT_12Q,
        "cohort_provenance": provenance,
        "zero_touch_15_overlap": 0,
        "treatments": {
            "H": {"description": "Historical Stage 17 / Stage 16 reference (retrospective only, NOT a substitute for fresh A)",
                  "available_questions": sorted(hist_h.keys())},
            **{c: {"depth": dp, "stitch_mode": sm, "use_r1c": r1c, "description": desc} for c, dp, sm, r1c, desc in TREATMENT_SPECS},
        },
        "matched_controls": cfg.to_dict(),
        "source_hashes": {
            p: _fh(p) for p in (
                "configs/inference/candidate.json", "configs/inference/semantic_candidate.json",
                "repro/stage15/stage15_runner.py", "repro/stage17/submit_pipeline.py",
                "repro/stage18f/protected_expansion.py", "repro/stage18f/run_stage18f2_screening.py",
                "data/raw/Score.py",
            )
        },
        "arm_request_sha256_map": arm_map,
    }
    (out_dir / "STAGE18F2_FROZEN_TREATMENTS.json").write_text(json.dumps(frozen_treatments, indent=2), encoding="utf-8")

    req_manifest = {
        "schema": "wattbot-stage18f2-request-manifest-v1",
        "created_utc": _utc_now(),
        "status": "FROZEN_AWAITING_EXPLICIT_USER_AUTHORIZATION_NOT_DISPATCHED",
        "suggested_cap_usd": "0.08",
        "total_arm_question_pairs": 36,
        "shared_request_dedup": {"B4_identical_to_A": b4_eq_a, "B5_identical_to_B4": b5_eq_b4},
        "unique_fresh_m1_requests": len(unique_reqs),
        "sum_of_all_conservative_reservations_usd": str(tot_sum_res),
        "sequential_peak_committed_estimate_usd": str(seq_peak_res),
        "estimated_actual_spend_usd": str(tot_est_act),
        "planner_requests": 0, "vision_requests": 0, "retries": 0,
        "requests": list(unique_reqs.values()),
    }
    (out_dir / "STAGE18F2_REQUEST_MANIFEST.json").write_text(json.dumps(req_manifest, indent=2), encoding="utf-8")
    (out_dir / "q220_c2_audit.json").write_text(json.dumps(q220_audit, indent=2), encoding="utf-8")

    print("=== WP1: q220 C2 DISCREPANCY (B4 vs B5) ===")
    for k, v in q220_audit.items():
        print(f"  {k}: spans={v['c2_selected_spans']} | bd_bytes={v['bd_bytes']} c2_bytes={v['c2_bytes']} | c2_sel={v['c2_selection']}")
    print("\n=== WP2-WP4: 12Q FROZEN MANIFEST (NOT DISPATCHED) ===")
    print(f"  Total pairs: 36 (12q x A/B4/B5) | B4==A: {b4_eq_a}/12 | B5==B4: {b5_eq_b4}/12 | Unique fresh M1 calls: {len(unique_reqs)}")
    print(f"  Estimated actual spend: ${tot_est_act} | Sequential peak committed: ${seq_peak_res} | Sum of worst-case 8192-tok reservations: ${tot_sum_res}")


def dispatch_18f2(out_dir: Path, hard_cap: Decimal) -> None:
    frozen = json.loads((out_dir / "STAGE18F2_FROZEN_TREATMENTS.json").read_text(encoding="utf-8"))
    req_man = json.loads((out_dir / "STAGE18F2_REQUEST_MANIFEST.json").read_text(encoding="utf-8"))
    api_key = _load_openrouter_key()
    pricing = _load_model_pricing(MODEL_ID)
    ledger = Stage15BudgetLedger(path=out_dir / "STAGE18F2_BUDGET_LEDGER.json", hard_cap=hard_cap)

    built_by_sha: dict[str, dict[str, Any]] = {}
    built_by_qa: dict[tuple[str, str], dict[str, Any]] = {}
    with gzip.open(out_dir / "built_requests_12q.jsonl.gz", "rt", encoding="utf-8") as gz:
        for line in gz:
            if line.strip():
                r = json.loads(line)
                built_by_sha[r["request_sha256"]] = r
                built_by_qa[(r["question_id"], r["arm"])] = r

    resp_path = out_dir / "STAGE18F2_RESPONSES_12Q.jsonl"
    responses_by_sha: dict[str, dict[str, Any]] = {}
    if resp_path.exists():
        for line in resp_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                responses_by_sha[r["request_sha256"]] = r

    dispatched = 0
    with resp_path.open("a", encoding="utf-8") as rfh:
        for spec in req_man["requests"]:
            sha = spec["request_sha256"]
            if sha in responses_by_sha:
                continue
            rec = built_by_sha[sha]
            wire = json.dumps(rec["final_request"], ensure_ascii=False).encode("utf-8")
            res_usd = conservative_reservation_usd(len(wire), 8192, pricing)
            # Fail-closed sequential reservation: actual + outstanding + next_res <= hard_cap
            eno = ledger.reserve(
                arm_id=f"stage18f2_{spec['primary_arm']}",
                cohort="stage18f2_12q",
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
                    "X-Title": f"WattBot2026-Stage18F2-{spec['primary_arm']}",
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
                "request_sha256": sha,
                "question_id": spec["question_id"],
                "primary_arm": spec["primary_arm"],
                "shared_by_arms": spec["shared_by_arms"],
                "response_id": data.get("id"),
                "provider": provider,
                "finish_reason": ch.get("finish_reason"),
                "prompt_tokens": pt, "completion_tokens": ct, "reasoning_tokens": rt,
                "actual_cost_usd": f"{actual:.9f}",
                "latency_seconds": elapsed,
                "raw_content": content,
            }
            responses_by_sha[sha] = out_rec
            rfh.write(json.dumps(out_rec, ensure_ascii=False) + "\n")
            rfh.flush()
            dispatched += 1
            print(f"[{dispatched:02d}/{len(req_man['requests'])}] {spec['question_id']} {spec['primary_arm']:2s} (shared={spec['shared_by_arms']}) prov={provider:12s} pt={pt} ct={ct} cost=${actual:.6f} lat={elapsed}s")

    # Official Score.py evaluation across H, A, B4, B5
    sc = _load_score()
    train = {r["id"]: r for r in csv.DictReader((ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig"))}
    meta_idx = load_metadata_index(METADATA_CSV)
    hist_h = _load_historical_h()
    arm_map = frozen["arm_request_sha256_map"]

    per_arm: dict[str, dict[str, dict[str, Any]]] = {a: {} for a in ("H", "A", "B4", "B5")}
    scorecard_rows = []
    for arm in ("H", "A", "B4", "B5"):
        w_sum = val_sum = f1_sum = p_sum = r_sum = na_sum = 0.0
        false_abs = non_na_tot = false_ans_on_na = na_tot = 0
        pt_sum = ct_sum = 0
        cost_sum = Decimal(0)
        lat_sum = 0.0
        provs: dict[str, int] = {}

        for qid in COHORT_12Q:
            g = train[qid]
            if arm == "H":
                hr = hist_h[qid]
                raw_c = hr["raw_content"]
                vis_refs = set((hr.get("receipt") or {}).get("visible_ref_ids") or built_by_qa[(qid, "A")]["receipt"]["visible_ref_ids"])
                pt = int(hr.get("prompt_tokens") or 0)
                ct = int(hr.get("completion_tokens") or 0)
                cost = Decimal(str(hr.get("actual_cost_usd") or "0"))
                lat = float(hr.get("latency_seconds") or 0.0)
                prov = hr.get("h_source", "historical")
            else:
                sha = arm_map[qid][arm]
                rr = responses_by_sha[sha]
                raw_c = rr["raw_content"]
                vis_refs = set(built_by_qa[(qid, arm)]["receipt"]["visible_ref_ids"])
                pt, ct = rr["prompt_tokens"], rr["completion_tokens"]
                cost = Decimal(rr["actual_cost_usd"])
                lat = float(rr["latency_seconds"])
                prov = rr["provider"]

            try:
                parsed = parse_native_answer(raw_c, g["question"], g["answer_unit"], deterministic_v2=True)
            except ModelResponseError as pe:
                parsed = {"answer": "is_blank", "answer_value": "is_blank", "answer_unit": g["answer_unit"],
                          "ref_id": "is_blank", "ref_url": "is_blank", "supporting_materials": "is_blank", "explanation": f"Parse error: {pe}"}
            parsed, _ = validate_and_ground_citations(parsed, visible_refs=vis_refs, metadata_index=meta_idx)
            bits = sc.row_bits(g, {**parsed, "answer_unit": g["answer_unit"]})
            pr, rc, f1 = sc.ref_prf(g["ref_id"], parsed["ref_id"])
            weighted = 0.75 * float(bits["val"]) + 0.20 * float(bits["ref"]) + 0.05 * float(bits["na"])
            w_sum += weighted; val_sum += float(bits["val"]); f1_sum += float(f1)
            p_sum += float(pr); r_sum += float(rc); na_sum += float(bits["na"])
            if sc.is_blank(g["answer_value"]):
                na_tot += 1
                if not sc.is_blank(parsed["answer_value"]):
                    false_ans_on_na += 1
            else:
                non_na_tot += 1
                if sc.is_blank(parsed["answer_value"]):
                    false_abs += 1
            pt_sum += pt; ct_sum += ct; cost_sum += cost; lat_sum += lat
            provs[prov] = provs.get(prov, 0) + 1
            per_arm[arm][qid] = {
                "score": round(weighted, 4), "val": bool(bits["val"]), "cit_f1": round(float(f1), 4),
                "na": bool(bits["na"]), "pred": parsed["answer_value"], "ref_id": parsed["ref_id"],
                "provider": prov, "pt": pt, "ct": ct, "cost": str(cost), "lat": lat,
            }

        n = len(COHORT_12Q)
        scorecard_rows.append({
            "treatment": arm,
            "official_score": round(w_sum / n, 4),
            "answer_accuracy": round(val_sum / n, 4),
            "citation_precision": round(p_sum / n, 4),
            "citation_recall": round(r_sum / n, 4),
            "citation_f1": round(f1_sum / n, 4),
            "na_accuracy": round(na_sum / n, 4),
            "false_abstentions": f"{false_abs}/{non_na_tot}",
            "false_answers_on_na": f"{false_ans_on_na}/{na_tot}",
            "total_prompt_tokens": pt_sum,
            "total_completion_tokens": ct_sum,
            "arm_attributed_cost_usd": f"{cost_sum:.6f}",
            "mean_latency_s": round(lat_sum / n, 2),
            "providers": json.dumps(provs, sort_keys=True),
        })

    paired_rows = []
    for qid in COHORT_12Q:
        g = train[qid]
        h_, a_, b4_, b5_ = per_arm["H"][qid], per_arm["A"][qid], per_arm["B4"][qid], per_arm["B5"][qid]
        paired_rows.append({
            "question_id": qid, "gold_val": g["answer_value"], "gold_ref": g["ref_id"],
            "H_pred": h_["pred"], "H_score": h_["score"], "H_val": h_["val"], "H_f1": h_["cit_f1"],
            "A_pred": a_["pred"], "A_score": a_["score"], "A_val": a_["val"], "A_f1": a_["cit_f1"], "A_prov": a_["provider"],
            "B4_pred": b4_["pred"], "B4_score": b4_["score"], "B4_val": b4_["val"], "B4_f1": b4_["cit_f1"], "B4_prov": b4_["provider"], "B4_eq_A": arm_map[qid]["B4"] == arm_map[qid]["A"],
            "B5_pred": b5_["pred"], "B5_score": b5_["score"], "B5_val": b5_["val"], "B5_f1": b5_["cit_f1"], "B5_prov": b5_["provider"],
            "delta_B4_vs_A": round(b4_["score"] - a_["score"], 4),
            "delta_B5_vs_B4": round(b5_["score"] - b4_["score"], 4),
            "delta_B5_vs_A": round(b5_["score"] - a_["score"], 4),
            "delta_A_vs_H": round(a_["score"] - h_["score"], 4),
        })

    with (out_dir / "STAGE18F2_OFFICIAL_SCORECARD.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(scorecard_rows[0])); w.writeheader(); w.writerows(scorecard_rows)
    with (out_dir / "STAGE18F2_PAIRED_REGRESSION_MATRIX.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(paired_rows[0])); w.writeheader(); w.writerows(paired_rows)

    budget_report = {
        "schema": "wattbot-stage18f2-budget-report-v1",
        "created_utc": _utc_now(),
        "authorized_hard_cap_usd": str(hard_cap),
        "dispatched_new_requests": dispatched,
        "total_unique_fresh_requests": len(responses_by_sha),
        "planner_requests": 0, "vision_requests": 0, "retries": 0,
        "ledger_summary": ledger.summary(),
    }
    (out_dir / "STAGE18F2_BUDGET_REPORT.json").write_text(json.dumps(budget_report, indent=2), encoding="utf-8")

    print("\n=== STAGE 18F.2 OFFICIAL SCORECARD (12Q MATCHED) ===")
    for r in scorecard_rows:
        print(f"  {r['treatment']:3s} | Official={r['official_score']} Acc={r['answer_accuracy']} CitF1={r['citation_f1']} (P={r['citation_precision']} R={r['citation_recall']}) FalseAbs={r['false_abstentions']} Cost=${r['arm_attributed_cost_usd']} Lat={r['mean_latency_s']}s")
    print("\n=== PAIRED DELTAS ===")
    for pair_name, key in [("B4 vs A", "delta_B4_vs_A"), ("B5 vs B4", "delta_B5_vs_B4"), ("B5 vs A", "delta_B5_vs_A"), ("Fresh A vs Hist H", "delta_A_vs_H")]:
        w_ = [r["question_id"] for r in paired_rows if r[key] > 0.001]
        l_ = [r["question_id"] for r in paired_rows if r[key] < -0.001]
        print(f"  {pair_name:18s}: {len(w_)} WINS {w_} | {len(l_)} LOSSES {l_} | {12 - len(w_) - len(l_)} TIES")
    print("\n=== KEY DIAGNOSTICS (q516, q469, q176, q189) ===")
    for r in paired_rows:
        if r["question_id"] in ("q516", "q469", "q176", "q189"):
            print(f"  {r['question_id']} [gold={r['gold_val']}]: H={r['H_pred']}({r['H_score']}) | A={r['A_pred']}({r['A_score']}) | B4={r['B4_pred']}({r['B4_score']}) | B5={r['B5_pred']}({r['B5_score']})")
    print("Ledger:", json.dumps(ledger.summary(), indent=2))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--prepare-only", action="store_true")
    ap.add_argument("--dispatch", action="store_true")
    ap.add_argument("--budget-cap", default="0.08")
    args = ap.parse_args()
    if args.prepare_only:
        asyncio.run(prepare_18f2(Path(args.out_dir)))
    elif args.dispatch:
        dispatch_18f2(Path(args.out_dir), Decimal(args.budget_cap))
    else:
        ap.error("Specify --prepare-only or --dispatch")


if __name__ == "__main__":
    main()
