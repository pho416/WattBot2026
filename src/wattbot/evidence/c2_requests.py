"""Opt-in BD+C2 native challenger: Stage 8F/9 BD request + Stage 10A C2 recovery.

Not imported by the production/submission path. Builds request bodies only; it
never calls a provider, mutates a budget, or reads labels. Paid dispatch stays
disabled (``dispatch_bd_c2_native``) until a separate campaign authorization.

Byte/hash conventions (all three are reported; none is substituted for another):

* ``ledger_request_sha256`` -- ``wattbot.common.digest`` (sorted keys, UTF-8),
  the hash recorded for physical requests in budget ledgers.
* ``stage10a_request_sha256`` -- SHA-256 of ``json.dumps(body, ensure_ascii=False)``,
  the Stage 10A C2 snapshot convention.
* ``wire_bytes`` -- ``json.dumps(body).encode()`` exactly as ``llm_io.request_json``
  POSTs it (ASCII-escaped). This is what the 256,000-byte ceiling is enforced on.

Stage 10A's own ``recovered_request_bytes`` column is an *accounting* metric:
recorded live baseline wire bytes plus the UTF-8 escaped insertion increment.
It equals true wire bytes only for ASCII insertions; frozen replay reproduces it
via ``stage10a_calibrated_request_bytes`` and still enforces the true wire limit.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
from typing import Callable, Iterable, Mapping, Sequence

from wattbot.common import digest, file_hash
from wattbot.contracts import ContractError
from wattbot.evidence.same_document_recovery import AuthenticatedTextSpan, append_bounded_source_spans, authenticated_page_spans, ranked_source_neighbors, relevant_source_documents

ARM = "BD_C2"
ARMS = ("A_native", "BD", "BF", ARM)  # BD_C2 is opt-in; existing arms unchanged.
MAX_REQUEST_BYTES = 256_000
SUPPLEMENTAL_BYTES = 10_000
MAX_SOURCE_SPANS = 2
ANSWER_CONTRACT_MARKER = "\n\nReturn STRICT JSON with the following keys, in this order:"
SYSTEM_CONTRACT_PREFIX = "\n\nTask serialization contract: "
REF_ID = re.compile(r"\[ref_id=([A-Za-z0-9_-]+)\]")
PAGE_NODE = re.compile(r"^(.+?):[^:]+:p(\d+)(?::|$)")
QUESTION_RE = re.compile(r"(?s)\nQuestion:\s*(.*?)\n\nContext:")
UNIT_RE = re.compile(r'"answer_unit"\s*:\s*"([^"]+)"')
PAID_DISPATCH_ENABLED = False


def hash_bytes(body: dict) -> bytes:
    """Stage 10A request-hash serialization."""
    return json.dumps(body, ensure_ascii=False).encode("utf-8")


def wire_bytes(body: dict) -> bytes:
    """Exact HTTP body bytes produced by ``wattbot.generation.llm_io.request_json``."""
    return json.dumps(body).encode("utf-8")


def request_bytes(body: dict) -> int:
    """Fail-closed full-request size: never smaller than the transport body."""
    return max(len(hash_bytes(body)), len(wire_bytes(body)))


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def request_identity(body: dict) -> dict:
    return {"ledger_request_sha256": digest(body),
            "stage10a_request_sha256": _sha(hash_bytes(body)),
            "wire_sha256": _sha(wire_bytes(body)),
            "utf8_bytes": len(hash_bytes(body)),
            "wire_bytes": len(wire_bytes(body))}


def first_serialized_difference(expected: bytes, actual: bytes) -> dict:
    limit = min(len(expected), len(actual))
    index = next((i for i in range(limit) if expected[i] != actual[i]), None)
    if index is None and len(expected) == len(actual):
        return {"offset": None, "detail": "identical"}
    index = limit if index is None else index
    return {"offset": index, "expected_length": len(expected), "actual_length": len(actual),
            "expected_slice": expected[max(0, index - 32):index + 32].decode("utf-8", "replace"),
            "actual_slice": actual[max(0, index - 32):index + 32].decode("utf-8", "replace")}


def question_from_prompt(prompt: str) -> str:
    found = QUESTION_RE.findall(prompt)
    if len(found) != 1 or not found[0].strip():
        raise ContractError("Native BD prompt lacks a unique question/context boundary")
    return found[0].strip()


def validate_native_bd_body(body: dict, *, task_contract: str | None = None,
                            max_request_bytes: int = MAX_REQUEST_BYTES) -> None:
    """Fail closed unless ``body`` is a valid, in-limit Stage 9 native request."""
    messages = body.get("messages") if isinstance(body, dict) else None
    if (not isinstance(messages, list) or [m.get("role") for m in messages] != ["system", "user"]
            or not all(isinstance(m.get("content"), str) for m in messages)):
        raise ContractError("Expected a two-message (system, user) native BD request")
    system, user = messages[0]["content"], messages[1]["content"]
    if system.count(SYSTEM_CONTRACT_PREFIX) != 1:
        raise ContractError("Native system prompt lacks the single Stage 9 answer contract")
    if task_contract is not None and not system.endswith(SYSTEM_CONTRACT_PREFIX + task_contract):
        raise ContractError("Native system prompt carries a different Stage 9 answer contract")
    if user.count(ANSWER_CONTRACT_MARKER) != 1:
        raise ContractError("Native user prompt lacks the single answer-format tail")
    question_from_prompt(user)
    if request_bytes(body) > max_request_bytes:
        raise ContractError("Native BD request already exceeds the hard byte limit")


def stage10a_calibrated_request_bytes(original_prompt: str, recorded_wire_bytes: int) -> Callable[[str], int]:
    """Stage 10A accounting: recorded live baseline + UTF-8 escaped insertion."""
    if original_prompt.count(ANSWER_CONTRACT_MARKER) != 1:
        raise ContractError("Cannot locate the single frozen native answer-contract tail")
    head, tail = original_prompt.split(ANSWER_CONTRACT_MARKER, 1)
    stable_tail = ANSWER_CONTRACT_MARKER + tail

    def size(candidate_prompt: str) -> int:
        if not candidate_prompt.startswith(head) or not candidate_prompt.endswith(stable_tail):
            raise ContractError("Recovery changed frozen user content outside the insertion point")
        inserted = candidate_prompt[len(head):len(candidate_prompt) - len(stable_tail)]
        if inserted and not inserted.startswith("\n\n"):
            raise ContractError("Unexpected Stage 10A evidence insertion prefix")
        return recorded_wire_bytes + (len(json.dumps(inserted, ensure_ascii=False).encode("utf-8")) - 2
                                      if inserted else 0)
    return size


def _authenticate_and_dedupe(ranked_spans, visible_docs, pdf_paths):
    pdf_hashes: dict[str, str] = {}
    seen_ids, seen_text, unique = set(), set(), []
    for score, span in ranked_spans:
        if span.document_id not in visible_docs:
            raise ContractError("C2 source is not a document cited in the BD prompt")
        if (type(span.physical_page) is not int or span.physical_page < 1 or not span.text.strip()
                or not span.span_id.strip() or len(span.bbox) != 4):
            raise ContractError("C2 source span has invalid provenance")
        if _sha(span.text.encode("utf-8")) != span.text_sha256:
            raise ContractError("C2 original source text hash mismatch")
        path = pdf_paths.get(span.document_id)
        if path is None:
            raise ContractError("No authenticated PDF path for C2 source")
        if span.document_id not in pdf_hashes:
            pdf_hashes[span.document_id] = file_hash(Path(path))
        if pdf_hashes[span.document_id] != span.source_sha256:
            raise ContractError("C2 source PDF hash mismatch")
        folded = re.sub(r"\s+", " ", span.text).strip().casefold()
        if (span.document_id, span.span_id) in seen_ids or folded in seen_text:
            continue
        seen_ids.add((span.document_id, span.span_id))
        seen_text.add(folded)
        unique.append((score, span))
    return unique, pdf_hashes


def build_bd_c2_native_request(
    bd_body: dict,
    ranked_spans: Sequence[tuple[float, AuthenticatedTextSpan]],
    *,
    pdf_paths: Mapping[str, Path],
    titles: Mapping[str, str] | None = None,
    task_contract: str | None = None,
    max_request_bytes: int = MAX_REQUEST_BYTES,
    supplemental_byte_budget: int = SUPPLEMENTAL_BYTES,
    max_spans: int = MAX_SOURCE_SPANS,
    accounting: Callable[[str], int] | None = None,
) -> tuple[dict, dict]:
    """Insert authenticated C2 spans into a complete BD body; return (body, receipt).

    Only the user prompt's evidence insertion point changes. ``accounting``
    defaults to the full serialized request size (``request_bytes``); frozen
    replay passes the Stage 10A calibrated function. The true wire size is
    always re-checked against ``max_request_bytes``.
    """
    if max_request_bytes <= 0 or supplemental_byte_budget < 0 or max_spans < 0:
        raise ContractError("Invalid native C2 request budget")
    validate_native_bd_body(bd_body, task_contract=task_contract, max_request_bytes=max_request_bytes)
    original = deepcopy(bd_body)
    prompt = original["messages"][1]["content"]
    unique, pdf_hashes = _authenticate_and_dedupe(ranked_spans, set(REF_ID.findall(prompt)), pdf_paths)

    def full_request_bytes(candidate_prompt: str) -> int:
        trial = deepcopy(original)
        trial["messages"][1]["content"] = candidate_prompt
        return request_bytes(trial)

    recovered_prompt, packing = append_bounded_source_spans(
        prompt, unique, request_bytes=accounting or full_request_bytes,
        max_request_bytes=max_request_bytes, supplemental_byte_budget=supplemental_byte_budget,
        max_spans=max_spans, titles=dict(titles or {}))
    result = deepcopy(original)
    result["messages"][1]["content"] = recovered_prompt

    head, tail = prompt.split(ANSWER_CONTRACT_MARKER, 1)
    if recovered_prompt != prompt and (not recovered_prompt.startswith(head + "\n\n")
                                       or not recovered_prompt.endswith(ANSWER_CONTRACT_MARKER + tail)):
        raise ContractError("C2 modified BD evidence or the native answer-format tail")
    if result["messages"][0] != original["messages"][0] or any(
            result[k] != original[k] for k in original if k != "messages") or set(result) != set(original):
        raise ContractError("C2 modified native system prompt or request metadata")
    if request_bytes(result) > max_request_bytes:
        raise ContractError("BD_C2 native request exceeds hard byte limit")
    selected = {s.span_id: s for _, s in unique if s.span_id in packing["selected_spans"]}
    baseline, recovered = request_identity(original), request_identity(result)
    receipt = {
        "schema": "wattbot-native-bd-c2-opt-in-v2",
        "arm": ARM,
        "baseline": baseline,
        "recovered": recovered,
        "accounting_bytes": {"baseline": packing["baseline_request_bytes"],
                             "recovered": packing["final_request_bytes"],
                             "method": "full_serialized_request" if accounting is None
                             else "stage10a_calibrated"},
        "wire_growth_bytes": recovered["wire_bytes"] - baseline["wire_bytes"],
        "system_sha256": _sha(original["messages"][0]["content"].encode("utf-8")),
        "baseline_user_sha256": _sha(prompt.encode("utf-8")),
        "recovered_user_sha256": _sha(recovered_prompt.encode("utf-8")),
        "selected_source_spans": [
            {"document_id": selected[x].document_id, "physical_page": selected[x].physical_page,
             "source_span_id": x, "source_sha256": selected[x].source_sha256,
             "text_sha256": selected[x].text_sha256} for x in packing["selected_spans"]],
        "source_pdf_sha256": pdf_hashes,
        "baseline_evidence_preserved": recovered_prompt.startswith(head),
        "answer_contract_preserved": recovered_prompt.endswith(ANSWER_CONTRACT_MARKER + tail),
        "native_metadata_preserved": True,
        "limits": {"max_request_bytes": max_request_bytes,
                   "supplemental_byte_budget": supplemental_byte_budget, "max_spans": max_spans},
        "provider_calls": 0,
        "labels_read": 0,
        "packing": packing,
    }
    return result, receipt


def visible_pages_from_node_ids(node_ids: Iterable[str]) -> dict[str, set[int]]:
    pages: dict[str, set[int]] = {}
    for node_id in node_ids:
        match = PAGE_NODE.match(str(node_id))
        if match:
            pages.setdefault(match.group(1), set()).add(int(match.group(2)))
    return pages


def operand_completion_documents(question: str, prompt: str, visible_docs: Iterable[str]) -> set[str]:
    """Stage 10A same-document operand completion (GPU-count questions only)."""
    entities = {x.casefold() for x in re.findall(r"\b[A-Z][A-Za-z0-9]+(?:-[A-Za-z0-9]+)+\b", question)}
    if not entities or not re.search(r"(?i)\b(?:number of (?:the )?GPUs|how many GPUs|count of GPUs)\b", question):
        return set()
    blocks: dict[str, str] = {}
    for match in re.finditer(r"\[ref_id=([a-zA-Z0-9_-]+)\](.*?)(?=\n---|\Z)", prompt, re.S):
        blocks[match.group(1)] = blocks.get(match.group(1), "") + " " + match.group(2)
    return {doc for doc in visible_docs if any(e in blocks.get(doc, "").casefold() for e in entities)}


def load_authenticated_corpus(root: Path, document_ids: Iterable[str] | None = None):
    selected = set(document_ids) if document_ids is not None else None
    manifest = json.loads((root / "data/processed/parse_manifest.json").read_text(encoding="utf-8-sig"))
    sources = {d["doc_id"]: d for d in manifest["documents"] if selected is None or d["doc_id"] in selected}
    parsed: dict[str, dict] = {}
    with (root / "data/processed/parsed_documents.jsonl").open(encoding="utf-8-sig") as handle:
        for line in handle:
            item = json.loads(line)
            if selected is None or item.get("doc_id") in selected:
                parsed[item["doc_id"]] = item
    return parsed, sources


def collect_ranked_c2_spans(question: str, prompt: str, *, root: Path, parsed: Mapping[str, dict],
                            sources: Mapping[str, dict], node_ids: Iterable[str] = (),
                            span_cache: dict | None = None):
    """Stage 10A candidate generation over the real BD prompt and authenticated PDFs."""
    unit = UNIT_RE.search(prompt)
    required_unit = unit.group(1) if unit else None
    visible_docs = sorted(set(REF_ID.findall(prompt)) & set(parsed))
    if not visible_docs:
        raise ContractError("No authenticated source documents in native BD prompt")
    scan_docs = relevant_source_documents(question, prompt, visible_docs, max_documents=4)
    visible_pages = visible_pages_from_node_ids(node_ids)
    operand_docs = operand_completion_documents(question, prompt, visible_docs)
    cache = span_cache if span_cache is not None else {}
    spans, pdf_paths, titles = [], {}, {}
    for doc_id in scan_docs:
        parsed_doc, source = parsed[doc_id], sources.get(doc_id)
        pdf = root / "data/papers" / f"{doc_id}.pdf"
        if (source is None or source.get("status") != "ok"
                or source.get("source_sha256") != parsed_doc.get("source_sha256") or not pdf.is_file()):
            raise ContractError(f"Parse manifest/source identity not verified: {doc_id}")
        if doc_id not in cache:
            cache[doc_id] = authenticated_page_spans(parsed_doc, pdf, expected_sha256=source["source_sha256"])
        allowed = set(visible_pages.get(doc_id, set()))
        if doc_id in operand_docs:
            allowed.update(s.physical_page for s in cache[doc_id])
        spans.extend(s for s in cache[doc_id] if s.physical_page in allowed)
        pdf_paths[doc_id] = pdf
    titles = {d: parsed[d].get("metadata", {}).get("title", d) for d in visible_docs}
    ranked = ranked_source_neighbors(question, prompt, visible_docs, spans, required_unit=required_unit)
    audit = {"visible_documents": visible_docs, "scanned_documents": scan_docs,
             "visible_source_pages": {d: sorted(p) for d, p in visible_pages.items() if d in scan_docs},
             "operand_completion_documents": sorted(operand_docs), "required_unit": required_unit,
             "eligible_candidate_count": len(ranked)}
    return ranked, pdf_paths, titles, audit


def prepare_bd_c2_native_request(bd_body: dict, *, root: Path, parsed: Mapping[str, dict],
                                 sources: Mapping[str, dict], node_ids: Iterable[str] = (),
                                 task_contract: str | None = None,
                                 recorded_wire_bytes: int | None = None,
                                 span_cache: dict | None = None) -> tuple[dict, dict]:
    """Real C2 on a complete BD body. ``recorded_wire_bytes`` selects frozen Stage 10A accounting."""
    validate_native_bd_body(bd_body, task_contract=task_contract)
    prompt = bd_body["messages"][1]["content"]
    question = question_from_prompt(prompt)
    ranked, pdf_paths, titles, audit = collect_ranked_c2_spans(
        question, prompt, root=root, parsed=parsed, sources=sources, node_ids=node_ids,
        span_cache=span_cache)
    accounting = (stage10a_calibrated_request_bytes(prompt, recorded_wire_bytes)
                  if recorded_wire_bytes is not None else None)
    body, receipt = build_bd_c2_native_request(bd_body, ranked, pdf_paths=pdf_paths, titles=titles,
                                               task_contract=task_contract, accounting=accounting)
    receipt["c2_selection"] = audit
    return body, receipt


def prepare_native_arm_request(arm: str, bd_body: dict, **c2_kwargs) -> tuple[dict, dict | None]:
    """Arm selector: ``BD`` returns the BD body untouched; ``BD_C2`` applies C2."""
    if arm == "BD":
        return bd_body, None
    if arm == ARM:
        return prepare_bd_c2_native_request(bd_body, **c2_kwargs)
    raise ContractError(f"Arm {arm!r} is not built by the BD_C2 challenger")


def dispatch_bd_c2_native(*_args, **_kwargs):
    """Paid BD_C2 inference is disabled.

    A future authorized campaign must send the prepared body through the
    existing Stage 9 ``BudgetAdapter.call`` / ``WaferLimit.request`` path (which
    is idempotent on these bodies); this module never opens a provider client.
    """
    raise ContractError("BD_C2 paid native dispatch is disabled until explicit campaign authorization")
