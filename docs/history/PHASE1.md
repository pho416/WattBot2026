# Phase 1: reproducible document retrieval

Python 3.11. No paid services, LLM generation, dataset downloads, or changes to `Score.py`.
The original downloader README remains intact. `RTK.md`, referenced in the supplied
instructions, was absent. This workspace was not a Git checkout when inspected.

## Run in PowerShell

```powershell
python -m venv --system-site-packages .venv
./.venv/Scripts/python.exe -m pip install -e '.[test]'
./.venv/Scripts/python.exe -m wattbot audit
./.venv/Scripts/python.exe -u -m wattbot parse --chunk-size 400
./.venv/Scripts/python.exe -m wattbot index
./.venv/Scripts/python.exe -m wattbot query 'How much energy does a ChatGPT query consume?' --top-k 5
./.venv/Scripts/python.exe -m wattbot evaluate --partition development --output outputs/development
./.venv/Scripts/python.exe -m pytest -q
```

For the exact dependency versions used in this run, install `repro/legacy/requirements-baseline.txt`
in the virtual environment before running the commands. The baseline needs only local
CPU inference and bm25s; it does not download embedding models or tokenizers.

After freezing the baseline, run its single holdout evaluation and full diagnostic export:

```powershell
./.venv/Scripts/python.exe -m wattbot evaluate --partition validation --output outputs/validation
./.venv/Scripts/python.exe -m wattbot evaluate --partition all --output outputs
./.venv/Scripts/python.exe -m wattbot report
```

## Architecture and artifact contracts

`audit.py` validates current PDFs, including every page's native text, instead of relying
on the historical downloader manifest. It reports missing/invalid sources and text-poor
pages. Actual metadata fields are `id`, `type`, `title`, `year`, `citation`, `url`,
`peer_reviewed`, `venue_evidence`, and `venue`. The competition's `ref_id` maps to metadata `id`.

`parsing.py` verifies the installed PyMuPDF4LLM implementation signature (the public
2.1 wrapper is variadic), explicitly selects neural layout, removes detected running
headers/footers, and preserves Markdown tables, block classes, bounding boxes, and
physical 1-based PDF page numbers. No OCR runs in this baseline: text-poor pages are
flagged, not silently treated as fully extracted. Figure content is limited to any
extracted text/captions, and mathematical notation may be lossy.

Each document contains raw page chunks plus sections with stable IDs, parent IDs,
heading paths and typed blocks: **document → section → chunk**. Markdown heading
depths determine hierarchy. Heading inference and adjacent caption attachment are
heuristics; raw layout output remains available for repair. Text chunks never cross
detected sections or pages. Chunk `source_bboxes` lists the source block group as coarse
spatial context; exact block geometry and text offsets remain in the raw page records.
Tables remain atomic with adjacent detected captions,
even above the soft size limit. The initial 400-token target uses explicit Unicode
word-or-punctuation tokens, not a model-specific tokenizer; no overlap is used.
Indexable text is title + section heading path + chunk text.

Caches are keyed by source SHA-256, parser schema/configuration and installed versions,
with an atomic JSON file per page. Rerunning retries failed pages and reuses successful
ones. Metadata/heading and chunk-size changes rebuild structure/chunks from page caches.
Keep `PARSER_SCHEMA` updated when changing extraction semantics. `--limit` is for smoke
runs in a separate `--output` directory. Final aggregates are atomically replaced after
the selected corpus finishes. `parse_manifest.json` updates after each document and
`extraction.log` records warnings/failures. Source files are never rewritten.

`indexing.py` uses bm25s Lucene BM25, k1=1.5, b=0.75, lowercase Unicode word tokens,
English stopwords, and no stemming. Both index configuration and corpus fingerprint are
saved. Matching builds reuse the index; differing builds require a new directory.

`retrieval.py` returns chunk ID, competition reference ID, title, section, page, content
type, text and score. By default each document is represented by its highest-scoring
chunk. All chunks are scored before document deduplication, avoiding candidate-window
recall loss. Ties are resolved deterministically. `query --chunks` disables deduplication.
Unmatched/stopword-only queries return no hits instead of arbitrary zero-score papers.

## Evaluation protocol

The seeded split fixes 196 development and 49 validation question IDs without looking
at citation/evidence labels. Both partitions retrieve against the same full corpus;
this measures question generalization, not generalization to unseen papers. BM25 is
untuned. A validation lock binds the holdout to its first index fingerprint and split.
CLI evaluation defaults to development. Full-set diagnostics are descriptive only;
do not tune on validation failures. Use development-only comparisons for subsequent
experiments; this already-exposed holdout cannot support repeated unbiased selection.

Document Recall@k is macro-averaged fraction of all reference documents retrieved.
Hit-rate@k (any reference) and all-refs@k are also exported to make multi-paper behavior
explicit. Precision@k divides by k, including unfilled slots. MRR uses the first relevant
document across the full positive-score document ranking; predictions export the top 20
and the full-ranking gold ranks. No-reference questions are counted and timed but
excluded from citation averages; retrieval alone does not measure abstention.

Type flags overlap; a question may appear in several type breakdowns. Cohort metrics use
the actual `Cohort` column. No test labels or answer/evidence text inform retrieval.
`supporting_materials` is free-form answer support rather than exhaustive chunk-level
relevance judgments: **no evidence-level recall is claimed**. These retrieval metrics
are not the leaderboard score, which also requires answer generation and abstention.

Artifacts: `data/processed/{parsed_documents,chunks}.jsonl`, per-document JSON, page cache,
manifest, statistics, `indexes/bm25/`, and `outputs/{corpus_audit,bm25_metrics}.json`,
`outputs/bm25_predictions.csv`, `outputs/retrieval_failures.csv`,
`outputs/retrieval_examples.{json,md}`. Predictions include the full top-20 representative
chunks for manual inspection. Failure rows include top-1 any-reference ranking misses
and incomplete gold sets at 20, with missed IDs at every evaluated cutoff.
Generated sources/caches/indexes/outputs and credentials are ignored by Git.

## Measurements

See `outputs/baseline_report.md` for the actual completed run, limitations, failure cases,
and next experiment, alongside the machine-readable metrics and three full-text examples.

