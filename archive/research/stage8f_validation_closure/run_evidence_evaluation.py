"""Offline Stage 8F evidence evaluation on the frozen evidence-development split.

Uses original-question-only local retrieval (no planner/provider), a read-only
copy of the pinned Kohaku index, and source-verified annotations kept outside
the retrieval code. It never reads answers, labels, or predictions.
"""
from __future__ import annotations

import asyncio
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import sys
import tempfile
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "repro/stage8d"))
import run_offline as s8d
import run_evidence_quality as s8dq
from wattbot.common import file_hash
from wattbot.contracts import Question
from wattbot.structure_aware import (build_evidence_groups, select_groups,
    table_structure_status, verified_table_text, dedupe_exact_authenticated_spans)
from wattbot.stage8d_hybrid import bounded_dense_preserving_union, fts5_or_query

OUT = Path(__file__).resolve().parent
SPLIT = OUT / "FROZEN_COHORT_SPLIT.json"
ANNOTATIONS = OUT / "EVIDENCE_ANNOTATIONS.json"
V19 = ROOT / "outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v19"
V13 = ROOT / "outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v13"
INDEX = ROOT / "outputs/research/backbone_duel_20261114/kohaku_index"
REFERENCE = ROOT / "outputs/research/linux_migration_20261115/upstream/kohaku"
STAGE8C_RUN = ROOT / "outputs/research/stage8c_fresh_abc/runs/run_stage8c_abc_20261120T172445Z_703a1ca2"
SUPPLEMENT_BYTES = 20_000
SUPPLEMENT_SPAN_LIMIT = 16


def sha_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def norm(value: str) -> str:
    return " ".join(value.casefold().split())


def materialize_pinned_snapshot(root: Path, destination: Path) -> tuple[Path, dict]:
    """Resolve Windows checkout pointer files against verified pinned HF blobs.

    The repository snapshot contains relative blob-reference text files where
    Hugging Face expects symlinks. Every referenced blob is verified against
    its Git-blob SHA-1 or LFS SHA-256 before a local hard link is made.
    """
    from wattbot.common import workspace_path
    asset = json.loads((root / "outputs/research/backbone_duel_20261114/jina_snapshot.json").read_text(encoding="utf-8"))
    revision = "ab036b023d30b4d1138c4c3bfa9f0c445ab455d6"
    if asset.get("revision") != revision or asset.get("model") != "jinaai/jina-embeddings-v3":
        raise RuntimeError("Jina snapshot identity differs from the pinned model/revision")
    source = workspace_path(root, asset["snapshot"])
    if source.name != revision or not source.is_dir():
        raise RuntimeError(f"Pinned Jina snapshot directory unavailable: {source}")
    destination.mkdir(parents=True, exist_ok=False)
    rows = []
    for original in sorted(p for p in source.rglob("*") if p.is_file()):
        raw = original.read_bytes()
        match = re.fullmatch(rb"(\.\./){2,3}blobs/([0-9a-f]{40}|[0-9a-f]{64})\s*", raw)
        target = (original.parent / raw.decode("ascii").strip()).resolve() if match else original
        if not target.is_file():
            raise RuntimeError(f"Pinned Jina blob missing for {original.relative_to(source)}: {target}")
        if match:
            blob_id = match.group(2).decode("ascii")
            size = target.stat().st_size
            if len(blob_id) == 40:
                hasher = hashlib.sha1(b"blob " + str(size).encode() + b"\0")
                with target.open("rb") as f:
                    for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
                        hasher.update(chunk)
                valid = hasher.hexdigest() == blob_id
                algorithm = "git-blob-sha1"
            else:
                hasher = hashlib.sha256()
                with target.open("rb") as f:
                    for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
                        hasher.update(chunk)
                valid = hasher.hexdigest() == blob_id
                algorithm = "sha256"
            if not valid:
                raise RuntimeError(f"Pinned Jina blob hash mismatch: {target.name}")
        else:
            blob_id = None
            algorithm = "snapshot-file-sha256"
            valid = True
        relative = original.relative_to(source)
        dest_file = destination / relative
        dest_file.parent.mkdir(parents=True, exist_ok=True)
        # The authorized workspace and the source asset may be mounted from
        # different Windows paths/volumes; copy verified local bytes rather
        # than attempting a cross-volume hard link.
        shutil.copyfile(target, dest_file)
        rows.append({"path": str(relative).replace("\\", "/"), "blob_id": blob_id,
                     "algorithm": algorithm, "size_bytes": target.stat().st_size,
                     "verified": valid, "resolved_file_sha256": file_hash(dest_file)})
    if not rows or any(not row["verified"] for row in rows):
        raise RuntimeError("Pinned Jina snapshot materialization incomplete")
    return destination, {"model": asset["model"], "revision": revision,
        "source_snapshot": str(source), "files": rows,
        "materialization": "experiment-local copies of independently hash-verified existing snapshot blobs; no downloads"}


def configure_authenticated_hf_cache(root: Path) -> tuple[Path, dict]:
    """Use the prior run-local, hash-attested HF cache rather than an empty cache."""
    # This existing helper validates the pinned Jina and dependency revisions,
    # resolves all 22 assets, and authenticates each inference module hash.
    from ax_six_pilot import _authenticated_jina_assets
    attestation = _authenticated_jina_assets()
    run_root = (root / "outputs/research/strong_native_kohaku/"
        "run_20261120T100507Z_a96987b5de/runtime3_cache")
    materialization_path = run_root / "MATERIALIZATION.json"
    provenance_path = (root / "outputs/research/strong_native_kohaku/"
        "run_20261120T100507Z_a96987b5de/deliverables/DYNAMIC_MODULE_PROVENANCE.json")
    materialization = json.loads(materialization_path.read_text(encoding="utf-8"))
    provenance = json.loads(provenance_path.read_text(encoding="utf-8-sig"))
    if provenance.get("dynamic_module_file_count") != 10 or provenance.get("dynamic_module_hash_matches") != 10 or provenance.get("dynamic_module_hash_mismatches") != 0:
        raise RuntimeError("Prior run dynamic-module provenance receipt is incomplete")
    if sha_bytes(materialization_path.read_bytes()) != provenance.get("materialization_manifest_sha256"):
        raise RuntimeError("Prior run materialization manifest hash differs from its provenance receipt")
    cache_root = run_root / "model_runtime_cache"
    hub = cache_root / "hub"
    modules = cache_root / "modules"
    local_model = run_root / "local_model_snapshot"
    if not all(p.is_dir() for p in (hub, modules, local_model)):
        raise RuntimeError("Previously verified run-local HF cache is incomplete")
    code_revision = attestation["dynamic_code_commit"]
    model_revision = attestation["model_revision"]
    ref = hub / "models--jinaai--xlm-roberta-flash-implementation/refs/main"
    if not ref.is_file() or ref.read_text(encoding="ascii").strip() != code_revision:
        raise RuntimeError("Run-local dynamic-code ref is not the authenticated pinned commit")
    expected_modules = {r["relative_path"]: r["sha256"] for r in attestation["authenticated_runtime_modules"]}
    module_root = modules / "transformers_modules/jinaai/xlm_hyphen_roberta_hyphen_flash_hyphen_implementation" / code_revision
    for relative, expected in expected_modules.items():
        path = module_root / relative
        if not path.is_file() or sha_bytes(path.read_bytes()) != expected:
            raise RuntimeError(f"Run-local authenticated Jina module missing or changed: {path}")
    model_files = {r["relative_path"]: r["resolved_sha256"] for r in attestation["resolved_files"]
                   if r["asset_kind"] == "jina_snapshot"}
    for relative, expected in model_files.items():
        path = local_model / relative
        if not path.is_file() or sha_bytes(path.read_bytes()) != expected:
            raise RuntimeError(f"Run-local pinned Jina model asset missing or changed: {path}")
    # Match the prior successful run's cache layout exactly. No new cache or
    # network fallback is allowed for this evaluation.
    os.environ.update({"HF_HOME": str(cache_root), "HF_HUB_CACHE": str(hub),
        "HF_MODULES_CACHE": str(modules), "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1", "HF_DATASETS_OFFLINE": "1"})
    attestation["previous_run_materialization_manifest_sha256"] = sha_bytes(materialization_path.read_bytes())
    attestation["previous_run_dynamic_provenance_sha256"] = sha_bytes(provenance_path.read_bytes())
    attestation["runtime_cache_environment"] = {k: os.environ[k] for k in
        ("HF_HOME", "HF_HUB_CACHE", "HF_MODULES_CACHE", "HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_DATASETS_OFFLINE")}
    attestation["runtime_resolution"] = "reused the prior run-local cache after checking all module and model asset hashes; no download"
    return local_model, attestation


def evidence_quality(question: dict, context: str, annotation: dict) -> dict:
    """Check source-anchored lexical cues, never the selector's own scores.

    An exact cue is a conservative presence check. It is not entailment or a
    proof of sufficiency; the independent annotation controls the denominator.
    """
    if annotation["annotation_status"] != "SOURCE_VERIFIED_REQUIREMENT_SET":
        return {"status": "UNKNOWN", "evaluated_requirement_count": 0,
                "visible_requirement_count": 0, "complete_set": "UNKNOWN"}
    qid = question["id"]
    cues = annotation.get("evaluation_cues", [])
    context_n = norm(context)
    checks = [all(norm(cue) in context_n for cue in group) for group in cues]
    return {"status": "EVALUABLE_SOURCE_CUE_PRESENCE",
            "evaluated_requirement_count": sum(len(group) for group in cues),
            "visible_requirement_count": sum(sum(norm(cue) in context_n for cue in group) for group in cues),
            "complete_set": any(checks), "alternative_sets_visible": checks,
            "limitation": "presence of independently source-verified phrases; not semantic entailment"}


def _select_context(baseline, candidates, question, strategy, body_bytes, budget, relations=()):
    groups = build_evidence_groups(list(baseline) + list(candidates), atomic_relations=relations)
    flatten = _flatten_unique
    chosen, audit = select_groups(groups, question, strategy=strategy,
        snippets_for_groups=flatten, request_bytes=lambda items: body_bytes(items),
        byte_budget=max(0, budget-body_bytes([])))
    return flatten(chosen), audit


def _flatten_unique(groups):
    output, seen = [], set()
    for group in groups:
        for member in group.members:
            node_id = getattr(member, "node_id", None)
            key = node_id if isinstance(node_id, str) and node_id else id(member)
            if key not in seen:
                seen.add(key)
                output.append(member)
    return output


def _authenticated_boundary_relations(boundary_audit, pairs_by_doc):
    relations = []
    for audit in boundary_audit:
        left_id, right_id = audit["left_span_id"], audit["right_span_id"]
        record = next((p for p in pairs_by_doc.get(audit["doc_id"], [])
                       if p["left"]["span_id"] == left_id and p["right"]["span_id"] == right_id), None)
        if (record is None or not record.get("authenticated")
                or record.get("source_sha256") != record.get("actual_pdf_sha256")):
            raise RuntimeError(f"Completion pair cannot be authenticated as an atomic relation: {left_id}/{right_id}")
        relations.append({"group_id": f"{left_id}::{right_id}",
            "member_ids": [left_id, right_id], "relation_type": "cross_page_continuation",
            "structural_status": "VERIFIED_CONTINUATION_PAIR"})
    return relations


async def run() -> tuple[list[dict], dict]:
    split_bytes = SPLIT.read_bytes()
    split_hash = sha_bytes(split_bytes)
    split = json.loads(split_bytes)
    cohort_hash = split["source_sha256"]
    expected_cohort = "024405bb092faf290e51e741b0c4387bbfdb3b2d47dba69a2c2d1c8fe4b18670"
    if cohort_hash != expected_cohort:
        raise RuntimeError("Frozen source cohort hash mismatch")
    if file_hash(ROOT / split["source_manifest"]) != expected_cohort:
        raise RuntimeError("Frozen source cohort manifest changed")
    receipt = json.loads((V19 / "RUN_RECEIPT.json").read_text(encoding="utf-8"))
    v13_receipt = json.loads((V13 / "RUN_RECEIPT.json").read_text(encoding="utf-8"))
    for path, key in ((INDEX / "manifest.json", "native_manifest_sha256"),
                      (INDEX / "native.db", "native_db_sha256"),
                      (V19 / "RUN_RECEIPT.json", "unused")):
        if key != "unused" and file_hash(path) != receipt[key]:
            raise RuntimeError(f"Pinned Stage 8F input hash mismatch: {path}")
    fts_path = V13 / "authenticated_kohaku_nodes_fts5.sqlite"
    if file_hash(fts_path) != v13_receipt["bm25_sidecar_sha256"]:
        raise RuntimeError("Authenticated BM25 sidecar hash mismatch")
    lock = json.loads((ROOT / "outputs/research/stage8c_fresh_abc/EXPERIMENT_CONFIG_LOCK.json").read_text(encoding="utf-8"))
    protocol = json.loads((STAGE8C_RUN / "protocol.json").read_text(encoding="utf-8"))
    from wattbot.api_budget import ModelLimit
    limit_data = protocol["limits"]["answer"]
    limit = ModelLimit(**{k: limit_data[k] for k in (
        "model", "input_per_million", "output_per_million", "context_tokens",
        "max_output_tokens", "max_request_bytes", "deadline_seconds")})
    from wattbot.corpus import Corpus
    from wattbot.kohaku_live import upstream, native_embedder

    # Force all Hugging Face reads into local-only mode. No fallback revision.
    local_snapshot, jina_attestation = configure_authenticated_hf_cache(ROOT)
    module = upstream(REFERENCE)
    from kohakurag.datastore import KVaultNodeStore, matches_to_snippets
    from kohakurag.pipeline import RAGPipeline
    corpus = Corpus.load(ROOT)
    titles = {doc: rec.get("metadata", {}).get("title", doc) for doc, rec in corpus.documents.items()}
    temp = Path(tempfile.mkdtemp(prefix="wattbot-stage8f-closure-readonly-", dir=OUT))
    temp_db = temp / "native.db"
    index_hash = file_hash(INDEX / "native.db")
    shutil.copy2(INDEX / "native.db", temp_db)
    if file_hash(temp_db) != index_hash:
        raise RuntimeError("Read-only index copy hash mismatch")
    store = KVaultNodeStore(temp_db, dimensions=1024)
    from kohakurag.embeddings import JinaEmbeddingModel
    import torch
    from functools import partial
    torch.set_num_threads(4)
    embedder = JinaEmbeddingModel(model_name=str(local_snapshot), device="cpu")
    embedder._ensure_model()
    embedder._model.encode = partial(embedder._model.encode, batch_size=8)
    if embedder.dimension != 1024:
        raise RuntimeError(f"Pinned Jina dimension mismatch: {embedder.dimension} != 1024")
    if getattr(getattr(embedder._model, "config", None), "hidden_size", None) != 1024:
        raise RuntimeError("Loaded Jina model config does not attest 1024 dimensions")
    expected_runtime = {r["relative_path"]: r["sha256"] for r in
                        jina_attestation["authenticated_runtime_modules"]}
    loaded_runtime = {}
    import sys as _sys
    for name, loaded in list(_sys.modules.items()):
        path_text = getattr(loaded, "__file__", None)
        if not path_text or "transformers_modules.jinaai.xlm_hyphen_roberta_hyphen_flash_hyphen_implementation" not in name:
            continue
        path = Path(path_text).resolve()
        try:
            relative = path.relative_to((Path(os.environ["HF_MODULES_CACHE"]) / "transformers_modules/jinaai/xlm_hyphen_roberta_hyphen_flash_hyphen_implementation" / jina_attestation["dynamic_code_commit"]).resolve()).as_posix()
        except ValueError:
            if path.name == "__init__.py" and path.read_bytes() == b"":
                continue
            raise RuntimeError(f"Loaded Jina module came from outside the pinned cache: {path}") from None
        if relative in expected_runtime:
            actual = sha_bytes(path.read_bytes())
            if actual != expected_runtime[relative]:
                raise RuntimeError(f"Loaded Jina module hash mismatch: {relative}")
            loaded_runtime[relative] = actual
    required_runtime = {"configuration_xlm_roberta.py", "modeling_lora.py", "modeling_xlm_roberta.py"}
    if not required_runtime.issubset(loaded_runtime):
        raise RuntimeError(f"Required authenticated runtime modules not loaded: {sorted(required_runtime-set(loaded_runtime))}")
    probe = embedder._model.encode("stage8f local embedding preflight", batch_size=1)
    if probe.shape[-1] != 1024:
        raise RuntimeError(f"Jina embedding probe has unexpected dimension: {probe.shape}")
    jina_attestation["loaded_runtime_module_sha256"] = loaded_runtime
    jina_attestation["embedding_probe_shape"] = list(probe.shape)

    class FixedQuestionPlanner:
        async def plan(self, question_text):
            return [question_text]

    pipeline = RAGPipeline(store=store, embedder=embedder, planner=FixedQuestionPlanner(),
        top_k=int(lock["intended_shared_settings"]["top_k"]), deduplicate_retrieval=True,
        rerank_strategy="frequency", parent_depth=1, child_depth=0,
        snippet_dedup="none", bm25_top_k=0)
    auth = s8d.SourceAuthenticator(corpus, ROOT)
    fts = sqlite3.connect(f"file:{fts_path.as_posix()}?mode=ro", uri=True)
    annotations_data = json.loads(ANNOTATIONS.read_text(encoding="utf-8"))
    annotations = {r["question_id"]: r for r in annotations_data["annotations"]}
    parsed_docs = s8dq.extract_parsed_docs(ROOT / "data/processed/parsed_documents.jsonl")
    started = time.perf_counter()
    output_rows, audit_rows = [], []
    all_db_ids = set()
    try:
        for qrecord in split["development_questions"]:
            question = Question(qrecord["id"], qrecord["question"], qrecord["answer_unit"])
            t0 = time.perf_counter()
            retrieval = await pipeline.retrieve(question.question)
            dense = list(retrieval.snippets)
            dense_matches = []
            for rank, snippet in enumerate(dense, 1):
                node = await store.get_node(snippet.node_id)
                if node.text != snippet.text:
                    raise RuntimeError(f"Dense/index text mismatch {question.id}/{snippet.node_id}")
                match = SimpleNamespace(node=node, score=1.0/rank)
                auth.match(match)
                dense_matches.append(match)
            lexical_matches = []
            expression = fts5_or_query(question.question)
            if expression:
                lexical_matches = s8d.search_sidecar(fts, store, question.question, limit=s8d.LEXICAL_TOP_K_PER_QUERY)
            for match in lexical_matches:
                auth.match(match)
            dense_ids = {s.node_id for s in dense}
            additions_matches = [m for m in lexical_matches if m.node.node_id not in dense_ids]
            lexical_snips = await matches_to_snippets(additions_matches, store,
                parent_depth=1, child_depth=0, dedup="none") if additions_matches else []
            # Preserve authentic dense-first sequence; cap supplemental BM25 by the existing v19 limits.
            body_bytes = lambda snippets: s8d.locked_request_body_bytes(limit,
                *s8dq.base.evidence_prompt(module, question, snippets)[:2])
            dense_bytes = body_bytes(dense)
            bounded_u, union_audit = bounded_dense_preserving_union(dense, lexical_snips,
                [question.question], request_bytes=body_bytes,
                supplemental_byte_budget=s8dq.SUPPLEMENT_BYTES,
                max_supplemental_spans=s8dq.SUPPLEMENT_SPAN_LIMIT)
            # Source completion operates only on authenticated candidate documents/pages.
            doc_ids = {((s.metadata or {}).get("document_id")) for s in dense + bounded_u
                       if (s.metadata or {}).get("document_id")}
            pages_by_doc = {}
            for s in dense:
                meta = s.metadata or {}; doc = meta.get("document_id"); page = meta.get("page")
                if doc and type(page) is int:
                    pages_by_doc.setdefault(doc, set()).update(x for x in range(max(1,page-2),page+3))
            spans, pairs, tables = {}, {}, {}
            from wattbot.stage8d_sources import _page_spans, extract_boundary_pairs, table_records
            for doc_id in sorted(doc_ids):
                doc = parsed_docs.get(doc_id); pdf = ROOT / "data/papers" / f"{doc_id}.pdf"
                expected = corpus.documents.get(doc_id, {}).get("source_sha256")
                if doc is None or not pdf.is_file() or file_hash(pdf) != expected or doc.get("source_sha256") != expected:
                    raise RuntimeError(f"Completion candidate source identity mismatch: {doc_id}")
                pairs[doc_id] = extract_boundary_pairs(doc, pdf)
                # Restrict table processing to pages close to dense hits; lexical-only hits never create table relationships.
                if pages_by_doc.get(doc_id):
                    tables[doc_id] = table_records(doc, pdf, physical_pages=pages_by_doc[doc_id])
            boundary, boundary_audit = s8dq.relevant_boundary_snippets(question, pairs, titles)
            boundary_relations = _authenticated_boundary_relations(boundary_audit, pairs)
            table_candidates, table_audit = s8dq.relevant_tables(question, tables, titles, cap=2)
            verified_tables, table_status = [], []
            table_index = {r["table_id"]: r for records in tables.values() for r in records}
            for candidate in table_audit:
                for table_id in candidate["table_ids"]:
                    record = table_index.get(table_id)
                    if not record:
                        table_status.append({"table_id": table_id, "status": "UNKNOWN_RECORD"}); continue
                    status = table_structure_status(record)
                    table_status.append({"table_id": table_id, "status": status})
                    if status == "VERIFIED_STRUCTURED":
                        verified_tables.append(SimpleNamespace(node_id=table_id,
                            document_title=titles.get(record["document_id"],record["document_id"]),
                            text=verified_table_text(record), metadata={"document_id":record["document_id"],
                            "page":record["physical_page"],"source_sha256":record["source_sha256"],
                            "source_span_id":table_id,"source_bbox":record.get("bbox"),
                            "attachment_type":"verified_table_cells","structure_status":status},rank=0,score=0.0))
            base_ids = {s.node_id for s in dense}
            u_extra = [s for s in bounded_u if s.node_id not in base_ids]
            completion_only = list(boundary)
            d_extra = list(u_extra) + completion_only
            d_context = list(dense) + d_extra
            # Whole snippet request bytes, with existing maximum request guard.
            if body_bytes(dense) > limit.max_request_bytes:
                raise RuntimeError(f"A_native exceeds locked request byte guard: {question.id}")
            # P modes preserve every original dense snippet; table candidates enter only if independently verified.
            contexts = {"A_P":list(dense),"A_native":list(dense),"B_P":list(bounded_u),
                        "C_P":list(dense)+completion_only,"D_P":d_context}
            budget = min(s8dq.SUPPLEMENT_BYTES,max(0,limit.max_request_bytes-dense_bytes))
            e_candidates, e_dedupe = dedupe_exact_authenticated_spans(u_extra+boundary)
            flatten=_flatten_unique
            # Select all groups over the preserved baseline so marginal
            # features reflect evidence already visible to the model.
            e_groups=build_evidence_groups(dense+e_candidates,atomic_relations=boundary_relations)
            e_selected,e_audit=select_groups(e_groups,question.question,strategy="setwise",
                snippets_for_groups=flatten,request_bytes=lambda items:body_bytes(items),
                byte_budget=budget,initial_groups=build_evidence_groups(dense))
            contexts["E_P"]=flatten(e_selected)
            f_context=list(d_context)
            for table_snip in verified_tables:
                if body_bytes(f_context+[table_snip]) <= min(limit.max_request_bytes,dense_bytes+budget):f_context.append(table_snip)
            contexts["F_P"]=f_context
            g_candidates,_=dedupe_exact_authenticated_spans(u_extra+boundary+verified_tables)
            g_groups=build_evidence_groups(dense+g_candidates,atomic_relations=boundary_relations)
            g_selected,g_audit=select_groups(g_groups,question.question,strategy="setwise",
                snippets_for_groups=flatten,request_bytes=lambda items:body_bytes(items),
                byte_budget=budget,initial_groups=build_evidence_groups(dense))
            contexts["G_P"]=flatten(g_selected)
            equal_budget=dense_bytes
            contexts["A_O"],_= _select_context(dense,[],question.question,"independent",body_bytes,equal_budget)
            contexts["B_O"],_= _select_context(dense,u_extra,question.question,"independent",body_bytes,equal_budget)
            contexts["C_O"],_= _select_context(dense,completion_only,question.question,"independent",body_bytes,equal_budget,relations=boundary_relations)
            contexts["D_O"],_= _select_context(dense,d_extra,question.question,"independent",body_bytes,equal_budget,relations=boundary_relations)
            contexts["E_O"],_= _select_context(dense,u_extra+boundary,question.question,"setwise",body_bytes,equal_budget,relations=boundary_relations)
            contexts["F_O"],_= _select_context(dense,d_extra+verified_tables,question.question,"independent",body_bytes,equal_budget,relations=boundary_relations)
            contexts["G_O"],_= _select_context(dense,u_extra+boundary+verified_tables,question.question,"setwise",body_bytes,equal_budget,relations=boundary_relations)
            for arm,snippets in contexts.items():
                system,prompt,context=s8dq.base.evidence_prompt(module,question,snippets)
                serialized=body_bytes(snippets)
                if serialized>limit.max_request_bytes:raise RuntimeError(f"request byte limit exceeded {question.id}/{arm}")
                if arm.endswith("_O") and serialized>equal_budget:raise RuntimeError(f"optimization byte budget exceeded {question.id}/{arm}")
                selected_ids={s.node_id for s in snippets}; baseline_ids={s.node_id for s in dense}
                qquality=evidence_quality(qrecord,context,annotations[question.id])
                output_rows.append({"question_id":question.id,"arm":arm,
                    "annotation_status":annotations[question.id]["annotation_status"],
                    "evidence_status":qquality["status"],"evaluable_requirement_count":qquality["evaluated_requirement_count"],
                    "visible_requirement_count":qquality["visible_requirement_count"],"complete_set":qquality["complete_set"],
                    "baseline_unique_ids":len(baseline_ids),"selected_unique_ids":len(selected_ids),
                    "baseline_retained_ids":len(baseline_ids&selected_ids),"baseline_displaced_ids":len(baseline_ids-selected_ids),
                    "supplemental_unique_ids":len(selected_ids-baseline_ids),
                    "exact_duplicate_text_count":len(snippets)-len({sha_bytes(s.text.strip().encode()) for s in snippets if s.text.strip()}),
                    "verified_table_candidates":sum(1 for x in table_status if x["status"]=="VERIFIED_STRUCTURED"),
                    "table_binding_statuses":json.dumps(table_status,separators=(",",":")),
                    "request_bytes":serialized,"token_count":"UNAVAILABLE",
                    "context_sha256":sha_bytes(context.encode()),"prompt_sha256":sha_bytes((system+prompt).encode()),
                    "source_document_ids":json.dumps(sorted({(s.metadata or {}).get("document_id") for s in snippets if (s.metadata or {}).get("document_id")})),
                    "selected_node_ids":json.dumps([s.node_id for s in snippets]),
                    "atomic_boundary_relation_count":len(boundary_relations),
                    "atomic_boundary_relations":json.dumps(boundary_relations,separators=(",",":")),
                    "local_retrieval_assembly_seconds":round(time.perf_counter()-t0,3)})
            audit_rows.append({"question_id":question.id,"retrieval_mode":"original_question_only_no_planner",
                "dense_match_count":len(retrieval.matches),"dense_snippet_count":len(dense),
                "lexical_hit_count":len(lexical_matches),"lexical_supplement_candidates":len(lexical_snips),
                "bounded_union_audit":union_audit,"completion_candidates":boundary_audit,
                "atomic_boundary_relations":boundary_relations,
                "table_candidates":table_audit,"table_statuses":table_status,
                "independent_cue_presence_is_not_entailment":True})
            all_db_ids.update(s.node_id for s in dense)
        if file_hash(INDEX/"native.db")!=index_hash:
            raise RuntimeError("Canonical index changed during read-only evaluation")
    finally:
        fts.close()
        try: store._executor.shutdown(wait=True)
        except Exception: pass
        for attr in ("_bm25","_para_full_vectors","_image_vectors","_vectors","_kv"):
            obj=getattr(store,attr,None);close=getattr(obj,"close",None)
            if callable(close):close()
        shutil.rmtree(temp,ignore_errors=True)
    summary={"schema":"stage8f-validation-closure-offline-evaluation-v1","split_sha256":split_hash,
        "source_cohort_sha256":expected_cohort,"question_ids":[q["id"] for q in split["development_questions"]],
        "record_count":len(output_rows),"retrieval_mode":"original-question-only local dense retrieval plus authenticated FTS5 lexical retrieval; no planner/provider call",
        "exact_model_tokenizer":"UNAVAILABLE; no model loaded for tokenization","native_answer_generation":0,
        "provider_calls":0,"proof_calls":0,"labels_or_predictions_read":False,
        "index_sha256":index_hash,"manifest_sha256":file_hash(INDEX/"manifest.json"),
        "fts5_sidecar_sha256":file_hash(fts_path),"elapsed_seconds":round(time.perf_counter()-started,3),
        "jina_runtime_attestation":jina_attestation,"jina_dimension":embedder.dimension,
        "table_candidate_status_count":sum(len(r["table_statuses"]) for r in audit_rows),
        "evaluation_interpretation":"independent source-cue visibility checks; not semantic entailment or answer quality",
        "loaded_runtime_modules":loaded_runtime,
        "embedding_probe_shape":list(probe.shape)}
    return output_rows, {"summary":summary,"question_audits":audit_rows}


def main() -> int:
    rows,audit=asyncio.run(run())
    csv_path=OUT/"EVIDENCE_EVALUATION.csv"
    fields=list(rows[0])
    with csv_path.open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(rows)
    write_json(OUT/"OFFLINE_EVALUATION_AUDIT.json",audit)
    write_json(OUT/"OFFLINE_EVALUATION_RECEIPT.json",{**audit["summary"],"csv_sha256":file_hash(csv_path),
        "audit_sha256":file_hash(OUT/"OFFLINE_EVALUATION_AUDIT.json")})
    print(json.dumps(audit["summary"],indent=2))
    print("csv",csv_path,"sha256",file_hash(csv_path))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
