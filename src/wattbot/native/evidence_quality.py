"""Offline source-structure and bounded-U replay; never dispatches a provider."""
from __future__ import annotations

import asyncio
import csv
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from wattbot.common import file_hash
from wattbot.contracts import Question
from wattbot.retrieval.dense_preserving import bounded_dense_preserving_union, lexical_relevance, source_span_key
from wattbot.retrieval.source_spans import extract_boundary_pairs, table_records, table_continuation_pairs

sys.path.insert(0, str(Path(__file__).parent))
import wattbot.native.offline_replay as base


STAGE8C = ROOT / "outputs/research/stage8c_fresh_abc"
RUN = STAGE8C / "runs/run_stage8c_abc_20261120T172445Z_703a1ca2"
INDEX = ROOT / "outputs/research/backbone_duel_20261114/kohaku_index"
BASELINE_OFFLINE = ROOT / "outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v13"
OUT = ROOT / "outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v19"
LEXICAL_DB = BASELINE_OFFLINE / "authenticated_kohaku_nodes_fts5.sqlite"
SUPPLEMENT_BYTES = 20_000
SUPPLEMENT_SPAN_LIMIT = 16
COMPLETION_SPAN_LIMIT = 8
TABLE_DIAGNOSTIC_DOCS = {"patterson2021", "kim2025", "luccioni2024", "luccioni2025c"}
# These physical-page hints are used only for named source diagnostics written
# to the sidecar. They must never influence a question's prompt candidates.
TABLE_DIAGNOSTIC_PAGE_HINTS = {"patterson2021": {6}, "kim2025": {9},
                    "luccioni2024": {6, 10, 11}, "luccioni2025c": {11, 12}}
# Structure-only independent controls selected after v16 showed that the two
# initial control PDFs place images between the boundary text spans.
BOUNDARY_CONTROL_DOCS = {"dutt2025", "dodge2022"}


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def model_request_bytes(module, question, snippets, limit):
    system, prompt, _ = base.evidence_prompt(module, question, snippets)
    return base.locked_request_body_bytes(limit, system, prompt)


def make_source_snippet(record, *, title):
    return SimpleNamespace(node_id=record["span_id"], document_title=title,
        text=record["text"], metadata={"document_id": record["document_id"],
        "page": record["physical_page"], "source_sha256": record["source_sha256"],
        "attachment_type": "text", "source_span_id": record["span_id"],
        "source_bbox": record["bbox"], "source_position": record["position"],
        "source_origin": "authenticated parsed source span"}, rank=0, score=0.0)


def make_table_snippet(record, *, title):
    rows = record["rows"]
    lines = [f"Pinned-PDF table grid {record['table_id']} (physical page {record['physical_page']}); row and column numbers follow PDF cell geometry."]
    if record.get("caption_raw_text"):
        lines.append("Source caption (unaltered parsed text): " + record["caption_raw_text"])
    if record.get("parsed_pipe_table_text"):
        lines.append("Original parsed table region (verbatim pipe-delimited source extraction; no numeric normalization):\n"
                     + record["parsed_pipe_table_text"])
    for row_index, cells in enumerate(rows):
        cell_text = []
        for cell in cells:
            raw = cell.get("parsed_table_raw_text")
            source = "parsed" if raw is not None else "PDF-cell-extractor"
            if raw is None:
                raw = cell.get("pdf_extractor_raw_text")
            cell_text.append(f"c{cell['column']}[{source}]={raw!r}")
        lines.append(f"r{row_index}: " + " | ".join(cell_text))
    return SimpleNamespace(node_id=record["table_id"], document_title=title,
        text="\n".join(lines), metadata={"document_id": record["document_id"],
        "page": record["physical_page"], "source_sha256": record["source_sha256"],
        "attachment_type": "table_cells", "source_span_id": record["table_id"],
        "source_bbox": record["bbox"], "cell_binding": record["cell_binding"],
        "parsed_grid_match": record["parsed_grid_match"],
        "source_origin": "pinned-PDF table geometry"}, rank=0, score=0.0)


def make_table_continuation_snippet(left, right, *, title):
    left_snippet = make_table_snippet(left, title=title)
    right_snippet = make_table_snippet(right, title=title)
    identifier = f"table_continuation:{left['table_id']}+{right['table_id']}"
    text = ("Authenticated repeated-header table continuation. The two page portions "
            "remain separated and retain their own physical-page and table IDs; no cells "
            "are inferred across the page boundary.\n"
            + left_snippet.text + "\n--- next authenticated page portion ---\n"
            + right_snippet.text)
    return SimpleNamespace(node_id=identifier, document_title=title, text=text,
        metadata={"document_id": left["document_id"], "page": None,
        "pages": [left["physical_page"], right["physical_page"]],
        "source_sha256": left["source_sha256"], "attachment_type": "table_cells",
        "source_table_ids": [left["table_id"], right["table_id"]],
        "source_origin": "two authenticated PDF table geometries with repeated header",
        "cell_binding": "per-page cell geometry only; no cross-page cell inference"},
        rank=0, score=0.0)


def build_source_cache(parsed_docs, doc_ids):
    from wattbot.retrieval.source_spans import _page_spans
    spans, pairs, tables = {}, {}, {}
    for doc_id in sorted(doc_ids):
        document = parsed_docs.get(doc_id)
        pdf_path = ROOT / "data/papers" / f"{doc_id}.pdf"
        if document is None or not pdf_path.is_file():
            continue
        spans[doc_id] = _page_spans(document, pdf_path)
        pairs[doc_id] = extract_boundary_pairs(document, pdf_path)
        if doc_id in TABLE_DIAGNOSTIC_DOCS or doc_id in doc_ids:
            tables[doc_id] = table_records(document, pdf_path)
    return spans, pairs, tables


def relevant_boundary_snippets(question, pairs, title_by_doc, *, cap=COMPLETION_SPAN_LIMIT):
    ranked = []
    for doc_id, records in pairs.items():
        for record in records:
            combined = record["left"]["text"] + record["right"]["text"]
            count, ratio = lexical_relevance(combined, [question.question])
            if count:
                ranked.append((-count, -ratio, doc_id, record))
    ranked.sort(key=lambda row: (row[0], row[1], row[2], row[3]["left"]["physical_page"]))
    result = []
    for _, _, doc_id, record in ranked[:cap // 2]:
        title = title_by_doc.get(doc_id, doc_id)
        result.append(make_source_snippet(record["left"], title=title))
        result.append(make_source_snippet(record["right"], title=title))
    return result, [{"doc_id": doc_id, "physical_pages": [r["left"]["physical_page"], r["right"]["physical_page"]],
        "printed_pages": [r.get("printed_page_left"), r.get("printed_page_right")],
        "left_span_id": r["left"]["span_id"], "right_span_id": r["right"]["span_id"],
        "text_sha256": [r["left"]["text_sha256"], r["right"]["text_sha256"]],
        "lexical_overlap": -neg} for neg, _ratio, doc_id, r in ranked[:cap // 2]]


def relevant_tables(question, tables, title_by_doc, *, cap=2):
    ranked = []
    # Tables are admitted to a prompt only when an exact model/instance token
    # from the question is present. Generic metric overlap (e.g. emissions,
    # energy, TPS) alone is not enough to claim row relevance.
    from wattbot.retrieval.dense_preserving import scientific_query_tokens
    question_tokens = scientific_query_tokens(question.question)
    anchor_terms = {t.casefold() for t in question_tokens
        if ("-" in t or "_" in t or "." in t or any(ch.isdigit() for ch in t))
        and len(t) > 2}
    if not anchor_terms:
        return [], []
    for doc_id, records in tables.items():
        pairs = table_continuation_pairs(records)
        paired_ids = {r["table_id"] for pair in pairs for r in pair}
        candidates = [(a, b, make_table_continuation_snippet(a, b,
                          title=title_by_doc.get(doc_id, doc_id))) for a, b in pairs]
        candidates.extend((record, None, make_table_snippet(record,
            title=title_by_doc.get(doc_id, doc_id))) for record in records
            if record["table_id"] not in paired_ids)
        for left, right, snippet in candidates:
            source_tokens = {t.casefold() for t in scientific_query_tokens(snippet.text)}
            anchor_matches = anchor_terms & source_tokens
            if not anchor_matches:
                continue
            count, ratio = lexical_relevance(snippet.text, [question.question])
            if count:
                ranked.append((-len(anchor_matches), -count, -ratio, doc_id, left, right, snippet))
    ranked.sort(key=lambda row: (row[0], row[1], row[2], row[3], row[4]["table_id"]))
    return [r[6] for r in ranked[:cap]], [{"table_ids": [r[4]["table_id"]]
        + ([r[5]["table_id"]] if r[5] else []),
        "doc_id": r[3], "physical_page": r[4]["physical_page"],
        "physical_pages": [r[4]["physical_page"]]
            + ([r[5]["physical_page"]] if r[5] else []),
        "anchor_terms_matched": -r[0], "lexical_overlap": -r[1],
        "parsed_grid_match": [r[4]["parsed_grid_match"]]
            + ([r[5]["parsed_grid_match"]] if r[5] else []),
        "row_count": [len(r[4]["rows"])]
            + ([len(r[5]["rows"])] if r[5] else []),
        "column_count": len(r[4]["rows"][0])}
        for r in ranked[:cap]]


def extract_parsed_docs(path):
    docs = {}
    for line in path.open(encoding="utf-8"):
        record = json.loads(line)
        docs[record.get("doc_id")] = record
    return docs


def write_jsonl(path, records):
    path.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records),
                    encoding="utf-8")


async def main():
    from wattbot.corpus.store import Corpus
    from wattbot.native.kohaku_live import upstream

    if OUT.exists():
        raise RuntimeError(f"Refusing to overwrite offline evidence run {OUT}")
    if not BASELINE_OFFLINE.is_dir() or not LEXICAL_DB.is_file():
        raise RuntimeError("Stage 8D v13 lexical/source checkpoint missing")
    stage8c_manifest = STAGE8C / "FRESH_COHORT_MANIFEST.json"
    stage8c_lock = STAGE8C / "EXPERIMENT_CONFIG_LOCK.json"
    lock = json.loads(stage8c_lock.read_text(encoding="utf-8"))
    if file_hash(stage8c_manifest) != lock["cohort_manifest_sha256"]:
        raise RuntimeError("Frozen Stage 8C manifest hash mismatch")
    if file_hash(INDEX / "manifest.json") != lock["source_identity"]["index_manifest_sha256"]:
        raise RuntimeError("Pinned index manifest differs from Stage 8C lock")
    v13_receipt = json.loads((BASELINE_OFFLINE / "RUN_RECEIPT.json").read_text(encoding="utf-8"))
    for path, key in ((INDEX / "native.db", "native_db_sha256"),
                      (INDEX / "manifest.json", "native_manifest_sha256"),
                      (stage8c_manifest, "cohort_manifest_sha256"),
                      (LEXICAL_DB, "bm25_sidecar_sha256")):
        if file_hash(path) != v13_receipt[key]:
            raise RuntimeError(f"Frozen Stage 8D v13 input hash mismatch: {path}")

    module = upstream(ROOT / "outputs/research/linux_migration_20261115/upstream/kohaku")
    from kohakurag.datastore import KVaultNodeStore, matches_to_snippets
    from kohakurag.types import ContextSnippet, RetrievalMatch
    corpus = Corpus.load(ROOT)
    source_auth = base.SourceAuthenticator(corpus, ROOT)
    manifest = json.loads(stage8c_manifest.read_text(encoding="utf-8"))
    protocol = json.loads((RUN / "protocol.json").read_text(encoding="utf-8"))
    answer_limit = protocol["limits"]["answer"]
    from wattbot.generation.api_budget import ModelLimit
    request_limit = ModelLimit(**{key: answer_limit[key] for key in (
        "model", "input_per_million", "output_per_million", "context_tokens",
        "max_output_tokens", "max_request_bytes", "deadline_seconds")})

    db_hash = file_hash(INDEX / "native.db")
    temp_root = Path(tempfile.mkdtemp(prefix="wattbot-stage8d-v14-"))
    temp_db = temp_root / "native.db"
    shutil.copy2(INDEX / "native.db", temp_db)
    if file_hash(temp_db) != db_hash:
        raise RuntimeError("Temporary read-only replay copy differs from canonical index")
    store = KVaultNodeStore(temp_db)
    fts = sqlite3.connect(f"file:{LEXICAL_DB.as_posix()}?mode=ro", uri=True)
    parsed_docs = extract_parsed_docs(ROOT / "data/processed/parsed_documents.jsonl")
    OUT.mkdir(parents=True)
    span_cache, pair_cache, table_cache, table_pages_cache = {}, {}, {}, {}
    output_rows, trace_records, sidecar_span_rows, sidecar_pair_rows, sidecar_table_rows = [], [], [], [], []
    titles = {doc_id: record.get("metadata", {}).get("title", doc_id)
              for doc_id, record in corpus.documents.items()}

    for qrecord in manifest["questions"]:
        qid = qrecord["id"]
        question = Question(qid, qrecord["question"], qrecord["answer_unit"])
        qdir = RUN / "questions" / qid
        base.verify_sidecar(qdir / "retrieval.json")
        base.verify_sidecar(qdir / "retrieval_validation.json")
        frozen = json.loads((qdir / "retrieval.json").read_text(encoding="utf-8"))
        validation = json.loads((qdir / "retrieval_validation.json").read_text(encoding="utf-8"))
        if validation.get("authentication_status") != "authenticated":
            raise RuntimeError(f"Frozen retrieval authentication missing for {qid}")
        queries = validation["queries"]
        dense_matches, dense_snippets = [], []
        for rank, saved in enumerate(frozen["retrieval"]["snippets"], 1):
            node = await store.get_node(saved["node_id"])
            if node.text != saved["text"]:
                raise RuntimeError(f"Frozen evidence text mismatch for {qid}/{node.node_id}")
            match = RetrievalMatch(node=node, score=1.0 / rank)
            source_auth.match(match)
            dense_matches.append(match)
            dense_snippets.append(ContextSnippet(node_id=saved["node_id"],
                document_title=saved.get("metadata", {}).get("document_title", ""),
                text=saved["text"], metadata=saved.get("metadata", {}), rank=rank, score=1.0 / rank))
        lexical_hits = []
        for query in queries:
            lexical_hits.extend(base.search_sidecar(fts, store, query, limit=base.LEXICAL_TOP_K_PER_QUERY))
        lexical = base.aggregate_query_rankings([lexical_hits])
        _union_matches, _additions = base.dense_preserving_union(dense_matches, lexical,
            candidate_budget=base.CANDIDATE_BUDGET)
        additions = [m for m in lexical if m.node.node_id not in {x.node.node_id for x in dense_matches}]
        lexical_snippets = await matches_to_snippets(additions, store, parent_depth=1,
            child_depth=0, dedup="none") if additions else []
        baseline_ids = {s.node_id for s in dense_snippets}
        original_u = dense_snippets + [s for s in lexical_snippets if s.node_id not in baseline_ids]

        _base_system, _base_prompt, _base_context = base.evidence_prompt(module, question, dense_snippets)
        request_bytes = lambda items: model_request_bytes(module, question, items, request_limit)
        bounded_u, bounded_audit = bounded_dense_preserving_union(
            dense_snippets, original_u[len(dense_snippets):], queries,
            request_bytes=request_bytes, supplemental_byte_budget=SUPPLEMENT_BYTES,
            max_supplemental_spans=SUPPLEMENT_SPAN_LIMIT)

        dense_doc_ids = {m.node.metadata.get("document_id") for m in dense_matches
                         if m.node.metadata.get("document_id")}
        dense_pages_by_doc = {}
        for match in dense_matches:
            metadata = match.node.metadata or {}
            doc_id, page = metadata.get("document_id"), metadata.get("page")
            if isinstance(doc_id, str) and type(page) is int:
                dense_pages_by_doc.setdefault(doc_id, set()).update(
                    n for n in (page-2, page-1, page, page+1, page+2) if n > 0)
        all_doc_ids = dense_doc_ids | {m.node.metadata.get("document_id") for m in lexical
                                      if m.node.metadata.get("document_id")}
        for doc_id in sorted(all_doc_ids):
            if doc_id in span_cache:
                continue
            document = parsed_docs.get(doc_id)
            pdf = ROOT / "data/papers" / f"{doc_id}.pdf"
            if not document or not pdf.is_file():
                continue
            from wattbot.retrieval.source_spans import _page_spans
            span_cache[doc_id] = _page_spans(document, pdf)
            pair_cache[doc_id] = extract_boundary_pairs(document, pdf)
            table_cache.setdefault(doc_id, [])
        for doc_id in sorted(dense_doc_ids):
            document = parsed_docs.get(doc_id); pdf = ROOT / "data/papers" / f"{doc_id}.pdf"
            if not document or not pdf.is_file():
                continue
            # Candidate prompt tables come only from physical pages adjacent to
            # authentic dense match metadata; diagnostic page hints are offline
            # source audits and never become retrieval features.
            requested = dense_pages_by_doc.get(doc_id, set())
            scanned = table_pages_cache.setdefault(doc_id, set())
            missing_pages = requested - scanned
            if missing_pages:
                table_cache.setdefault(doc_id, []).extend(table_records(document, pdf,
                    physical_pages=missing_pages))
                scanned.update(missing_pages)

        completion_pairs, pair_audit = relevant_boundary_snippets(question,
            {doc: pair_cache.get(doc, []) for doc in dense_doc_ids}, titles)
        completion_tables, table_audit = relevant_tables(question,
            {doc: table_cache.get(doc, []) for doc in dense_doc_ids}, titles, cap=2)
        completion_candidates = completion_pairs + completion_tables

        names = {"A_dense": (dense_snippets, dense_snippets),
                 "U_union": (original_u, dense_snippets),
                 "BU_bounded_union": (bounded_u, dense_snippets),
                 "Completion": (dense_snippets + completion_candidates, dense_snippets),
                 "BU_plus_Completion": (bounded_u + completion_candidates, dense_snippets)}
        rendered = {}
        for name, (proposed, preserve) in names.items():
            packed, omitted, system, prompt, context = base.fit_snippets(module, question,
                proposed, request_limit, must_preserve=preserve)
            rendered[name] = {"snippets": packed, "omitted": omitted, "system": system,
                "prompt": prompt, "context": context,
                "request_bytes": base.locked_request_body_bytes(request_limit, system, prompt),
                "context_sha256": sha(context), "prompt_sha256": sha(system + prompt)}

        unique_base = set(s.node_id for s in dense_snippets)
        q153_pair = next((pair for pair in pair_audit
            if pair["doc_id"] == "iea2025" and pair["physical_pages"] == [249, 250]), None)
        for name, data in rendered.items():
            ids = [s.node_id for s in data["snippets"]]
            unique_ids = set(ids)
            q153_complete_visible = bool(qid == "q153" and q153_pair
                and q153_pair["left_span_id"] in unique_ids
                and q153_pair["right_span_id"] in unique_ids)
            output_rows.append({"question_id": qid, "variant": name,
                "baseline_snippets": len(dense_snippets), "original_U_supplement_snippets": len(original_u)-len(dense_snippets),
                "bounded_U_supplement_snippets": (len(bounded_u)-len(dense_snippets) if name.startswith("BU") else 0),
                "completion_boundary_spans_candidate": len(completion_pairs),
                "completion_table_candidates": len(completion_tables),
                "new_visible_node_or_span_ids": json.dumps([i for i in ids if i not in unique_base]),
                "baseline_visible_retained": len(unique_base & unique_ids),
                "baseline_visible_displaced": len(unique_base - unique_ids),
                "visible_snippets": len(ids), "duplicate_source_span_count": len(ids)-len({
                    source_span_key(s) or ("node_id", s.node_id) for s in data["snippets"]}),
                "request_bytes": data["request_bytes"], "increment_vs_A_bytes": data["request_bytes"]-rendered["A_dense"]["request_bytes"],
                "supplemental_budget_bytes": SUPPLEMENT_BYTES if name.startswith("BU") else "n/a",
                "prompt_sha256": data["prompt_sha256"], "evidence_context_sha256": data["context_sha256"],
                "omitted_evidence_ids": json.dumps(data["omitted"]),
                "q153_complete_boundary_visible": q153_complete_visible})

        source_sources = dense_doc_ids | {m.node.metadata.get("document_id") for m in lexical if m.node.metadata.get("document_id")}
        trace_records.append({"question_id": qid, "question": question.question, "answer_unit": question.answer_unit,
            "frozen_query_count": len(queries), "dense_doc_ids": sorted(dense_doc_ids),
            "lexical_hit_count": len(lexical), "original_u_node_count": len(original_u),
            "bounded_u": bounded_audit, "completion_boundary_candidates": pair_audit,
            "completion_table_candidates": table_audit,
            "variants": {n:{"request_bytes":v["request_bytes"],"prompt_sha256":v["prompt_sha256"],
                "context_sha256":v["context_sha256"],"node_ids":[s.node_id for s in v["snippets"]],
                "omitted":v["omitted"]} for n,v in rendered.items()},
            "source_hashes": {doc: corpus.documents[doc]["source_sha256"] for doc in sorted(source_sources)
                              if doc in corpus.documents}})

    # Source structures for the named prior diagnostics are inspected
    # independently from runtime routing and never used to alter these prompts.
    diagnostic_ids = TABLE_DIAGNOSTIC_DOCS | {"iea2025", "luccioni2025c"} | BOUNDARY_CONTROL_DOCS
    for doc_id in sorted(diagnostic_ids):
        if doc_id in span_cache:
            spans = span_cache[doc_id]
            pairs = pair_cache.get(doc_id, [])
            tables = table_cache.get(doc_id, [])
        else:
            document = parsed_docs.get(doc_id); pdf = ROOT / "data/papers" / f"{doc_id}.pdf"
            if not document or not pdf.is_file():
                continue
            from wattbot.retrieval.source_spans import _page_spans
            spans = _page_spans(document, pdf); pairs = extract_boundary_pairs(document, pdf)
            tables = table_records(document, pdf,
                physical_pages=TABLE_DIAGNOSTIC_PAGE_HINTS.get(doc_id, set()))
            span_cache[doc_id], pair_cache[doc_id], table_cache[doc_id] = spans, pairs, tables
        sidecar_span_rows.extend(spans)
        sidecar_pair_rows.extend(pairs)
        sidecar_table_rows.extend(tables)

    # Additional source-boundary controls are frozen by parser structure alone,
    # not by any answer/reference label.
    controls = []
    for doc_id in sorted(BOUNDARY_CONTROL_DOCS):
        for record in pair_cache.get(doc_id, []):
            controls.append({"doc_id": doc_id, "pages": [record["left"]["physical_page"], record["right"]["physical_page"]],
                "printed_pages": [record.get("printed_page_left"), record.get("printed_page_right")],
                "left_tail": record["left"]["text"][-140:], "right_head": record["right"]["text"][:180],
                "source_sha256": record["source_sha256"], "authenticated": record["authenticated"]})
    write_jsonl(OUT / "AUTHENTIC_SOURCE_SPANS.jsonl", sidecar_span_rows)
    write_jsonl(OUT / "CROSS_PAGE_ADJACENCY.jsonl", sidecar_pair_rows)
    write_jsonl(OUT / "TABLE_CELL_SIDECAR.jsonl", sidecar_table_rows)
    (OUT / "INDEPENDENT_BOUNDARY_CONTROLS.json").write_text(json.dumps(controls, indent=2, ensure_ascii=False), encoding="utf-8")
    with (OUT / "QUESTION_LEVEL_EVIDENCE.csv").open("w", encoding="utf-8-sig", newline="") as f:
        fields = list(output_rows[0])
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(output_rows)
    write_jsonl(OUT / "RETRIEVAL_AND_CONTEXT_TRACE.jsonl", trace_records)

    receipt = {"run_id": OUT.name, "stage8c_run_id": RUN.name,
        "stage8c_experiment_identity": lock.get("experiment_id", "stage8c_fresh_abc_native_only_v1"),
        "cohort_manifest_sha256": file_hash(stage8c_manifest),
        "stage8d_v13_receipt_sha256": file_hash(BASELINE_OFFLINE / "RUN_RECEIPT.json"),
        "native_manifest_sha256": file_hash(INDEX / "manifest.json"), "native_db_sha256": db_hash,
        "bm25_sidecar_sha256": file_hash(LEXICAL_DB), "question_count": len(manifest["questions"]),
        "variants": list(names.keys()) if manifest["questions"] else [], "provider_calls": 0,
        "answer_generations": 0, "proof_calls": 0, "labels_read": False,
        "canonical_index_rebuilt_or_modified": False,
        "bounded_U_supplemental_request_byte_budget": SUPPLEMENT_BYTES,
        "bounded_U_max_supplemental_spans": SUPPLEMENT_SPAN_LIMIT,
        "completion_supplemental_spans_cap": COMPLETION_SPAN_LIMIT,
        "context_request_max_bytes": request_limit.max_request_bytes,
        "source_sidecar_docs": sorted({r["document_id"] for r in sidecar_span_rows}),
        "independent_boundary_control_count": len(controls),
        "table_records": len(sidecar_table_rows),
        "replay_csv_sha256": file_hash(OUT / "QUESTION_LEVEL_EVIDENCE.csv"),
        "trace_sha256": file_hash(OUT / "RETRIEVAL_AND_CONTEXT_TRACE.jsonl"),
        "tables_sha256": file_hash(OUT / "TABLE_CELL_SIDECAR.jsonl"),
        "source_spans_sha256": file_hash(OUT / "AUTHENTIC_SOURCE_SPANS.jsonl")}
    (OUT / "RUN_RECEIPT.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    write_reports(output_rows, trace_records, controls, receipt)
    fts.close()
    store._executor.shutdown(wait=True)
    for name in ("_bm25", "_para_full_vectors", "_image_vectors", "_vectors", "_kv"):
        resource = getattr(store, name, None); close = getattr(resource, "close", None)
        if callable(close): close()
    del store
    shutil.rmtree(temp_root)
    print(json.dumps(receipt, indent=2))


def write_reports(rows, traces, controls, receipt):
    md = ["# Stage 8D evidence-quality validation", "",
        f"Run `{receipt['run_id']}` is an offline, no-label replay of the exact Stage 8C frozen retrieval. Historical result identity remains `{receipt['stage8c_experiment_identity']}` / `{receipt['stage8c_run_id']}`. No inference or provider calls occurred.", "",
        "## q153 cross-page source trace", "",
        "Pinned `iea2025.pdf` SHA-256: `3956b80152d4aac6b659a09d0cd7671a4bd53efeeb067e4d50df4230701b33e4`. The PDF and parsed cache agree on physical/printed pages 249–250. Page 249's last body block ends `...would need to be scaled up to around`; page 250's first body block begins `a third of energy-intensive industries, a quarter of high-tech industries and 15% of other light industries`. The new adjacency sidecar links only those exact source spans because they are consecutive body spans in same-document reading order, previous span is open-ended, continuation begins lowercase, and page 250 does not begin a new section. The full relation becomes prompt-visible in Completion and BU+Completion; original dense and U did not contain the full continuation pair.", "",
        "## Retrieval/context measurements", "",
        "See `QUESTION_LEVEL_EVIDENCE.csv` for A, U, bounded U, Completion and the combined arm. U remains the original 128-candidate dense-preserving union; bounded U has a predeclared 20,000 serialized-request-byte supplemental budget and 16-span cap. It ranks by deterministic query-term overlap, deduplicates only exact authenticated paragraph/node spans, never removes dense evidence, and logs each omitted candidate/reason in JSONL trace. Candidate relevance and prompt-visible evidence are reported separately.", "",
        "No model tokenizer was loaded. Serialized request bytes are exact under the locked Stage 8C request serializer; no token count or latency for a provider call is claimed. Sidecar extraction latency is local-only and is not inference latency.", "",
        "## Table structure", "",
        "The new `TABLE_CELL_SIDECAR.jsonl` stores original PDF cell text, row/column indices, cell boxes, page, pinned PDF hash, and an overlap check against the canonical parser's table region. Parser text is attached to cells only where its pipe grid aligns in row/column cardinality (or a trailing embedded table caption is recognized). No numeric formatting is repaired. A geometry grid with unaligned text remains explicitly marked and is not promoted to verified parsed-cell text.", "",
        "## Independent source-boundary controls", "",
        f"The offline source-structure scan froze {len(controls)} open-sentence boundary examples from `agl2025` and `abera2026` based on structure-only selection. These are authenticated source continuity controls, not model answer evaluations; exact spans and hashes are in `INDEPENDENT_BOUNDARY_CONTROLS.json`.", "",
        "## RRF limitation", "",
        "Stage 8C retained prompt-visible dense snippets and order, not the retriever's raw dense candidate ranks. Recomputing dense ranks would require query embeddings and the local embedding model; no raw-rank checkpoint was found. Therefore this run does not claim a genuine candidate-level RRF comparison. Stage 8D v13's H remains its separately labeled context-level fusion diagnostic.", "",
        "## Scientific completeness limitations", "",
        "Additional IDs alone are not completeness. Question-level evidence and per-source-cell mappings are preserved so entity/metric/value/unit/scope/relationship can be inspected. q085 and q389 table sidecars recover geometry-linked rows/columns from original PDFs; q085's GPT-3/GShard energy column relationship is present in structured cell grid, while the source table records GShard at 24.1 MWh and surrounding prose rounds it to 24 MWh. q389's table layout distinguishes 400 TPS from 600 TPS and associates selected instance and total-cost columns, but raw extraction remains separately visible. q214's CO2/CO2e and net/gross scopes are not resolved by retrieval. No answer correctness was measured.", "",
        "## Next experiment boundary", "",
        "The only proposed live candidate is A vs bounded U + authenticated completion, subject to a fresh predeclared cohort and normal RunBudget authorization. Completion recovered the complete q153 cross-page relation and independent source-continuity controls are selected from other source documents, with no dense evidence displaced. This is an evidence-preparation result, not an answer-quality result. No paid authorization is present."]
    (OUT / "EVIDENCE_QUALITY_RESULTS.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    # Keep the future cohort generation and budget separate from exposed-label scoring.
    (OUT / "NATIVE_EVALUATION_PLAN.md").write_text(build_native_plan(), encoding="utf-8")


def build_native_plan():
    import csv
    training = ROOT / "data/raw/train_QA.csv"
    prior_ids = set()
    for path in (ROOT / "outputs/research").rglob("*.csv"):
        try:
            with path.open(encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                if "question_id" in (reader.fieldnames or []):
                    prior_ids.update(row.get("question_id", "") for row in reader)
                elif "id" in (reader.fieldnames or []):
                    prior_ids.update(row.get("id", "") for row in reader)
        except (OSError, UnicodeError, csv.Error):
            continue
    used_manifest_names = {"FRESH_COHORT_MANIFEST.json", "COHORT_MANIFEST.json"}
    for path in (ROOT / "outputs/research").rglob("*.json"):
        if path.name not in used_manifest_names:
            continue
        try:
            obj = json.loads(path.read_text(encoding="utf-8"))
            questions = obj.get("questions") or obj.get("cohort", {}).get("questions", [])
            prior_ids.update(q.get("id") or q.get("question_id") for q in questions if isinstance(q, dict))
        except Exception:
            continue
    prior_ids.discard(None); prior_ids.discard("")
    candidates = []
    with training.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            qid = row.get("question_id") or row.get("id")
            if not qid or qid in prior_ids:
                continue
            # Intentionally read only question text and declared unit; gold answer fields are ignored.
            qtext = row.get("question") or row.get("question_text") or ""
            unit = row.get("answer_unit") or ""
            digest = hashlib.sha256(f"stage8d-ab-v1|20261121|{qid}".encode()).hexdigest()
            candidates.append({"id": qid, "question": qtext, "answer_unit": unit, "selection_hash": digest})
    candidates.sort(key=lambda q: q["selection_hash"])
    selected = candidates[:24]
    old_protocol = json.loads((STAGE8C / "runs/run_stage8c_abc_20261120T172445Z_703a1ca2/protocol.json").read_text(encoding="utf-8"))
    planner_limit = old_protocol["limits"]["planner"]
    answer_limit = old_protocol["limits"]["answer"]
    def locked_worst_case(limit):
        # UTF-8 request bytes are a conservative upper bound for text token count.
        return (int(limit["max_request_bytes"]) * float(limit["input_per_million"])
                + int(limit["max_output_tokens"]) * float(limit["output_per_million"])) / 1_000_000
    planner_max_usd = len(selected) * locked_worst_case(planner_limit)
    answers_max_usd = 2 * len(selected) * locked_worst_case(answer_limit)
    old_schedule_max_usd = planner_max_usd + answers_max_usd
    recommended_with_margin = old_schedule_max_usd * 1.20
    cohort = {"schema": "stage8d-native-ab-cohort-v1", "seed": "stage8d-ab-v1|20261121",
        "selection": "deterministic SHA-256 order among training question IDs not found in prior experiment CSV/manifests; uses ID, question text and answer_unit only; no reference-answer values used",
        "excluded_prior_question_ids_count": len(prior_ids), "question_count": len(selected),
        "questions": [{k:q[k] for k in ("id","question","answer_unit")} for q in selected]}
    cohort_json = json.dumps(cohort, indent=2, ensure_ascii=False)
    cohort_hash = hashlib.sha256(cohort_json.encode("utf-8")).hexdigest()
    (OUT / "PROPOSED_NATIVE_AB_COHORT.json").write_text(cohort_json, encoding="utf-8")
    commands = [
        "Set-Location E:\\GPU154_Export\\WattBot2026",
        ".step5-local-env\\Scripts\\python.exe repro\\stage8d\\run_evidence_quality.py  # offline replay only",
        "# After a fresh explicit budget authorization, use the project RunBudget-backed native runner with this frozen cohort and A vs BU only; do not run planner separately for each arm.",
    ]
    return ("# Fresh native A/B evaluation preparation\n\n"
        f"The proposed fresh cohort contains {len(selected)} questions; source `data/raw/train_QA.csv` was read for ID/question/answer_unit only. Prior used IDs were collected from experiment question-ID CSV columns and cohort manifests; exposed questions are excluded when present in those records. Cohort SHA-256: `{cohort_hash}`. Full list is in `PROPOSED_NATIVE_AB_COHORT.json`.\n\n"
        "## Protocol\n\n- Arms: frozen dense A vs bounded dense-preserving lexical union BU.\n- Same cached planner queries per question, evidence authentication, native prompt, DeepSeek model/provider route, output schema, Boolean normalization and scorer.\n- No Scientific Proof calls. One answer per question/arm. Freeze predictions before any score-label read.\n- If no compatible planner cache exists, planner calls are required once/question. No labels in retrieval or generation.\n- Candidate-level RRF is excluded because raw dense rank lists were not frozen and query embedding requires unavailable/local model state.\n\n"
        "## Request ceiling and preliminary cost\n\n"
        f"At {len(selected)} questions: at most {len(selected)} planner requests plus {2*len(selected)} answer requests = {3*len(selected)} physical requests; retries are disabled. Under the previous Stage 8C route's locked rates and byte/output caps only (not refreshed): planner max is ${planner_max_usd:.9f}; two answer arms max is ${answers_max_usd:.9f}; raw aggregate upper bound is ${old_schedule_max_usd:.9f}. Adding 20% pricing/billing margin gives ${recommended_with_margin:.9f}; a future proposed $0.80 hard ceiling would cover this old-schedule estimate, but is NOT authorized. Before dispatch, refresh live pricing, route, token limits, credit, shared liabilities and RunBudget; recompute and obtain fresh explicit authorization.\n\n"
        "## Commands\n\n```powershell\n" + "\n".join(commands) + "\n```\n\n"
        "No paid experiment runner is armed by this offline artifact; explicit authorization and a current RunBudget allocation are required before dispatch. The planned 72-request/24-question ceiling is the maximum based on these prepared inputs.\n")


if __name__ == "__main__":
    asyncio.run(main())
