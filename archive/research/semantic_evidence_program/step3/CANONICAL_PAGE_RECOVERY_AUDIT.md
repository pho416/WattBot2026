# Canonical local page/context recovery audit

## Existing method and route

`Corpus.recover_tables` in [corpus.py](../../../../wattbot/corpus.py) validates the document against the loaded corpus manifest and delegates to the existing original-PDF table extraction code. Step 3 calls it only when a typed table requirement has a known exact source page, uses `geometry_adapter=True`, and validates returned document ID, page, and source SHA-256 before merging.

The controller chooses local context before index recovery when a table header/cell is missing from a retained packet at a known page, or when a source anchor proves a missing parent context can be expanded from the canonical Kohaku hierarchy. Local page reads, hierarchy reads, and index searches have separate counters and limits. A source gap with no known page/parent must go through Kohaku index retrieval; semantic-pending-only evidence must do neither.

## Read-only real page receipt

[canonical_page_context_q222_geometry.json](./test_receipts/canonical_page_context_q222_geometry.json) is a successful real PDF page-context invocation through `KohakuWattBot.recover_evidence_gaps` and the canonical `Corpus.recover_tables` method. It reuses only the exposed q222 native evidence packet and a question-only schema fixture; it provides no answer key or citation to the planner.

- Initial anchor: native Kohaku node `gao2025:sec21:p44`, page 21, PDF SHA-256 `b9f2d340...bdbd2d8`; table grid unavailable.
- Route: overall `RECOVERABLE_EVIDENCE_GAP`, with table role `PAGE_TABLE`.
- Work: one page lookup, zero index retrieval operations, zero provider requests.
- Result: one source-validated geometry table packet; table, number, and dependent fact all `SUPPORTED` by existing Step 2 rules.
- Stop: `NO_RECOVERY_NEEDED`; PDF hash unchanged.

The negative receipt `canonical_page_context_q222_fixture.json` records the first native-only extraction attempt. It lacked faithful cell geometry and remained a candidate; no answer support was accepted. Corrective implementation now requests geometry explicitly. Unit tests also reject wrong source page and wrong header and skip redundant lookup when complete table context is already present.

## Boundaries

Page recovery restores local source context only. It does not establish a cross-document bridge, perform semantic interpretation, or establish that a co-located value belongs to a model. It is not a substitute for the still-pending genuine Kohaku index bridge-recovery demonstration. Page reads are bounded to two per question, and source page identity/hash are validated against the frozen corpus manifest.
