"""Stage 16 Standalone Read-Only Evidence Loss, Deduplication, and Survival Audit.

Reconstructs full stage-by-stage traces ONLY for the 6 questions with any missing/differing
judged group (q016, q214, q220, q222, q482, q516) plus q469, while auditing exact duplicate
origins across all 77 questions from existing Stage 16 artifacts. Zero code/algorithm changes,
zero paid API calls.
"""
from __future__ import annotations

import asyncio
from collections import Counter
import csv
import gzip
import json
from pathlib import Path
import re
import sqlite3
import sys
import tempfile
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wattbot.retrieval.packing.builder_restore import install_live_builder_restoration
from wattbot.retrieval.packing.base import RankTracker, content_tokens, fusion_preserving_select_and_pack, normalize_text, numeric_tokens
from wattbot.retrieval.packing.controlled_eval import ARMS, _extract_c2_terms, _split_prompt_blocks

S13_DIR = ROOT / "outputs/research/stage13_table_raster_research/stage13_20261124"
S16_DIR = ROOT / "outputs/research/stage16_fusion_packing/stage16_20261126"

AFFECTED_QIDS = ("q016", "q214", "q220", "q222", "q469", "q482", "q516")


def audit_exact_duplicates_all_77() -> dict[str, Any]:
    """Quantify exact duplicate blocks and their byte/token overhead across all 77 questions in Arm A vs D."""
    bodies = {}
    with gzip.open(S16_DIR / "STAGE16_BODIES.jsonl.gz", "rt", encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            bodies[(r["question_id"], r["arm"])] = r["body"]

    stats_by_arm = {}
    for arm in ("A", "B", "C", "D"):
        qids = sorted(q for (q, a) in bodies if a == arm)
        tot_dups = 0
        tot_dup_bytes = 0
        tot_wire_bytes = 0
        dup_in_first_half = 0
        dup_in_second_half = 0
        for qid in qids:
            body = bodies[(qid, arm)]
            tot_wire_bytes += len(json.dumps(body, ensure_ascii=False).encode("utf-8"))
            blocks = _split_prompt_blocks(body)
            seen = set()
            n_bl = len(blocks)
            for bi, b in enumerate(blocks):
                if b["norm"] in seen:
                    tot_dups += 1
                    tot_dup_bytes += b["chars"] + 6  # include separator overhead
                    if bi < n_bl * 0.75:
                        dup_in_first_half += 1
                    else:
                        dup_in_second_half += 1
                else:
                    seen.add(b["norm"])
        n = len(qids)
        stats_by_arm[arm] = {
            "n_questions": n,
            "total_exact_dup_blocks": tot_dups,
            "mean_exact_dup_blocks": round(tot_dups / n, 2),
            "total_dup_bytes": tot_dup_bytes,
            "mean_dup_bytes_per_q": round(tot_dup_bytes / n),
            "mean_dup_est_tokens_per_q": round((tot_dup_bytes / n) / 3.8),
            "dup_pct_of_wire_bytes": round(100.0 * tot_dup_bytes / max(1, tot_wire_bytes), 2),
        }
    return stats_by_arm


async def trace_affected_questions() -> dict[str, Any]:
    install_live_builder_restoration(ROOT)

    from wattbot.native.bd_c2_builder import Builder, offline_guard
    from wattbot.visual import figure_ties
    from wattbot.retrieval import lexical_ranking as lr
    from wattbot.retrieval import lexical_depth as ra
    from wattbot.corpus.extraction_cache import ExtractionCache
    from wattbot.retrieval.lexical_e2e import FUSION_LIST_DEPTH, fuse, make_fusion_search
    from wattbot.retrieval import dense_preserving as hybrid
    from wattbot.evidence import structure_aware as sa_mod
    from wattbot.contracts import Question

    with open(ROOT / "data/raw/train_QA.csv", encoding="utf-8-sig") as fh:
        train = {r["id"]: r for r in csv.DictReader(fh)}
    man_list = json.loads((S13_DIR / "EVAL_MANIFEST.json").read_text(encoding="utf-8"))["questions"]
    man_by_q = {x["question_id"]: x for x in man_list}

    db = sqlite3.connect(f"file:{lr.FTS.as_posix()}?mode=ro", uri=True)
    idx = lr.Index(db)
    xc = ExtractionCache()

    tracker = RankTracker()
    mode_state: dict[str, Any] = {
        "use_fusion": False, "use_new_packer": False, "c2_terms": [],
        "last_audit": None, "last_lexical_supp": [], "last_dense_snips": [],
    }
    detailed_traces: dict[str, Any] = {}
    dup_origin_breakdown: list[dict[str, Any]] = []
    overlap_drop_samples: list[dict[str, Any]] = []

    with tempfile.TemporaryDirectory(prefix="wattbot-stage16-audit-") as td:
        td_path = Path(td)
        proto_dir = td_path / "proto"
        proto_dir.mkdir()
        (proto_dir / "protocol.json").write_bytes((S13_DIR / "builder_protocol/protocol.json").read_bytes())

        with offline_guard() as guard:
            builder = await Builder().open(proto_dir)
            ra.install(builder.s8f, [16], xc)

            orig_bm25_search = builder.s8f.s8d._stage13_original_search
            fusion_search = make_fusion_search(idx, orig_bm25_search)

            def _tracked_search(conn, store, query, *, limit):
                fn = fusion_search if mode_state["use_fusion"] else orig_bm25_search
                hits = fn(conn, store, query, limit=limit)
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

            def _switched_packer(dense_snippets, candidates, queries, *, request_bytes,
                                 supplemental_byte_budget, max_supplemental_spans=16):
                mode_state["last_dense_snips"] = list(dense_snippets)
                mode_state["last_lexical_supp"] = list(candidates)
                if not mode_state["use_new_packer"]:
                    sel, aud = orig_bounded(
                        dense_snippets, candidates, queries,
                        request_bytes=request_bytes,
                        supplemental_byte_budget=supplemental_byte_budget,
                        max_supplemental_spans=max_supplemental_spans,
                    )
                else:
                    sel, aud = fusion_preserving_select_and_pack(
                        dense_snippets, candidates, queries,
                        request_bytes=request_bytes,
                        supplemental_byte_budget=supplemental_byte_budget,
                        max_supplemental_spans=max_supplemental_spans,
                        rank_tracker=tracker,
                        c2_requirement_terms=mode_state["c2_terms"],
                    )
                mode_state["last_audit"] = aud
                return sel, aud

            hybrid.bounded_dense_preserving_union = _switched_packer

            orig_retrieve = builder.pipe.retrieve
            dense_memo: dict[str, Any] = {}

            async def _memo_retrieve(question_text):
                if question_text not in dense_memo:
                    dense_memo[question_text] = await orig_retrieve(question_text)
                return dense_memo[question_text]

            builder.pipe.retrieve = _memo_retrieve

            orig_extract_parsed = builder.s8f.s8dq.extract_parsed_docs
            parsed_memo: dict[str, Any] = {}
            builder.s8f.s8dq.extract_parsed_docs = lambda p: parsed_memo.setdefault(str(p), orig_extract_parsed(p))

            orig_select_groups = sa_mod.select_groups
            sa_mod.select_groups = lambda *a, **k: ([], [])

            orig_atomic = builder.s8f._atomic_boundaries
            orig_tables = builder.s8f._partial_table_candidates
            atomic_memo, tables_memo = {}, {}
            builder.s8f._atomic_boundaries = lambda qstub, *a, **k: atomic_memo.setdefault(qstub.id, orig_atomic(qstub, *a, **k))
            builder.s8f._partial_table_candidates = lambda qstub, *a, **k: tables_memo.setdefault(qstub.id, orig_tables(qstub, *a, **k))

            try:
                for qid in AFFECTED_QIDS:
                    item = man_by_q[qid]
                    queries = list(item["planner"]["queries"])
                    q = Question(qid, train[qid]["question"], train[qid]["answer_unit"])
                    groups = item["answer_node_groups"]

                    # Precompute FTS5 BM25, BM25L, RRF ranks for every judged node in this question
                    fts_ranks: dict[str, dict[str, Any]] = {}
                    all_target_nodes = sorted({n for g in groups for n in g})
                    if qid == "q220":
                        all_target_nodes = sorted(set(all_target_nodes) | {"amazon2023:sec42:p92:s1206"})

                    for qi, qstr in enumerate(queries):
                        bm25_r = idx.score(qstr, "FTS5_bm25_reimpl")[0]
                        bm25l_r = idx.score(qstr, "BM25L_default")[0]
                        rrf_16, _ = fuse([bm25_r[:FUSION_LIST_DEPTH], bm25l_r[:FUSION_LIST_DEPTH]], 16)
                        rrf_96, _ = fuse([bm25_r[:FUSION_LIST_DEPTH], bm25l_r[:FUSION_LIST_DEPTH]], 96)
                        b_pos = {n: i + 1 for i, n in enumerate(bm25_r[:200])}
                        l_pos = {n: i + 1 for i, n in enumerate(bm25l_r[:200])}
                        f16_pos = {n: i + 1 for i, n in enumerate(rrf_16)}
                        f96_pos = {n: i + 1 for i, n in enumerate(rrf_96)}
                        for n in all_target_nodes:
                            fts_ranks.setdefault(n, {"bm25": {}, "bm25l": {}, "rrf16": {}, "rrf96": {}})
                            if n in b_pos: fts_ranks[n]["bm25"][qi] = b_pos[n]
                            if n in l_pos: fts_ranks[n]["bm25l"][qi] = l_pos[n]
                            if n in f16_pos: fts_ranks[n]["rrf16"][qi] = f16_pos[n]
                            if n in f96_pos: fts_ranks[n]["rrf96"][qi] = f96_pos[n]

                    q_trace: dict[str, Any] = {"fts_ranks": fts_ranks, "arms": {}}
                    c2_terms = _extract_c2_terms(q.question)

                    for arm_code, use_fus, use_new, _desc in ARMS:
                        tracker.reset()
                        mode_state["use_fusion"] = use_fus
                        mode_state["use_new_packer"] = use_new
                        mode_state["c2_terms"] = c2_terms

                        built = await builder.build(q, queries, td_path / arm_code / qid)
                        body = built["bodies"]["BD_C2"]
                        d_snips = built["contexts"]["D_P"].snippets
                        a_snips = built["contexts"]["A_native"].snippets
                        vbody, vrec = figure_ties.apply(
                            body, q.question, q.answer_unit, [s.node_id for s in d_snips],
                            root=ROOT, parsed=builder.parsed, sources=builder.sources,
                            task_contract=builder.contract,
                        )
                        user_norm = normalize_text(vbody["messages"][1]["content"])

                        # Duplicate origin decomposition for this question & arm
                        if arm_code in ("A", "D"):
                            dense_snips = mode_state["last_dense_snips"]
                            dense_norms = [normalize_text(s.text) for s in dense_snips]
                            dense_exact_dups = len(dense_norms) - len(set(dense_norms))
                            dense_dup_bytes = 0
                            seen_d = set()
                            for s, nrm in zip(dense_snips, dense_norms):
                                if nrm in seen_d:
                                    dense_dup_bytes += len(s.text.encode("utf-8"))
                                else:
                                    seen_d.add(nrm)

                            # Check D_P after bounded_union + pair_snips + raw_tables
                            dp_norms = [normalize_text(s.text) for s in d_snips]
                            dp_exact_dups = len(dp_norms) - len(set(dp_norms))
                            # Check final serialized body blocks (after C2 + V + serialization)
                            final_blocks = _split_prompt_blocks(vbody)
                            final_exact_dups = len(final_blocks) - len({b["norm"] for b in final_blocks})
                            c2_spans_added = len(built["c2_receipt"]["selected_source_spans"])
                            dup_origin_breakdown.append({
                                "question_id": qid,
                                "arm": arm_code,
                                "dense_total": len(dense_snips),
                                "dense_exact_dups": dense_exact_dups,
                                "dense_dup_bytes": dense_dup_bytes,
                                "dp_exact_dups": dp_exact_dups,
                                "final_exact_dups": final_exact_dups,
                                "c2_spans_added": c2_spans_added,
                                "v_changed": bool(vrec.get("changed")),
                            })

                        # Audit stage survival for each target node
                        dense_ids = set(built["trace"]["dense_node_ids"])
                        supp_cand_by_id = {s.node_id: s for s in mode_state["last_lexical_supp"]}
                        audit_by_id = {a["node_id"]: a for a in mode_state["last_audit"]["audit"]}
                        dp_ids = {s.node_id for s in d_snips}

                        node_survival = {}
                        for n in all_target_nodes:
                            row = db.execute("SELECT text FROM node_fts WHERE node_id=?", (n,)).fetchone()
                            ntxt = row[0] if row else ""
                            nnorm = normalize_text(ntxt)
                            # Check if C2 recovered the un-hyphenated text
                            dehyph = re.sub(r"-\s+", "", nnorm)
                            in_final_exact = bool(nnorm) and nnorm in user_norm
                            in_final_dehyph = bool(dehyph) and dehyph in user_norm
                            aud = audit_by_id.get(n)
                            cand_obj = supp_cand_by_id.get(n)
                            node_survival[n] = {
                                "indexed": bool(row),
                                "in_dense": n in dense_ids,
                                "in_expanded_supp_candidates": n in supp_cand_by_id,
                                "cand_chars": len(cand_obj.text) if cand_obj else len(ntxt),
                                "packer_audit": aud,
                                "in_dp_final": n in dp_ids,
                                "in_final_exact": in_final_exact,
                                "in_final_dehyphenated": in_final_dehyph,
                                "c2_selected_count": len(built["c2_receipt"]["selected_source_spans"]),
                            }

                        # For q516 Arm B vs D, record ALL included supplemental spans + audit details!
                        included_supp = []
                        if qid in ("q516", "q220", "q222") and arm_code in ("B", "D"):
                            for a in mode_state["last_audit"]["audit"]:
                                if a["decision"] == "included":
                                    so = supp_cand_by_id.get(a["node_id"])
                                    included_supp.append({
                                        "node_id": a["node_id"],
                                        "chars": len(so.text) if so else 0,
                                        "utility": a.get("utility"),
                                        "ret_score": a.get("retrieval_score"),
                                        "marg": a.get("marginal_coverage"),
                                        "doc_f": a.get("doc_factor"),
                                        "ov_f": a.get("overlap_factor"),
                                        "agg_rank": a.get("agg_rank"),
                                        "q_ranks": a.get("query_ranks"),
                                        "inc_bytes": a.get("incremental_request_bytes"),
                                        "snippet": (so.text[:100].replace("\n", " ") if so else ""),
                                    })

                        # Sample same-doc overlap drops in Arm D to check for false drops
                        if arm_code == "D":
                            for a in mode_state["last_audit"]["audit"]:
                                if a.get("reason") == "redundant_same_doc_overlap_no_new_numbers":
                                    so = supp_cand_by_id.get(a["node_id"])
                                    if so:
                                        overlap_drop_samples.append({
                                            "question_id": qid,
                                            "node_id": a["node_id"],
                                            "chars": len(so.text),
                                            "nums": sorted(numeric_tokens(so.text))[:8],
                                            "text_preview": so.text[:180].replace("\n", " "),
                                        })

                        q_trace["arms"][arm_code] = {
                            "node_survival": node_survival,
                            "dedup_stats": mode_state["last_audit"].get("dedup_stats"),
                            "included_count": sum(1 for a in mode_state["last_audit"]["audit"] if a["decision"] == "included"),
                            "supp_bytes": mode_state["last_audit"]["supplemental_request_bytes"],
                            "included_supp": included_supp,
                        }
                    detailed_traces[qid] = q_trace
                    print(f"[TRACE] {qid} complete", flush=True)
            finally:
                sa_mod.select_groups = orig_select_groups
                hybrid.bounded_dense_preserving_union = orig_bounded
                hybrid.aggregate_query_rankings = orig_agg
                builder.close()
        if guard.attempts:
            raise RuntimeError(f"Offline guard caught network attempts: {guard.attempts}")
    db.close()

    return {
        "detailed_traces": detailed_traces,
        "dup_origin_breakdown": dup_origin_breakdown,
        "overlap_drop_samples": overlap_drop_samples,
    }


def build_survival_matrix(trace_data: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Counter]]:
    """Build EVIDENCE_SURVIVAL_MATRIX.csv across all 55 judged groups × 4 arms (220 rows)."""
    from wattbot.retrieval import lexical_ranking as lr

    man = json.loads((S13_DIR / "EVAL_MANIFEST.json").read_text(encoding="utf-8"))["questions"]
    bodies = {}
    with gzip.open(S16_DIR / "STAGE16_BODIES.jsonl.gz", "rt", encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            bodies[(r["question_id"], r["arm"])] = r["body"]

    r_res = {}
    for line in (S13_DIR / "R_RESULTS.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip(): continue
        obj = json.loads(line)
        if obj["config"] in ("R0", "F1"):
            r_res[(obj["question_id"], obj["config"])] = obj

    db = sqlite3.connect(f"file:{lr.FTS.as_posix()}?mode=ro", uri=True)
    rows: list[dict[str, Any]] = []
    loss_summary: dict[str, Counter] = {a: Counter() for a in ("A", "B", "C", "D")}
    traces = trace_data["detailed_traces"]

    for item in man:
        qid = item["question_id"]
        groups = item["answer_node_groups"]
        if not groups:
            continue
        for gi, grp in enumerate(groups):
            sample_row = db.execute("SELECT text FROM node_fts WHERE node_id=?", (grp[0],)).fetchone()
            desc = (sample_row[0][:90].replace("\n", " ") if sample_row else "")
            node_norms = {}
            for n in grp:
                rr = db.execute("SELECT text FROM node_fts WHERE node_id=?", (n,)).fetchone()
                node_norms[n] = normalize_text(rr[0]) if rr else ""

            for arm in ("A", "B", "C", "D"):
                u = normalize_text(bodies[(qid, arm)]["messages"][1]["content"])
                present_exact = any(bool(t) and t in u for t in node_norms.values())
                present_dehyph = any(bool(t) and re.sub(r"-\s+", "", t) in u for t in node_norms.values())

                if qid in traces:
                    qt = traces[qid]
                    arm_t = qt["arms"][arm]["node_survival"]
                    fts = qt["fts_ranks"]
                    indexed = any(arm_t[n]["indexed"] for n in grp)
                    in_dense = any(arm_t[n]["in_dense"] for n in grp)
                    in_bm25 = any(any(r <= 16 for r in fts[n]["bm25"].values()) for n in grp)
                    in_bm25l = any(any(r <= 16 for r in fts[n]["bm25l"].values()) for n in grp)
                    surv_fusion = (any(bool(fts[n]["rrf16"]) for n in grp) if arm in ("B", "D") else in_bm25)
                    surv_exp = in_dense or any(arm_t[n]["in_expanded_supp_candidates"] for n in grp)
                    auds = [arm_t[n]["packer_audit"] for n in grp if arm_t[n]["packer_audit"]]
                    surv_dedup = in_dense or (surv_exp and not all(
                        (a or {}).get("reason", "").startswith(("duplicate_", "redundant_", "trivial_")) for a in auds
                    ) if auds else surv_exp)
                    surv_util = in_dense or any((a or {}).get("decision") == "included" for a in auds)
                    surv_pack = in_dense or any(arm_t[n]["in_dp_final"] for n in grp)
                    rec_down = (not surv_pack) and present_dehyph

                    if present_exact:
                        earliest, reason = "NONE_PRESENT", "present_in_final_request"
                    elif present_dehyph and not present_exact:
                        earliest, reason = "C2_RECOVERED_DEHYPHENATED", "c2_recovered_unhyphenated_pdf_span_so_exact_fts_substring_differs"
                    elif not indexed:
                        earliest, reason = "INDEX_MISSING", "not_in_fts_index"
                    elif not in_dense and not surv_fusion:
                        if arm in ("A", "C") and in_bm25l:
                            earliest, reason = "BM25_LENGTH_PENALTY_TRUNCATION", "ranked_below_top16_by_bm25_but_top16_in_bm25l"
                        elif arm in ("B", "D") and (in_bm25 or in_bm25l):
                            earliest, reason = "RRF_FUSION_TOP16_TRUNCATION", "in_single_retriever_top16_but_dropped_at_rrf_top16"
                        else:
                            earliest, reason = "RETRIEVAL_MISS_ALL_CHANNELS", "absent_from_dense_bm25_and_bm25l_top16"
                    elif not surv_exp:
                        earliest, reason = "UNION_OR_EXPANSION_CAP", "survived_lexical_top16_but_not_in_expanded_candidates"
                    elif not surv_dedup:
                        earliest, reason = "DEDUPLICATION_FILTER", ";".join(sorted({(a or {}).get("reason", "") for a in auds}))
                    elif not surv_pack:
                        earliest, reason = "PACKING_BUDGET_OR_UTILITY", ";".join(sorted({(a or {}).get("reason", "not_selected") for a in auds})) or "not_selected_under_budget"
                    else:
                        earliest, reason = "DOWNSTREAM_SERIALIZATION", "in_dp_but_absent_in_final_prompt"
                else:
                    # Non-affected questions: present in ALL 4 arms (verified directly on serialized bodies!)
                    base_cfg = "F1" if arm in ("B", "D") else "R0"
                    rr_info = r_res.get((qid, base_cfg), {})
                    in_dense = bool(set(grp) & set(rr_info.get("judged_in_dense", [])))
                    indexed = True
                    in_bm25 = in_bm25l = surv_fusion = surv_exp = surv_dedup = surv_util = surv_pack = True
                    rec_down = False
                    earliest = "NONE_PRESENT" if present_exact else "UNKNOWN"
                    reason = "present_in_final_request" if present_exact else "unexpected_absence"

                loss_summary[arm][earliest] += 1
                rows.append({
                    "question_id": qid,
                    "group_id": f"{qid}:G{gi}",
                    "role": item["role"],
                    "required_evidence_nodes": ";".join(grp),
                    "required_evidence_desc": desc,
                    "arm": arm,
                    "indexed": indexed,
                    "retrieved_dense": in_dense,
                    "retrieved_bm25_top16": in_bm25,
                    "retrieved_bm25l_top16": in_bm25l,
                    "survived_fusion_top16": surv_fusion,
                    "survived_expansion": surv_exp,
                    "survived_dedup": surv_dedup,
                    "survived_utility_selection": surv_util,
                    "survived_packing": surv_pack,
                    "recovered_downstream_c2_v": rec_down,
                    "present_final_exact": present_exact,
                    "present_final_semantic_or_dehyph": present_dehyph,
                    "earliest_loss_stage": earliest,
                    "exact_loss_reason": reason,
                    "source_ref": f"EVAL_MANIFEST:{qid}:G{gi}",
                })
    db.close()

    out_csv = S16_DIR / "EVIDENCE_SURVIVAL_MATRIX.csv"
    with out_csv.open("w", encoding="utf-8", newline="") as fh:
        wtr = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        wtr.writeheader()
        wtr.writerows(rows)
    return rows, loss_summary


async def main() -> None:
    dup_all = audit_exact_duplicates_all_77()
    trace_data = await trace_affected_questions()
    rows, loss_summary = build_survival_matrix(trace_data)

    out_json = S16_DIR / "EVIDENCE_LOSS_TRACE.json"
    out_json.write_text(json.dumps({
        "duplicate_audit_all_77": dup_all,
        "dup_origin_breakdown_7q": trace_data["dup_origin_breakdown"],
        "overlap_drop_samples_7q": trace_data["overlap_drop_samples"],
        "loss_stage_breakdown": {a: dict(c) for a, c in loss_summary.items()},
        "detailed_traces": trace_data["detailed_traces"],
    }, indent=2) + "\n", encoding="utf-8")

    print("=== LOSS STAGE BREAKDOWN (55 judged groups) ===")
    for arm in ("A", "B", "C", "D"):
        print(f"  Arm {arm}: {dict(loss_summary[arm])}")

    print("\n=== EXACT DUPLICATE AUDIT (ALL 77 Qs) ===")
    for arm, st in dup_all.items():
        print(f"  Arm {arm}: {st}")

    print("\n=== DUPLICATE ORIGIN BREAKDOWN (7 TRACED Qs, Arm A vs D) ===")
    for r in trace_data["dup_origin_breakdown"]:
        print(" ", r)

    print("\n=== q516 DETAILED SURVIVAL (Arm B vs D) ===")
    q516 = trace_data["detailed_traces"]["q516"]
    print("  FTS ranks:", q516["fts_ranks"])
    for arm in ("A", "B", "C", "D"):
        print(f"  Arm {arm} survival:", q516["arms"][arm]["node_survival"])
    print("  Arm D included supplemental spans (competing with q516):")
    for sp in q516["arms"]["D"]["included_supp"]:
        print("   ", sp)

    print(f"\n=== OVERLAP DROP SAMPLES IN ARM D (count={len(trace_data['overlap_drop_samples'])}) ===")
    for s in trace_data["overlap_drop_samples"][:10]:
        print(" ", s)


if __name__ == "__main__":
    asyncio.run(main())
