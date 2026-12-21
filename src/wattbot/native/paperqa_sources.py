"""Lossless WattBot sources for PaperQA's public Docs.aadd_texts contract.

This module does not implement a replacement planner, retriever or summarizer.
The original extraction and its fidelity limitations travel with each Text.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import re
from typing import Any

from wattbot.common import digest
from wattbot.contracts import ContractError, EvidencePacket

UPSTREAM_COMMIT = "c692d0dfeac4a0296599f7fe21a253a58b7ac12a"


@dataclass(frozen=True)
class PaperQASource:
    """Immutable original text plus canonical, hashable provenance sidecar."""

    name: str
    doc_id: str
    page: int
    original_text: str
    provenance_json: str
    source_digest: str

    @classmethod
    def from_packet(cls, packet: EvidencePacket) -> "PaperQASource":
        if (not packet.id or not packet.doc_id or packet.page < 1
                or not re.fullmatch(r"[0-9a-f]{64}", packet.source_sha256)
                or not isinstance(packet.text, str) or not packet.text.strip()):
            raise ContractError("PaperQA ingestion requires a real source ID/page/hash/text")
        for span in packet.spans:
            if (not 0 <= span.start <= span.end <= len(packet.text)
                    or packet.text[span.start:span.end] != span.text):
                raise ContractError("PaperQA source span does not match original text")
        raw = asdict(packet)
        # Runtime slot reservations belong to baseline planning, not to corpus
        # evidence. They must never become PaperQA query hints.
        raw["slots"] = []
        sidecar = json.dumps(raw, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return cls(packet.id, packet.doc_id, packet.page, packet.text, sidecar, digest(raw))

    def packet(self) -> EvidencePacket:
        from wattbot.contracts import SourceSpan
        raw = json.loads(self.provenance_json)
        if (digest(raw) != self.source_digest or raw["id"] != self.name
                or raw["doc_id"] != self.doc_id or raw["page"] != self.page
                or raw["text"] != self.original_text):
            raise ContractError("PaperQA source provenance changed")
        raw["spans"] = [SourceSpan(**s) for s in raw["spans"]]
        return EvidencePacket(**raw)

    def quote(self, start: int, end: int) -> dict[str, Any]:
        if not 0 <= start < end <= len(self.original_text):
            raise ContractError("Quote outside source text")
        packet = self.packet()
        return {"source_id": self.name, "doc_id": self.doc_id, "page": self.page,
                "source_sha256": packet.source_sha256, "start": start, "end": end,
                "quote": self.original_text[start:end]}

    def to_upstream(self, doc):
        """Construct the actual pinned PaperQA Text, preserving hashable extras.

        Text.__hash__ rejects list/dict extras. A canonical JSON string preserves
        bboxes, spans, quantities, table headers, qualifiers and caption links
        without flattening or losing their original types in the sidecar.
        """
        from paperqa.types import Text
        self.packet()  # reject corruption before passing evidence upstream
        if doc.dockey != self.doc_id or doc.docname != self.doc_id:
            raise ContractError("PaperQA document identity differs from WattBot source")
        return Text(text=self.original_text, name=self.name, doc=doc,
                    wattbot_provenance=self.provenance_json,
                    wattbot_source_digest=self.source_digest,
                    wattbot_page=self.page)

    @classmethod
    def from_upstream(cls, text):
        """Recover original evidence even when Context.text.text was stripped.

        PaperQA summaries and raw quotations are distinct objects. A generated
        summary is never promoted to an original PDF span.
        """
        raw = json.loads(text.wattbot_provenance)
        # Docs.aadd_texts may rename a repeated document's DISPLAY name (e.g.
        # xia2024 -> xia2024a). Its immutable dockey and provenance stay original.
        # Native citation IDs remain native; original evidence IDs use the
        # authenticated sidecar rather than a mutable display label.
        original_name = raw["id"]
        alias_name = str(text.doc.docname) + original_name[len(raw["doc_id"]):]
        if text.name not in {original_name, alias_name}:
            raise ContractError("PaperQA Text display name is not a native document alias")
        result = cls(original_name, raw["doc_id"], raw["page"], raw["text"],
                     text.wattbot_provenance, text.wattbot_source_digest)
        result.packet()
        if (text.doc.dockey != result.doc_id or text.wattbot_page != result.page
                or text.text not in ("", result.original_text)):
            raise ContractError("PaperQA Text identity/content changed")
        return result


def corpus_sources(corpus) -> dict[str, list[PaperQASource]]:
    """Ingest every original chunk, without a question or any evaluation labels."""
    result = {doc_id: [] for doc_id in corpus.documents}
    for chunk in corpus.chunks:
        source = PaperQASource.from_packet(corpus.packet(chunk["chunk_id"]))
        result[source.doc_id].append(source)
    if any(not records for records in result.values()):
        raise ContractError("A corpus document has no PaperQA source evidence")
    return result
