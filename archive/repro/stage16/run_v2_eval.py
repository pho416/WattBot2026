"""Stage 16 V2 Intervention Isolation & Final 77-Question Offline Validation Runner.

Reuses existing Stage 16 A/B/D_v1 artifacts without rerunning unchanged arms!
- Isolation mode (--isolate): compares D_v1, D_v2, D_v1_dedup, D_v2_dedup on the 10-question
  diagnostic + correct-control set (q220, q222, q469, q516, q565, q053, q088, q436, q522, q573).
- Full cohort mode (--shard k/4, --merge): runs ONLY Fusion + Packer V2 (D_v2 & D_v2_dedup)
  across all 77 questions (~2.5 min total across 4 shards!), joins against existing A, B, D_v1,
  and produces the frozen deduplicated M1 + deterministic_v2 paired native evaluation manifest
  reusing exact matching Stage 15 M1 responses (zero paid calls!).
"""
from __future__ import annotations

import argparse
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
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wattbot.retrieval.packing.builder_restore import install_live_builder_restoration
from wattbot.retrieval.packing.base import RankTracker, normalize_text
from wattbot.retrieval.packing.packer import PACKER_V2_VERSION, fusion_preserving_select_and_pack_v2, safe_dedupe_serialized_body
from wattbot.retrieval.packing.controlled_eval import OUT_DIR, S13_DIR, _extract_c2_terms, _load_workloads, _measure_body_quality
from wattbot.common import digest
from wattbot.contracts import ContractError, Question

S15_DIR = ROOT / "outputs/research/stage15_native_reasoning/stage15_20261126"
ISOLATION_QIDS = ("q220", "q222", "q469", "q516", "q565", "q053", "q088", "q436", "q522", "q573")


def _load_existing_v1_bodies(qids: set[str] | None = None) -> dict[tuple[str, str], dict[str, Any]]:
    out = {}
    with gzip.open(OUT_DIR / "STAGE16_BODIES.jsonl.gz", "rt", encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            if qids and r["question_id"] not in qids:
                continue
            if r["arm"] in ("A", "B", "D"):
                out[(r["question_id"], r["arm"])] = r["body"]
    return out


async def run_d_v2(
    only_qids: set[str] | None = None,
    *,
    shard_idx: int | None = None,
    shard_total: int | None = None,
    tag_prefix: str = "v2",
) -> dict[str, Any]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    install_live_builder_restoration(ROOT)

    from wattbot.native.bd_c2_builder import Builder, offline_guard
    from wattbot.visual import figure_ties
    from wattbot.retrieval import lexical_ranking as lr
    from wattbot.retrieval import lexical_depth as ra
    from wattbot.corpus.extraction_cache import ExtractionCache
    from wattbot.retrieval.lexical_e2e import make_fusion_search
    from wattbot.retrieval import dense_preserving as hybrid
    from wattbot.evidence import structure_aware as sa_mod

    workloads, _, _ = _load_workloads()
    if only_qids:
        workloads = [w for w in workloads if w["question_id"] in only_qids]
    if shard_idx is not None and shard_total is not None:
        workloads = [w for i, w in enumerate(workloads) if i % shard_total == shard_idx]

    v2_dir = OUT_DIR / "v2_shards"
    v2_dir.mkdir(parents=True, exist_ok=True)
    tag = f"{tag_prefix}_shard_{shard_idx}_of_{shard_total}" if shard_idx is not None else tag_prefix
    rows_jsonl = v2_dir / f"rows_{tag}.jsonl"
    bodies_jsonl = v2_dir / f"bodies_{tag}.jsonl"

    done_qids: set[str] = set()
    rows_out: list[dict[str, Any]] = []
    if rows_jsonl.exists():
        counts = Counter()
        for line in rows_jsonl.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            rows_out.append(r)
            counts[r["question_id"]] += 1
        done_qids = {q for q, c in counts.items() if c >= 2}

    db = sqlite3.connect(f"file:{lr.FTS.as_posix()}?mode=ro", uri=True)
    idx = lr.Index(db)
    db.close()
    xc = ExtractionCache()
    tracker = RankTracker()
    state: dict[str, Any] = {"c2_terms": [], "packer_ms": 0.0}

    t_all = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="wattbot-stage16-v2-") as td:
        td_path = Path(td)
        proto_dir = td_path / "proto"
        proto_dir.mkdir()
        (proto_dir / "protocol.json").write_bytes((S13_DIR / "builder_protocol/protocol.json").read_bytes())

        with offline_guard() as guard:
            builder = await Builder().open(proto_dir)
            ra.install(builder.s8f, [16], xc)

            orig_bm25 = builder.s8f.s8d._stage13_original_search
            fusion_search = make_fusion_search(idx, orig_bm25)

            def _tracked_fusion(conn, store, query, *, limit):
                hits = fusion_search(conn, store, query, limit=limit)
                tracker.record_query_hits(hits)
                return hits

            builder.s8f.s8d._stage13_original_search = _tracked_fusion

            orig_agg = hybrid.aggregate_query_rankings

            def _tracked_agg(lexical_by_query):
                res = orig_agg(lexical_by_query)
                tracker.record_aggregated(res)
                return res

            hybrid.aggregate_query_rankings = _tracked_agg

            orig_bounded = hybrid.bounded_dense_preserving_union

            def _v2_packer(dense_snippets, candidates, queries, *, request_bytes,
                           supplemental_byte_budget, max_supplemental_spans=16):
                tp0 = time.perf_counter()
                res = fusion_preserving_select_and_pack_v2(
                    dense_snippets, candidates, queries,
                    request_bytes=request_bytes,
                    supplemental_byte_budget=supplemental_byte_budget,
                    max_supplemental_spans=max_supplemental_spans,
                    rank_tracker=tracker,
                    c2_requirement_terms=state["c2_terms"],
                )
                state["packer_ms"] = round((time.perf_counter() - tp0) * 1000.0, 2)
                return res

            hybrid.bounded_dense_preserving_union = _v2_packer

            orig_extract_parsed = builder.s8f.s8dq.extract_parsed_docs
            parsed_memo: dict[str, Any] = {}
            builder.s8f.s8dq.extract_parsed_docs = lambda p: parsed_memo.setdefault(str(p), orig_extract_parsed(p))

            orig_select_groups = sa_mod.select_groups
            sa_mod.select_groups = lambda *a, **k: ([], [])

            try:
                with rows_jsonl.open("a", encoding="utf-8") as rfh, bodies_jsonl.open("a", encoding="utf-8") as bfh:
                    for wi, w in enumerate(workloads, 1):
                        qid = w["question_id"]
                        if qid in done_qids:
                            print(f"[{tag} {wi:02d}/{len(workloads)}] {qid} skipped", flush=True)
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
                        state["c2_terms"] = _extract_c2_terms(w["question"])
                        state["packer_ms"] = 0.0
                        tracker.reset()

                        t0 = time.perf_counter()
                        built = await builder.build(q, w["queries"], td_path / qid)
                        build_s = round(time.perf_counter() - t0, 2)
                        body = built["bodies"]["BD_C2"]
                        d_snips = built["contexts"]["D_P"].snippets
                        a_ids = {s.node_id for s in built["contexts"]["A_native"].snippets}
                        supp_docs = {
                            (s.metadata or {}).get("document_id") or s.node_id.split(":", 1)[0]
                            for s in d_snips if s.node_id not in a_ids
                        }
                        vbody, vrec = figure_ties.apply(
                            body, q.question, q.answer_unit, [s.node_id for s in d_snips],
                            root=ROOT, parsed=builder.parsed, sources=builder.sources,
                            task_contract=builder.contract,
                        )
                        vbody_dedup, dedup_meta = safe_dedupe_serialized_body(vbody)
                        b_audit = built["trace"]["bounded_union_audit"]

                        for arm_name, cur_body, d_meta in (
                            ("D_v2", vbody, {"removed_exact_dups": 0, "removed_bytes": 0}),
                            ("D_v2_dedup", vbody_dedup, dedup_meta),
                        ):
                            req_sha = digest(cur_body)
                            u_norm = normalize_text(cur_body["messages"][1]["content"])
                            inreq_exact = {n: (n in node_text and node_text[n] in u_norm) for n in judged}
                            inreq_dehyph = {n: (n in node_text and re.sub(r"-\s+", "", node_text[n]) in u_norm) for n in judged}
                            qstats = _measure_body_quality(cur_body, gold_docs)
                            rec = {
                                "question_id": qid,
                                "arm": arm_name,
                                "in_stage13": w["in_stage13"],
                                "in_native20c": w["in_native20c"],
                                "role": w["role"],
                                "judged": bool(judged),
                                "judged_in_request": any(inreq_exact.values()),
                                "groups_covered": sum(any(inreq_exact.get(n) for n in g) for g in groups),
                                "groups_covered_dehyph": sum(any(inreq_dehyph.get(n) for n in g) for g in groups),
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
                                "dedup_removed_blocks": d_meta["removed_exact_dups"],
                                "dedup_removed_bytes": d_meta["removed_bytes"],
                                "build_seconds": build_s,
                                "packer_ms": state["packer_ms"],
                                "v_policy": vrec.get("policy", ""),
                                "request_sha256": req_sha,
                            }
                            rows_out.append(rec)
                            rfh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                            rfh.flush()
                            bfh.write(json.dumps({
                                "question_id": qid, "arm": arm_name,
                                "request_sha256": req_sha, "body": cur_body,
                            }, ensure_ascii=False) + "\n")
                            bfh.flush()
                        print(f"[{tag} {wi:02d}/{len(workloads)}] {qid} done ({build_s}s)", flush=True)
            finally:
                sa_mod.select_groups = orig_select_groups
                hybrid.bounded_dense_preserving_union = orig_bounded
                hybrid.aggregate_query_rankings = orig_agg
                builder.close()
        if guard.attempts:
            raise ContractError(f"Offline guard caught network attempts: {guard.attempts}")
    return {"tag": tag, "rows": len(rows_out), "wall_seconds": round(time.perf_counter() - t_all, 1)}


def summarize_isolation() -> dict[str, Any]:
    """Compare D_v1, D_v2, D_v1_dedup, D_v2_dedup on the 10-question isolation set."""
    from wattbot.retrieval import lexical_ranking as lr

    qset = set(ISOLATION_QIDS)
    workloads, _, _ = _load_workloads()
    w_by_q = {w["question_id"]: w for w in workloads if w["question_id"] in qset}
    v1_bodies = _load_existing_v1_bodies(qset)

    # Load D_v2 & D_v2_dedup from isolation shard
    v2_bodies = {}
    bpath = OUT_DIR / "v2_shards/bodies_isolate.jsonl"
    for line in bpath.read_text(encoding="utf-8").splitlines():
        if not line.strip(): continue
        obj = json.loads(line)
        v2_bodies[(obj["question_id"], obj["arm"])] = obj["body"]

    db = sqlite3.connect(f"file:{lr.FTS.as_posix()}?mode=ro", uri=True)
    comp_rows = []
    for qid in ISOLATION_QIDS:
        w = w_by_q[qid]
        groups = w["answer_node_groups"]
        judged = sorted({n for g in groups for n in g})
        node_text = {}
        for n in judged:
            row = db.execute("SELECT text FROM node_fts WHERE node_id=?", (n,)).fetchone()
            if row: node_text[n] = normalize_text(row[0])
        gold_docs = set(w["gold_documents"])

        b_v1 = v1_bodies[(qid, "D")]
        b_v1_dedup, _ = safe_dedupe_serialized_body(b_v1)
        b_v2 = v2_bodies[(qid, "D_v2")]
        b_v2_dedup = v2_bodies[(qid, "D_v2_dedup")]

        for arm, bd in (("D_v1", b_v1), ("D_v2", b_v2), ("D_v1_dedup", b_v1_dedup), ("D_v2_dedup", b_v2_dedup)):
            u = normalize_text(bd["messages"][1]["content"])
            inreq = {n: (n in node_text and node_text[n] in u) for n in judged}
            st = _measure_body_quality(bd, gold_docs)
            comp_rows.append({
                "question_id": qid, "arm": arm,
                "groups": f"{sum(any(inreq.get(n) for n in g) for g in groups)}/{len(groups)}",
                "gdocs": f"{st['gold_docs_covered']}/{st['gold_docs_total']}",
                "dups": st["exact_dup_blocks"], "ov": st["same_doc_overlap_blocks"],
                "udocs": st["unique_docs"], "wire_bytes": st["wire_bytes"], "est_tokens": st["est_tokens"],
            })
    db.close()

    agg = {}
    for arm in ("D_v1", "D_v2", "D_v1_dedup", "D_v2_dedup"):
        ar = [r for r in comp_rows if r["arm"] == arm]
        g_cov = sum(int(r["groups"].split("/")[0]) for r in ar)
        g_tot = sum(int(r["groups"].split("/")[1]) for r in ar)
        gd_full = sum(1 for r in ar if r["gdocs"].split("/")[0] == r["gdocs"].split("/")[1])
        agg[arm] = {
            "n": len(ar), "groups_covered": f"{g_cov}/{g_tot}", "full_gold_docs": f"{gd_full}/{len(ar)}",
            "mean_exact_dups": round(sum(r["dups"] for r in ar) / len(ar), 2),
            "mean_overlap": round(sum(r["ov"] for r in ar) / len(ar), 2),
            "mean_unique_docs": round(sum(r["udocs"] for r in ar) / len(ar), 2),
            "mean_wire_bytes": round(sum(r["wire_bytes"] for r in ar) / len(ar)),
            "mean_est_tokens": round(sum(r["est_tokens"] for r in ar) / len(ar)),
        }
    out = {"isolation_qids": list(ISOLATION_QIDS), "aggregate": agg, "per_question": comp_rows}
    (OUT_DIR / "STAGE16_V2_ISOLATION.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    return out


def merge_full_v2() -> dict[str, Any]:
    """Merge all 4 V2 shards, join against existing A, B, D_v1, and build final frozen M1 manifest."""
    v2_dir = OUT_DIR / "v2_shards"
    seen_qa: dict[tuple[str, str], dict[str, Any]] = {}
    for p in sorted(v2_dir.glob("rows_v2_shard_*.jsonl")):
        for line in p.read_text(encoding="utf-8").splitlines():
            if not line.strip(): continue
            r = json.loads(line)
            seen_qa[(r["question_id"], r["arm"])] = r
    v2_rows = [seen_qa[k] for k in sorted(seen_qa)]

    bodies_gz = OUT_DIR / "STAGE16_V2_BODIES.jsonl.gz"
    seen_b: set[tuple[str, str]] = set()
    with gzip.open(bodies_gz, "wt", encoding="utf-8") as bfh:
        for p in sorted(v2_dir.glob("bodies_v2_shard_*.jsonl")):
            with p.open("r", encoding="utf-8") as infh:
                for line in infh:
                    if not line.strip(): continue
                    obj = json.loads(line)
                    k = (obj["question_id"], obj["arm"])
                    if k not in seen_b:
                        seen_b.add(k)
                        bfh.write(line)

    csv_path = OUT_DIR / "STAGE16_V2_ABLATION.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        wtr = csv.DictWriter(fh, fieldnames=list(v2_rows[0].keys()))
        wtr.writeheader()
        wtr.writerows(v2_rows)

    # Load existing Stage 16 A, B, D_v1 rows for direct comparison
    v1_rows = list(csv.DictReader((OUT_DIR / "STAGE16_CONTROLLED_ABLATION.csv").open(encoding="utf-8")))
    by_v1 = {(r["question_id"], r["arm"]): r for r in v1_rows}
    by_v2 = {(r["question_id"], r["arm"]): r for r in v2_rows}
    qids_all = sorted({r["question_id"] for r in v2_rows})

    def _agg_v2(subset: list[dict[str, Any]]) -> dict[str, Any]:
        out = {}
        for arm in ("D_v2", "D_v2_dedup"):
            ar = [r for r in subset if r["arm"] == arm]
            if not ar: continue
            n = len(ar)
            jr = [r for r in ar if r["judged"]]
            out[arm] = {
                "n": n,
                "judged_questions": len(jr),
                "judged_in_request_exact": sum(1 for r in jr if r["judged_in_request"]),
                "groups_covered_exact": sum(r["groups_covered"] for r in jr),
                "groups_covered_with_c2_dehyph": sum(r["groups_covered_dehyph"] for r in jr),
                "groups_possible": sum(r["groups_total"] for r in jr),
                "full_gold_doc_coverage": sum(1 for r in ar if r["gold_docs_covered"] == r["gold_docs_total"]),
                "mean_exact_dup_blocks": round(sum(r["exact_dup_blocks"] for r in ar) / n, 2),
                "mean_same_doc_overlap_blocks": round(sum(r["same_doc_overlap_blocks"] for r in ar) / n, 2),
                "mean_unique_docs": round(sum(r["unique_docs"] for r in ar) / n, 2),
                "mean_supp_unique_docs": round(sum(r["supp_unique_docs"] for r in ar) / n, 2),
                "mean_wire_bytes": round(sum(r["wire_bytes"] for r in ar) / n),
                "mean_est_tokens": round(sum(r["est_tokens"] for r in ar) / n),
                "mean_supp_bytes": round(sum(r["supp_bytes"] for r in ar) / n),
                "mean_dedup_removed_bytes": round(sum(r["dedup_removed_bytes"] for r in ar) / n),
                "mean_packer_ms": round(sum(r["packer_ms"] for r in ar) / n, 2),
            }
        return out

    # Check exact reusable Stage 15 M1 responses (matching request_sha256!)
    reusable_m1_shas: dict[str, str] = {}
    for fn in ("runs/dev__M1_deepseek_v41_flash_on.jsonl", "runs/independent_validation__M1_deepseek_v41_flash_on.jsonl"):
        p = S15_DIR / fn
        if p.exists():
            for line in p.read_text(encoding="utf-8").splitlines():
                if not line.strip(): continue
                obj = json.loads(line)
                # Map question_id -> baseline_request_sha256 from frozen cohorts
                reusable_m1_shas[obj["question_id"]] = fn
    s15_base_shas: dict[str, str] = {}
    for fn in ("DEV_COHORT_FROZEN.json", "IND_VAL_COHORT_FROZEN.json"):
        p = S15_DIR / fn
        if p.exists():
            for it in json.loads(p.read_text(encoding="utf-8"))["items"]:
                if it["question_id"] in reusable_m1_shas:
                    s15_base_shas[it["question_id"]] = digest(it["body"])

    pairs = []
    unique_new_hashes: set[str] = set()
    reused_a_count = 0
    for qid in qids_all:
        ra = by_v1[(qid, "A")]
        rd = by_v2[(qid, "D_v2_dedup")]
        a_sha = ra["request_sha256"]
        d_sha = rd["request_sha256"]
        a_reusable = (s15_base_shas.get(qid) == a_sha)
        if a_reusable:
            reused_a_count += 1
        else:
            unique_new_hashes.add(a_sha)
        unique_new_hashes.add(d_sha)
        pairs.append({
            "question_id": qid,
            "in_stage13": rd["in_stage13"],
            "in_native20c": rd["in_native20c"],
            "role": rd["role"],
            "arm_A_sha256": a_sha,
            "arm_A_reusable_from_stage15_M1": a_reusable,
            "arm_D_v2_dedup_sha256": d_sha,
            "arm_A_wire_bytes": int(ra["wire_bytes"]),
            "arm_D_v2_dedup_wire_bytes": int(rd["wire_bytes"]),
            "bytes_saved": int(ra["wire_bytes"]) - int(rd["wire_bytes"]),
        })

    n_new_calls = len(unique_new_hashes)
    # Expected cost: M1 observed mean ($0.00178/q for A, ~25% cheaper ~$0.00135/q for D_v2_dedup)
    exp_cost = round(n_new_calls * 0.00155, 4)
    cons_res = round(n_new_calls * 0.0050, 4)

    native_manifest = {
        "schema": "wattbot-stage16-v2-paired-native-eval-manifest-v1",
        "status": "FROZEN_PREPARED_ONLY_NO_PAID_CALLS_EXECUTED",
        "frozen_model_config": {
            "model_id": "deepseek/deepseek-v4.1-flash-1017",
            "reasoning": {"effort": "medium"},
            "max_tokens": 8192,
            "temperature": 0.0,
            "deterministic_v2": True,
            "visual_enrichment": "disabled_consistently_across_arms",
        },
        "arms_compared": [
            "A: Historical BD_C2_V + M1",
            "D_v2_dedup: Fusion + Packer V2 + Safe Dense Deduplication + M1",
        ],
        "total_questions": len(qids_all),
        "exact_reusable_stage15_M1_arm_A": reused_a_count,
        "new_unique_api_calls_required": n_new_calls,
        "expected_cost_usd": exp_cost,
        "conservative_reservation_usd": cons_res,
        "pairs": pairs,
    }
    (OUT_DIR / "STAGE16_V2_NATIVE_EVAL_MANIFEST.json").write_text(
        json.dumps(native_manifest, indent=2) + "\n", encoding="utf-8"
    )

    # Gains/losses of D_v2_dedup vs A
    gains_g, losses_g, gains_d, losses_d = [], [], [], []
    for qid in qids_all:
        ra = by_v1[(qid, "A")]
        rd = by_v2[(qid, "D_v2_dedup")]
        if rd["judged"]:
            ga, gd = int(ra["groups_covered"]), int(rd["groups_covered"])
            if gd > ga: gains_g.append(f"{qid}({ga}->{gd}/{rd['groups_total']})")
            elif gd < ga: losses_g.append(f"{qid}({ga}->{gd}/{rd['groups_total']})")
        gda, gdd = int(ra["gold_docs_covered"]), int(rd["gold_docs_covered"])
        if gdd > gda: gains_d.append(f"{qid}({gda}->{gdd}/{rd['gold_docs_total']})")
        elif gdd < gda: losses_d.append(f"{qid}({gda}->{gdd}/{rd['gold_docs_total']})")

    summary = {
        "packer_version": PACKER_V2_VERSION,
        "stage13_61": _agg_v2([r for r in v2_rows if r["in_stage13"]]),
        "native20c_20": _agg_v2([r for r in v2_rows if r["in_native20c"]]),
        "all_77": _agg_v2(v2_rows),
        "vs_arm_A": {
            "judged_group_gains": gains_g,
            "judged_group_losses": losses_g,
            "gold_doc_gains": gains_d,
            "gold_doc_losses": losses_d,
        },
        "native_eval_manifest_summary": {k: v for k, v in native_manifest.items() if k != "pairs"},
    }
    (OUT_DIR / "STAGE16_V2_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--isolate", action="store_true")
    ap.add_argument("--shard", default="")
    ap.add_argument("--merge", action="store_true")
    args = ap.parse_args()
    if args.isolate:
        asyncio.run(run_d_v2(set(ISOLATION_QIDS), tag_prefix="isolate"))
        out = summarize_isolation()
        print("ISOLATION AGGREGATE:", json.dumps(out["aggregate"], indent=2))
        for r in out["per_question"]:
            if r["question_id"] in ("q220", "q222", "q469", "q516", "q565"):
                print(" ", r)
    elif args.merge:
        s = merge_full_v2()
        print("V2 SUMMARY:", json.dumps(s, indent=2))
    elif args.shard:
        a, b = args.shard.split("/")
        res = asyncio.run(run_d_v2(shard_idx=int(a), shard_total=int(b)))
        print(json.dumps(res, indent=2))
