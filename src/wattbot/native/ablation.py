"""Stage 8F offline evidence ablation; no model or provider calls."""
from __future__ import annotations

import asyncio
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "repro/stage8d"))

import wattbot.native.offline_replay as s8d
import wattbot.native.evidence_quality as s8dq
from wattbot.common import file_hash
from wattbot.contracts import Question
from wattbot.evidence.structure_aware import build_evidence_groups, select_groups, table_structure_status, verified_table_text, verified_table_row_relations, render_verified_table_row_relation, verified_table_visual_subrows, render_verified_visual_subrow_group, dedupe_exact_authenticated_spans

V19 = ROOT / "outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v19"
STAGE8C = ROOT / "outputs/research/stage8c_fresh_abc"
STAGE8C_RUN = STAGE8C / "runs/run_stage8c_abc_20261120T172445Z_703a1ca2"
INDEX = ROOT / "outputs/research/backbone_duel_20261114/kohaku_index"
REFERENCE = ROOT / "outputs/research/linux_migration_20261115/upstream/kohaku"
OUT = Path(__import__("os").environ.get("WATTBOT_STAGE8F_OUT",
    str(ROOT / "outputs/research/stage8f_structure_aware/offline_run_20261121_v7")))
SUPPLEMENT_BUDGET = 20_000


def sha_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def recover_table_record(table_id, corpus, parsed_docs, table_records):
    if table_id in table_records:
        cached = table_records[table_id]
        # Frozen v19 sidecars predate the independent Page.get_textbox channel.
        # Re-read only this table page from the already authenticated local PDF.
        if all("source_textbox_raw_text" in cell
               for row in cached.get("rows", []) for cell in row):
            return cached
    owners = [doc for doc in corpus.documents if table_id.startswith(f"{doc}:pdf")]
    if len(owners) != 1:
        return None
    match = re.fullmatch(re.escape(owners[0]) + r":pdf(\d+):table(\d+)", table_id)
    if not match:
        return None
    doc_id, page = owners[0], int(match.group(1))
    document = parsed_docs.get(doc_id)
    pdf = ROOT / "data/papers" / f"{doc_id}.pdf"
    if document is None or not pdf.is_file():
        return None
    records = s8dq.table_records(document, pdf, physical_pages={page})
    for record in records:
        if record["table_id"] == table_id:
            table_records[table_id] = record
            return record
    return None


async def run():
    if OUT.exists():
        raise RuntimeError(f"Refusing to overwrite immutable Stage 8F run: {OUT}")
    receipt = json.loads((V19 / "RUN_RECEIPT.json").read_text(encoding="utf-8"))
    for path, key in ((INDEX / "manifest.json", "native_manifest_sha256"),
                      (INDEX / "native.db", "native_db_sha256"),
                      (V19 / "RETRIEVAL_AND_CONTEXT_TRACE.jsonl", "trace_sha256"),
                      (V19 / "TABLE_CELL_SIDECAR.jsonl", "tables_sha256"),
                      (V19 / "AUTHENTIC_SOURCE_SPANS.jsonl", "source_spans_sha256")):
        if file_hash(path) != receipt[key]:
            raise RuntimeError(f"Frozen input hash mismatch: {path}")
    lock = json.loads((STAGE8C / "EXPERIMENT_CONFIG_LOCK.json").read_text(encoding="utf-8"))
    cohort_path = STAGE8C / "FRESH_COHORT_MANIFEST.json"
    if file_hash(cohort_path) != lock["cohort_manifest_sha256"]:
        raise RuntimeError("Frozen Stage 8C cohort mismatch")
    protocol = json.loads((STAGE8C_RUN / "protocol.json").read_text(encoding="utf-8"))
    answer_limit = protocol["limits"]["answer"]
    from wattbot.generation.api_budget import ModelLimit
    limit = ModelLimit(**{k: answer_limit[k] for k in (
        "model", "input_per_million", "output_per_million", "context_tokens",
        "max_output_tokens", "max_request_bytes", "deadline_seconds")})

    from wattbot.corpus.store import Corpus
    from wattbot.native.kohaku_live import upstream
    module = upstream(REFERENCE)
    from kohakurag.datastore import KVaultNodeStore
    from kohakurag.types import ContextSnippet
    corpus = Corpus.load(ROOT)
    titles = {doc: record.get("metadata", {}).get("title", doc)
              for doc, record in corpus.documents.items()}
    temp = Path(tempfile.mkdtemp(prefix="wattbot-stage8f-readonly-"))
    temp_db = temp / "native.db"
    db_hash = file_hash(INDEX / "native.db")
    shutil.copy2(INDEX / "native.db", temp_db)
    if file_hash(temp_db) != db_hash:
        raise RuntimeError("Read-only replay database copy hash mismatch")
    store = KVaultNodeStore(temp_db)
    auth = s8d.SourceAuthenticator(corpus, ROOT)

    trace_records = read_jsonl(V19 / "RETRIEVAL_AND_CONTEXT_TRACE.jsonl")
    span_records = {r["span_id"]: r for r in read_jsonl(V19 / "AUTHENTIC_SOURCE_SPANS.jsonl")}
    boundary_records = read_jsonl(V19 / "CROSS_PAGE_ADJACENCY.jsonl")
    boundary_by_pair = {(r["left"]["span_id"], r["right"]["span_id"]): r for r in boundary_records}
    for pair in boundary_records:
        span_records.setdefault(pair["left"]["span_id"], pair["left"])
        span_records.setdefault(pair["right"]["span_id"], pair["right"])
    table_records = {r["table_id"]: r for r in read_jsonl(V19 / "TABLE_CELL_SIDECAR.jsonl")}
    table_statuses = {table_id: table_structure_status(record)
                      for table_id, record in table_records.items()}
    parsed_docs = s8dq.extract_parsed_docs(ROOT / "data/processed/parsed_documents.jsonl")
    extracted_spans_by_doc = {}

    all_rows, question_rows, run_trace = [], [], []
    independent_controls = json.loads((V19 / "INDEPENDENT_BOUNDARY_CONTROLS.json").read_text(encoding="utf-8"))
    independent_control_results = []
    for control in independent_controls:
        matches = [p for p in boundary_records if p["document_id"] == control["doc_id"]
            and [p["left"]["physical_page"], p["right"]["physical_page"]] == control["pages"]]
        if len(matches) != 1:
            raise RuntimeError(f"Independent source-boundary control is missing or ambiguous: {control['doc_id']}/{control['pages']}")
        pair = matches[0]
        if (not pair.get("authenticated") or pair.get("source_sha256") != control["source_sha256"]
                or pair["left"]["text_sha256"] != sha_bytes(pair["left"]["text"].encode("utf-8"))
                or pair["right"]["text_sha256"] != sha_bytes(pair["right"]["text"].encode("utf-8"))):
            raise RuntimeError(f"Independent boundary source identity failed: {control['doc_id']}")
        pdf = ROOT / "data/papers" / f"{control['doc_id']}.pdf"
        if file_hash(pdf) != control["source_sha256"]:
            raise RuntimeError(f"Independent boundary PDF hash mismatch: {control['doc_id']}")
        pair_members = [s8dq.make_source_snippet(pair["left"], title=titles.get(control["doc_id"], control["doc_id"])),
                        s8dq.make_source_snippet(pair["right"], title=titles.get(control["doc_id"], control["doc_id"]))]
        groups = build_evidence_groups(pair_members, atomic_relations=[{"group_id": "independent-control",
            "member_ids": [pair["left"]["span_id"], pair["right"]["span_id"]],
            "relation_type": pair["relation"], "structural_status": "VERIFIED_CONTINUATION_PAIR"}])
        if len(groups) != 1 or groups[0].member_ids != (pair["left"]["span_id"], pair["right"]["span_id"]):
            raise RuntimeError("Independent boundary pair was not preserved atomically")
        independent_control_results.append({"document_id": control["doc_id"], "pages": control["pages"],
            "source_sha256": control["source_sha256"], "left_span_id": pair["left"]["span_id"],
            "right_span_id": pair["right"]["span_id"], "left_text_sha256": pair["left"]["text_sha256"],
            "right_text_sha256": pair["right"]["text_sha256"], "authenticated_pair": True,
            "atomic_group_constructed": True, "question_relevance": "NOT_EVALUATED_NO_QUESTION_LABEL"})
    total_started = time.perf_counter()
    for trace in trace_records:
        qid = trace["question_id"]
        qrecord = next(q for q in json.loads(cohort_path.read_text(encoding="utf-8"))["questions"] if q["id"] == qid)
        question = Question(qid, qrecord["question"], qrecord["answer_unit"])
        qdir = STAGE8C_RUN / "questions" / qid
        s8d.verify_sidecar(qdir / "retrieval.json")
        s8d.verify_sidecar(qdir / "retrieval_validation.json")
        frozen = json.loads((qdir / "retrieval.json").read_text(encoding="utf-8"))
        validation = json.loads((qdir / "retrieval_validation.json").read_text(encoding="utf-8"))
        if validation.get("authentication_status") != "authenticated" or validation.get("queries", [None])[0] != question.question:
            raise RuntimeError(f"Frozen planner/evidence validation failed for {qid}")
        frozen_snips = {}
        dense = []
        for rank, saved in enumerate(frozen["retrieval"]["snippets"], 1):
            node = await store.get_node(saved["node_id"])
            if node.text != saved["text"] or node.metadata.get("document_id") != saved.get("metadata", {}).get("document_id"):
                raise RuntimeError(f"Frozen dense source mismatch: {qid}/{node.node_id}")
            auth.match(SimpleNamespace(node=node))
            snippet = ContextSnippet(node_id=node.node_id,
                document_title=saved.get("metadata", {}).get("document_title", titles.get(node.metadata.get("document_id"), "")),
                text=node.text, metadata=dict(saved.get("metadata", {})), rank=rank, score=1.0/rank)
            frozen_snips[node.node_id] = snippet
            dense.append(snippet)

        def body_bytes(snippets):
            system, prompt, _ = s8d.evidence_prompt(module, question, snippets)
            return s8d.locked_request_body_bytes(limit, system, prompt)

        # All v19 arms are reconstructed from their immutable node-ID ordering.
        variant_ids = trace["variants"]
        original_sets = {}
        for trace_name, stage8f_name in (("A_dense", "A"), ("BU_bounded_union", "B"),
                ("Completion", "C"), ("BU_plus_Completion", "D")):
            snippets = []
            for rank, node_id in enumerate(variant_ids[trace_name]["node_ids"], 1):
                snippet = frozen_snips.get(node_id)
                if snippet is None:
                    if node_id in span_records:
                        record = span_records[node_id]
                        if (record.get("actual_pdf_sha256") != record.get("source_sha256")
                                or record.get("text_sha256") != sha_bytes(record["text"].encode("utf-8"))):
                            raise RuntimeError(f"Authenticated span hash mismatch {qid}/{node_id}")
                        pdf = ROOT / "data/papers" / f"{record['document_id']}.pdf"
                        if file_hash(pdf) != record["source_sha256"]:
                            raise RuntimeError(f"Authenticated source PDF mismatch {record['document_id']}")
                        snippet = s8dq.make_source_snippet(record,
                            title=titles.get(record["document_id"], record["document_id"]))
                    elif node_id in table_records:
                        record = table_records[node_id]
                        pdf = ROOT / "data/papers" / f"{record['document_id']}.pdf"
                        if file_hash(pdf) != record["source_sha256"] or record.get("actual_pdf_sha256") != record["source_sha256"]:
                            raise RuntimeError(f"Table source hash mismatch {node_id}")
                        snippet = s8dq.make_table_snippet(record,
                            title=titles.get(record["document_id"], record["document_id"]))
                    elif ":table" in node_id and (record := recover_table_record(
                            node_id, corpus, parsed_docs, table_records)) is not None:
                        pdf = ROOT / "data/papers" / f"{record['document_id']}.pdf"
                        if file_hash(pdf) != record["source_sha256"]:
                            raise RuntimeError(f"Recovered table PDF hash mismatch {node_id}")
                        snippet = s8dq.make_table_snippet(record,
                            title=titles.get(record["document_id"], record["document_id"]))
                    else:
                        # Some frozen v19 source snippets were generated from parsed PDF
                        # page boxes and are not KVault nodes. Recover only an exact
                        # canonical span ID from the existing parsed document and pinned PDF.
                        found = None
                        for doc_id in corpus.documents:
                            prefix = f"{doc_id}:pdf"
                            if node_id.startswith(prefix):
                                if doc_id not in extracted_spans_by_doc:
                                    document = parsed_docs.get(doc_id)
                                    pdf = ROOT / "data/papers" / f"{doc_id}.pdf"
                                    if document is None or not pdf.is_file():
                                        raise RuntimeError(f"Missing parsed source for frozen span {node_id}")
                                    extracted_spans_by_doc[doc_id] = {
                                        r["span_id"]: r for r in __import__("wattbot.retrieval.source_spans", fromlist=["_page_spans"])._page_spans(document, pdf)}
                                found = extracted_spans_by_doc[doc_id].get(node_id)
                                break
                        if found is None:
                            node = await store.get_node(node_id)
                            auth.match(SimpleNamespace(node=node))
                            snippet = ContextSnippet(node_id=node.node_id,
                                document_title=titles.get((node.metadata or {}).get("document_id", ""), ""),
                                text=node.text, metadata=dict(node.metadata or {}), rank=rank, score=0.0)
                        else:
                            snippet = s8dq.make_source_snippet(found,
                                title=titles.get(found["document_id"], found["document_id"]))
                    frozen_snips[node_id] = snippet
                snippets.append(snippet)
            original_sets[stage8f_name] = snippets
        baseline_ids = {s.node_id for s in original_sets["A"]}
        dense_base = original_sets["A"]
        d_set = original_sets["D"]
        d_extra = [s for s in d_set if s.node_id not in baseline_ids]
        effective_supplement_budget = min(SUPPLEMENT_BUDGET,
            max(0, limit.max_request_bytes - body_bytes(dense_base)))

        # Candidate continuation groups are exact, separately authenticated adjacent-page spans.
        atomic_relations, boundary_snippets = [], []
        for candidate in trace.get("completion_boundary_candidates", []):
            key = (candidate["left_span_id"], candidate["right_span_id"])
            pair = boundary_by_pair.get(key)
            if not pair or not pair.get("authenticated"):
                continue
            left, right = pair["left"], pair["right"]
            if (left.get("text_sha256") != sha_bytes(left["text"].encode("utf-8"))
                    or right.get("text_sha256") != sha_bytes(right["text"].encode("utf-8"))
                    or left.get("source_sha256") != pair.get("source_sha256")
                    or right.get("source_sha256") != pair.get("source_sha256")):
                raise RuntimeError(f"Boundary span identity mismatch {qid}/{key}")
            pdf = ROOT / "data/papers" / f"{pair['document_id']}.pdf"
            if file_hash(pdf) != pair["source_sha256"]:
                raise RuntimeError(f"Boundary PDF hash mismatch: {pair['document_id']}")
            pair_snips = [s8dq.make_source_snippet(left, title=titles.get(pair["document_id"], pair["document_id"])),
                          s8dq.make_source_snippet(right, title=titles.get(pair["document_id"], pair["document_id"]))]
            boundary_snippets.extend(pair_snips)
            atomic_relations.append({"group_id": f"boundary:{key[0]}+{key[1]}",
                "member_ids": [key[0], key[1]], "relation_type": pair["relation"],
                "structural_status": "VERIFIED_CONTINUATION_PAIR"})

        verified_tables = []
        table_candidate_status = []
        for candidate in trace.get("completion_table_candidates", []):
            for table_id in candidate.get("table_ids", []):
                record = recover_table_record(table_id, corpus, parsed_docs, table_records)
                if not record:
                    table_candidate_status.append({"table_id": table_id, "status": "UNKNOWN_RECORD"})
                    continue
                status = table_statuses.setdefault(table_id, table_structure_status(record))
                table_candidate_status.append({"table_id": table_id, "status": status})
                if status == "VERIFIED_STRUCTURED":
                    text = verified_table_text(record)
                    verified_tables.append(SimpleNamespace(node_id=table_id,
                        document_title=titles.get(record["document_id"], record["document_id"]),
                        text=text, metadata={"document_id": record["document_id"],
                            "page": record["physical_page"], "source_sha256": record["source_sha256"],
                            "source_span_id": table_id, "source_bbox": record["bbox"],
                            "attachment_type": "verified_table_cells",
                            "structure_status": "VERIFIED_STRUCTURED"}, rank=0, score=0.0))
                # A table can remain globally ambiguous while one complete row
                # has authenticated header/value geometry. Keep the row atomic;
                # never promote the entire table or emit a partial row.
                row_relations = verified_table_row_relations(record)
                relation_rows = [(f"{table_id}:row:r{relation['row']}",
                                  render_verified_table_row_relation(relation),
                                  relation["cells"], "VERIFIED_PARTIAL_ROW")
                                 for relation in row_relations]
                if not relation_rows:
                    visual_by_row = {}
                    for relation in verified_table_visual_subrows(record):
                        visual_by_row.setdefault(relation["detector_row"], []).append(relation)
                    for detector_row, subrows in visual_by_row.items():
                        relation_rows.append((f"{table_id}:subrowgroup:r{detector_row}",
                            render_verified_visual_subrow_group(subrows),
                            [cell for item in subrows for cell in item["cells"]],
                            "VERIFIED_VISUAL_SUBROW_GROUP"))
                for relation_id, relation_text, relation_cells, relation_status in relation_rows:
                    verified_tables.append(SimpleNamespace(node_id=relation_id,
                        document_title=titles.get(record["document_id"], record["document_id"]),
                        text=relation_text,
                        metadata={"document_id": record["document_id"],
                            "page": record["physical_page"],
                            "source_sha256": record["source_sha256"],
                            "source_span_id": relation_id,
                            "source_table_id": table_id,
                            "source_cell_boxes": [box for cell in relation_cells
                                for box in (cell.get("header_bbox"), cell.get("value_bbox_line", cell.get("value_bbox")))
                                if box is not None],
                            "attachment_type": ("verified_table_row_relation" if relation_status == "VERIFIED_PARTIAL_ROW"
                                else "verified_table_visual_subrow"),
                            "structure_status": relation_status,
                            "table_status": status}, rank=0, score=0.0))

        # P packing keeps the complete baseline and exact frozen v19 B/C/D contexts.
        contexts = {"A_P": dense_base, "B_P": original_sets["B"],
                    "C_P": original_sets["C"], "D_P": d_set}
        # E is D plus set-wise selected authenticated continuations within the existing supplement cap.
        select_candidates, dedupe_e_audit = dedupe_exact_authenticated_spans(d_extra + boundary_snippets)
        candidate_groups = build_evidence_groups(select_candidates, atomic_relations=atomic_relations)
        def flatten(groups): return [member for group in groups for member in group.members]
        selected_e, audit_e = select_groups(candidate_groups, question.question,
            strategy="setwise", snippets_for_groups=flatten,
            request_bytes=lambda items: body_bytes(dense_base + items), byte_budget=effective_supplement_budget)
        contexts["E_P"] = dense_base + flatten(selected_e)
        # F adds complete source-cell rows; the full table can remain ambiguous.
        f_candidates, dedupe_f_audit = dedupe_exact_authenticated_spans(d_extra + verified_tables)
        selected_f, audit_f = select_groups(build_evidence_groups(f_candidates), question.question,
            strategy="independent", snippets_for_groups=flatten,
            request_bytes=lambda items: body_bytes(dense_base + items), byte_budget=effective_supplement_budget)
        # P mode is an additive table ablation: retain D exactly and append a
        # verified table only if it fits. No D evidence is silently displaced.
        f_p = list(d_set)
        f_p_audit = []
        for table_snippet in verified_tables:
            proposal = f_p + [table_snippet]
            if body_bytes(proposal) <= min(limit.max_request_bytes,
                    body_bytes(dense_base) + effective_supplement_budget):
                f_p = proposal
                f_p_audit.append({"table_id": table_snippet.node_id, "decision": "included"})
            else:
                f_p_audit.append({"table_id": table_snippet.node_id, "decision": "omitted",
                                  "reason": "supplemental_budget"})
        contexts["F_P"] = f_p
        g_candidates, dedupe_g_audit = dedupe_exact_authenticated_spans(d_extra + boundary_snippets + verified_tables)
        all_g = build_evidence_groups(g_candidates,
            atomic_relations=atomic_relations)
        selected_g, audit_g = select_groups(all_g, question.question, strategy="setwise",
            snippets_for_groups=flatten, request_bytes=lambda items: body_bytes(dense_base + items),
            byte_budget=effective_supplement_budget)
        contexts["G_P"] = dense_base + flatten(selected_g)

        # Equal-budget optimization; A_native remains separately represented as exact frozen context.
        equal_budget = body_bytes(dense_base)
        contexts["A_O"] = _select_context(dense_base, [], question.question, "independent", body_bytes, equal_budget)
        contexts["B_O"] = _select_context(dense_base, [s for s in original_sets["B"] if s.node_id not in baseline_ids], question.question, "independent", body_bytes, equal_budget)
        contexts["C_O"] = _select_context(dense_base, [s for s in original_sets["C"] if s.node_id not in baseline_ids], question.question, "independent", body_bytes, equal_budget)
        contexts["D_O"] = _select_context(dense_base, d_extra, question.question, "independent", body_bytes, equal_budget)
        contexts["E_O"] = _select_context(dense_base, d_extra + boundary_snippets, question.question, "setwise", body_bytes, equal_budget, atomic_relations)
        contexts["F_O"] = _select_context(dense_base, f_candidates, question.question, "independent", body_bytes, equal_budget)
        contexts["G_O"] = _select_context(dense_base, g_candidates, question.question, "setwise", body_bytes, equal_budget, atomic_relations)
        contexts["A_native"] = dense_base

        for arm, snippets in contexts.items():
            system, prompt, context_text = s8d.evidence_prompt(module, question, snippets)
            request_bytes = body_bytes(snippets)
            if request_bytes > limit.max_request_bytes:
                raise RuntimeError(f"Context exceeds locked provider request size: {qid}/{arm}")
            if arm.endswith("_O") and request_bytes > equal_budget:
                raise RuntimeError(f"Equal-budget context exceeds A_native cap: {qid}/{arm}")
            baseline_unique = set(s.node_id for s in dense_base)
            selected_ids = set(s.node_id for s in snippets)
            question_rows.append({"question_id": qid, "question": question.question,
                "answer_unit": question.answer_unit, "arm": arm,
                "node_count": len(snippets), "unique_node_count": len(selected_ids),
                "baseline_visible_ids": len(baseline_unique),
                "baseline_retained_ids": len(baseline_unique & selected_ids),
                "baseline_displaced_ids": len(baseline_unique - selected_ids),
                "supplemental_ids": len(selected_ids - baseline_unique),
                "duplicate_exact_text_count": len(snippets)-len({sha_bytes(s.text.strip().encode("utf-8")) for s in snippets if s.text.strip()}),
                "request_bytes": request_bytes, "token_count": "UNAVAILABLE",
                "context_sha256": sha_bytes(context_text.encode("utf-8")),
                "prompt_sha256": sha_bytes((system+prompt).encode("utf-8")),
                "source_document_ids": json.dumps(sorted({(s.metadata or {}).get("document_id", "") for s in snippets if (s.metadata or {}).get("document_id")}), ensure_ascii=False),
                "selected_node_ids": json.dumps([s.node_id for s in snippets], ensure_ascii=False),
                "selected_member_provenance": json.dumps([{
                    "member_id": s.node_id,
                    "document_id": (s.metadata or {}).get("document_id"),
                    "physical_page": (s.metadata or {}).get("page"),
                    "pages": (s.metadata or {}).get("pages"),
                    "source_sha256": (s.metadata or {}).get("source_sha256"),
                    "source_span_id": (s.metadata or {}).get("source_span_id", s.node_id),
                    "source_position": (s.metadata or {}).get("source_position", (s.metadata or {}).get("position")),
                    "source_bbox": (s.metadata or {}).get("source_bbox", (s.metadata or {}).get("bbox")),
                    "source_origin": (s.metadata or {}).get("source_origin", "frozen_or_native_source"),
                    "structure_status": (s.metadata or {}).get("structure_status", "UNSTRUCTURED"),
                    "text_sha256": sha_bytes(s.text.encode("utf-8")),
                    "reading_order": i,
                } for i, s in enumerate(snippets)], ensure_ascii=False),
                "selection_audit": json.dumps({"E_P": audit_e, "F_P": f_p_audit, "G_P": audit_g} if arm.endswith("_P") else {}, ensure_ascii=False)})
            if arm in {"A_P", "D_P"}:
                original_name = "A_dense" if arm == "A_P" else "BU_plus_Completion"
                frozen_variant = variant_ids[original_name]
                if (question_rows[-1]["prompt_sha256"] != frozen_variant["prompt_sha256"]
                        or request_bytes != frozen_variant["request_bytes"]):
                    raise RuntimeError(f"Frozen arm replay differs from v19: {qid}/{arm}")
            if arm == "F_P" and not verified_tables and question_rows[-1]["prompt_sha256"] != variant_ids["BU_plus_Completion"]["prompt_sha256"]:
                raise RuntimeError(f"No-table F_P must reproduce D exactly: {qid}")

        # Record independent source-requirement status only from existing annotations; unannotated is UNKNOWN.
        run_trace.append({"question_id": qid, "question_sha256": sha_bytes(question.question.encode()),
            "frozen_planner_queries_sha256": sha_bytes(json.dumps(validation["queries"], ensure_ascii=False).encode()),
            "baseline_context_sha256": variant_ids["A_dense"]["context_sha256"],
            "v19_d_context_sha256": variant_ids["BU_plus_Completion"]["context_sha256"],
            "table_candidates": table_candidate_status,
            "selector_audits": {"E_P": audit_e, "F_P": f_p_audit, "G_P": audit_g,
                "F_O": audit_f, "supplemental_dedupe": {"E": dedupe_e_audit,
                    "F": dedupe_f_audit, "G": dedupe_g_audit}},
            "boundary_groups": [r["group_id"] for r in atomic_relations],
            "evidence_metrics": "UNKNOWN unless independently annotated requirement set exists"})

    if file_hash(INDEX / "native.db") != db_hash:
        raise RuntimeError("Canonical native index changed during Stage 8F replay")
    run_dir = OUT
    run_dir.mkdir(parents=True)
    with (run_dir / "OFFLINE_ABLATION_RESULTS.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(question_rows[0])); writer.writeheader(); writer.writerows(question_rows)
    with (run_dir / "EVIDENCE_GROUP_TRACE.jsonl").open("w", encoding="utf-8") as f:
        for row in run_trace: f.write(json.dumps(row, ensure_ascii=False, sort_keys=True)+"\n")
    write_json(run_dir / "TABLE_STRUCTURE_STATUS.json", {"status_counts": {
        status: sum(value == status for value in table_statuses.values()) for status in
        ("VERIFIED_STRUCTURED", "PARTIAL_STRUCTURE", "AMBIGUOUS_BINDING", "EXTRACTION_CONFLICT")},
        "table_records": len(table_records), "by_table_id": table_statuses})
    write_json(run_dir / "INDEPENDENT_BOUNDARY_CONTROL_VALIDATION.json", {
        "controls_from_frozen_stage8d_sidecar": len(independent_control_results),
        "results": independent_control_results,
        "interpretation": "Authentic adjacent source spans were preserved as atomic groups; no question-answer completeness was inferred."})
    write_json(run_dir / "RUN_RECEIPT.json", {"run_id": run_dir.name,
        "baseline_stage8d_run": "offline_run_20261121_v19",
        "stage8d_trace_sha256": file_hash(V19 / "RETRIEVAL_AND_CONTEXT_TRACE.jsonl"),
        "stage8d_tables_sha256": file_hash(V19 / "TABLE_CELL_SIDECAR.jsonl"),
        "stage8d_source_spans_sha256": file_hash(V19 / "AUTHENTIC_SOURCE_SPANS.jsonl"),
        "stage8d_boundary_pairs_sha256": file_hash(V19 / "CROSS_PAGE_ADJACENCY.jsonl"),
        "native_db_sha256": db_hash, "native_manifest_sha256": file_hash(INDEX / "manifest.json"),
        "stage8c_cohort_sha256": file_hash(cohort_path), "question_count": len(trace_records),
        "independent_24_question_cohort_sha256": file_hash(V19 / "PROPOSED_NATIVE_AB_COHORT.json"),
        "code_sha256": {"structure_aware.py": file_hash(ROOT / "src/wattbot/evidence/structure_aware.py"),
            "run_ablation.py": file_hash(Path(__file__).resolve()),
            "stage8d_hybrid.py": file_hash(ROOT / "src/wattbot/retrieval/dense_preserving.py")},
        "arms": ["A", "B", "C", "D", "E", "F", "G"], "packing_modes": ["P", "O"],
        "recorded_configs": sorted({r["arm"] for r in question_rows}),
        "provider_calls": 0, "answer_generations": 0, "proof_calls": 0,
        "labels_read": False, "candidate_profile_modified": False,
        "canonical_index_modified": False, "exact_native_answer_tokenizer": "unavailable; no model load",
        "elapsed_seconds": round(time.perf_counter()-total_started, 3),
        "prediction_accuracy": "NOT_MEASURED_NO_GENERATION"})
    store._executor.shutdown(wait=True)
    for name in ("_bm25", "_para_full_vectors", "_image_vectors", "_vectors", "_kv"):
        close = getattr(getattr(store, name, None), "close", None)
        if callable(close): close()
    shutil.rmtree(temp, ignore_errors=True)
    return len(question_rows)


def _select_context(baseline, candidates, question, strategy, body_bytes, budget, relations=()):
    groups = build_evidence_groups(list(baseline) + list(candidates), atomic_relations=relations)
    def flatten(gs): return [m for group in gs for m in group.members]
    chosen, _ = select_groups(groups, question, strategy=strategy,
        snippets_for_groups=flatten, request_bytes=lambda items: body_bytes(items),
        byte_budget=max(0, budget-body_bytes([])))
    return flatten(chosen)


if __name__ == "__main__":
    print(f"offline_context_records={asyncio.run(run())}")
