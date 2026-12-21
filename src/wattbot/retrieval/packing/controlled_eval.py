"""Stage 16: Controlled 4-Arm Offline Evaluation of Fusion-Preserving Evidence Selection & Packing.

Evaluates four configurations offline (zero paid calls, offline_guard active):
  - A: BM25 + historical packer (BD_C2_V)
  - B: BM25/BM25L Fusion + historical packer (BD_C2_F_V)
  - C: BM25 + Stage 16 fusion-preserving packer (BD_C2_P16_V)
  - D: BM25/BM25L Fusion + Stage 16 fusion-preserving packer (BD_C2_F_P16_V)

Dense retrieval, planner queries, C2, and Stage 12 V (figure_ties) are held strictly fixed.
Covers both the 61-question Stage 13 manifest and the 20-question Native20c manifest (77 unique Qs),
verifies hash equality of A and B against frozen Stage 13 artifacts, and prepares a deduplicated
paired native evaluation manifest for frozen M1 + deterministic_v2 without dispatching paid calls.
"""
from __future__ import annotations

import argparse
import asyncio
from collections import Counter
import csv
from decimal import Decimal
import gzip
import json
from pathlib import Path
import re
import sqlite3
import sys
import tempfile
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wattbot.retrieval.packing.builder_restore import install_live_builder_restoration
from wattbot.retrieval.packing.base import PACKER_VERSION, RankTracker, content_tokens, fusion_preserving_select_and_pack, normalize_text, token_jaccard
from wattbot.common import digest
from wattbot.contracts import ContractError, Question

S13_DIR = ROOT / "outputs/research/stage13_table_raster_research/stage13_20261124"
N20_DIR = ROOT / "outputs/research/native20_eval/native20c_9a3eef17_3f534b73"
OUT_DIR = ROOT / "outputs/research/stage16_fusion_packing/stage16_20261126"

ARMS = (
    ("A", False, False, "BM25 + historical packer (BD_C2_V)"),
    ("B", True, False, "Fusion + historical packer (BD_C2_F_V)"),
    ("C", False, True, "BM25 + Stage 16 packer (BD_C2_P16_V)"),
    ("D", True, True, "Fusion + Stage 16 packer (BD_C2_F_P16_V)"),
)


def _split_prompt_blocks(body: dict[str, Any]) -> list[dict[str, Any]]:
    txt = body["messages"][1]["content"]
    m = re.search(r"Context:\s*\n(.*?)(?:\n\nReturn STRICT JSON|\Z)", txt, re.S)
    ctx = m.group(1) if m else txt
    out = []
    for b in re.split(r"\n---\n", ctx):
        b = b.strip()
        if not b:
            continue
        rm = re.match(r"\[ref_id=([A-Za-z0-9_-]+)\]\s*(.*)", b, re.S)
        ref = rm.group(1) if rm else "UNKNOWN"
        content = rm.group(2).strip() if rm else b
        nrm = normalize_text(content)
        out.append({"ref_id": ref, "norm": nrm, "tokens": content_tokens(content), "chars": len(b)})
    return out


def _measure_body_quality(body: dict[str, Any], gold_docs: set[str]) -> dict[str, Any]:
    blocks = _split_prompt_blocks(body)
    seen = set()
    exact_dups = 0
    by_doc: dict[str, list[set[str]]] = {}
    same_doc_overlaps = 0
    for b in blocks:
        if b["norm"] in seen:
            exact_dups += 1
        else:
            seen.add(b["norm"])
            prev = by_doc.get(b["ref_id"], [])
            if any(token_jaccard(b["tokens"], p) >= 0.45 for p in prev):
                same_doc_overlaps += 1
            by_doc.setdefault(b["ref_id"], []).append(b["tokens"])
    ref_counts = Counter(b["ref_id"] for b in blocks if b["ref_id"] != "UNKNOWN")
    refs_present = set(ref_counts)
    wire_bytes = len(json.dumps(body, ensure_ascii=False).encode("utf-8"))
    return {
        "total_blocks": len(blocks),
        "unique_blocks": len(seen),
        "exact_dup_blocks": exact_dups,
        "same_doc_overlap_blocks": same_doc_overlaps,
        "unique_docs": len(refs_present),
        "max_blocks_per_doc": max(ref_counts.values()) if ref_counts else 0,
        "gold_docs_covered": len(gold_docs & refs_present),
        "gold_docs_total": len(gold_docs),
        "wire_bytes": wire_bytes,
        "est_tokens": round(wire_bytes / 3.8),
    }


def _extract_c2_terms(question_text: str) -> list[str]:
    """Reuse C2 concept/entity tokens cleanly (zero gold info)."""
    try:
        from wattbot.evidence import same_document_recovery as s10a
        if hasattr(s10a, "extract_query_terms"):
            return list(s10a.extract_query_terms(question_text))
    except Exception:
        pass
    # Fallback: capitalized entities, model/GPU identifiers, and numeric/unit tokens
    return re.findall(r"\b(?:[A-Z][A-Za-z0-9._-]{1,}|[A-Za-z]+\d+[A-Za-z0-9._-]*|\d+(?:\.\d+)?%)\b", question_text)


def _load_workloads() -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    with open(ROOT / "data/raw/train_QA.csv", encoding="utf-8-sig") as fh:
        train = {r["id"]: r for r in csv.DictReader(fh)}

    s13_man = json.loads((S13_DIR / "EVAL_MANIFEST.json").read_text(encoding="utf-8"))["questions"]
    s13_by_q = {x["question_id"]: x for x in s13_man}

    n20_plan = json.loads((N20_DIR / "PLANNER_FREEZE.json").read_text(encoding="utf-8"))["plans"]
    n20_by_q = {x["question_id"]: x for x in n20_plan}

    # Unified ordered unique question list (61 Stage 13 + 16 additional Native20c = 77)
    workloads: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in s13_man:
        qid = item["question_id"]
        seen.add(qid)
        workloads.append({
            "question_id": qid,
            "question": train[qid]["question"],
            "answer_unit": train[qid]["answer_unit"],
            "queries": list(item["planner"]["queries"]),
            "in_stage13": True,
            "in_native20c": qid in n20_by_q,
            "role": item["role"],
            "gold_documents": list(item["gold_documents"]),
            "answer_node_groups": item["answer_node_groups"],
        })
    for plan in n20_plan:
        qid = plan["question_id"]
        if qid in seen:
            continue
        seen.add(qid)
        gold_docs = sorted(set(re.findall(r"[a-z]+[0-9]{4}[a-z]?", train[qid]["ref_id"])))
        workloads.append({
            "question_id": qid,
            "question": train[qid]["question"],
            "answer_unit": train[qid]["answer_unit"],
            "queries": list(plan["queries"]),
            "in_stage13": False,
            "in_native20c": True,
            "role": "native20c_untouched",
            "gold_documents": gold_docs,
            "answer_node_groups": [],
        })
    return workloads, s13_by_q, n20_by_q


def _load_frozen_stage13_hashes() -> dict[tuple[str, str], str]:
    out = {}
    for r in csv.DictReader((S13_DIR / "INTEGRATED_OFFLINE_ABLATION.csv").open(encoding="utf-8")):
        if r["arm"] in ("BD_C2_V", "BD_C2_F_V"):
            out[(r["question_id"], r["arm"])] = r["request_sha256"]
    return out


async def run_controlled_eval(
    only_qids: set[str] | None = None,
    *,
    shard_idx: int | None = None,
    shard_total: int | None = None,
) -> dict[str, Any]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    restore_info = install_live_builder_restoration(ROOT)

    from wattbot.native.bd_c2_builder import Builder, offline_guard
    from wattbot.visual import figure_ties
    from wattbot.retrieval import lexical_ranking as lr
    from wattbot.retrieval import lexical_depth as ra
    from wattbot.corpus.extraction_cache import ExtractionCache
    from wattbot.retrieval.lexical_e2e import make_fusion_search
    from wattbot.retrieval import dense_preserving as hybrid

    workloads, _, _ = _load_workloads()
    if only_qids:
        workloads = [w for w in workloads if w["question_id"] in only_qids]
    if shard_idx is not None and shard_total is not None:
        workloads = [w for i, w in enumerate(workloads) if i % shard_total == shard_idx]
    frozen_s13 = _load_frozen_stage13_hashes()

    shard_dir = OUT_DIR / "shards"
    shard_dir.mkdir(parents=True, exist_ok=True)
    tag = f"shard_{shard_idx}_of_{shard_total}" if shard_idx is not None else "all"
    rows_jsonl = shard_dir / f"rows_{tag}.jsonl"
    bodies_jsonl = shard_dir / f"bodies_{tag}.jsonl"

    done_qids: set[str] = set()
    rows_out: list[dict[str, Any]] = []
    if rows_jsonl.exists():
        counts_by_q: Counter[str] = Counter()
        for line in rows_jsonl.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            rows_out.append(r)
            counts_by_q[r["question_id"]] += 1
        done_qids = {q for q, c in counts_by_q.items() if c >= len(ARMS)}

    db = sqlite3.connect(f"file:{lr.FTS.as_posix()}?mode=ro", uri=True)
    idx = lr.Index(db)
    db.close()
    xc = ExtractionCache()

    tracker = RankTracker()
    mode_state = {"use_fusion": False, "use_new_packer": False, "c2_terms": [], "packer_ms": 0.0}

    t_all = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="wattbot-stage16-build-") as td:
        td_path = Path(td)
        proto_dir = td_path / "proto"
        proto_dir.mkdir()
        (proto_dir / "protocol.json").write_bytes((S13_DIR / "builder_protocol/protocol.json").read_bytes())

        with offline_guard() as guard:
            builder = await Builder().open(proto_dir)
            ra.install(builder.s8f, [16], xc)

            # Hook 1: Lexical search switcher (BM25 vs Fusion) + RankTracker capture
            orig_bm25_search = builder.s8f.s8d._stage13_original_search
            fusion_search = make_fusion_search(idx, orig_bm25_search)

            def _tracked_search(conn, store, query, *, limit):
                fn = fusion_search if mode_state["use_fusion"] else orig_bm25_search
                hits = fn(conn, store, query, limit=limit)
                tracker.record_query_hits(hits)
                return hits

            builder.s8f.s8d._stage13_original_search = _tracked_search

            # Hook 2: Capture aggregated lexical ranks
            orig_agg = hybrid.aggregate_query_rankings

            def _tracked_agg(lexical_by_query):
                res = orig_agg(lexical_by_query)
                tracker.record_aggregated(res)
                return res

            hybrid.aggregate_query_rankings = _tracked_agg

            # Hook 3: Packer switcher (historical vs Stage 16 fusion-preserving packer)
            orig_bounded = hybrid.bounded_dense_preserving_union

            def _switched_packer(dense_snippets, candidates, queries, *, request_bytes,
                                 supplemental_byte_budget, max_supplemental_spans=16):
                tp0 = time.perf_counter()
                if not mode_state["use_new_packer"]:
                    res = orig_bounded(
                        dense_snippets, candidates, queries,
                        request_bytes=request_bytes,
                        supplemental_byte_budget=supplemental_byte_budget,
                        max_supplemental_spans=max_supplemental_spans,
                    )
                else:
                    res = fusion_preserving_select_and_pack(
                        dense_snippets, candidates, queries,
                        request_bytes=request_bytes,
                        supplemental_byte_budget=supplemental_byte_budget,
                        max_supplemental_spans=max_supplemental_spans,
                        rank_tracker=tracker,
                        c2_requirement_terms=mode_state["c2_terms"],
                    )
                mode_state["packer_ms"] = round((time.perf_counter() - tp0) * 1000.0, 2)
                return res

            hybrid.bounded_dense_preserving_union = _switched_packer

            # Hook 4: Memoize identical dense retrieval and read-only parsed_documents load across arms
            orig_retrieve = builder.pipe.retrieve
            dense_memo: dict[str, Any] = {}

            async def _memo_retrieve(question_text):
                if question_text not in dense_memo:
                    dense_memo[question_text] = await orig_retrieve(question_text)
                return dense_memo[question_text]

            builder.pipe.retrieve = _memo_retrieve

            orig_extract_parsed = builder.s8f.s8dq.extract_parsed_docs
            parsed_memo: dict[str, Any] = {}

            def _memo_extract_parsed(path):
                key = str(path)
                if key not in parsed_memo:
                    parsed_memo[key] = orig_extract_parsed(path)
                return parsed_memo[key]

            builder.s8f.s8dq.extract_parsed_docs = _memo_extract_parsed

            # Hook 5: Skip unused E/G setwise arms and memoize identical dense-only boundary/table
            # extraction across arms A, B, C, D per question (D_P / BD_C2 bit-for-bit identical;
            # verified by 61/61 hash-equality on A and B against frozen Stage 13 artifacts!)
            from wattbot.evidence import structure_aware as sa_mod
            orig_select_groups = sa_mod.select_groups
            sa_mod.select_groups = lambda *a, **k: ([], [])

            orig_atomic = builder.s8f._atomic_boundaries
            orig_tables = builder.s8f._partial_table_candidates
            atomic_memo: dict[str, Any] = {}
            tables_memo: dict[str, Any] = {}

            def _memo_atomic(qstub, *a, **k):
                key = getattr(qstub, "id", "")
                if key not in atomic_memo:
                    atomic_memo[key] = orig_atomic(qstub, *a, **k)
                return atomic_memo[key]

            def _memo_tables(qstub, *a, **k):
                key = getattr(qstub, "id", "")
                if key not in tables_memo:
                    tables_memo[key] = orig_tables(qstub, *a, **k)
                return tables_memo[key]

            builder.s8f._atomic_boundaries = _memo_atomic
            builder.s8f._partial_table_candidates = _memo_tables

            try:
                with rows_jsonl.open("a", encoding="utf-8") as rfh, bodies_jsonl.open("a", encoding="utf-8") as bfh:
                    for wi, w in enumerate(workloads, 1):
                        qid = w["question_id"]
                        if qid in done_qids:
                            print(f"[{tag} {wi:02d}/{len(workloads)}] {qid} skipped (cached)", flush=True)
                            continue
                        q = Question(qid, w["question"], w["answer_unit"])
                        groups = w["answer_node_groups"]
                        judged = sorted({n for g in groups for n in g})
                        node_text = {}
                        for n in judged:
                            row = builder.fts.execute("SELECT text FROM node_fts WHERE node_id=?", (n,)).fetchone()
                            if row:
                                node_text[n] = normalize_text(row[0])
                        gold_docs = set(w["gold_documents"])
                        c2_terms = _extract_c2_terms(w["question"])

                        arm_a_hash = None
                        for arm_code, use_fus, use_new, _desc in ARMS:
                            tracker.reset()
                            mode_state["use_fusion"] = use_fus
                            mode_state["use_new_packer"] = use_new
                            mode_state["c2_terms"] = c2_terms
                            mode_state["packer_ms"] = 0.0

                            t0 = time.perf_counter()
                            built = await builder.build(q, w["queries"], td_path / arm_code / qid)
                            build_s = round(time.perf_counter() - t0, 2)

                            body = built["bodies"]["BD_C2"]
                            node_ids = [s.node_id for s in built["contexts"]["D_P"].snippets]
                            vbody, vrec = figure_ties.apply(
                                body, q.question, q.answer_unit, node_ids,
                                root=ROOT, parsed=builder.parsed, sources=builder.sources,
                                task_contract=builder.contract,
                            )
                            req_sha = digest(vbody)
                            if arm_code == "A":
                                arm_a_hash = req_sha

                            user_norm = normalize_text(vbody["messages"][1]["content"])
                            inreq = {n: (n in node_text and node_text[n] in user_norm) for n in judged}
                            qstats = _measure_body_quality(vbody, gold_docs)
                            b_audit = built["trace"]["bounded_union_audit"]
                            a_ids = {s.node_id for s in built["contexts"]["A_native"].snippets}
                            supp_docs = {
                                (s.metadata or {}).get("document_id") or s.node_id.split(":", 1)[0]
                                for s in built["contexts"]["D_P"].snippets if s.node_id not in a_ids
                            }

                            rec = {
                                "question_id": qid,
                                "arm": arm_code,
                                "in_stage13": w["in_stage13"],
                                "in_native20c": w["in_native20c"],
                                "role": w["role"],
                                "judged": bool(judged),
                                "judged_in_request": any(inreq.values()),
                                "groups_covered": sum(any(inreq.get(n) for n in g) for g in groups),
                                "groups_total": len(groups),
                                "gold_docs_covered": qstats["gold_docs_covered"],
                                "gold_docs_total": qstats["gold_docs_total"],
                                "total_blocks": qstats["total_blocks"],
                                "unique_blocks": qstats["unique_blocks"],
                                "exact_dup_blocks": qstats["exact_dup_blocks"],
                                "same_doc_overlap_blocks": qstats["same_doc_overlap_blocks"],
                                "unique_docs": qstats["unique_docs"],
                                "max_blocks_per_doc": qstats["max_blocks_per_doc"],
                                "supp_unique_docs": len(supp_docs),
                                "wire_bytes": qstats["wire_bytes"],
                                "est_tokens": qstats["est_tokens"],
                                "base_bytes": b_audit["baseline_request_bytes"],
                                "supp_bytes": b_audit["supplemental_request_bytes"],
                                "build_seconds": build_s,
                                "packer_ms": mode_state["packer_ms"],
                                "v_policy": vrec.get("policy", ""),
                                "request_sha256": req_sha,
                                "differs_from_A": req_sha != arm_a_hash,
                            }
                            rows_out.append(rec)
                            rfh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                            rfh.flush()
                            bfh.write(json.dumps({
                                "question_id": qid, "arm": arm_code,
                                "request_sha256": req_sha, "body": vbody,
                            }, ensure_ascii=False) + "\n")
                            bfh.flush()
                        print(f"[{tag} {wi:02d}/{len(workloads)}] {qid} done", flush=True)
            finally:
                builder.s8f._atomic_boundaries = orig_atomic
                builder.s8f._partial_table_candidates = orig_tables
                sa_mod.select_groups = orig_select_groups
                hybrid.bounded_dense_preserving_union = orig_bounded
                hybrid.aggregate_query_rankings = orig_agg
                builder.close()
        if guard.attempts:
            raise ContractError(f"Offline guard caught network attempts: {guard.attempts}")

    if shard_idx is not None:
        return {"shard": tag, "rows": len(rows_out), "wall_seconds": round(time.perf_counter() - t_all, 1)}
    return merge_shards(rows_override=rows_out, wall_seconds=round(time.perf_counter() - t_all, 1))


def merge_shards(*, rows_override: list[dict[str, Any]] | None = None, wall_seconds: float = 0.0) -> dict[str, Any]:
    """Merge all completed shard JSONLs into canonical Stage 16 CSV, gzipped bodies, summary, and M1 manifest."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    shard_dir = OUT_DIR / "shards"
    frozen_s13 = _load_frozen_stage13_hashes()

    if rows_override is not None:
        rows_out = list(rows_override)
    else:
        seen_qa: dict[tuple[str, str], dict[str, Any]] = {}
        for p in sorted(shard_dir.glob("rows_shard_*.jsonl")):
            for line in p.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                r = json.loads(line)
                seen_qa[(r["question_id"], r["arm"])] = r
        rows_out = [seen_qa[k] for k in sorted(seen_qa)]

        # Also consolidate bodies into STAGE16_BODIES.jsonl.gz
        bodies_path = OUT_DIR / "STAGE16_BODIES.jsonl.gz"
        seen_b: set[tuple[str, str]] = set()
        with gzip.open(bodies_path, "wt", encoding="utf-8") as bfh:
            for p in sorted(shard_dir.glob("bodies_shard_*.jsonl")):
                with p.open("r", encoding="utf-8") as infh:
                    for line in infh:
                        if not line.strip():
                            continue
                        obj = json.loads(line)
                        k = (obj["question_id"], obj["arm"])
                        if k not in seen_b:
                            seen_b.add(k)
                            bfh.write(line)

    hash_checks = {"A_checked": 0, "A_matched": 0, "B_checked": 0, "B_matched": 0}
    for r in rows_out:
        qid, arm, sha = r["question_id"], r["arm"], r["request_sha256"]
        if arm == "A" and (qid, "BD_C2_V") in frozen_s13:
            hash_checks["A_checked"] += 1
            if sha == frozen_s13[(qid, "BD_C2_V")]:
                hash_checks["A_matched"] += 1
        elif arm == "B" and (qid, "BD_C2_F_V") in frozen_s13:
            hash_checks["B_checked"] += 1
            if sha == frozen_s13[(qid, "BD_C2_F_V")]:
                hash_checks["B_matched"] += 1

    csv_path = OUT_DIR / "STAGE16_CONTROLLED_ABLATION.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        wtr = csv.DictWriter(fh, fieldnames=list(rows_out[0].keys()))
        wtr.writeheader()
        wtr.writerows(rows_out)

    def _agg(subset_rows: list[dict[str, Any]]) -> dict[str, Any]:
        out = {}
        for arm_code, _, _, desc in ARMS:
            ar = [r for r in subset_rows if r["arm"] == arm_code]
            if not ar:
                continue
            n = len(ar)
            judged_r = [r for r in ar if r["judged"]]
            out[arm_code] = {
                "description": desc,
                "n": n,
                "judged_questions": len(judged_r),
                "judged_in_request_count": sum(1 for r in judged_r if r["judged_in_request"]),
                "groups_covered_total": sum(r["groups_covered"] for r in judged_r),
                "groups_possible_total": sum(r["groups_total"] for r in judged_r),
                "full_gold_doc_coverage_count": sum(1 for r in ar if r["gold_docs_covered"] == r["gold_docs_total"]),
                "mean_exact_dup_blocks": round(sum(r["exact_dup_blocks"] for r in ar) / n, 2),
                "mean_same_doc_overlap_blocks": round(sum(r["same_doc_overlap_blocks"] for r in ar) / n, 2),
                "mean_unique_docs": round(sum(r["unique_docs"] for r in ar) / n, 2),
                "mean_supp_unique_docs": round(sum(r["supp_unique_docs"] for r in ar) / n, 2),
                "mean_wire_bytes": round(sum(r["wire_bytes"] for r in ar) / n),
                "mean_est_tokens": round(sum(r["est_tokens"] for r in ar) / n),
                "mean_supp_bytes": round(sum(r["supp_bytes"] for r in ar) / n),
                "mean_packer_ms": round(sum(r["packer_ms"] for r in ar) / n, 2),
                "differs_from_A_count": sum(1 for r in ar if r["differs_from_A"]),
            }
        return out

    by_q_arm = {(r["question_id"], r["arm"]): r for r in rows_out}
    qids_all = sorted({r["question_id"] for r in rows_out})
    ad_pairs = []
    unique_hashes: set[str] = set()
    for qid in qids_all:
        ra_row, rd_row = by_q_arm[(qid, "A")], by_q_arm[(qid, "D")]
        diff = ra_row["request_sha256"] != rd_row["request_sha256"]
        unique_hashes.add(ra_row["request_sha256"])
        unique_hashes.add(rd_row["request_sha256"])
        ad_pairs.append({
            "question_id": qid,
            "in_stage13": ra_row["in_stage13"],
            "in_native20c": ra_row["in_native20c"],
            "role": ra_row["role"],
            "arm_A_sha256": ra_row["request_sha256"],
            "arm_D_sha256": rd_row["request_sha256"],
            "requests_differ": diff,
            "arm_A_wire_bytes": ra_row["wire_bytes"],
            "arm_D_wire_bytes": rd_row["wire_bytes"],
        })

    n_unique_ad = len(unique_hashes)
    native_manifest = {
        "schema": "wattbot-stage16-paired-native-eval-manifest-v1",
        "status": "PREPARED_ONLY_NO_PAID_CALLS_EXECUTED",
        "frozen_model_config": {
            "model_id": "deepseek/deepseek-v4.1-flash-1017",
            "reasoning": {"effort": "medium"},
            "max_tokens": 8192,
            "temperature": 0.0,
            "deterministic_v2": True,
            "visual_enrichment": "disabled_consistently_across_arms",
        },
        "arms_paired": ["A (BM25 + historical packer)", "D (Fusion + Stage 16 packer)"],
        "total_questions": len(qids_all),
        "questions_with_different_requests": sum(1 for p in ad_pairs if p["requests_differ"]),
        "deduplicated_unique_requests_A_vs_D": n_unique_ad,
        "expected_cost_usd_at_m1_observed_mean": round(n_unique_ad * 0.00178, 4),
        "conservative_reservation_usd": round(n_unique_ad * 0.0055, 4),
        "pairs": ad_pairs,
    }
    (OUT_DIR / "STAGE16_NATIVE_EVAL_MANIFEST.json").write_text(
        json.dumps(native_manifest, indent=2) + "\n", encoding="utf-8"
    )

    summary = {
        "packer_version": PACKER_VERSION,
        "wall_seconds": wall_seconds,
        "frozen_hash_equivalence": hash_checks,
        "stage13_61": _agg([r for r in rows_out if r["in_stage13"]]),
        "native20c_20": _agg([r for r in rows_out if r["in_native20c"]]),
        "key_diagnostics": {
            qid: {arm: by_q_arm[(qid, arm)] for arm, _, _, _ in ARMS if (qid, arm) in by_q_arm}
            for qid in ("q220", "q222", "q469", "q516", "q565")
            if (qid, "A") in by_q_arm
        },
        "native_eval_manifest_summary": {
            k: v for k, v in native_manifest.items() if k != "pairs"
        },
    }
    (OUT_DIR / "STAGE16_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--qids", default="", help="Optional comma-separated subset of question IDs")
    ap.add_argument("--shard", default="", help="Optional shard spec like 0/4")
    ap.add_argument("--merge", action="store_true", help="Merge completed shard outputs")
    args = ap.parse_args()
    if args.merge:
        s = merge_shards()
        print("HASH_CHECKS:", json.dumps(s["frozen_hash_equivalence"]))
        print("STAGE13_61:", json.dumps(s["stage13_61"], indent=2))
        print("NATIVE20C_20:", json.dumps(s["native20c_20"], indent=2))
    else:
        only = {x.strip() for x in args.qids.split(",") if x.strip()} or None
        s_idx = s_tot = None
        if args.shard:
            a, b = args.shard.split("/")
            s_idx, s_tot = int(a), int(b)
        s = asyncio.run(run_controlled_eval(only, shard_idx=s_idx, shard_total=s_tot))
        print(json.dumps(s, indent=2))
