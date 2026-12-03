"""Frozen, offline Stage 8F D_P replay for Stage 10A mechanism controls.

This is an audit harness. It calls the production-equivalent _build_contexts
selector, packer, and native serializer using authenticated frozen planner and
dense retrieval artifacts. It never invokes a planner model or answer model.
"""
from __future__ import annotations

import asyncio
import csv
import hashlib
import importlib.util
import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[4]
OUT = Path(__file__).resolve().parent
CAMPAIGN = ROOT / "outputs/research/full_development_evaluation/paid_runs/option_c_6e7b8f003a29"
INDEX = ROOT / "outputs/research/backbone_duel_20261114/kohaku_index"
INDEX_COPY = OUT / "input/native.db"
FTS = ROOT / "outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v13/authenticated_kohaku_nodes_fts5.sqlite"
REFERENCE = ROOT / "outputs/research/linux_migration_20261115/upstream/kohaku"
CODE = [
    "repro/stage8f/native_multiarm_runner.py", "repro/stage8f/run_ablation.py",
    "repro/stage8d/run_offline.py", "repro/stage8d/run_evidence_quality.py",
    "wattbot/stage8d_hybrid.py", "wattbot/stage8d_sources.py",
    "wattbot/structure_aware.py", "wattbot/kohaku_live.py",
    "wattbot/openrouter_resume.py", "wattbot/api_budget.py",
]


def sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def load_runtime():
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(ROOT / "repro/stage8d"))
    sys.path.insert(0, str(ROOT / "repro/stage8f"))
    sys.path.insert(0, str(REFERENCE / "src"))
    import native_multiarm_runner as runner
    from wattbot.corpus import Corpus
    from wattbot.kohaku_live import upstream
    from wattbot.contracts import Question
    from kohakurag.datastore import KVaultNodeStore, matches_to_snippets
    from kohakurag.types import RetrievalMatch
    import sqlite3

    # These caches remove repeated PDF parsing only. Keys bind the exact source
    # SHA and page subset; all question-specific ranking/selection still runs.
    if not getattr(runner, "_stage10a_replay_cache_installed", False):
        boundary_cache = {}
        old_pairs = runner.s8dq.extract_boundary_pairs
        def cached_pairs(document, pdf_path, *args, **kwargs):
            key = (document.get("doc_id"), document.get("source_sha256"), str(pdf_path.resolve()))
            if key not in boundary_cache:
                boundary_cache[key] = old_pairs(document, pdf_path, *args, **kwargs)
            return boundary_cache[key]
        runner.s8dq.extract_boundary_pairs = cached_pairs
        import wattbot.stage8d_sources as sources
        old_tables = sources.table_records
        table_cache = {}
        def cached_tables(document, pdf_path, *args, **kwargs):
            pages = kwargs.get("physical_pages")
            key = (document.get("doc_id"), document.get("source_sha256"),
                   str(pdf_path.resolve()), tuple(sorted(pages)) if pages is not None else None)
            if key not in table_cache:
                table_cache[key] = old_tables(document, pdf_path, *args, **kwargs)
            return table_cache[key]
        sources.table_records = cached_tables
        runner._stage10a_replay_cache_installed = True

    protocol = json.loads((CAMPAIGN / "protocol.json").read_text(encoding="utf-8"))
    manifest = json.loads((CAMPAIGN / "FRESH_COHORT_MANIFEST.json").read_text(encoding="utf-8"))
    plans_doc = json.loads((CAMPAIGN / "PLANNER_FREEZE.json").read_text(encoding="utf-8"))
    plans = plans_doc["plans"]
    questions = [Question(x["id"], x["question"], x["answer_unit"]) for x in manifest["selected_questions"]]
    traces = {x["question_id"]: x for x in jsonl(CAMPAIGN / "actual_context_assembly/RETRIEVAL_AND_SELECTION_TRACE.jsonl")}
    prompts = jsonl(CAMPAIGN / "actual_context_assembly/PROMPT_AND_EVIDENCE.jsonl")
    prompt_map = {(x["question_id"], x["arm"]): x for x in prompts}
    ledger = json.loads((CAMPAIGN / "BUDGET_LEDGER.json").read_text(encoding="utf-8"))
    from wattbot.common import digest
    archive_bodies = {}
    request_root = ROOT / "outputs/research/backbone_api_budget/allocations/canonical_option_c_6e7b8f003a29"
    bd_attempts = {a["question_id"]: a for a in ledger["physical_attempts"]
                   if a.get("candidate") == "option_c_6e7b8f003a29_BD" and a.get("status") == "completed"}
    if len(bd_attempts) != 24:
        raise RuntimeError("Authenticated campaign ledger does not contain 24 BD requests")
    for qid, attempt in bd_attempts.items():
        body = json.loads((request_root / f"request-{int(attempt['number']):04d}.json").read_text(encoding="utf-8"))
        if digest(body) != attempt["request_hash"]:
            raise RuntimeError(f"Archived BD request hash mismatch: {qid}")
        frozen = prompt_map[(qid, "D_P")]
        if body["messages"][0]["content"] != frozen["system"] or body["messages"][1]["content"] != frozen["prompt"]:
            raise RuntimeError(f"Archived request message differs from frozen D_P prompt: {qid}")
        archive_bodies[qid] = (body, attempt)
    if plans_doc.get("labels_read") is not False or plans_doc.get("question_ids") != protocol["question_ids"]:
        raise RuntimeError("Frozen planner identity/label-use invariant failed")
    if len(questions) != 24 or len(plans) != 24:
        raise RuntimeError("Expected the exact 24-question frozen campaign")
    if sha_file(INDEX_COPY) != protocol["index_sha256"]["native_db"]:
        raise RuntimeError("Disposable native index copy hash mismatch")
    if sha_file(FTS) != protocol["source_hashes"][str(FTS.resolve())]:
        raise RuntimeError("Authenticated FTS sidecar hash mismatch")
    module = upstream(REFERENCE)
    corpus = Corpus.load(ROOT)
    store = KVaultNodeStore(INDEX_COPY, dimensions=1024)
    fts = sqlite3.connect(f"file:{FTS.as_posix()}?mode=ro", uri=True)
    auth = runner.s8d.SourceAuthenticator(corpus, ROOT)

    class FrozenPipe:
        async def retrieve(self, question):
            qid = next((q.id for q in questions if q.question == question), None)
            if qid is None:
                raise RuntimeError("BD replay requested a question outside the frozen cohort")
            if qid not in traces:
                raise RuntimeError(f"No frozen retrieval trace for {qid}")
            matches = [RetrievalMatch(node=store._sync_get_node(nid), score=0.0)
                       for nid in traces[qid]["dense_node_ids"]]
            snippets = await matches_to_snippets(matches, store, parent_depth=1,
                                                  child_depth=0, dedup="none")
            saved = prompt_map[(qid, "A_native")]["node_ids"]
            if [s.node_id for s in snippets] != saved:
                raise RuntimeError(f"Frozen dense context mismatch for {qid}")
            return SimpleNamespace(matches=matches, snippets=snippets)

    pipe = FrozenPipe()
    # Match the original native BD request-limit contract. The model route and
    # answer contract are frozen from the campaign protocol; no request dispatch.
    from wattbot.openrouter_resume import WaferLimit
    limit = WaferLimit(**protocol["limits"])
    return runner, corpus, store, fts, auth, module, pipe, limit, questions, plans, prompt_map, traces, archive_bodies


def run_arm(arm: str, *, top_k: int = 16):
    (runner, corpus, store, fts, auth, module, pipe, limit, questions, plans,
     prompt_map, traces) = load_runtime()
    original_search = runner.s8d.search_sidecar
    original_union = runner.hybrid.bounded_dense_preserving_union if hasattr(runner, "hybrid") else None
    # _build_contexts imports hybrid inside the function; patch the module object.
    import wattbot.stage8d_hybrid as hybrid
    original_union = hybrid.bounded_dense_preserving_union
    retrieval_time = [0.0]
    calls = [0]

    def search(conn, st, query, *, limit):
        start = time.perf_counter()
        result = original_search(conn, st, query, limit=top_k)
        retrieval_time[0] += time.perf_counter() - start
        calls[0] += 1
        return result

    runner.s8d.search_sidecar = search
    neighbor_rows = {"expanded_candidates": 0, "added_snippets": 0}
    if arm == "N":
        from kohakurag.types import ContextSnippet

        def union_with_neighbors(dense_snippets, candidates, queries, **kwargs):
            # Candidate order is the original retrieved BM25 candidate order.
            # Add only immediate sibling spans under the same authenticated
            # parent, deterministically left then right; downstream selector,
            # budgets, and packer remain the frozen implementation.
            existing = {s.node_id for s in dense_snippets}
            existing.update(getattr(m, "node", SimpleNamespace(node_id=None)).node_id for m in candidates)
            expanded = list(candidates)
            seen = set(existing)
            for rank, match in enumerate(candidates, 1):
                node = match.node
                if not node.parent_id:
                    continue
                parent = store._sync_get_node(node.parent_id)
                try:
                    idx = parent.child_ids.index(node.node_id)
                except ValueError:
                    continue
                for neighbor_id in parent.child_ids[max(0, idx - 1):idx] + parent.child_ids[idx + 1:idx + 2]:
                    if neighbor_id in seen:
                        continue
                    neighbor = store._sync_get_node(neighbor_id)
                    meta = neighbor.metadata or {}
                    if meta.get("document_id") != (node.metadata or {}).get("document_id"):
                        continue
                    # Siblings are neighboring source spans from the exact same
                    # indexed parent. Existing provenance authentication checks
                    # the source PDF hash/page/text before selection.
                    auth.match(SimpleNamespace(node=neighbor))
                    expanded.append(SimpleNamespace(node=neighbor, score=getattr(match, "score", 0.0)))
                    seen.add(neighbor_id)
                    neighbor_rows["added_snippets"] += 1
                neighbor_rows["expanded_candidates"] += 1
            return original_union(dense_snippets, expanded, queries, **kwargs)

        hybrid.bounded_dense_preserving_union = union_with_neighbors
    run_dir = OUT / "arms" / (f"K{top_k}" if arm == "K" else arm)
    start = time.perf_counter()
    try:
        contexts, records, new_traces = asyncio.run(runner._build_contexts(
            run_dir, json.loads((CAMPAIGN / "protocol.json").read_text(encoding="utf-8")),
            questions, plans, ROOT, module, pipe, store, fts, corpus, auth, limit))
    finally:
        runner.s8d.search_sidecar = original_search
        hybrid.bounded_dense_preserving_union = original_union
        fts.close()
        store._executor.shutdown(wait=True)
    elapsed = time.perf_counter() - start
    dp = {r["question_id"]: r for r in records if r["arm"] == "D_P"}
    if len(dp) != 24:
        raise RuntimeError(f"Builder emitted {len(dp)} D_P rows for {arm}")
    for qid, record in dp.items():
        frozen = prompt_map[(qid, "D_P")]
        if arm == "C0" and record["request_sha256"] != frozen["request_sha256"]:
            raise RuntimeError(f"C0 request mismatch {qid}: {record['request_sha256']} != {frozen['request_sha256']}")
    return {"arm": arm, "top_k": top_k, "records": dp,
            "traces": {r["question_id"]: r for r in new_traces},
            "elapsed_seconds": elapsed, "retrieval_seconds": retrieval_time[0],
            "retrieval_calls": calls[0], "neighbor_rows": neighbor_rows}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    (runner, corpus, store, fts, auth, module, _pipe, limit, questions, plans,
     prompt_map, traces, archive_bodies) = load_runtime()
    import re
    from kohakurag.types import ContextSnippet
    from wattbot.kohaku_live import render_native_prompt
    from wattbot.common import digest
    from wattbot.api_budget import ModelLimit
    from wattbot import stage8d_hybrid as hybrid
    from kohakurag.datastore import matches_to_snippets
    # The original C0 selector/packer candidates and serialized prompt are
    # frozen/authenticated in the Stage 8F archive. Rehydrate each exact snippet
    # from that prompt; then run the real native serializer and real whole-span
    # packer for C0 and the added candidates. This avoids re-running dense
    # retrieval or rescanning unrelated PDFs.
    def frozen_snippets(qid, arm):
        rec = prompt_map[(qid, arm)]
        template = "\nContext:\n"
        if template not in rec["prompt"]:
            raise RuntimeError(f"Frozen native prompt context marker missing: {qid}/{arm}")
        context = rec["prompt"].split(template, 1)[1].split("\n\nReturn STRICT JSON", 1)[0]
        blocks = context.split("\n---\n")
        if len(blocks) != len(rec["node_ids"]):
            raise RuntimeError(f"Frozen prompt node/context count mismatch: {qid}/{arm}")
        result = []
        for i, (block, nid) in enumerate(zip(blocks, rec["node_ids"])):
            match = re.match(r"^\[ref_id=([^\]]+)\] (.*)$", block, re.S)
            if not match:
                raise RuntimeError(f"Frozen snippet header malformed: {qid}/{nid}")
            doc_id, text = match.groups()
            try:
                node = store._sync_get_node(nid)
                meta = dict(node.metadata or {})
                if text.strip() != node.text.strip():
                    raise RuntimeError(f"Frozen snippet/index text mismatch: {qid}/{nid}")
            except KeyError:
                meta = {"document_id": doc_id, "source_sha256": corpus.documents[doc_id]["source_sha256"],
                        "attachment_type": "text", "source_span_id": nid,
                        "source_origin": "authenticated frozen Stage 8F prompt"}
                page = re.search(r":pdf(\d+):", nid)
                if page:
                    meta["page"] = int(page.group(1))
            result.append(ContextSnippet(node_id=nid, document_title=doc_id, text=text,
                metadata=meta, rank=i, score=0.0))
        # Verify the real renderer reproduces the exact frozen system and prompt.
        q = next(q for q in questions if q.id == qid)
        system, prompt, context = render_native_prompt(module, q,
            SimpleNamespace(question=q.question, snippets=result, matches=[]), context_mode="baseline")
        if prompt != rec["prompt"] or sha_bytes(context.encode()) != rec["context_sha256"]:
            raise RuntimeError(f"C0 renderer replay mismatch: {qid}/{arm}; prompt={prompt == rec['prompt']}; context_hash={sha_bytes(context.encode())}/{rec['context_sha256']}")
        return result

    def request_for(q, snippets):
        _system, prompt, _ = render_native_prompt(module, q,
            SimpleNamespace(question=q.question, snippets=snippets, matches=[]), context_mode="baseline")
        # The exact system string is frozen in each authenticated native request
        # record; use it verbatim even when current imported module metadata has
        # drifted independently of the user prompt template.
        system = prompt_map[(q.id, "D_P")]["system"]
        original, _attempt = archive_bodies[q.id]
        body = dict(original)
        body["messages"] = [dict(x) for x in original["messages"]]
        body["messages"][1]["content"] = prompt
        return limit.request(body)[0], system, prompt

    def supplement(q, base, candidates, queries, *, budget=10_000):
        def serialized_bytes(snips):
            body, _, _ = request_for(q, snips)
            return len(json.dumps(body).encode("utf-8"))
        selected, audit_row = hybrid.bounded_dense_preserving_union(base, candidates, queries,
            request_bytes=serialized_bytes, supplemental_byte_budget=budget,
            max_supplemental_spans=16)
        # Reuse the genuine Stage 8D byte-aware whole-snippet packer. All C0
        # spans are must-preserve, so an intervention cannot silently replace
        # the baseline request evidence.
        packed, omitted, _, _, _ = runner.s8d.fit_snippets(module, q, selected, limit, must_preserve=base)
        return packed, audit_row, omitted

    from wattbot.contracts import Question
    results = []
    raw_qids = [q.id for q in questions]
    topks = {16, 80, 100, 120}
    search_cache = {}
    search_seconds = {k: 0.0 for k in topks}
    try:
        import psutil
        process = psutil.Process()
        def rss_mb(): return process.memory_info().rss / (1024 * 1024)
    except Exception:
        def rss_mb(): return None
    peak_rss_mb = 0.0
    cpu_start = time.process_time()
    start_total = time.perf_counter()
    for q, plan in zip(questions, plans):
        arm_start = time.perf_counter()
        qid = q.id
        base = frozen_snippets(qid, "D_P")
        frozen_dense = frozen_snippets(qid, "A_native")
        dense_ids = {s.node_id for s in frozen_dense}
        packed_c0, c0_omitted, _, packed_prompt, _ = runner.s8d.fit_snippets(
            module, q, base, limit, must_preserve=frozen_dense)
        if ([s.node_id for s in packed_c0] != [s.node_id for s in base]
                or c0_omitted or packed_prompt != prompt_map[(qid, "D_P")]["prompt"]):
            raise RuntimeError(f"Real BD packer does not reproduce frozen C0: {qid}")
        c0_body, c0_system, c0_prompt = request_for(q, base)
        c0_digest = digest(c0_body)
        archived = prompt_map[(qid, "D_P")]
        archived_body, attempt = archive_bodies[qid]
        if c0_digest != attempt["request_hash"] or c0_body != archived_body:
            raise RuntimeError(f"C0 original wire request mismatch {qid}: {c0_digest} != {attempt['request_hash']}")
        c0_nbytes = len(json.dumps(c0_body).encode("utf-8"))
        c0_entry = {"question_id": qid, "arm": "C0", "top_k": 16, "request_sha256": c0_digest,
            "request_bytes": c0_nbytes, "prompt_sha256": sha_bytes((c0_system + c0_prompt).encode()),
            "node_ids": [s.node_id for s in base], "baseline_retained": len({s.node_id for s in base}),
            "baseline_total": len({s.node_id for s in base}), "baseline_snippet_count": len(base),
            "baseline_duplicate_node_occurrences": len(base) - len({s.node_id for s in base}),
            "supplemental_count": 0, "displaced": [],
            "source_hashes": archived["source_hashes"], "source_document_ids": archived["source_document_ids"],
            "candidate_count": 0, "selection_included": [], "selection_omitted": [],
            "construction_seconds": 0.0}
        results.append(c0_entry)
        c0_entry["construction_seconds"] = time.perf_counter() - arm_start
        if rss_mb() is not None: peak_rss_mb = max(peak_rss_mb, rss_mb())

        # Frozen candidate pool for direct-neighbor expansion and depth controls.
        pool_by_k = {}
        for k in sorted(topks):
            hits = []
            for query in plan["queries"]:
                key = (query, k)
                if key not in search_cache:
                    started = time.perf_counter()
                    search_cache[key] = runner.s8d.search_sidecar(fts, store, query, limit=k)
                    search_seconds[k] += time.perf_counter() - started
                hits.append(search_cache[key])
            aggregated = hybrid.aggregate_query_rankings(hits)
            for m in aggregated:
                auth.match(m)
            pool_by_k[k] = aggregated

        # N: deterministic immediate sibling expansion over actual frozen dense
        # candidates and authentic BM25 top-16 candidates.
        n_started = time.perf_counter()
        direct = list(pool_by_k[16])
        direct_by_id = {m.node.node_id: m for m in direct}
        for nid in traces[qid]["dense_node_ids"]:
            direct_by_id.setdefault(nid, SimpleNamespace(node=store._sync_get_node(nid), score=0.0))
        n_neighbors = []
        seen_neighbor = set(direct_by_id) | {s.node_id for s in base}
        for candidate in direct_by_id.values():
            node = candidate.node
            if not node.parent_id:
                continue
            parent = store._sync_get_node(node.parent_id)
            try:
                i = parent.child_ids.index(node.node_id)
            except ValueError:
                continue
            for neighbor_id in parent.child_ids[max(0, i - 1):i] + parent.child_ids[i + 1:i + 2]:
                if neighbor_id in seen_neighbor:
                    continue
                neighbor = store._sync_get_node(neighbor_id)
                if (neighbor.metadata or {}).get("document_id") != (node.metadata or {}).get("document_id"):
                    continue
                auth.match(SimpleNamespace(node=neighbor))
                n_neighbors.append(SimpleNamespace(node=neighbor, score=candidate.score))
                seen_neighbor.add(neighbor_id)
        n_snips = awaitable_matches_to_snippets(n_neighbors, store)
        for m in n_neighbors:
            pass
        n_context, n_audit, n_omitted = supplement(q, base, n_snips, plan["queries"])
        _emit_arm(results, q, "N", 16, n_context, base, c0_body, request_for, n_audit, n_omitted,
                  len(direct_by_id), time.perf_counter() - n_started)
        if rss_mb() is not None: peak_rss_mb = max(peak_rss_mb, rss_mb())

        for k in (80, 100, 120):
            k_started = time.perf_counter()
            candidate_matches = [m for m in pool_by_k[k] if m.node.node_id not in {s.node_id for s in base}]
            extra_snips = awaitable_matches_to_snippets(candidate_matches, store)
            for m in candidate_matches:
                auth.match(m)
            context, audit_row, omitted = supplement(q, base, extra_snips, plan["queries"])
            _emit_arm(results, q, "K", k, context, base, c0_body, request_for, audit_row, omitted,
                      len(pool_by_k[k]), time.perf_counter() - k_started)
            if rss_mb() is not None: peak_rss_mb = max(peak_rss_mb, rss_mb())

    (OUT / "replay_outputs.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    run_seconds = time.perf_counter() - start_total
    (OUT / "replay_run_metrics.json").write_text(json.dumps({"arms": ["C0", "N", "K80", "K100", "K120"],
        "question_count": len(raw_qids), "rows": len(results), "run_seconds": run_seconds,
        "process_cpu_seconds": time.process_time() - cpu_start,
        "peak_sampled_rss_mb": peak_rss_mb or None, "bm25_wall_seconds_by_top_k": search_seconds,
        "fts_searches": len(search_cache), "retrieval_recomputed": False,
        "native_calls": 0, "frozen_prompts_verified": 24}, indent=2), encoding="utf-8")
    fts.close()
    store._executor.shutdown(wait=True)
    print(f"completed compact frozen replay; rows={len(results)}; elapsed={run_seconds:.2f}s")


def awaitable_matches_to_snippets(matches, store):
    from kohakurag.datastore import matches_to_snippets
    async def make():
        if not matches:
            return []
        return await matches_to_snippets(matches, store, parent_depth=1, child_depth=0, dedup="none")
    return asyncio.run(make())


def _emit_arm(results, q, arm, top_k, context, base, c0_body, request_for, audit_row, omitted,
              candidate_count, elapsed):
    from wattbot.common import digest
    body, system, prompt = request_for(q, context)
    b = len(json.dumps(body).encode("utf-8"))
    base_ids = {s.node_id for s in base}
    ids = [s.node_id for s in context]
    import collections
    text_counts = collections.Counter(sha_bytes(s.text.strip().encode("utf-8")) for s in context)
    duplicate_texts = sum(n - 1 for n in text_counts.values() if n > 1)
    results.append({"question_id": q.id, "arm": arm, "top_k": top_k,
        "request_sha256": digest(body), "request_bytes": b, "prompt_sha256": sha_bytes((system + prompt).encode()),
        "node_ids": ids, "baseline_retained": len(base_ids & set(ids)), "baseline_total": len(base_ids),
        "baseline_snippet_count": len(base),
        "baseline_duplicate_node_occurrences": len(base) - len(base_ids),
        "duplicate_text_occurrences": duplicate_texts,
        "supplemental_count": len(set(ids) - base_ids), "displaced": sorted(base_ids - set(ids)),
        "source_hashes": sorted({(s.metadata or {}).get("source_sha256") for s in context
                                  if (s.metadata or {}).get("source_sha256")}),
        "source_document_ids": sorted({(s.metadata or {}).get("document_id") for s in context
                                       if (s.metadata or {}).get("document_id")}),
        "candidate_count": candidate_count,
        "selection_included": [x["node_id"] for x in audit_row.get("audit", []) if x.get("decision") == "included"],
        "selection_omitted": [x["node_id"] for x in audit_row.get("audit", []) if x.get("decision") == "omitted"],
        "omitted_by_packer": omitted, "construction_seconds": elapsed})


if __name__ == "__main__":
    main()
