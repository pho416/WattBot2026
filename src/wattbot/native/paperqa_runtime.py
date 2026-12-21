"""Source-native ingestion/search gate, deliberately not an inference substitute.

No planner, evidence scoring, answer generation, or scientific abstention is
implemented here. Passing this gate does not certify the upstream agent loop.
"""
from __future__ import annotations

import asyncio
from collections import Counter
import csv
import os
from pathlib import Path
import sys

from wattbot.common import file_hash
from wattbot.contracts import ContractError
from wattbot.corpus.store import Corpus
from wattbot.native.paperqa_sources import PaperQASource, UPSTREAM_COMMIT, corpus_sources
from wattbot.storage import save


def installed_source_check(reference: Path) -> dict:
    """Check installed implementation bytes against the inspected source pin."""
    import paperqa
    import paperqa_pypdf
    installed = {"paperqa": Path(paperqa.__file__).parent,
                 "paperqa_pypdf": Path(paperqa_pypdf.__file__).parent}
    sources = {"paperqa": reference / "src/paperqa",
               "paperqa_pypdf": reference / "packages/paper-qa-pypdf/src/paperqa_pypdf"}
    rows = []
    for package, directory in sources.items():
        for path in sorted(directory.rglob("*")):
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            relative = path.relative_to(directory)
            target = installed[package] / relative
            original = file_hash(path)
            match = target.is_file() and file_hash(target) == original
            rows.append({"file": f"{package}/{relative.as_posix()}",
                         "sha256": original, "installed_matches": match})
    if not rows or any(not r["installed_matches"] for r in rows):
        raise ContractError("Installed PaperQA source differs from pinned reference")
    # A local build label describes packaging, not a released PaperQA2 version.
    return {"build_version": paperqa.__version__, "files": rows,
            "upstream_commit": UPSTREAM_COMMIT}


async def _boundary(root: Path, output: Path, reference: Path) -> dict:
    from paperqa import Docs, Settings
    from paperqa.agents.search import SearchIndex, get_directory_index
    from paperqa.types import DocDetails

    source_check = installed_source_check(reference)
    corpus = Corpus.load(root)
    sources = corpus_sources(corpus)
    with (root / "data/raw/metadata.csv").open(encoding="utf-8-sig", newline="") as f:
        metadata = {row["id"]: row for row in csv.DictReader(f)}
    # This is an explicitly offline ingestion setting: no embeddings yet.
    # Dense/MMR retrieval and evidence summaries remain unexecuted, not replaced.
    settings = Settings(parsing={"defer_embedding": True}, agent={
        "rebuild_index": False, "index": {
            "name": "wattbot-source-boundary", "paper_directory": str(root / "data/papers"),
            "index_directory": str(output / "tantivy"), "sync_with_paper_directory": False}})
    # build=False loads a PREPARED index and correctly refuses an empty one.
    # Prepare it using the real public SearchIndex ingestion contract first.
    index = SearchIndex(fields=[*SearchIndex.REQUIRED_FIELDS, "title", "year"],
                        index_name=settings.agent.index.name,
                        index_directory=settings.agent.index.index_directory)
    source_count = 0
    for doc_id, records in sources.items():
        row = metadata[doc_id]
        if not row.get("citation") or not row.get("title"):
            raise ContractError(f"Missing original bibliographic metadata: {doc_id}")
        doc = DocDetails(docname=doc_id, dockey=doc_id, doc_id=doc_id, key=doc_id,
                         title=row["title"], year=int(row["year"]), citation=row["citation"],
                         content_hash=corpus.documents[doc_id]["source_sha256"],
                         fields_to_overwrite_from_metadata=set())
        texts = [s.to_upstream(doc) for s in records]
        collection = Docs()
        if not await collection.aadd_texts(texts, doc, settings):
            raise ContractError(f"Upstream ingestion rejected {doc_id}")
        # SearchIndex uses PICKLE_COMPRESSED for Docs (its abstract VectorStore
        # cannot be reconstructed from a generic JSON model_validate call).
        # Exercise the actual storage format used by PaperSearch.
        restored = index.storage.read_from_string(index.storage.write_to_string(collection))
        for text, source in zip(restored.texts, records, strict=True):
            if PaperQASource.from_upstream(text) != source:
                raise ContractError("Upstream serialization changed original evidence")
        source_count += len(texts)
        await index.add_document({"file_location": str(root / "data/papers" / (doc_id + ".pdf")),
                                  "body": "\n".join(t.text for t in texts),
                                  "title": row["title"], "year": str(row["year"])},
                                 document=collection, lock_acquisition_max_retries=1)
    await index.save_index()
    index = await get_directory_index(settings=settings, build=False)
    queries = []
    # PDF-content probes only; no evaluation questions, answers, or gold refs.
    for query in ("water consumption", "model training"):
        found = await index.query(query, top_n=8, field_subset=["body", "title"])
        results = []
        for collection in found:
            for text in collection.texts:
                PaperQASource.from_upstream(text)
            results.append({"doc_ids": list(collection.docs), "sources": len(collection.texts)})
        if not results:
            raise ContractError(f"Native corpus query returned no results: {query}")
        queries.append({"query": query, "results": results})
    return {"installed_source": source_check, "documents": len(sources),
            "source_chunks": source_count, "indexed_documents": await index.count,
            "queries": queries, "settings": settings.model_dump(mode="json"),
            "corpus_fingerprint": corpus.fingerprint,
            "executed_stages": ["Text/DocDetails", "Docs.aadd_texts", "Docs serialization",
                                "get_directory_index(build=False)", "SearchIndex.add_document",
                                "SearchIndex.save_index", "SearchIndex.query"],
            "not_executed": ["ToolSelector planning", "PaperSearch tool dispatch",
                             "dense/MMR retrieval", "GatherEvidence/map_fxn_summary",
                             "GenerateAnswer/Docs.aquery", "Complete stopping", "submission"],
            "paid_api_calls": 0, "inference_trace": False,
            "limits": "Native document search works; answer-evidence sufficiency and agent fidelity remain unverified."}


def check(root: Path, output: Path, reference: Path) -> dict:
    """Run one native offline gate and retain a mapped upstream execution trace."""
    import subprocess
    sha = subprocess.run(["git", "-c", f"safe.directory={reference.as_posix()}",
                          "-C", str(reference), "rev-parse", "HEAD"],
                         capture_output=True, text=True, check=True).stdout.strip()
    if sha != UPSTREAM_COMMIT:
        raise ContractError("PaperQA reference HEAD differs from inspected pin")
    output.mkdir(parents=True, exist_ok=False)
    # Avoid writes to the user's global .pqa cache and remote model-cost fetches.
    overrides = {"PQA_HOME": str(output), "LITELLM_LOCAL_MODEL_COST_MAP": "True"}
    previous = {k: os.environ.get(k) for k in overrides}
    os.environ.update(overrides)
    calls, first_calls = Counter(), []
    old_profile = sys.getprofile()

    def profile(frame, event, arg):
        if event != "call":
            return
        filename = frame.f_code.co_filename
        if "paperqa" not in filename:
            return
        path = Path(filename)
        if "paperqa" not in path.parts and "paperqa_pypdf" not in path.parts:
            return
        package_index = next(i for i, p in enumerate(path.parts) if p in {"paperqa", "paperqa_pypdf"})
        relative = Path(*path.parts[package_index:]).as_posix()
        key = (relative, frame.f_code.co_qualname, frame.f_code.co_firstlineno)
        if key not in calls:
            first_calls.append(key)
        calls[key] += 1

    try:
        sys.setprofile(profile)
        result = asyncio.run(_boundary(root, output, reference))
        result["trace"] = [{"file": f, "function": fn, "line": line, "call_events": calls[f, fn, line]}
                           for f, fn, line in first_calls]
        save(output / "native_boundary.json", result)
        return {"documents": result["documents"], "source_chunks": result["source_chunks"],
                "indexed_documents": result["indexed_documents"], "paid_api_calls": 0,
                "inference_trace": False, "report": str(output / "native_boundary.json")}
    except Exception as exc:
        save(output / "failure.json", {"error_type": type(exc).__name__, "error": str(exc),
                                      "inference_trace": False})
        raise
    finally:
        sys.setprofile(old_profile)
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
