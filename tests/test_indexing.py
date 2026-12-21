import pytest
from wattbot.common import write_jsonl
from wattbot.corpus.indexing import build_index
from wattbot.retrieval.sparse import Retriever


def chunk(cid, doc, text, title="Paper"):
    return {"chunk_id": cid, "doc_id": doc, "ref_id": doc, "title": title,
            "section_path": ["Results"], "section": "Results", "page_number": 1, "text": text}


def test_index_roundtrip_vocab_metadata_and_exact_dedup(tmp_path):
    rows = [chunk("a1", "a", "water water cooling"), chunk("a2", "a", "water cooling"),
            chunk("b1", "b", "energy generation", "QuasarX benchmark")]
    source = tmp_path / "chunks.jsonl"
    write_jsonl(source, rows)
    path = tmp_path / "index"
    built = build_index(source, path)
    assert built["documents"] == 2
    assert build_index(source, path)["cached"]
    r = Retriever(path)
    assert r.search("QuasarX")[0]["doc_id"] == "b"  # Title-only match, not query-local token ID 0
    assert len(r.search("water")) == 1
    assert len(r.search("water", deduplicate=False)) == 2
    assert r.search("xyzzynotinvocab") == []
    assert r.search("the and") == []
    assert r.search("Results", top_k=100) == r.search("Results", top_k=100)
    with pytest.raises(ValueError):
        build_index(source, path, k1=2)


def test_duplicate_chunk_ids_rejected(tmp_path):
    source = tmp_path / "chunks.jsonl"
    write_jsonl(source, [chunk("a", "a", "water"), chunk("a", "b", "energy")])
    with pytest.raises(ValueError, match="Duplicate"):
        build_index(source, tmp_path / "index")

