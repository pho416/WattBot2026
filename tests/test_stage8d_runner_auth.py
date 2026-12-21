from types import SimpleNamespace

import pytest

from wattbot.native.offline_replay import SourceAuthenticator
from wattbot.common import file_hash


def match(doc_id="paper", source_hash=None, text="source sentence", page=2):
    return SimpleNamespace(node=SimpleNamespace(node_id="paper:sec1:p1:s1", text=text,
        metadata={"document_id": doc_id, "source_sha256": source_hash, "page": page}))


def test_missing_redundant_hash_is_derived_from_manifest_and_pdf(tmp_path):
    pdf = tmp_path / "data" / "papers" / "paper.pdf"
    pdf.parent.mkdir(parents=True)
    pdf.write_bytes(b"authenticated fixture pdf bytes")
    digest = file_hash(pdf)
    auth = SourceAuthenticator(SimpleNamespace(documents={"paper": {"source_sha256": digest}}), tmp_path)
    auth.match(match())
    assert auth.audit[0]["authenticated"] is True
    assert auth.audit[0]["source_hash_origin"] == "manifest_plus_actual_pdf"
    assert auth.audit[0]["actual_pdf_sha256"] == digest


def test_existing_hash_must_match_pinned_and_actual_pdf(tmp_path):
    pdf = tmp_path / "data" / "papers" / "paper.pdf"
    pdf.parent.mkdir(parents=True)
    pdf.write_bytes(b"pdf bytes")
    digest = file_hash(pdf)
    auth = SourceAuthenticator(SimpleNamespace(documents={"paper": {"source_sha256": digest}}), tmp_path)
    auth.match(match(source_hash=digest))
    with pytest.raises(RuntimeError, match="conflicts"):
        auth.match(match(source_hash="0" * 64))


def test_missing_or_ambiguous_identity_and_empty_text_fail_closed(tmp_path):
    pdf = tmp_path / "data" / "papers" / "paper.pdf"
    pdf.parent.mkdir(parents=True)
    pdf.write_bytes(b"pdf bytes")
    digest = file_hash(pdf)
    auth = SourceAuthenticator(SimpleNamespace(documents={"paper": {"source_sha256": digest}}), tmp_path)
    with pytest.raises(RuntimeError, match="exact document identity"):
        auth.match(match(doc_id="unknown"))
    with pytest.raises(RuntimeError, match="empty"):
        auth.match(match(text="  "))
