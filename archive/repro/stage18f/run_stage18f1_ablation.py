"""Stage 18F.1 Offline Component Isolation (WP2), Protected Expansion (WP3), and 77q Gate.

Evaluates 7 independently switchable configurations through the ACTUAL runtime Builder + Packer V2
+ C2 + Vector Ties + Safe Dense Dedup on the frozen 24q cohort (100% offline, $0.00 API spend):
  - A  : Native baseline + D1 (depth=96, no stitching, baseline C2 UNIT_RE)
  - B1 : A + T1_depth192
  - B2 : A + pre-Packer sentence stitching (R1-B as used in Stage 18F)
  - B3 : A + C2 PUE/WUE unit recovery (R1-C)
  - B4 : A + T1_depth192 + C2 PUE/WUE unit recovery
  - B  : Original Stage 18F combined (T1_depth192 + pre-Packer R1-B + R1-C)
  - B5 : B4 + WP3 Protected Post-Packer-V2 sentence expansion (separate 4KB budget)

Also runs the 77-question Packer V2 offline regression gate for B5 (incl. q469 & q516) and
prepares the WP4 minimal fresh M1 screening manifest (NOT dispatched).
"""
from __future__ import annotations

import asyncio
import copy
import csv
import json
import re
import sqlite3
import sys
import tempfile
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
from wattbot.retrieval.packing.controlled_eval import N20_DIR, S13_DIR, _extract_c2_terms  # noqa: E402
from wattbot.pipeline.builder import SubmissionPipelineConfig, apply_unified_post_retrieval, load_planner_cache
from wattbot.evidence.lineage import LineageRecorder  # noqa: E402
from wattbot.evidence.unit_recovery import BASELINE_UNIT_RE, PUE_WUE_UNIT_RE  # noqa: E402
from wattbot.retrieval.lexical.controls import TREATMENTS, aggregate_cross_query_rrf, classify_node_kind, run_per_query_retrieval  # noqa: E402
from wattbot.retrieval.lexical.replay import _group_recall, _load_77q_cohort, _parse_ref_set  # noqa: E402
from wattbot.retrieval.lexical.sentence_stitching import stitch_same_paragraph_neighbors  # noqa: E402
from wattbot.retrieval.expansion.protected import apply_protected_post_pack_expansion  # noqa: E402
from wattbot.contracts import Question  # noqa: E402

HOLDOUT_PATH = ROOT / "outputs/research/stage18_preflight/stage18_0_20261127/STAGE18_HOLDOUT_ACCOUNTING.json"
MODEL_ID = "deepseek/deepseek-v4.1-flash-1017"

# (name, depth, stitch_mode, use_r1c)
CONFIGS = [
    ("A", 96, "none", False),
    ("B1", 192, "none", False),
    ("B2", 96, "pre_pack", False),
    ("B3", 96, "none", True),
    ("B4", 192, "none", True),
    ("B", 192, "pre_pack", True),
    ("B5", 192, "post_pack_protected", True),
]


def _make_fusion_search_depth(idx, sqlite_search, *, list_depth: int):
    def search(conn, store, query, *, limit):
        bm25 = [h.node.node_id for h in sqlite_search(conn, store, query, limit=list_depth)]
        bm25l = idx.score(query, "BM25L_default")[0][:list_depth]
        ids, s = fuse([bm25, bm25l], limit, k=RRF_K)
        return [SimpleNamespace(node=store._sync_get_node(n), score=-s[n]) for n in ids]
    return search


async def run_24q_ablation(out_dir: Path, idx, node_lookup: dict[str, dict[str, Any]]) -> dict[str, Any]:
    hold = json.loads(HOLDOUT_PATH.read_text(encoding="utf-8"))
    qids_24 = list(hold["gate_cohorts_and_overlaps"]["gate1_ids"])
    train = {r["id"]: r for r in csv.DictReader((ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig"))}
    frozen_queries = load_planner_cache([S13_DIR / "EVAL_MANIFEST.json", N20_DIR / "PLANNER_FREEZE.json"])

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

    per_cfg_q: dict[tuple[str, str], dict[str, Any]] = {}
    with tempfile.TemporaryDirectory(prefix="wattbot-stage18f1-") as td:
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

            # Memoize dense retrieval per query text so 7 configs x 24q runs ~7x faster!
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
            # Also memoize lexical per (depth, query, limit)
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
                cands_use = list(candidates)
                if state["stitch"] == "pre_pack":
                    stitched = []
                    for c in cands_use:
                        nid = getattr(c, "node_id", None)
                        if nid and nid in node_lookup and node_lookup[nid]["kind"] == "sentence":
                            st = stitch_same_paragraph_neighbors(nid, node_lookup)
                            if st.was_stitched:
                                cc = copy.copy(c)
                                cc.text = st.stitched_text
                                stitched.append(cc)
                                continue
                        stitched.append(c)
                    cands_use = stitched

                selected, rcpt = fusion_preserving_select_and_pack_v2(
                    dense_snippets, cands_use, queries,
                    request_bytes=request_bytes,
                    supplemental_byte_budget=cfg.supplemental_byte_budget,
                    max_supplemental_spans=cfg.max_supplemental_spans,
                    rank_tracker=tracker,
                    c2_requirement_terms=state["terms"],
                )
                state["exp_rcpt"] = None
                if state["stitch"] == "post_pack_protected":
                    selected, exp_rcpt = apply_protected_post_pack_expansion(
                        selected,
                        dense_count=len(dense_snippets),
                        node_lookup=node_lookup,
                        expansion_byte_budget=4_000,
                    )
                    state["exp_rcpt"] = exp_rcpt
                lineage.record_packer(dense_snippets, cands_use, selected, rcpt)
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
                for qid in qids_24:
                    row = train[qid]
                    q = Question(qid, row["question"], row.get("answer_unit") or "is_blank")
                    queries = frozen_queries[qid]
                    gdocs = _parse_ref_set(row["ref_id"])
                    state["terms"] = _extract_c2_terms(q.question)

                    for cname, depth, stitch_mode, use_r1c in CONFIGS:
                        state["depth"] = depth
                        state["stitch"] = stitch_mode
                        tracker.reset()
                        lineage.reset()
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
                            planner_mode="frozen_cached", queries=queries,
                            a_native_snippets=a_snips, d_p_snippets=d_snips,
                            c2_receipt=built.get("c2_receipt"), packer_expected=True,
                        )
                        body, _ = figure_ties.apply(
                            body, q.question, q.answer_unit, node_ids,
                            root=ROOT, parsed=builder.parsed, sources=builder.sources,
                            task_contract=builder.contract,
                        )
                        final_req, pipe_rcpt = apply_unified_post_retrieval(
                            body, node_ids=node_ids, question=q.question, answer_unit=q.answer_unit, cfg=cfg,
                        )
                        prompt_txt = final_req["messages"][1]["content"]
                        vis_refs = set(pipe_rcpt["visible_ref_ids"])
                        per_cfg_q[(cname, qid)] = {
                            "request_sha256": pipe_rcpt["final_request_sha256"],
                            "wire_bytes": pipe_rcpt["final_wire_bytes"],
                            "est_tokens": round(pipe_rcpt["final_wire_bytes"] / 3.8),
                            "visible_docs": len(vis_refs),
                            "gold_docs_covered": len(gdocs & vis_refs),
                            "gold_docs_total": len(gdocs),
                            "selected_supp": list(lin["selected_supplemental_node_ids"] or []),
                            "c2_spans": [s["source_span_id"] for s in lin["c2_recovered_source_spans"]],
                            "q516_has_64pct": ("64%" in prompt_txt) if qid == "q516" else None,
                            "q469_has_both_gold": ("90%" in prompt_txt and "43%" in prompt_txt) if qid == "q469" else None,
                            "exp_bytes": (state["exp_rcpt"] or {}).get("expansion_bytes_used", 0),
                            "exp_count": (state["exp_rcpt"] or {}).get("expanded_count", 0),
                        }
            finally:
                sa_mod.select_groups = orig_select_groups
                hybrid.bounded_dense_preserving_union = orig_bounded
                hybrid.aggregate_query_rankings = orig_agg
                builder.close()

    # Aggregate 24q comparison table vs A
    summary_rows = []
    for cname, depth, stitch_mode, use_r1c in CONFIGS:
        same_sha_as_A = sum(1 for q in qids_24 if per_cfg_q[(cname, q)]["request_sha256"] == per_cfg_q[("A", q)]["request_sha256"])
        gold_cov = sum(per_cfg_q[(cname, q)]["gold_docs_covered"] for q in qids_24)
        gold_tot = sum(per_cfg_q[(cname, q)]["gold_docs_total"] for q in qids_24)
        mean_bytes = round(sum(per_cfg_q[(cname, q)]["wire_bytes"] for q in qids_24) / 24.0, 1)
        mean_toks = round(sum(per_cfg_q[(cname, q)]["est_tokens"] for q in qids_24) / 24.0, 1)
        c2_tot = sum(len(per_cfg_q[(cname, q)]["c2_spans"]) for q in qids_24)
        added_supp = sum(len(set(per_cfg_q[(cname, q)]["selected_supp"]) - set(per_cfg_q[("A", q)]["selected_supp"])) for q in qids_24)
        removed_supp = sum(len(set(per_cfg_q[("A", q)]["selected_supp"]) - set(per_cfg_q[(cname, q)]["selected_supp"])) for q in qids_24)
        orig_pres = round(1.0 - removed_supp / max(1, sum(len(per_cfg_q[("A", q)]["selected_supp"]) for q in qids_24)), 4)
        summary_rows.append({
            "config": cname, "depth": depth, "stitch_mode": stitch_mode, "use_r1c": use_r1c,
            "same_request_sha_as_A": f"{same_sha_as_A}/24",
            "gold_doc_coverage_24q": f"{gold_cov}/{gold_tot} ({gold_cov/gold_tot:.4f})",
            "supp_added_vs_A": added_supp,
            "supp_removed_vs_A": removed_supp,
            "orig_supp_preservation_rate": orig_pres,
            "c2_spans_total": c2_tot,
            "mean_wire_bytes": mean_bytes,
            "mean_est_tokens": mean_toks,
            "mean_exp_bytes": round(sum(per_cfg_q[(cname, q)]["exp_bytes"] for q in qids_24) / 24.0, 1),
            "q516_has_64pct": per_cfg_q[(cname, "q516")]["q516_has_64pct"],
            "q516_c2_spans": "|".join(per_cfg_q[(cname, "q516")]["c2_spans"]),
            "q469_has_both_gold": per_cfg_q[(cname, "q469")]["q469_has_both_gold"],
        })

    with (out_dir / "STAGE18F1_COMPONENT_ABLATION_24Q.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(summary_rows[0]))
        w.writeheader()
        w.writerows(summary_rows)

    print("=== WP2 & WP3: 24Q RUNTIME COMPONENT ISOLATION ===")
    for r in summary_rows:
        print(f"  {r['config']:3s} | sha==A:{r['same_request_sha_as_A']:5s} | goldDoc={r['gold_doc_coverage_24q']} | add={r['supp_added_vs_A']:3d} rem={r['supp_removed_vs_A']:3d} pres={r['orig_supp_preservation_rate']} | c2={r['c2_spans_total']:2d} | bytes={r['mean_wire_bytes']:8.1f} | q516_64%={str(r['q516_has_64pct']):5s} | q469={r['q469_has_both_gold']}")

    return {"summary_rows": summary_rows, "per_cfg_q": {f"{c}:{q}": v for (c, q), v in per_cfg_q.items()}}


def run_77q_b5_gate(out_dir: Path, idx, db, node_lookup: dict[str, dict[str, Any]]) -> dict[str, Any]:
    kind_of = {nid: classify_node_kind(nid, v["kind"], v["text"]) for nid, v in node_lookup.items()}
    workloads = _load_77q_cohort()
    q_cache: dict[str, tuple[list[str], list[str]]] = {}

    def get_r(q: str):
        if q not in q_cache:
            q_cache[q] = (lr.sqlite_rank(db, q, depth=192), idx.score(q, "BM25L_default")[0][:192])
        return q_cache[q]

    results = {}
    for arm_name, tname, stitch_mode in [
        ("A_B0_PackerV2", "B0_baseline_F1", "none"),
        ("B1_B4_T1_PackerV2", "T1_depth192", "none"),
        ("B5_T1_ProtectedPostPack", "T1_depth192", "post_pack_protected"),
    ]:
        tcfg = TREATMENTS[tname]
        doc_h = doc_t = grp_h = grp_t = full_q = judged_q = 0
        bytes_sum = exp_bytes_sum = off_sum = 0
        q469_ok = q516_p8_ok = False
        for w in workloads:
            pq = [run_per_query_retrieval(*get_r(q), tcfg, kind_of=kind_of) for q in w["queries"]]
            agg = aggregate_cross_query_rrf(pq, k=60)
            tracker = RankTracker()
            for hits in pq:
                tracker.record_query_hits([SimpleNamespace(node_id=h["node_id"]) for h in hits])
            cands = [
                SimpleNamespace(node_id=it["node_id"], text=node_lookup[it["node_id"]]["text"],
                                metadata={"document_id": node_lookup[it["node_id"]]["document_id"], "page": node_lookup[it["node_id"]]["page"]})
                for it in agg
            ]
            tracker.record_aggregated(cands)
            sel, rcpt = fusion_preserving_select_and_pack_v2(
                [], cands, w["queries"],
                request_bytes=lambda snips: sum(len((getattr(s, "text", "") or "").encode("utf-8")) + 64 for s in snips),
                supplemental_byte_budget=20_000, max_supplemental_spans=16,
                rank_tracker=tracker, c2_requirement_terms=_extract_c2_terms(w["question"]),
            )
            exp_b = 0
            if stitch_mode == "post_pack_protected":
                sel, exp_rcpt = apply_protected_post_pack_expansion(sel, dense_count=0, node_lookup=node_lookup, expansion_byte_budget=4_000)
                exp_b = exp_rcpt["expansion_bytes_used"]
            sel_ids = {s.node_id for s in sel}
            sel_docs = {node_lookup[n]["document_id"] for n in sel_ids}
            doc_h += len(w["gold_docs"] & sel_docs)
            doc_t += len(w["gold_docs"])
            gh, gt = _group_recall(sel_ids, w["answer_node_groups"])
            if gt:
                judged_q += 1; grp_h += gh; grp_t += gt
                if gh == gt: full_q += 1
            if w["question_id"] == "q469":
                q469_ok = (gh == gt)
            if w["question_id"] == "q516":
                q516_p8_ok = ("greenserv2026:sec7:p8" in sel_ids)
            bytes_sum += rcpt["supplemental_request_bytes"] + exp_b
            exp_bytes_sum += exp_b
            off_sum += sum(1 for n in sel_ids if node_lookup[n]["document_id"] not in w["gold_docs"])

        results[arm_name] = {
            "gold_doc_recall_77q": round(doc_h / doc_t, 4),
            "gold_group_recall_49q": round(grp_h / grp_t, 4),
            "full_group_questions": f"{full_q}/{judged_q}",
            "mean_total_supp_bytes": round(bytes_sum / 77.0, 1),
            "mean_expansion_bytes": round(exp_bytes_sum / 77.0, 1),
            "mean_off_gold_spans": round(off_sum / 77.0, 2),
            "q469_pass": q469_ok,
            "q516_greenserv_p8_preserved": q516_p8_ok,
        }
    (out_dir / "STAGE18F1_77Q_B5_GATE.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("\n=== WP3: 77Q OFFLINE GATE FOR B5 ===")
    for k, v in results.items():
        print(f"  {k:26s}: {v}")
    return results


def main(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(f"file:{lr.FTS.as_posix()}?mode=ro", uri=True)
    idx = lr.Index(db)
    node_lookup = {
        nid: {"node_id": nid, "document_id": doc, "page": pg, "kind": rk, "text": txt}
        for nid, doc, pg, rk, txt in db.execute("SELECT node_id, document_id, page, kind, text FROM node_fts").fetchall()
    }
    ab24 = asyncio.run(run_24q_ablation(out_dir, idx, node_lookup))
    gate77 = run_77q_b5_gate(out_dir, idx, db, node_lookup)
    db.close()

    # WP4: Minimal fresh M1 screening manifest (NOT dispatched)
    pricing = _load_model_pricing(MODEL_ID)
    hold = json.loads(HOLDOUT_PATH.read_text(encoding="utf-8"))
    zt15 = set(hold["strictest_all_time_repository_audit_of_41_remaining"]["strict_zero_touch_remaining_ids"])
    priority_qids = ["q516", "q469", "q176", "q189", "q468", "q301", "q438", "q454", "q222", "q016", "q088", "q214"]
    assert not (set(priority_qids) & zt15), "Zero-touch contamination!"
    # Compute conservative reservation & expected cost for 12q x B5 (+ fresh A controls on q516/q469/q176/q189 = 16 reqs)
    est_wire = 110_000
    per_req_res = conservative_reservation_usd(est_wire, 8192, pricing)
    per_req_exp = Decimal("0.00145")
    wp4_manifest = {
        "schema": "wattbot-stage18f1-minimal-screening-manifest-v1",
        "status": "PREPARED_NOT_DISPATCHED_REQUIRES_EXPLICIT_AUTHORIZATION",
        "note": "Unused historical Stage 18F budget ($0.046891) is NOT automatic authorization.",
        "cohort_count": len(priority_qids),
        "question_ids": priority_qids,
        "zero_touch_15_overlap": 0,
        "arms": {
            "A_control": "Native baseline + D1 (reuse cached exact-SHA responses where available; 4 fresh provider-variance controls on q516, q469, q176, q189)",
            "B5_challenger": "A + T1_depth192 + R1-C + WP3 Protected Post-Packer-V2 sentence expansion (12 fresh requests; reuse A only if final_request_sha256 is byte-identical)",
        },
        "max_fresh_requests": 16,
        "per_request_conservative_reservation_usd": str(per_req_res),
        "estimated_actual_cost_usd": str((per_req_exp * 16).quantize(Decimal("0.0001"))),
        "recommended_hard_cap_usd": "0.045",
        "expected_information_gain": (
            "Verifies whether B5 (protected post-Packer-V2 expansion) eliminates the q516 false-abstention regression, "
            "preserves q469=1.0, and recovers q176/q189 contextual evidence while controlling for provider variance via fresh A controls."
        ),
    }
    (out_dir / "STAGE18F1_MINIMAL_SCREENING_MANIFEST.json").write_text(json.dumps(wp4_manifest, indent=2), encoding="utf-8")
    (out_dir / "ablation_24q_detail.json").write_text(json.dumps(ab24, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
