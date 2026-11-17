"""Targeted offline PaperQA source-boundary audit; no inference or QA labels.

Checks exact preservation separately from original-PDF fidelity. A passing text
roundtrip cannot certify table geometry, equations or chart-derived numbers.
"""
from dataclasses import asdict
import json
from pathlib import Path
import re

from .common import digest, file_hash
from .contracts import ContractError
from .corpus import Corpus
from .paperqa_sources import PaperQASource, UPSTREAM_COMMIT
from .storage import save


def normalized(text):
    return re.sub(r"\s+", " ", text).casefold()


def check(root: Path, manifest: Path, output: Path):
    import pymupdf
    specification = json.loads(manifest.read_text(encoding="utf-8"))
    cases = specification["cases"]
    pages = {(c["doc_id"], c["page"]) for c in cases}
    if len(pages) != 12 or len(cases) != 24:
        raise ContractError("Fidelity manifest must contain 12 pages and 24 elements")
    corpus = Corpus.load(root)
    output.mkdir(parents=True, exist_ok=False)
    native, hashes = {}, {}
    for doc_id, page in sorted(pages):
        path = root / "data/papers" / (doc_id + ".pdf")
        sha = file_hash(path)
        if sha != corpus.documents[doc_id]["source_sha256"]:
            raise ContractError("Original PDF differs from parsing provenance")
        with pymupdf.open(path) as pdf:
            p = pdf[page - 1]
            native[doc_id, page] = p.get_text(sort=True)
            p.get_pixmap(dpi=100, alpha=False).save(output / f"{doc_id}-p{page}.png")
        hashes[doc_id] = sha
    rows = []
    for case in cases:
        available = corpus.pages[case["doc_id"], case["page"]]
        tokens = case["tokens"]
        # These targets are a PDF audit fixture, not a query-generation input.
        # Keep one existing source region; never concatenate unrelated passages
        # to manufacture an apparent source anchor.
        best = max(available, key=lambda c: sum(normalized(t) in normalized(c["text"]) for t in tokens))
        packet = corpus.packet(best["chunk_id"])
        source = PaperQASource.from_packet(packet)
        restored = source.packet()
        expected = asdict(packet)
        expected["slots"] = []
        preserved = asdict(restored) == expected
        quotes = [source.quote(s.start, s.end) for s in restored.spans if s.end > s.start]
        missing = [t for t in tokens if normalized(t) not in normalized(source.original_text)]
        native_missing = [t for t in tokens if normalized(t) not in normalized(native[case["doc_id"], case["page"]])]
        rows.append({**case, "source_id": source.name, "source_digest": source.source_digest,
                     "source_sha256": packet.source_sha256, "bboxes": packet.bboxes,
                     "contract_preserved": preserved, "original_quote_anchors": quotes,
                     "missing_parsed_tokens": missing, "missing_native_tokens": native_missing,
                     "token_fidelity_pass": not missing and not native_missing,
                     "structural_fidelity": "unresolved" if case.get("unresolved") else "not_certified",
                     "evidence_digest": digest(expected)})
    result = {"upstream_commit": UPSTREAM_COMMIT, "pages": len(pages), "elements": len(cases),
              "contract_pass": sum(r["contract_preserved"] for r in rows),
              "token_fidelity_pass": sum(r["token_fidelity_pass"] for r in rows),
              "known_structural_failures": sum(bool(r.get("unresolved")) for r in rows),
              "source_hashes": hashes, "manifest_sha256": file_hash(manifest),
              "paid_api_calls": 0, "qa_gold_access": False, "cases": rows,
              "limits": "Exact text/metadata retention is not a complete table/formula/chart fidelity certification. No PaperQA agent execution is implied."}
    save(output / "fidelity.json", result)
    return {k: v for k, v in result.items() if k != "cases"}
