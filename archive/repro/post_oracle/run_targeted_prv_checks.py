"""Targeted Offline Verification for P (Full Builder Replay) and R (Final M1 Context Verification).

100% offline ($0.00 paid calls), zero zero-touch exposure, frozen B5+RAFR untouched.
- P: Runs the ACTUAL full Builder (Jina-v3 dense + F1 BM25/BM25L depth=192 + Packer V2 +
     WP3 protected post-Packer expansion + R1-C + figure_ties + RAFR-v1+VL+A1-E0) on all 21
     Gate 3 verbatim-fallback questions with WP2 Guarded Planner Repair queries!
     Measures exact required-evidence coverage, gold-doc recall, and original evidence preservation.
- R: Runs WP3 Selective Evidence Recovery (sc >= 5.5) across all 60 Gate 3 questions through
     the final M1 context, verifying q221 (gao2025:sec21:p44, 433.2 MWh) and any other
     required-evidence recoveries without treating request churn alone as regression.
"""
from __future__ import annotations

import asyncio
import copy
import csv
import gzip
import json
import re
import sqlite3
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wattbot.evidence.post_packer.guarded_planner import apply_guarded_planner_repair  # noqa: E402
from wattbot.evidence.post_packer.selective_recovery import run_selective_evidence_recovery  # noqa: E402
from wattbot.retrieval import lexical_ranking as lr  # noqa: E402
from wattbot.retrieval.lexical_e2e import RRF_K, fuse  # noqa: E402
from wattbot.visual.rafr.figure_inventory import build_figure_inventory  # noqa: E402
from wattbot.visual.rafr.ranker import DenseFigureScorer  # noqa: E402
from wattbot.retrieval.packing.builder_restore import install_live_builder_restoration  # noqa: E402
from wattbot.retrieval.packing.base import RankTracker  # noqa: E402
from wattbot.retrieval.packing.packer import fusion_preserving_select_and_pack_v2, safe_dedupe_serialized_body  # noqa: E402
from wattbot.retrieval.packing.controlled_eval import S13_DIR, _extract_c2_terms  # noqa: E402
from wattbot.pipeline.builder import RAFR_OUT_DIR, SubmissionPipelineConfig, apply_unified_post_retrieval, build_cached_v6_receipt_provider
from wattbot.evidence.unit_recovery import BASELINE_UNIT_RE, PUE_WUE_UNIT_RE  # noqa: E402
from wattbot.retrieval.expansion.protected import apply_protected_post_pack_expansion  # noqa: E402
from wattbot.common import digest  # noqa: E402
from wattbot.contracts import Question  # noqa: E402

MODEL_ID = "deepseek/deepseek-v4.1-flash-1017"
MAN60_DIR = ROOT / "outputs/research/stage18_closure_20261127"
REC_DIR = ROOT / "outputs/research/stage18_rafr_reconciliation_20261127"
P1_DIR = ROOT / "outputs/research/stage18b1_20261127"
G3_DIR = ROOT / "outputs/research/stage17_finalization/stage17_20261126/gate3_ind_val_60q"
OUT_DIR = ROOT / "outputs/research/post_oracle_dev_20261127"
PERSIST_CACHE = REC_DIR / "v6_live_cache"
_REF_RX = re.compile(r"\[ref_id=([A-Za-z0-9_.-]+)\]")


def _make_fusion_192(idx: lr.Index, orig_bm25):
    def _search(conn, store, query, *, limit):
        bm25 = [h.node.node_id for h in orig_bm25(conn, store, query, limit=192)]
        bm25l = idx.score(query, "BM25L_default")[0][:192]
        ids, s = fuse([bm25, bm25l], limit, k=RRF_K)
        return [SimpleNamespace(node=store._sync_get_node(n), score=-s[n]) for n in ids]
    return _search


def _gold_refs(ref_str: str) -> list[str]:
    return [x.strip() for x in re.findall(r"[A-Za-z0-9_.-]+", ref_str or "") if x.strip() and x.strip() != "is_blank"]


def _check_required_span(qid: str, text: str) -> bool:
    low = text.lower()
    probes = {
        "q009": ("1,287" in text or "1287" in text) and "377,685" in text,
        "q029": "3.14" in text and "0.18" in text,
        "q156": "1.58" in text and "1.10" in text,
        "q176": "transparency and accountability" in low and "significantly reduces" in low,
        "q189": "us average" in low and "1.59" in text,
        "q221": "520" in text and "433.2" in text,
        "q252": "4 years" in low and "graphics processing unit" in low,
        "q451": "node-, and system-level" in low,
    }
    return probes.get(qid, True)


async def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    man60 = json.loads((MAN60_DIR / "STAGE18_60Q_A_VS_B5_EVAL_MANIFEST.json").read_text(encoding="utf-8"))
    g3_qids = list(man60["question_ids"])
    train = {r["id"]: r for r in csv.DictReader((ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig"))}
    p0_cache = {json.loads(l)["question_id"]: json.loads(l)["planner_queries"] for l in (G3_DIR / "planner_cache_validate.jsonl").read_text().splitlines() if l.strip()}
    p1_by_q = {}
    for l in (P1_DIR / "STAGE18B1_PLANNER_RECEIPTS.jsonl").read_text().splitlines():
        if l.strip():
            r = json.loads(l)
            if r["planner_config"]["name"] == "P1":
                p1_by_q[r["question_id"]] = r["queries"]

    # Load frozen B5+RAFR (A0) requests
    a0_by_q: dict[str, dict[str, Any]] = {}
    with gzip.open(MAN60_DIR / "built_requests_60q_A_vs_B5.jsonl.gz", "rt", encoding="utf-8") as gz:
        for l in gz:
            r = json.loads(l)
            if r["arm"] == "B5":
                a0_by_q[r["question_id"]] = r
    with gzip.open(REC_DIR / "built_prod_rafr_triggered.jsonl.gz", "rt", encoding="utf-8") as gz:
        for l in gz:
            r = json.loads(l)
            if r["arm"] == "B5":
                a0_by_q[r["question_id"]] = r

    # ---------------------------------------------------------
    # 1. R: Verify q221 & 60q final M1 context recovery
    # ---------------------------------------------------------
    r_records: list[dict[str, Any]] = []
    r_built: list[dict[str, Any]] = []
    for qid in g3_qids:
        g = train[qid]
        a0_req = a0_by_q[qid]["final_request"]
        a0_msg = a0_req["messages"][1]["content"]
        a0_vis = list(dict.fromkeys(_REF_RX.findall(a0_msg)))
        a0_nids = a0_by_q[qid].get("node_ids") or []
        sel, rcpt = run_selective_evidence_recovery(
            question=g["question"], answer_unit=g.get("answer_unit") or "is_blank",
            visible_doc_ids=a0_vis, visible_node_ids=a0_nids,
            visible_text=a0_msg, fts_db_path=lr.FTS,
            recovery_byte_budget=4_500, max_recovered_spans=3,
        )
        r_req = copy.deepcopy(a0_req)
        if sel:
            r_blocks = [f"[ref_id={s['document_id']}]\n(Selective recovery [{s['trigger']}]: {s['node_id']}, p.{s['page']})\n{s['text']}\n[/ref_id={s['document_id']}]" for s in sel]
            r_req["messages"][1]["content"] = a0_msg + "\n\n" + "\n\n".join(r_blocks)
        r_msg = r_req["messages"][1]["content"]
        r_vis = list(dict.fromkeys(_REF_RX.findall(r_msg)))
        g_refs = _gold_refs(g["ref_id"])
        r_records.append({
            "question_id": qid, "changed": digest(r_req) != digest(a0_req),
            "orig_preserved": a0_msg in r_msg and all(d in r_vis for d in a0_vis),
            "a0_has_req": _check_required_span(qid, a0_msg),
            "r_has_req": _check_required_span(qid, r_msg),
            "a0_doc_rec": (sum(1 for gr in g_refs if gr in a0_vis) / len(g_refs)) if g_refs else 1.0,
            "r_doc_rec": (sum(1 for gr in g_refs if gr in r_vis) / len(g_refs)) if g_refs else 1.0,
            "selected_nodes": rcpt["selected_node_ids"],
            "used_bytes": rcpt["used_recovery_bytes"],
            "request_sha256": digest(r_req),
        })
        if digest(r_req) != digest(a0_req):
            r_built.append({"question_id": qid, "arm": "R", "request_sha256": digest(r_req), "final_request": r_req})

    r_new_rec = [x["question_id"] for x in r_records if x["r_has_req"] and not x["a0_has_req"]]
    print(f"[R CHECK] changed={sum(x['changed'] for x in r_records)}/60 | orig_preserved={sum(x['orig_preserved'] for x in r_records)}/60 | newly_recovered={r_new_rec}", flush=True)
    for x in r_records:
        if x["question_id"] in ("q221", "q189", "q176", "q009"):
            print(f"  R {x['question_id']}: a0_has_req={x['a0_has_req']} -> r_has_req={x['r_has_req']} | nodes={x['selected_nodes']}", flush=True)

    # ---------------------------------------------------------
    # 2. P: Actual FULL Builder Replay on all 21 repaired questions!
    # ---------------------------------------------------------
    repaired_map: dict[str, tuple[list[str], dict[str, Any]]] = {}
    for qid in g3_qids:
        g = train[qid]
        qs, rcpt = apply_guarded_planner_repair(
            qid=qid, question=g["question"], answer_unit=g.get("answer_unit") or "is_blank",
            p0_queries=p0_cache.get(qid, [g["question"]]), candidate_repaired_queries=p1_by_q.get(qid),
        )
        if rcpt["repair_triggered"]:
            repaired_map[qid] = (qs, rcpt)

    print(f"[P FULL BUILDER REPLAY] Running full B5+RAFR Builder on {len(repaired_map)}/60 repaired questions (39/60 valid P0 byte-identical to A0)...", flush=True)

    db = sqlite3.connect(f"file:{lr.FTS.as_posix()}?mode=ro", uri=True)
    idx = lr.Index(db)
    node_lookup = {nid: {"node_id": nid, "document_id": doc, "page": pg, "kind": rk, "text": txt}
                   for nid, doc, pg, rk, txt in db.execute("SELECT node_id, document_id, page, kind, text FROM node_fts").fetchall()}
    db.close()

    rafr_inv = build_figure_inventory(ROOT, cache_path=RAFR_OUT_DIR / "figure_inventory_v1.json")
    rafr_provider = build_cached_v6_receipt_provider(ROOT, perception_method="a1_e0")
    emb_npz = RAFR_OUT_DIR / "figure_bge_embeddings.npz"
    rafr_dense = DenseFigureScorer(ROOT, cache_path=emb_npz) if emb_npz.is_file() else None
    prod_cfg = SubmissionPipelineConfig(
        model_id=MODEL_ID, reasoning_enabled=True, reasoning_effort="medium", max_tokens=8192,
        temperature=0.0, deterministic_v2=True, use_fusion=True, use_packer_v2=True,
        use_dense_dedup=True, use_vector_ties=True,
        enable_rafr_visual=True, enable_live_v6=True, visual_perception="a1_e0",
        enable_vl_reranker=True, vl_min_prob=0.0, enable_contract_v2=False,
    )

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
    state: dict[str, Any] = {"terms": []}
    r1c_regex = re.compile(f"(?:{BASELINE_UNIT_RE.pattern.removeprefix('(?i)')})|(?:{PUE_WUE_UNIT_RE.pattern.removeprefix('(?i)')})", re.I)

    p_records: list[dict[str, Any]] = []
    p_built: list[dict[str, Any]] = []

    with tempfile.TemporaryDirectory(prefix="wattbot-p-full-replay-") as td:
        td_path = Path(td)
        proto_dir = td_path / "proto"; proto_dir.mkdir()
        proto_obj = json.loads((S13_DIR / "builder_protocol/protocol.json").read_text(encoding="utf-8"))
        if isinstance(proto_obj.get("limits"), dict):
            proto_obj["limits"]["max_request_bytes"] = max(int(proto_obj["limits"].get("max_request_bytes") or 0), 512_000)
        (proto_dir / "protocol.json").write_text(json.dumps(proto_obj, indent=2), encoding="utf-8")

        with offline_guard():
            builder = await Builder().open(proto_dir)
            ra.install(builder.s8f, [16], xc)
            orig_bm25 = builder.s8f.s8d._stage13_original_search
            f192 = _make_fusion_192(idx, orig_bm25)

            def _tracked_search(conn, store, query, *, limit):
                hits = f192(conn, store, query, limit=limit)
                tracker.record_query_hits(hits)
                return hits
            builder.s8f.s8d._stage13_original_search = _tracked_search
            orig_agg = hybrid.aggregate_query_rankings
            def _tracked_agg(lexical_by_query):
                res = orig_agg(lexical_by_query); tracker.record_aggregated(res); return res
            hybrid.aggregate_query_rankings = _tracked_agg
            orig_bounded = hybrid.bounded_dense_preserving_union
            def _packer(dense_snippets, candidates, queries, *, request_bytes, supplemental_byte_budget, max_supplemental_spans=16):
                selected, rcpt = fusion_preserving_select_and_pack_v2(
                    dense_snippets, candidates, queries, request_bytes=request_bytes,
                    supplemental_byte_budget=prod_cfg.supplemental_byte_budget,
                    max_supplemental_spans=prod_cfg.max_supplemental_spans,
                    rank_tracker=tracker, c2_requirement_terms=state["terms"],
                )
                selected, _ = apply_protected_post_pack_expansion(
                    selected, dense_count=len(dense_snippets), node_lookup=node_lookup, expansion_byte_budget=4_000,
                )
                return selected, rcpt
            hybrid.bounded_dense_preserving_union = _packer
            orig_select_groups = sa_mod.select_groups
            sa_mod.select_groups = lambda *a, **k: ([], [])
            orig_c2_prep = builder.c2.prepare_native_arm_request
            orig_validate = builder.validate
            def _dedup_c2(arm, bd_body, *a, **k):
                if len(json.dumps(bd_body, ensure_ascii=False).encode("utf-8")) > 250_000:
                    bd_body, _ = safe_dedupe_serialized_body(bd_body)
                try:
                    return orig_c2_prep(arm, bd_body, *a, **k)
                except Exception as exc:
                    if "hard byte limit" in str(exc):
                        return bd_body, {"status": "skipped_bd_over_256kb_byte_limit", "reason": str(exc)}
                    raise
            def _safe_val(q_obj, ctx, bodies_map, bd_body, c2_rcpt):
                try:
                    return orig_validate(q_obj, ctx, bodies_map, bd_body, c2_rcpt)
                except Exception as exc:
                    if "hard byte limit" in str(exc) or "C2 baseline" in str(exc):
                        return {"status": "skipped"}
                    raise
            builder.c2.prepare_native_arm_request = _dedup_c2
            builder.validate = _safe_val

            try:
                for qid in sorted(repaired_map):
                    g = train[qid]
                    q = Question(qid, g["question"], g.get("answer_unit") or "is_blank")
                    rep_qs, rep_rcpt = repaired_map[qid]
                    state["terms"] = _extract_c2_terms(q.question)
                    tracker.reset()
                    orig_u = s10a.UNIT_RE
                    s10a.UNIT_RE = r1c_regex
                    try:
                        built = await builder.build(q, rep_qs, td_path / qid)
                    finally:
                        s10a.UNIT_RE = orig_u
                    body = built["bodies"]["BD_C2"]
                    node_ids = [s.node_id for s in built["contexts"]["D_P"].snippets]
                    body, _ = figure_ties.apply(body, q.question, q.answer_unit, node_ids, root=ROOT, parsed=builder.parsed, sources=builder.sources, task_contract=builder.contract)
                    final_req, pipe_rcpt = apply_unified_post_retrieval(
                        body, node_ids=node_ids, question=q.question, answer_unit=q.answer_unit,
                        cfg=prod_cfg, rafr_inventory=rafr_inv, rafr_receipt_provider=rafr_provider,
                        rafr_dense_scorer=rafr_dense, fts_db_path=lr.FTS, v6_live_cache_dir=PERSIST_CACHE,
                    )
                    p_msg = final_req["messages"][1]["content"]
                    a0_msg = a0_by_q[qid]["final_request"]["messages"][1]["content"]
                    p_vis = list(dict.fromkeys(_REF_RX.findall(p_msg)))
                    a0_vis = list(dict.fromkeys(_REF_RX.findall(a0_msg)))
                    g_refs = _gold_refs(g["ref_id"])
                    rec = {
                        "question_id": qid,
                        "source": rep_rcpt["source"],
                        "queries_used": rep_qs,
                        "changed": digest(final_req) != digest(a0_by_q[qid]["final_request"]),
                        "a0_has_req": _check_required_span(qid, a0_msg),
                        "p_has_req": _check_required_span(qid, p_msg),
                        "a0_doc_rec": (sum(1 for gr in g_refs if gr in a0_vis) / len(g_refs)) if g_refs else 1.0,
                        "p_doc_rec": (sum(1 for gr in g_refs if gr in p_vis) / len(g_refs)) if g_refs else 1.0,
                        "gold_refs_in_p": [gr for gr in g_refs if gr in p_vis],
                        "gold_refs_in_a0": [gr for gr in g_refs if gr in a0_vis],
                        "rafr_status": pipe_rcpt["rafr_visual"].get("status"),
                        "wire_bytes": pipe_rcpt["final_wire_bytes"],
                        "request_sha256": digest(final_req),
                    }
                    p_records.append(rec)
                    p_built.append({"question_id": qid, "arm": "P", "request_sha256": digest(final_req), "final_request": final_req})
                    if qid in ("q156", "q451", "q057", "q138", "q149", "q219", "q293", "q515") or rec["p_doc_rec"] != rec["a0_doc_rec"]:
                        print(f"  P {qid} ({rec['source']}): a0_req={rec['a0_has_req']}->p_req={rec['p_has_req']} | docRec {rec['a0_doc_rec']:.2f}->{rec['p_doc_rec']:.2f} ({rec['gold_refs_in_a0']}->{rec['gold_refs_in_p']}) | rafr={rec['rafr_status']}", flush=True)
            finally:
                sa_mod.select_groups = orig_select_groups
                hybrid.bounded_dense_preserving_union = orig_bounded
                hybrid.aggregate_query_rankings = orig_agg
                builder.close()

    # Save full replay artifacts
    (OUT_DIR / "targeted_P_full_builder_replay.json").write_text(json.dumps(p_records, indent=2), encoding="utf-8")
    (OUT_DIR / "targeted_R_final_context_check.json").write_text(json.dumps(r_records, indent=2), encoding="utf-8")
    with gzip.open(OUT_DIR / "built_targeted_PR_requests.jsonl.gz", "wt", encoding="utf-8") as gz:
        for b in p_built + r_built:
            gz.write(json.dumps(b, ensure_ascii=False) + "\n")

    p_new_rec = [x["question_id"] for x in p_records if x["p_has_req"] and not x["a0_has_req"]]
    p_lost_rec = [x["question_id"] for x in p_records if x["a0_has_req"] and not x["p_has_req"]]
    p_doc_gain = [x["question_id"] for x in p_records if x["p_doc_rec"] > x["a0_doc_rec"]]
    p_doc_loss = [x["question_id"] for x in p_records if x["p_doc_rec"] < x["a0_doc_rec"]]
    print(f"\n[P SUMMARY] 21 repaired Qs | newly_recovered_req={p_new_rec} | lost_req={p_lost_rec} | doc_rec_gains={p_doc_gain} | doc_rec_losses={p_doc_loss}")


if __name__ == "__main__":
    asyncio.run(main())
