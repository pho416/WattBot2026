"""Rebuild BD_EVIDENCE_RECOVERY prompts from frozen native requests, offline."""
from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from wattbot.stage10a_evidence_recovery import (  # noqa: E402
    append_bounded_source_spans, authenticated_page_spans, ranked_source_neighbors,
    relevant_source_documents)

RUN = ROOT / "outputs/research/full_development_evaluation/paid_runs/option_c_6e7b8f003a29"
OUT = ROOT / "outputs/research/stage10a_evidence_fidelity"
REQUESTS = ROOT / "outputs/research/backbone_api_budget/allocations/canonical_option_c_6e7b8f003a29"
MAX_REQUEST_BYTES = 256_000
SUPPLEMENTAL_BYTES = 10_000
MAX_SPANS = 2


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def serialized(body: dict) -> bytes:
    return json.dumps(body, ensure_ascii=False).encode("utf-8")


def question_from_prompt(prompt: str) -> str:
    found = re.findall(r"(?s)\nQuestion:\s*(.*?)\n\nContext:", prompt)
    if len(found) != 1 or not found[0].strip():
        raise ValueError("Frozen BD prompt lacks a unique question/context boundary")
    return found[0].strip()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((ROOT / "data/processed/parse_manifest.json").read_text(encoding="utf-8-sig"))
    expected = {r["doc_id"]: r for r in manifest["documents"]}
    parsed = {}
    for line in (ROOT / "data/processed/parsed_documents.jsonl").open(encoding="utf-8-sig"):
        item = json.loads(line)
        parsed[item["doc_id"]] = item
    ledger = json.loads((RUN / "BUDGET_LEDGER.json").read_text(encoding="utf-8-sig"))
    bd_attempts = {a["question_id"]: a for a in ledger["physical_attempts"]
                   if a.get("candidate") == "option_c_6e7b8f003a29_BD" and a.get("status") == "completed"}
    if len(bd_attempts) != 24:
        raise ValueError(f"Expected 24 completed frozen BD attempts, found {len(bd_attempts)}")
    with (RUN / "REQUEST_SIZE_AUDIT_LIVE.csv").open(encoding="utf-8-sig", newline="") as f:
        request_sizes = {(r["question_id"], r["arm"]): int(r["request_bytes"])
                         for r in csv.DictReader(f)}
    live_contexts = json.loads((RUN / "PROMPT_AND_EVIDENCE_LIVE.jsonl").read_text(encoding="utf-8-sig"))["records"]
    live_bd = {r["question_id"]: r for r in live_contexts if r["arm"] == "BD"}

    cache = {}
    rows = []
    all_source_records = []
    for qid, attempt in sorted(bd_attempts.items()):
        started = time.perf_counter()
        request_path = REQUESTS / f"request-{int(attempt['number']):04d}.json"
        original_body = json.loads(request_path.read_text(encoding="utf-8-sig"))
        if (original_body.get("model") != "deepseek/deepseek-v4.1-flash-1017"
                or len(original_body.get("messages", [])) != 2
                or original_body["messages"][1].get("role") != "user"):
            raise ValueError(f"Frozen request contract mismatch: {qid}")
        prompt = original_body["messages"][1]["content"]
        question = question_from_prompt(prompt)
        unit_match = re.search(r'"answer_unit"\s*:\s*"([^"]+)"', prompt)
        required_unit = unit_match.group(1) if unit_match else None
        visible_docs = sorted(set(re.findall(r"\[ref_id=([a-zA-Z0-9_-]+)\]", prompt)) & set(parsed))
        if not visible_docs:
            raise ValueError(f"No authenticated source documents in frozen prompt: {qid}")
        scan_docs = relevant_source_documents(question, prompt, visible_docs, max_documents=4)
        visible_pages = {}
        for node_id in live_bd[qid].get("node_ids", []):
            page_match = re.match(r"^(.+?):[^:]+:p(\d+)(?::|$)", node_id)
            if page_match:
                visible_pages.setdefault(page_match.group(1), set()).add(int(page_match.group(2)))
        entity_terms = {x.casefold() for x in re.findall(r"\b[A-Z][A-Za-z0-9]+(?:-[A-Za-z0-9]+)+\b", question)}
        blocks = {}
        for match in re.finditer(r"\[ref_id=([a-zA-Z0-9_-]+)\](.*?)(?=\n---|\Z)", prompt, re.S):
            blocks.setdefault(match.group(1), "")
            blocks[match.group(1)] += " " + match.group(2)
        gpu_count_query = bool(re.search(r"(?i)\b(?:number of (?:the )?GPUs|how many GPUs|count of GPUs)\b", question))
        operand_docs = {doc for doc in visible_docs if gpu_count_query and entity_terms
                        and any(entity in blocks.get(doc, "").casefold() for entity in entity_terms)}
        spans = []
        for doc_id in scan_docs:
            parsed_doc = parsed[doc_id]
            source = expected.get(doc_id)
            pdf = ROOT / "data/papers" / f"{doc_id}.pdf"
            if (source is None or source.get("status") != "ok"
                    or source.get("source_sha256") != parsed_doc.get("source_sha256")
                    or not pdf.is_file()):
                raise ValueError(f"Parse manifest/source identity not verified: {doc_id}")
            if doc_id not in cache:
                cache[doc_id] = authenticated_page_spans(
                    parsed_doc, pdf, expected_sha256=source["source_sha256"])
                print(f"authenticated_source_document={doc_id} spans={len(cache[doc_id])}", flush=True)
            allowed_pages = set(visible_pages.get(doc_id, set()))
            if doc_id in operand_docs:
                allowed_pages.update(s.physical_page for s in cache[doc_id])
            spans.extend(s for s in cache[doc_id] if s.physical_page in allowed_pages)
        ranked = ranked_source_neighbors(question, prompt, visible_docs, spans,
                                         required_unit=required_unit)
        recorded_size = request_sizes[(qid, "BD")]
        original_serialized_size = len(serialized(original_body))
        marker = "\n\nReturn STRICT JSON with the following keys, in this order:"
        original_head, original_tail = prompt.split(marker, 1)
        stable_tail = marker + original_tail

        def request_size(candidate_prompt: str) -> int:
            if not candidate_prompt.startswith(original_head) or not candidate_prompt.endswith(stable_tail):
                raise ValueError("Recovery prompt changed frozen user content outside evidence insertion point")
            inserted = candidate_prompt[len(original_head):-len(stable_tail)]
            if inserted and not inserted.startswith("\n\n"):
                raise ValueError("Unexpected Stage10A evidence insertion prefix")
            escaped_increment = max(0, len(serialized(inserted)) - 2) if inserted else 0
            # JSON string escaping is additive for this insertion. Calibrate
            # against the authenticated archived request byte count.
            return recorded_size + escaped_increment

        recovered_prompt, packing = append_bounded_source_spans(
            prompt, ranked, request_bytes=request_size,
            max_request_bytes=MAX_REQUEST_BYTES,
            supplemental_byte_budget=SUPPLEMENTAL_BYTES,
            max_spans=MAX_SPANS,
            titles={d: parsed[d].get("metadata", {}).get("title", d) for d in visible_docs})
        body = dict(original_body)
        body["messages"] = [dict(x) for x in original_body["messages"]]
        body["messages"][1]["content"] = recovered_prompt
        packed_bytes = serialized(body)
        if request_size(recovered_prompt) != len(packed_bytes) - original_serialized_size + recorded_size:
            raise AssertionError("Serialized request delta is not deterministic")
        baseline_span_ids = {s.span_id for s in spans if re.sub(r"\s+", " ", s.text).strip().casefold()
                             in re.sub(r"\s+", " ", prompt).casefold()}
        selected_ids = packing["selected_spans"]
        selected = {s.span_id: s for _, s in ranked if s.span_id in selected_ids}
        for span_id in selected_ids:
            span = selected[span_id]
            if (span.document_id not in visible_docs or span.span_id in baseline_span_ids
                    or span.source_sha256 != expected[span.document_id]["source_sha256"]):
                raise AssertionError("Supplemental evidence provenance/dedup check failed")
        elapsed = time.perf_counter() - started
        row = {
            "question_id": qid,
            "baseline_request_sha256": sha_bytes(serialized(original_body)),
            "recovered_request_sha256": sha_bytes(packed_bytes),
            "baseline_user_sha256": sha_bytes(prompt.encode("utf-8")),
            "recovered_user_sha256": sha_bytes(recovered_prompt.encode("utf-8")),
            "baseline_request_bytes": recorded_size,
            "recovered_request_bytes": request_size(recovered_prompt),
            "request_growth_bytes": request_size(recovered_prompt) - recorded_size,
            "baseline_sources": json.dumps(visible_docs),
            "question_answer_unit_contract": required_unit or "UNKNOWN",
            "source_documents_scanned": json.dumps(scan_docs),
            "visible_source_pages": json.dumps({d: sorted(p) for d, p in visible_pages.items() if d in scan_docs}),
            "same_document_operand_completion_sources": json.dumps(sorted(operand_docs)),
            "recovered_span_ids": json.dumps(selected_ids),
            "recovered_source_pages": json.dumps([
                {"document_id": selected[x].document_id, "physical_page": selected[x].physical_page,
                 "source_span_id": x, "source_sha256": selected[x].source_sha256,
                 "text_sha256": selected[x].text_sha256} for x in selected_ids]),
            "baseline_evidence_preserved": True,
            "duplicate_exact_spans": 0,
            "supplemental_byte_budget": SUPPLEMENTAL_BYTES,
            "max_spans": MAX_SPANS,
            "request_limit_bytes": MAX_REQUEST_BYTES,
            "context_tokens": "UNKNOWN_NO_COMPATIBLE_LOCAL_TOKENIZER",
            "local_recovery_latency_seconds": f"{elapsed:.6f}",
            "eligible_candidate_count": len(ranked),
            "selection_diagnostics": json.dumps(packing, ensure_ascii=False),
            "recovered_user_prompt": recovered_prompt,
        }
        rows.append(row)
        print(f"completed_question={qid} candidates={len(ranked)} selected={len(selected_ids)} "
              f"bytes={recorded_size}->{request_size(recovered_prompt)} latency_s={elapsed:.3f}", flush=True)
        for _, span in ranked:
            all_source_records.append({"question_id": qid, "source_span_id": span.span_id,
                "document_id": span.document_id, "physical_page": span.physical_page,
                "source_sha256": span.source_sha256, "text_sha256": span.text_sha256,
                "selected": span.span_id in selected_ids, "original_text": span.text})

    fields = list(rows[0])
    with (OUT / "EVIDENCE_COVERAGE_COMPARISON.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)
    with (OUT / "PROMPT_SIZE_AND_LATENCY.csv").open("w", encoding="utf-8-sig", newline="") as f:
        subset = ["question_id", "baseline_request_bytes", "recovered_request_bytes", "request_growth_bytes",
                  "context_tokens", "local_recovery_latency_seconds", "eligible_candidate_count",
                  "recovered_span_ids", "baseline_evidence_preserved", "duplicate_exact_spans"]
        w = csv.DictWriter(f, fieldnames=subset); w.writeheader(); w.writerows([{k:r[k] for k in subset} for r in rows])
    with (OUT / "SOURCE_SPAN_CANDIDATES.jsonl").open("w", encoding="utf-8") as f:
        for row in all_source_records:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"STAGE10A_OFFLINE_BUILD_OK questions={len(rows)} source_docs_cached={len(cache)} "
          f"total_candidates={len(all_source_records)} selected={sum(len(json.loads(r['recovered_span_ids'])) for r in rows)}")
    print("baseline evidence preserved; provider_calls=0; labels_read=0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
