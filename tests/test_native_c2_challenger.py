"""Stage 11A BD_C2 challenger tests: no provider, budget, retrieval-index or label access."""
from copy import deepcopy
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import socket
import sys

import pytest

from wattbot.evidence import c2_requests as c2
from wattbot.contracts import ContractError
from wattbot.evidence.same_document_recovery import AuthenticatedTextSpan

ROOT = Path(__file__).resolve().parents[1]
MARKER = c2.ANSWER_CONTRACT_MARKER
CONTRACT = "answer_value is the substantive supported answer."
QUESTION = "What energy consumption in MWh did the Helios cluster training require?"


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def make_body(context="The Helios cluster was used for training.", unit="MWh"):
    user = (f"Answer the question.\nQuestion: {QUESTION}\n\nContext:\n---\n[ref_id=paper] {context}"
            f'\n\nAdditional info: {{"answer_unit": "{unit}"}}' + MARKER + "\n- answer_value (string)\n\nJSON Answer:")
    return {"model": "frozen-test-model", "temperature": 0, "max_tokens": 4096,
            "reasoning": {"enabled": False},
            "provider": {"only": ["wafer"], "max_price": {"request": "0"}},
            "messages": [{"role": "system", "content": "Use only context.\n\nTask serialization contract: " + CONTRACT},
                         {"role": "user", "content": user}]}


def make_span(pdf, text="Training on the Helios cluster required energy consumption of 12 MWh in total.",
              span_id="paper:pdf2:box1", doc="paper"):
    return AuthenticatedTextSpan(span_id=span_id, document_id=doc, physical_page=2,
                                 source_sha256=hashlib.sha256(pdf.read_bytes()).hexdigest(),
                                 text_sha256=sha(text), text=text, bbox=(1.0, 2.0, 3.0, 4.0))


@pytest.fixture
def pdf(tmp_path):
    path = tmp_path / "paper.pdf"
    path.write_bytes(b"frozen PDF content")
    return path


def build(body, spans, pdf, **kw):
    return c2.build_bd_c2_native_request(body, [(1.0, s) for s in spans], pdf_paths={"paper": pdf},
                                         titles={"paper": "Paper"}, task_contract=CONTRACT, **kw)


def test_bd_arm_is_untouched_when_c2_disabled(pdf):
    body = make_body()
    same, receipt = c2.prepare_native_arm_request("BD", body)
    assert same is body and receipt is None
    result, receipt = build(body, [], pdf)
    assert c2.hash_bytes(result) == c2.hash_bytes(body) and c2.wire_bytes(result) == c2.wire_bytes(body)
    assert receipt["baseline"] == receipt["recovered"] and receipt["selected_source_spans"] == []
    with pytest.raises(ContractError):
        c2.prepare_native_arm_request("BF", body)


def test_insertion_point_and_native_contract_preserved(pdf):
    body = make_body()
    original = deepcopy(body)
    result, receipt = build(body, [make_span(pdf)], pdf)
    assert body == original
    head, tail = body["messages"][1]["content"].split(MARKER, 1)
    new = result["messages"][1]["content"]
    assert new.startswith(head + "\n\n---\n[ref_id=paper] Paper; physical page 2; source span paper:pdf2:box1\n")
    assert new.endswith(MARKER + tail) and "12 MWh" in new
    assert result["messages"][0] == body["messages"][0]
    assert {k: v for k, v in result.items() if k != "messages"} == {k: v for k, v in body.items() if k != "messages"}
    assert receipt["baseline_evidence_preserved"] and receipt["answer_contract_preserved"]
    assert receipt["selected_source_spans"][0]["source_span_id"] == "paper:pdf2:box1"


@pytest.mark.parametrize("mutate, message", [
    (lambda b: b["messages"][0].update(content="no contract"), "Stage 9 answer contract"),
    (lambda b: b["messages"][0].update(content="x\n\nTask serialization contract: other"), "different Stage 9"),
    (lambda b: b["messages"][1].update(content=b["messages"][1]["content"] + MARKER), "single answer-format"),
    (lambda b: b["messages"][1].update(content=b["messages"][1]["content"].replace("\nQuestion:", "\nQ:")),
     "question/context"),
    (lambda b: b["messages"].append({"role": "user", "content": "extra"}), "two-message"),
])
def test_invalid_or_ambiguous_requests_fail_closed(pdf, mutate, message):
    body = make_body()
    mutate(body)
    with pytest.raises(ContractError, match=message):
        build(body, [make_span(pdf)], pdf)


def test_oversize_baseline_fails_closed(pdf):
    body = make_body()
    with pytest.raises(ContractError, match="already exceeds"):
        build(body, [], pdf, max_request_bytes=len(c2.wire_bytes(body)) - 1)


def test_source_authentication(pdf, tmp_path):
    body, span = make_body(), make_span(pdf)
    with pytest.raises(ContractError, match="text hash"):
        build(body, [replace(span, text_sha256="0" * 64)], pdf)
    with pytest.raises(ContractError, match="not a document"):
        build(body, [make_span(pdf, doc="other")], pdf)
    with pytest.raises(ContractError, match="No authenticated PDF"):
        c2.build_bd_c2_native_request(body, [(1.0, span)], pdf_paths={}, task_contract=CONTRACT)
    pdf.write_bytes(b"tampered")
    with pytest.raises(ContractError, match="PDF hash"):
        build(body, [span], pdf)


def test_full_request_byte_budget_counts_json_ascii_escaping(pdf):
    text = "Training on the Helios cluster required energy consumption of ≈ 12 MWh (𝜖 = 0.1)."
    body, span = make_body(), make_span(pdf, text=text)
    result, receipt = build(body, [span], pdf)
    # Accounting is the true transport body, which ASCII-escapes ≈ and 𝜖.
    assert receipt["accounting_bytes"]["recovered"] == len(c2.wire_bytes(result)) == receipt["recovered"]["wire_bytes"]
    assert receipt["recovered"]["wire_bytes"] > receipt["recovered"]["utf8_bytes"]
    growth = receipt["wire_growth_bytes"]
    fits, _ = build(body, [span], pdf, supplemental_byte_budget=growth)
    assert fits == result
    omitted, r2 = build(body, [span], pdf, supplemental_byte_budget=growth - 1)
    assert omitted == body and r2["packing"]["audit"][0]["reason"] == "supplemental_byte_budget"
    limit = len(c2.wire_bytes(result))
    assert build(body, [span], pdf, max_request_bytes=limit)[0] == result
    capped, r3 = build(body, [span], pdf, max_request_bytes=limit - 1)
    assert capped == body and r3["packing"]["audit"][0]["reason"] == "absolute_request_limit"


def test_stage10a_accounting_differs_from_wire_only_for_non_ascii(pdf):
    """Regression for the previous Stage 11A failure (q516): two distinct byte metrics."""
    body = make_body()
    recorded = len(c2.wire_bytes(body))
    accounting = c2.stage10a_calibrated_request_bytes(body["messages"][1]["content"], recorded)
    for text, equal in (("Helios cluster energy consumption was 12 MWh.", True),
                        ("Helios cluster energy consumption was ≈ 12 MWh.", False)):
        result, receipt = build(body, [make_span(pdf, text=text)], pdf, accounting=accounting)
        assert receipt["accounting_bytes"]["method"] == "stage10a_calibrated"
        assert (receipt["accounting_bytes"]["recovered"] == receipt["recovered"]["wire_bytes"]) is equal
        assert receipt["recovered"]["wire_bytes"] <= c2.MAX_REQUEST_BYTES


def test_duplicate_spans_suppressed_and_deterministic(pdf):
    body, span = make_body(), make_span(pdf)
    twin = make_span(pdf, text=span.text.replace(" ", "  "), span_id="paper:pdf2:box9")
    first = build(body, [span, span, twin], pdf)
    second = build(deepcopy(body), [span, span, twin], pdf)
    assert first == second
    assert c2.hash_bytes(first[0]) == c2.hash_bytes(second[0])
    assert [s["source_span_id"] for s in first[1]["selected_source_spans"]] == ["paper:pdf2:box1"]
    assert first[0]["messages"][1]["content"].count("12 MWh") == 1


def test_paid_dispatch_disabled(pdf):
    with pytest.raises(ContractError, match="disabled"):
        c2.dispatch_bd_c2_native(make_body())


def test_new_question_mode_with_mock_planner_and_authenticated_corpus(tmp_path):
    """Generic path: real ranking/packing on an arbitrary prompt, no historical IDs."""
    (tmp_path / "data/papers").mkdir(parents=True)
    (tmp_path / "data/processed").mkdir(parents=True)
    pdf = tmp_path / "data/papers/paper.pdf"
    pdf.write_bytes(b"authentic source")
    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
    parsed = {"paper": {"doc_id": "paper", "source_sha256": digest, "metadata": {"title": "Helios Paper"}}}
    sources = {"paper": {"doc_id": "paper", "status": "ok", "source_sha256": digest}}
    good = make_span(pdf)
    off_page = AuthenticatedTextSpan("paper:pdf9:box1", "paper", 9, digest, sha(good.text + " x"),
                                     good.text + " x", good.bbox)
    cache = {"paper": [good, off_page]}
    body = make_body()
    result, receipt = c2.prepare_bd_c2_native_request(
        body, root=tmp_path, parsed=parsed, sources=sources, node_ids=["paper:sec:p2:n1"],
        task_contract=CONTRACT, span_cache=cache)
    assert [s["source_span_id"] for s in receipt["selected_source_spans"]] == ["paper:pdf2:box1"]
    assert receipt["c2_selection"]["visible_source_pages"] == {"paper": [2]}
    assert "Helios Paper; physical page 2" in result["messages"][1]["content"]
    sources["paper"]["source_sha256"] = "0" * 64
    with pytest.raises(ContractError, match="source identity"):
        c2.prepare_bd_c2_native_request(body, root=tmp_path, parsed=parsed, sources=sources,
                                        node_ids=["paper:sec:p2:n1"], span_cache=cache)


FROZEN = ROOT / "outputs/research/stage10a_mechanism_selection/final_replay/c2_current/EVIDENCE_COVERAGE_COMPARISON.csv"


@pytest.mark.skipif(not FROZEN.is_file(), reason="authoritative Stage 10A snapshot not present")
def test_all_24_frozen_requests_match_stage10a_without_network(monkeypatch):
    attempts = []

    def blocked(*args, **kwargs):
        attempts.append(args)
        raise AssertionError("network/provider call during offline preparation")
    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)
    import wattbot.generation.llm_io as llm_io
    monkeypatch.setattr(llm_io, "request_json", blocked)
    sys.path.insert(0, str(ROOT / "repro/stage11a"))
    import prepare_frozen
    result = prepare_frozen.replay()
    assert result["mismatches"] == []
    assert len(result["records"]) == 24 and all(r["match"] for r in result["records"])
    assert result["changed_requests"] == result["snapshot_changed_requests"]
    assert all(r["recovered"]["wire_bytes"] <= c2.MAX_REQUEST_BYTES for r in result["records"])
    assert attempts == []
