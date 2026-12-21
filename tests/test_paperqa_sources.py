"""Isolated lossless source-boundary tests; not live PaperQA accuracy tests."""
from dataclasses import replace
import json

import pytest

from wattbot.contracts import ContractError, EvidencePacket, SourceSpan
from wattbot.native.paperqa_sources import PaperQASource


def packet(text="|Model|Cost (zettaFLOPs)|\n|GPT-3|376.41 ± 53.77|\nEstimated 2024"):
    return EvidencePacket("paper:c:table", "paper", "paper:c:table", 7, "a" * 64,
                          text, [SourceSpan(0, len(text), text)],
                          bboxes=[[1, 2, 3, 4]], caption="Table 7", modality="table",
                          table={"header": ["Model", "Cost (zettaFLOPs)"]},
                          quantities=[{"token": "376.41", "nearby_units": "zettaFLOPs"}],
                          qualifiers=["estimated", "2024"], slots=["baseline-only"])


@pytest.mark.parametrize("text", [
    "376.41 ± 53.77 zettaFLOPs", "5.439 million liters", "4-bit, 2024, US only",
    "(0.18,3.1)", "[60,124] billion liters", "CO2e = 0.954pt",
    "pt = 1.58t(pc + pr + gpg)\n1000", "Table 1\n|GPU|W|\n|H100|700|",
])
def test_text_and_provenance_roundtrip(text):
    original = packet(text)
    source = PaperQASource.from_packet(original)
    restored = source.packet()
    assert restored.text == original.text
    assert restored.bboxes == original.bboxes
    assert restored.quantities == original.quantities
    assert restored.qualifiers == original.qualifiers
    assert restored.table == original.table
    assert restored.caption == original.caption
    assert restored.slots == []
    assert hash(source)


def test_source_quote_has_exact_offsets():
    source = PaperQASource.from_packet(packet())
    start = source.original_text.index("376.41")
    quote = source.quote(start, start + 6)
    assert quote["quote"] == "376.41"
    assert quote["doc_id"] == "paper" and quote["page"] == 7


@pytest.mark.parametrize("field,value", [("page", 0), ("source_sha256", "missing"),
                                        ("doc_id", ""), ("text", "")])
def test_invalid_provenance_rejected(field, value):
    with pytest.raises(ContractError):
        PaperQASource.from_packet(replace(packet(), **{field: value}))


def test_invented_span_rejected():
    original = packet()
    original.spans = [SourceSpan(0, 3, "999")]
    with pytest.raises(ContractError):
        PaperQASource.from_packet(original)


def test_corrupt_sidecar_rejected():
    source = PaperQASource.from_packet(packet())
    raw = json.loads(source.provenance_json)
    raw["text"] = "Invented evidence"
    with pytest.raises(ContractError):
        replace(source, provenance_json=json.dumps(raw)).packet()


def upstream_doc():
    from paperqa.types import Doc
    return Doc(docname="paper", dockey="paper", citation="Original paper citation")


def test_actual_upstream_text_roundtrip():
    pytest.importorskip("paperqa")
    from paperqa.types import Text
    source = PaperQASource.from_packet(packet())
    text = source.to_upstream(upstream_doc())
    assert hash(text)
    restored = Text.model_validate_json(text.model_dump_json())
    assert PaperQASource.from_upstream(restored) == source


def test_actual_upstream_stripped_context_keeps_original():
    pytest.importorskip("paperqa")
    from paperqa.types import Context
    source = PaperQASource.from_packet(packet())
    text = source.to_upstream(upstream_doc())
    context = Context(context="A synthetic summary, not original evidence", text=text, score=8)
    stripped = context.model_copy(update={"text": text.model_copy(update={"text": ""})})
    restored = Context.model_validate_json(stripped.model_dump_json())
    assert PaperQASource.from_upstream(restored.text) == source
    assert source.original_text != restored.context


def test_actual_upstream_citation_binding():
    # A serializer/citation unit test, not a generated answer or agent trace.
    pytest.importorskip("paperqa")
    from paperqa.types import Context, PQASession
    source = PaperQASource.from_packet(packet())
    context = Context(context=source.original_text, text=source.to_upstream(upstream_doc()), score=8)
    session = PQASession(question="Synthetic citation serialization check", contexts=[context],
                         raw_answer=f"376.41 zettaFLOPs ({context.id}).")
    session.populate_formatted_answers_and_bib_from_raw_answer()
    assert session.used_contexts == {context.id}
    assert source.name in session.answer
    assert "Original paper citation" in session.references


def test_actual_native_display_alias_preserves_immutable_source():
    pytest.importorskip('paperqa')
    source = PaperQASource.from_packet(packet())
    doc = upstream_doc().model_copy(update={'docname': 'papera'})
    text = source.to_upstream(upstream_doc()).model_copy(update={'name': 'papera:c:table', 'doc': doc})
    assert PaperQASource.from_upstream(text) == source
