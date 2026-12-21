"""Replay frozen Stage 8C queries through local Kohaku dense/BM25 retrieval only.

No labels, provider clients, answer generation, proof pipeline, or index writes.
Run from repository root: .step5-local-env/Scripts/python.exe src/wattbot/native/offline_replay.py
"""
from __future__ import annotations

import asyncio
import csv
from dataclasses import asdict
import gc
import hashlib
import json
from pathlib import Path
import sqlite3
import shutil
import sys
import tempfile
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from wattbot.common import file_hash
from wattbot.contracts import Question
from wattbot.retrieval.dense_preserving import aggregate_query_rankings, dense_preserving_union, needs_local_continuation, reciprocal_rank_fusion, fts5_or_query, valid_paragraph_continuation

STAGE8C = ROOT / "outputs/research/stage8c_fresh_abc"
RUN = STAGE8C / "runs/run_stage8c_abc_20261120T172445Z_703a1ca2"
OUT = ROOT / "outputs/research/stage8d_hybrid_evidence"
INDEX = ROOT / "outputs/research/backbone_duel_20261114/kohaku_index"
REFERENCE = ROOT / "outputs/research/linux_migration_20261115/upstream/kohaku"
CANDIDATE_BUDGET = 128       # shared pool cap; covers <=67 frozen baseline nodes + 48 BM25 slots
LEXICAL_TOP_K_PER_QUERY = 16
RRF_K = 60


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verify_sidecar(path: Path) -> None:
    sidecar = path.with_suffix(path.suffix + ".sha256")
    if not sidecar.is_file():
        raise RuntimeError(f"Missing frozen artifact checksum: {sidecar}")
    expected = sidecar.read_text(encoding="utf-8").strip().split()[0]
    actual = file_hash(path)
    if expected != actual:
        raise RuntimeError(f"Frozen Stage 8C artifact hash mismatch: {path}")


class FrozenPlanner:
    def __init__(self, queries):
        self.queries = list(queries)

    async def plan(self, _question):
        return list(self.queries)


class SourceAuthenticator:
    def __init__(self, corpus, root):
        self.corpus = corpus
        self.root = root
        self.pdf_hashes = {}
        self.audit = []

    def match(self, match):
        node = match.node
        meta = node.metadata or {}
        doc_id = meta.get("document_id")
        expected = self.corpus.documents.get(doc_id, {}).get("source_sha256")
        if not isinstance(doc_id, str) or not expected:
            raise RuntimeError(f"Candidate lacks exact document identity in manifest: {node.node_id}")
        node_hash = meta.get("source_sha256")
        if node_hash and node_hash != expected:
            raise RuntimeError(f"Candidate source hash conflicts with manifest: {node.node_id}")
        pdf = self.root / "data/papers" / f"{doc_id}.pdf"
        if doc_id not in self.pdf_hashes:
            self.pdf_hashes[doc_id] = file_hash(pdf)
        actual = self.pdf_hashes[doc_id]
        if actual != expected:
            raise RuntimeError(f"Original PDF hash mismatch for {doc_id}")
        if not isinstance(node.text, str) or not node.text.strip():
            raise RuntimeError(f"Candidate source text is empty: {node.node_id}")
        if type(meta.get("page")) is not int or meta["page"] < 1:
            raise RuntimeError(f"Candidate page locator is invalid: {node.node_id}")
        self.audit.append({"node_id": node.node_id, "doc_id": doc_id,
            "page": meta["page"], "node_hash_present": bool(node_hash),
            "source_hash_origin": "index_metadata" if node_hash else "manifest_plus_actual_pdf",
            "pinned_pdf_sha256": expected, "actual_pdf_sha256": actual,
            "text_sha256": sha(node.text.encode("utf-8")), "authenticated": True})


def dedupe_snippets(snippets):
    output, seen = [], set()
    for snippet in snippets:
        key = snippet.node_id
        if key not in seen:
            output.append(snippet)
            seen.add(key)
    return output


def build_authenticated_bm25_sidecar(store, corpus, root, path: Path, auth):
    """Build an isolated exact-node FTS5 sidecar; never touch native.db."""
    if not sqlite3.connect(":memory:").execute(
            "SELECT sqlite_compileoption_used('ENABLE_FTS5')").fetchone()[0]:
        raise RuntimeError("Python SQLite lacks FTS5 support")
    if path.exists():
        raise RuntimeError(f"Refusing to overwrite Stage 8D lexical sidecar: {path}")
    conn = sqlite3.connect(path)
    conn.execute("CREATE VIRTUAL TABLE node_fts USING fts5(node_id UNINDEXED, "
                 "document_id UNINDEXED, page UNINDEXED, kind UNINDEXED, text, "
                 "tokenize='unicode61')")
    conn.execute("CREATE TABLE sidecar_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    accepted = skipped = indexed = 0
    skip_reasons = {}
    batch = []
    for key in store._kv.keys():
        if isinstance(key, bytes):
            node_id_value = key.decode("utf-8", errors="strict")
        else:
            node_id_value = str(key)
        if node_id_value == store.META_KEY:
            continue
        try:
            node = store._sync_get_node(node_id_value)
            if node.kind.value not in {"sentence", "paragraph"}:
                continue
            match = SimpleNamespace(node=node, score=0.0)
            auth.match(match)
            accepted += 1
            batch.append((node.node_id, node.metadata["document_id"],
                          node.metadata["page"], node.kind.value, node.text))
            if len(batch) >= 1000:
                conn.executemany("INSERT INTO node_fts(node_id,document_id,page,kind,text) VALUES(?,?,?,?,?)", batch)
                indexed += len(batch); batch.clear()
        except Exception as exc:
            skipped += 1
            reason = str(exc).split(":",1)[0]
            skip_reasons[reason] = skip_reasons.get(reason, 0) + 1
    if batch:
        conn.executemany("INSERT INTO node_fts(node_id,document_id,page,kind,text) VALUES(?,?,?,?,?)", batch)
        indexed += len(batch)
    if indexed != accepted:
        raise RuntimeError("Authenticated BM25 sidecar record count mismatch")
    source_meta = {"native_manifest_sha256": file_hash(INDEX / "manifest.json"),
        "native_db_sha256": file_hash(INDEX / "native.db"),
        "corpus_fingerprint": corpus.fingerprint,
        "fts_schema": "node_fts(node_id UNINDEXED,document_id UNINDEXED,page UNINDEXED,kind UNINDEXED,text)",
        "tokenizer": "SQLite FTS5 unicode61", "node_count_authenticated": indexed,
        "node_count_skipped": skipped, "skip_reasons": skip_reasons,
        "source_identity_is_claim_support": False}
    conn.executemany("INSERT INTO sidecar_meta(key,value) VALUES(?,?)",
                     [(k, json.dumps(v, ensure_ascii=False, sort_keys=True)) for k,v in source_meta.items()])
    conn.commit()
    count = conn.execute("SELECT count(*) FROM node_fts").fetchone()[0]
    if count != indexed:
        raise RuntimeError("BM25 sidecar FTS row count verification failed")
    return conn, source_meta


def search_sidecar(conn, store, query: str, *, limit: int):
    expression = fts5_or_query(query)
    if not expression:
        return []
    rows = conn.execute("SELECT node_id, bm25(node_fts) AS score FROM node_fts "
        "WHERE node_fts MATCH ? ORDER BY score ASC, node_id ASC LIMIT ?",
        (expression, limit)).fetchall()
    return [SimpleNamespace(node=store._sync_get_node(node_id), score=float(score))
            for node_id, score in rows]


def evidence_prompt(module, question, snippets):
    from wattbot.native.kohaku_live import render_native_prompt
    retrieval = SimpleNamespace(question=question.question, snippets=snippets, matches=[])
    system, prompt, context = render_native_prompt(module, question, retrieval,
                                                   context_mode="baseline", task_contract="")
    return system, prompt, context


def locked_request_body_bytes(request_limit, system, prompt):
    """Match ModelLimit.request serialization without reserving or dispatching."""
    body = {"model": request_limit.model,
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": prompt}],
        "max_tokens": request_limit.max_output_tokens, "stream": False,
        "reasoning": {"enabled": False}, "usage": {"include": True},
        "provider": {"allow_fallbacks": False, "require_parameters": True,
            "max_price": {"prompt": float(request_limit.input_per_million),
                          "completion": float(request_limit.output_per_million)}}}
    return len(json.dumps(body, ensure_ascii=False).encode("utf-8"))


def fit_snippets(module, question, snippets, request_limit, *, must_preserve=()):
    """Whole-snippet packing under the existing request-byte ceiling.

    Must-preserve baseline packets are never removed. Additional packets that
    do not fit are recorded as context omissions, not retrieval failures.
    """
    # Preserve the frozen baseline sequence exactly, including repeated
    # hierarchical snippets (Stage 8C explicitly used snippet_dedup='none').
    selected = list(must_preserve)
    selected_ids = {s.node_id for s in selected}
    for item in snippets:
        if item.node_id not in selected_ids:
            selected.append(item)
            selected_ids.add(item.node_id)
    def request_bytes(system, prompt):
        return locked_request_body_bytes(request_limit, system, prompt)

    system, prompt, context = evidence_prompt(module, question, selected)
    if request_bytes(system, prompt) <= request_limit.max_request_bytes:
        return selected, [], system, prompt, context
    if must_preserve:
        selected = list(must_preserve)
        system, prompt, context = evidence_prompt(module, question, selected)
        if request_bytes(system, prompt) > request_limit.max_request_bytes:
            raise RuntimeError("Frozen dense baseline exceeds its locked request-byte budget")
        omitted = []
        for item in snippets:
            if item.node_id in {s.node_id for s in selected}:
                continue
            candidate = selected + [item]
            sys_text, prompt_text, ctx = evidence_prompt(module, question, candidate)
            if request_bytes(sys_text, prompt_text) <= request_limit.max_request_bytes:
                selected = candidate
                system, prompt, context = sys_text, prompt_text, ctx
            else:
                omitted.append(item.node_id)
        return selected, omitted, system, prompt, context
    selected = []
    omitted = []
    for item in snippets:
        candidate = selected + [item]
        sys_text, prompt_text, ctx = evidence_prompt(module, question, candidate)
        if request_bytes(sys_text, prompt_text) <= request_limit.max_request_bytes:
            selected = candidate
            system, prompt, context = sys_text, prompt_text, ctx
        else:
            omitted.append(item.node_id)
    if not selected:
        system, prompt, context = evidence_prompt(module, question, [])
    return selected, omitted, system, prompt, context


async def completion_matches(dense_matches, store, auth, *, cap=8):
    """Add at most one adjacent paragraph only at an explicit open punctuation boundary."""
    from kohakurag.types import NodeKind, RetrievalMatch
    found, seen = [], set()
    for original in dense_matches:
        if len(found) >= cap or original.node.kind != NodeKind.PARAGRAPH:
            continue
        current = original.node
        if not needs_local_continuation(current.text) or not current.parent_id:
            continue
        parent = await store.get_node(current.parent_id)
        try:
            position = parent.child_ids.index(current.node_id)
        except ValueError:
            continue
        if position + 1 >= len(parent.child_ids):
            continue
        sibling = await store.get_node(parent.child_ids[position + 1])
        if sibling.node_id in seen or not valid_paragraph_continuation(current, sibling):
            continue
        if not sibling.text.strip():
            continue
        candidate = RetrievalMatch(node=sibling, score=float(original.score))
        auth.match(candidate)
        found.append(candidate)
        seen.add(sibling.node_id)
    return found


async def main():
    from wattbot.corpus.store import Corpus
    from wattbot.native.kohaku_live import upstream
    from wattbot.generation.api_budget import ModelLimit

    # Import the pinned source tree before importing Kohaku modules. This uses
    # the already-present checkout and does not install/download anything.
    module = upstream(REFERENCE)
    from kohakurag.datastore import KVaultNodeStore, matches_to_snippets
    from kohakurag.types import ContextSnippet, NodeKind, RetrievalMatch

    manifest_path = STAGE8C / "FRESH_COHORT_MANIFEST.json"
    lock_path = STAGE8C / "EXPERIMENT_CONFIG_LOCK.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    if file_hash(manifest_path) != lock["cohort_manifest_sha256"]:
        raise RuntimeError("Frozen cohort manifest hash differs from Stage 8C lock")
    if lock["question_ids"] != [r["id"] for r in manifest["questions"]]:
        raise RuntimeError("Stage 8C cohort order/IDs differ from frozen lock")
    run_id = "stage8c_abc_20261120T172445Z_703a1ca2"
    if RUN.name != "run_" + run_id:
        raise RuntimeError("Stage 8C run identity mismatch")
    if not INDEX.joinpath("native.db").is_file():
        raise RuntimeError("Pinned native KVault is missing")
    index_manifest = json.loads((INDEX / "manifest.json").read_text(encoding="utf-8"))
    if index_manifest.get("upstream_commit") != "f3d27c8d24616b75508795766355632640979e5b":
        raise RuntimeError("Native index is not from the pinned Kohaku commit")
    if file_hash(INDEX / "manifest.json") != lock["source_identity"]["index_manifest_sha256"]:
        raise RuntimeError("Pinned native manifest differs from Stage 8C source lock")
    corpus = Corpus.load(ROOT)
    chunks_hash = file_hash(ROOT / "indexes/bm25/chunks.jsonl")
    parse_hash = file_hash(ROOT / "data/processed/parse_manifest.json")
    if (chunks_hash != index_manifest["corpus_fingerprint"]["chunks"] or
            parse_hash != index_manifest["corpus_fingerprint"]["parse_manifest"]):
        raise RuntimeError("BM25/source corpus fingerprint is incompatible with native index")
    protocol = json.loads((RUN / "protocol.json").read_text(encoding="utf-8"))
    answer_limit = protocol["limits"]["answer"]
    request_limit = ModelLimit(**{key: answer_limit[key] for key in (
        "model", "input_per_million", "output_per_million", "context_tokens",
        "max_output_tokens", "max_request_bytes", "deadline_seconds")})

    # The frozen Stage 8C receipt contains the exact dense evidence actually
    # shown to the model. Use that as the baseline candidate list. This avoids
    # re-embedding queries and, critically, avoids any implicit model download.
    # Work on a temporary byte-identical DB copy because KVault's constructor
    # writes its dimension metadata on open even when the index is only read.
    index_db_sha256 = file_hash(INDEX / "native.db")
    temp_root = Path(tempfile.mkdtemp(prefix="wattbot-stage8d-"))
    temp_db = temp_root / "native.db"
    shutil.copy2(INDEX / "native.db", temp_db)
    if file_hash(temp_db) != index_db_sha256:
        raise RuntimeError("Temporary native DB copy differs from pinned index bytes")
    store = KVaultNodeStore(temp_db)
    auth = SourceAuthenticator(corpus, ROOT)
    OUT.mkdir(parents=True, exist_ok=True)
    run_dir = OUT / "offline_run_20261121_v13"
    if run_dir.exists():
        raise RuntimeError(f"Refusing to overwrite prior Stage 8D offline run: {run_dir}")
    run_dir.mkdir()
    sidecar_path = run_dir / "authenticated_kohaku_nodes_fts5.sqlite"
    bm25_conn, sidecar_meta = build_authenticated_bm25_sidecar(store, corpus, ROOT, sidecar_path, auth)
    (run_dir / "BM25_SIDECAR_MANIFEST.json").write_text(
        json.dumps(sidecar_meta, indent=2), encoding="utf-8")
    output_rows = []
    trace_lines = []

    for record in manifest["questions"]:
        qid = record["id"]
        question = Question(qid, record["question"], record["answer_unit"])
        qdir = RUN / "questions" / qid
        frozen_retrieval_path = qdir / "retrieval.json"
        frozen_validation_path = qdir / "retrieval_validation.json"
        verify_sidecar(frozen_retrieval_path)
        verify_sidecar(frozen_validation_path)
        frozen = json.loads(frozen_retrieval_path.read_text(encoding="utf-8"))
        validation = json.loads(frozen_validation_path.read_text(encoding="utf-8"))
        if frozen["question_id"] != qid or validation["question_id"] != qid:
            raise RuntimeError(f"Question identity mismatch in frozen receipt: {qid}")
        if validation.get("authentication_status") != "authenticated" or not validation.get("retrieval_completed"):
            raise RuntimeError(f"Frozen retrieval is not authenticated/completed: {qid}")
        queries = validation.get("queries")
        if not isinstance(queries, list) or not queries or any(not isinstance(x, str) or not x.strip() for x in queries):
            raise RuntimeError(f"Frozen planner query list is missing or malformed: {qid}")
        if queries[0].strip() != question.question.strip():
            raise RuntimeError(f"Frozen planner queries do not retain original question: {qid}")

        archived = frozen["retrieval"]["snippets"]
        dense_snippets = []
        dense_unique = []
        for rank, saved in enumerate(archived, 1):
            node = await store.get_node(saved["node_id"])
            if node.text != saved["text"]:
                raise RuntimeError(f"Frozen dense text differs from pinned node text: {qid}/{node.node_id}")
            if node.metadata.get("document_id") != saved.get("metadata", {}).get("document_id"):
                raise RuntimeError(f"Frozen dense document identity differs from pinned node: {qid}/{node.node_id}")
            match = RetrievalMatch(node=node, score=1.0 / rank)
            auth.match(match)
            dense_unique.append(match)
            dense_snippets.append(ContextSnippet(node_id=saved["node_id"],
                document_title=saved.get("metadata", {}).get("document_title", ""),
                text=saved["text"], metadata=saved.get("metadata", {}), rank=rank,
                score=1.0 / rank))
        replay_match = True  # exact saved Stage 8C prompt-visible dense set, node and text verified

        lexical_by_query = []
        bm25_started = time.perf_counter()
        for query in queries:
            hits = search_sidecar(bm25_conn, store, query, limit=LEXICAL_TOP_K_PER_QUERY)
            for hit in hits:
                auth.match(hit)
            lexical_by_query.append(hits)
        bm25_elapsed_ms = (time.perf_counter() - bm25_started) * 1000
        lexical = aggregate_query_rankings(lexical_by_query)
        union, union_additions = dense_preserving_union(dense_unique, lexical,
            candidate_budget=CANDIDATE_BUDGET)
        fused, rrf_audit = reciprocal_rank_fusion(dense_unique, lexical,
            rrf_k=RRF_K, candidate_budget=CANDIDATE_BUDGET)
        completion_started = time.perf_counter()
        completions = await completion_matches(dense_unique, store, auth)
        completion_elapsed_ms = (time.perf_counter() - completion_started) * 1000
        union_plus_completion, _ = dense_preserving_union(union, completions,
            candidate_budget=CANDIDATE_BUDGET)
        fused_plus_completion, _ = dense_preserving_union(fused, completions,
            candidate_budget=CANDIDATE_BUDGET)

        lexical_only_snippets = await matches_to_snippets(union_additions, store,
            parent_depth=1, child_depth=0, dedup="none") if union_additions else []
        union_snippets = dense_snippets + [s for s in lexical_only_snippets
            if s.node_id not in {b.node_id for b in dense_snippets}]
        rrf_snippets = await matches_to_snippets(fused, store,
            parent_depth=1, child_depth=0, dedup="none")
        completion_snippets = await matches_to_snippets(completions, store,
            parent_depth=1, child_depth=0, dedup="none") if completions else []
        union_e_snippets = union_snippets + [s for s in completion_snippets
            if s.node_id not in {b.node_id for b in union_snippets}]
        rrf_e_snippets = list(rrf_snippets) + [s for s in completion_snippets
            if s.node_id not in {b.node_id for b in rrf_snippets}]

        variants = {
            "A_dense": (dense_snippets, dense_snippets),
            "U_union": (union_snippets, dense_snippets),
            "H_rrf": (rrf_snippets, ()),
            "E_completion": (dense_snippets + completion_snippets, dense_snippets),
            "U_plus_E": (union_e_snippets, dense_snippets),
            "H_plus_E": (rrf_e_snippets, ()),
        }
        variant_context = {}
        prompt_build_ms = {}
        for name, (proposed, preserve) in variants.items():
            prompt_started = time.perf_counter()
            packed, omitted, system, prompt, context = fit_snippets(module, question,
                proposed, request_limit, must_preserve=preserve)
            prompt_build_ms[name] = (time.perf_counter() - prompt_started) * 1000
            prompt_bytes = len((system + prompt).encode("utf-8"))
            request_body_bytes = locked_request_body_bytes(request_limit, system, prompt)
            token_count = None  # Exact provider tokenizer unavailable offline; don't load a model.
            variant_context[name] = {"snippets": packed, "omitted": omitted,
                "system": system, "prompt": prompt, "context": context,
                "prompt_bytes": prompt_bytes, "request_body_bytes": request_body_bytes,
                "tokens_proxy": token_count,
                "context_sha256": sha(context.encode("utf-8")),
                "prompt_sha256": sha((system + prompt).encode("utf-8"))}

        a_ids = [s.node_id for s in variant_context["A_dense"]["snippets"]]
        a_unique_ids = list(dict.fromkeys(a_ids))
        for name, data in variant_context.items():
            ids = [s.node_id for s in data["snippets"]]
            unique_ids = list(dict.fromkeys(ids))
            baseline_ids = set(a_unique_ids)
            row = {"question_id": qid, "variant": name,
                "frozen_planner_queries": len(queries), "baseline_dense_candidates": len(dense_unique),
                "bm25_candidates_available": len(lexical),
                "bm25_candidates_used": len(lexical) if name.startswith(("U_", "H_")) else 0,
                "bm25_novel_candidates": len(union_additions) if name.startswith(("U_", "H_")) else 0,
                "completion_candidates": len(completions), "context_snippets": len(ids),
                "prompt_bytes": data["prompt_bytes"], "serialized_request_bytes": data["request_body_bytes"],
                "shared_bm25_latency_ms": round(bm25_elapsed_ms, 3),
                "shared_completion_latency_ms": round(completion_elapsed_ms, 3),
                "prompt_pack_latency_ms": round(prompt_build_ms[name], 3),
                "tokenizer_proxy_count": data["tokens_proxy"],
                "context_sha256": data["context_sha256"], "prompt_sha256": data["prompt_sha256"],
                "baseline_evidence_retained": len(baseline_ids & set(unique_ids)),
                "baseline_evidence_displaced": len(baseline_ids - set(unique_ids)),
                "duplicate_node_snippets": len(ids) - len(set(ids)),
                "duplicate_exact_text_snippets": len(data["snippets"]) - len({sha(s.text.strip().encode("utf-8")) for s in data["snippets"] if s.text.strip()}),
                "new_prompt_visible_node_ids": json.dumps([i for i in unique_ids if i not in baseline_ids]),
                "omitted_due_byte_cap": json.dumps(data["omitted"]),
                "source_mapping": "exact Kohaku node ID + document manifest + actual PDF SHA-256",
                "frozen_dense_evidence_verified": replay_match,
                "table_cell_header_binding": "not inferred; verify only if existing authenticated table artifact is present"}
            output_rows.append(row)
        trace_lines.append({"question_id": qid, "question": question.question,
            "answer_unit": question.answer_unit, "queries": queries,
            "dense_node_ids": [m.node.node_id for m in dense_unique],
            "lexical_node_ids": [m.node.node_id for m in lexical],
            "union_additions": [m.node.node_id for m in union_additions],
            "rrf": rrf_audit, "completion_candidates": [m.node.node_id for m in completions],
            "local_latency_ms": {"bm25_all_frozen_queries": round(bm25_elapsed_ms, 3),
                "completion": round(completion_elapsed_ms, 3),
                "prompt_packing_by_variant": {k: round(v, 3) for k, v in prompt_build_ms.items()}},
            "frozen_dense_evidence_verified": replay_match,
            "variants": {name: {"node_ids": [s.node_id for s in item["snippets"]],
                "context_sha256": item["context_sha256"], "prompt_sha256": item["prompt_sha256"],
                "prompt_bytes": item["prompt_bytes"], "tokens_proxy": item["tokens_proxy"],
                "omitted": item["omitted"]} for name, item in variant_context.items()},
            "source_authentication": [x for x in auth.audit if x["doc_id"] in
                {m.node.metadata.get("document_id") for m in dense_unique + lexical + completions}]})
    if file_hash(INDEX / "native.db") != index_db_sha256:
        raise RuntimeError("Pinned native index changed during offline evidence replay")
    bm25_conn.commit()
    bm25_conn.close()
    records_path = run_dir / "retrieval_trace.jsonl"
    records_path.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in trace_lines), encoding="utf-8")
    fields = list(output_rows[0]) if output_rows else []
    with (run_dir / "QUESTION_LEVEL_EVIDENCE.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader(); writer.writerows(output_rows)
    sidecar_manifest_path = run_dir / "BM25_SIDECAR_MANIFEST.json"
    receipt = {"run_id": run_dir.name, "stage8c_run_id": run_id,
        "cohort_manifest_sha256": file_hash(manifest_path), "config_lock_sha256": file_hash(lock_path),
        "native_manifest_sha256": file_hash(INDEX / "manifest.json"),
        "native_db_sha256": file_hash(INDEX / "native.db"), "bm25_chunks_sha256": chunks_hash,
        "parse_manifest_sha256": parse_hash, "pinned_kohaku_commit": index_manifest["upstream_commit"],
        "corpus_fingerprint": corpus.fingerprint,
        "bm25_sidecar_sha256": file_hash(sidecar_path),
        "bm25_sidecar_manifest_sha256": file_hash(sidecar_manifest_path),
        "bm25_authenticated_node_count": sidecar_meta["node_count_authenticated"],
        "bm25_skipped_node_count": sidecar_meta["node_count_skipped"],
        "bm25_skip_reasons": sidecar_meta["skip_reasons"],
        "question_count": len(manifest["questions"]), "variants": list(variants.keys()) if output_rows else [],
        "provider_calls": 0, "answer_generations": 0, "labels_read": False,
        "native_index_rebuilt": False, "max_candidates": CANDIDATE_BUDGET,
        "max_request_bytes": request_limit.max_request_bytes, "lexical_top_k_per_query": LEXICAL_TOP_K_PER_QUERY,
        "rrf_k": RRF_K, "evidence_identity": "exact native Kohaku node IDs; no cross-granularity document-only merge",
        "retrieval_query_mode": "frozen authenticated Stage 8C planner queries; no planner redispatch",
        "retrieval_trace_sha256": file_hash(records_path), "question_csv_sha256": file_hash(run_dir / "QUESTION_LEVEL_EVIDENCE.csv")}
    (run_dir / "RUN_RECEIPT.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    write_reports(run_dir, output_rows, trace_lines, receipt)
    store._executor.shutdown(wait=True)
    for resource_name in ("_bm25", "_para_full_vectors", "_image_vectors", "_vectors", "_kv"):
        resource = getattr(store, resource_name, None)
        close = getattr(resource, "close", None)
        if callable(close):
            close()
    del store
    gc.collect()
    shutil.rmtree(temp_root)
    print(json.dumps(receipt, indent=2))


def write_reports(run_dir, rows, traces, receipt):
    md = ["# Offline hybrid evidence ablation", "",
        f"Run `{receipt['run_id']}` used the frozen Stage 8C query lists and the pinned Kohaku KVault. No provider calls, answer generations, labels, or index writes occurred.", "",
        "## Arms", "", "- A_dense: exact frozen Stage 8C dense/model-visible evidence and unchanged prompt rendering.",
        "- U_union: preserve all frozen dense context snippets/order; append novel same-store BM25 nodes.",
        "- H_rrf: exact-node RRF (k=60) over frozen model-visible dense order and same-store BM25 aggregate ranks.",
        "- E_completion: dense context plus only structurally adjacent same-page paragraphs when source text ends at an open punctuation boundary.",
        "- U_plus_E and H_plus_E: the respective retrieval policy plus that same bounded completion.", "",
        "This is retrieval/context measurement only. There are no accuracy or official-score claims. The exact local Jina tokenizer was not loaded because its remote-code dependency was unavailable offline; UTF-8 prompt bytes and exact serialized request bytes are recorded instead.", "",
        "## Coverage and packing metrics", "",
        "See `QUESTION_LEVEL_EVIDENCE.csv`. It reports dense baseline candidates, BM25 candidate availability/use, new prompt-visible IDs, completion, baseline retention/displacement, exact duplicate counts, context/prompt hashes, serialized request bytes and local retrieval/packing latency.", "",
        "## Summary by arm", "", "| Variant | Qs | Mean BM25 candidates used | Mean novel visible nodes | Mean displaced baseline nodes | Mean exact-text duplicates | Mean request bytes | Mean BM25 ms |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for name in ("A_dense", "U_union", "H_rrf", "E_completion", "U_plus_E", "H_plus_E"):
        subset = [r for r in rows if r["variant"] == name]
        def mean(key):
            values = []
            for row in subset:
                value = row.get(key)
                if value in (None, ""):
                    continue
                values.append(len(json.loads(value)) if key == "new_prompt_visible_node_ids" else float(value))
            return sum(values) / len(values) if values else None
        exact = all(r["frozen_dense_evidence_verified"] for r in subset)
        def fmt(value, digits=2):
            return "n/a" if value is None else f"{value:.{digits}f}"
        md.append(f"| {name} | {len(subset)} | {fmt(mean('bm25_candidates_used'))} | {fmt(mean('new_prompt_visible_node_ids'))} | {fmt(mean('baseline_evidence_displaced'))} | {fmt(mean('duplicate_exact_text_snippets'))} | {fmt(mean('serialized_request_bytes'),0)} | {fmt(mean('shared_bm25_latency_ms'),1)} |")
    md += ["", "Novel prompt-visible counts use exact node IDs in packed context. A is the frozen Stage 8C model-visible dense evidence, not a fresh dense retrieval replay; each saved node ID, text and document identity was checked against the pinned native store. The Stage 8C receipts preserve planner queries and final prompt-visible snippets but not all raw dense match ranks; RRF therefore fuses the frozen prompt-visible dense order with per-query BM25 ranks and is a context-level RRF comparison, not a replay of the lost raw dense ranking.", "",
        "## Interpretation guardrails", "",
        "Candidate discovery is not evidence delivery: only node IDs in the final context count as prompt-visible. Exact node identity is used for overlap; document-only matches are not merged. BM25 additions authenticate to a unique manifest document and actual PDF hash. These checks authenticate source identity, not claim support.", "",
        "The experimental limit is the locked Stage 8C serialized request envelope (200,000 bytes). The 128-node cap is shared across U/H/E combinations; BM25 returns at most 16 exact-node candidates per frozen planner query (48 before aggregation). A and all baseline evidence remain protected in U/E; H may displace passages and reports that count. Token counts are not claimed because the answer-model tokenizer was unavailable without remote-code/model access; exact request bytes and the locked ModelLimit byte/context contract are preserved.", "",
        "No new native answer was generated, so whether any evidence delta changes answer accuracy, citations, abstention, or scientific reasoning remains unmeasured."]
    (run_dir / "OFFLINE_ABLATION_RESULTS.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    diff_lines = ["# Context diffs", "", "A is the frozen Stage 8C dense/model-visible context. Text is not copied here; authenticated node IDs, source identity, exact context hashes and candidate provenance are in the JSONL trace. The table lists exact new/lost IDs and displacements for each question.", ""]
    for trace in traces:
        baseline_order = list(dict.fromkeys(trace['variants']['A_dense']['node_ids']))
        diff_lines += [f"## {trace['question_id']}", "", f"Question: {trace['question']}", "", f"Baseline unique node IDs ({len(baseline_order)}): `{', '.join(baseline_order)}`", ""]
        base = set(baseline_order)
        for name in ("U_union", "H_rrf", "E_completion", "U_plus_E", "H_plus_E"):
            ids = list(dict.fromkeys(trace['variants'][name]['node_ids'])); chosen = set(ids)
            diff_lines.append(f"- **{name}:** +{len(chosen-base)} unique node IDs `{', '.join(i for i in ids if i not in base)}`; displaced {len(base-chosen)} unique baseline IDs `{', '.join(i for i in baseline_order if i not in chosen)}`; context SHA-256 `{trace['variants'][name]['context_sha256']}`.")
        diff_lines.append("")
    (run_dir / "CONTEXT_DIFFS.md").write_text("\n".join(diff_lines), encoding="utf-8")


if __name__ == "__main__":
    asyncio.run(main())
