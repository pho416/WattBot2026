import hashlib

import pytest

from wattbot.contracts import ContractError
from wattbot.stage10a_evidence_recovery import (
    AuthenticatedTextSpan,
    append_bounded_source_spans,
    authenticated_page_spans,
    ranked_source_neighbors,
)


def span(doc, page, text, *, span_id="s1"):
    return AuthenticatedTextSpan(
        span_id=span_id,
        document_id=doc,
        physical_page=page,
        source_sha256="a" * 64,
        text_sha256=hashlib.sha256(text.encode()).hexdigest(),
        text=text,
        bbox=(0.0, 0.0, 10.0, 10.0),
    )


def test_authenticated_extraction_rejects_manifest_or_span_hash_mismatch(tmp_path):
    source = tmp_path / "paper.pdf"
    source.write_bytes(b"authenticated source bytes")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    document = {"doc_id": "paper", "source_sha256": digest}

    def extract(_document, _path):
        return [{
            "actual_pdf_sha256": digest,
            "source_sha256": digest,
            "document_id": "paper",
            "physical_page": 2,
            "span_id": "paper:pdf2:box1",
            "text_sha256": "b" * 64,
            "text": "A source paragraph.",
            "bbox": [0, 0, 10, 10],
        }]

    rows = authenticated_page_spans(document, source, expected_sha256=digest,
                                    span_extractor=extract)
    assert rows[0].physical_page == 2
    assert rows[0].document_id == "paper"

    with pytest.raises(ContractError, match="source PDF"):
        authenticated_page_spans(document, source, expected_sha256="0" * 64,
                                 span_extractor=extract)

    def tampered(*_args):
        return [{**extract(None, None)[0], "actual_pdf_sha256": "0" * 64}]

    with pytest.raises(ContractError, match="Unauthenticated"):
        authenticated_page_spans(document, source, expected_sha256=digest,
                                 span_extractor=tampered)


def test_metric_gate_accepts_relevant_measure_and_rejects_unrelated_percent():
    question = ("Against a baseline that sends every query to the largest model, "
                "an energy-aware LLM router is reported to reduce energy consumption by what percentage?")
    prompt = "[ref_id=greenserv] energy-aware router largest baseline energy consumption context"
    relevant = span(
        "greenserv", 8,
        "Compared to static baselines, the router reduces energy consumption versus the largest baseline by 64%.")
    unrelated = span(
        "greenserv", 7,
        "There was a 14% reduction in total scheduled training slots during the experiment.",
        span_id="s2",
    )
    ranked = ranked_source_neighbors(question, prompt, ["greenserv"],
                                     [unrelated, relevant], required_unit="percent")
    assert [item.span_id for _, item in ranked] == ["s1"]


def test_gpu_count_operand_is_same_document_and_preserves_original_scope():
    question = "Given total GPU hours and the number of GPUs used, estimate wall-clock time in days for JetMoE-8B."
    prompt = "[ref_id=shen2024] JetMoE-8B total pre-training 30,000 H100 GPU hours"
    correct = span("shen2024", 6,
                   "We train JetMoE-8B on a cluster containing 12 nodes and 96 H100s.")
    unrelated = span("other", 2,
                     "JetMoE-8B used 128 H100s in a different experiment.", span_id="s2")
    ranked = ranked_source_neighbors(question, prompt, ["shen2024", "other"],
                                     [correct, unrelated], required_unit="days")
    assert [item.span_id for _, item in ranked] == ["s1"]
    assert "96 H100s" in ranked[0][1].text


def test_bounded_append_preserves_baseline_and_frozen_tail_and_is_deterministic():
    marker = "\n\nReturn STRICT JSON with the following keys, in this order:"
    prompt = "baseline evidence exact bytes" + marker + " answer schema"
    source = span("paper", 3, "The source reports energy consumption of 12 MWh.")

    def wire_size(value):
        return len(("{\"prompt\":" + __import__("json").dumps(value, ensure_ascii=False) + "}").encode())

    result, receipt = append_bounded_source_spans(
        prompt, [(1.0, source)], request_bytes=wire_size,
        max_request_bytes=1000, supplemental_byte_budget=500, max_spans=1)
    assert result.startswith("baseline evidence exact bytes")
    assert result.endswith(marker + " answer schema")
    assert "physical page 3" in result
    assert receipt["selected_spans"] == ["s1"]
    repeated, repeated_receipt = append_bounded_source_spans(
        prompt, [(1.0, source)], request_bytes=wire_size,
        max_request_bytes=1000, supplemental_byte_budget=500, max_spans=1)
    assert repeated == result
    assert repeated_receipt == receipt

    bounded, bounded_receipt = append_bounded_source_spans(
        prompt, [(1.0, source)], request_bytes=wire_size,
        max_request_bytes=wire_size(prompt) + 1,
        supplemental_byte_budget=500, max_spans=1)
    assert bounded == prompt
    assert bounded_receipt["selected_spans"] == []
    assert bounded_receipt["audit"][0]["reason"] == "absolute_request_limit"


def test_ambiguous_figure_ocr_is_not_promoted_without_original_text_geometry():
    question = "What range does the chart show for inter-token latency?"
    prompt = "[ref_id=chart] Figure 5 has x-axis ticks 0 2 4 and a bar, OCR text only"
    ocr_only = span("chart", 5, "Figure 5 0 2 4 seconds batch one", span_id="ocr")
    ranked = ranked_source_neighbors(question, prompt, ["chart"], [ocr_only],
                                     required_unit="seconds")
    assert ranked == []

