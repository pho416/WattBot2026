# Step 03 provenance and hierarchy audit

Step 3 reuses Step 2's `KohakuEvidence` wrapper and original `EvidencePacket` format. It does not invent source IDs or convert a shared page/document into a semantic link.

## Index-returned nodes

`recover_gap_queries` in [kohaku_recovery.py](../../../../wattbot/kohaku_recovery.py) passes native snippets through `canonical_kohaku_evidence`. That adapter validates the original document identity against `Corpus.documents`, page identity, source SHA-256, node identity, exact packet text, supplied hierarchy metadata, source kind, and any supplied table metadata. It keeps native node order and deduplicates only repeated copies of the same node identity. Distinct node IDs with identical text remain separate.

Recovered packets are merged only when `source_identity_verified=True`; repeated IDs must agree on document/page/hash/text. New nodes keep their original order, then deterministic recovery order, and the round receipt records whether each node came from page, hierarchy, or index recovery plus its recovery round and query IDs. The adapter retains original quote text and table context; it does not manufacture omitted source offsets or hierarchy fields.

## Local hierarchy and source-page context

When an exact retained anchor identifies a missing parent/section context, the canonical local adapter uses the existing Kohaku `store.get_context(parent_depth=1, child_depth=0)` and revalidates each node against the same corpus document hash. The upstream implementation returns the seed plus at most one parent at that configuration; node reads are separately counted. If the source contract lacks a verifiable parent/node, Step 3 does not invent one.

For a table row/header gap at an already known original page, `KohakuWattBot.recover_evidence_gaps` routes to `Corpus.recover_tables(doc_id, page, geometry_adapter=True)`. It checks exact `doc_id`, page, and manifest SHA-256 before merging. Page lookup is capped at two and duplicate page visits are suppressed. The method reads the original PDF and does not write the PDF or index.

The read-only q222 page receipt uses an existing native Kohaku packet (`gao2025:sec21:p44`, page 21) from the exposed saved run. Its initial packet had no faithful table grid. One original-page geometry lookup recovered the caption, six headers, rows, cell spans, and source hash; the table, numeric requirement, and dependent fact became `SUPPORTED`. There were zero index retrieval operations and provider requests. The PDF hash remained `b9f2d340332db8ad0dcfb12ba3b3605a8801800c06df9dde51123e261bdbd2d8`. See [canonical_page_context_q222_geometry.json](./test_receipts/canonical_page_context_q222_geometry.json).

An earlier negative diagnostic used native table extraction without geometry. It returned a page packet whose header/cell grid was not faithful, so the table remained a candidate and no support was claimed; see [canonical_page_context_q222_fixture.json](./test_receipts/canonical_page_context_q222_fixture.json). This finding motivated the opt-in `geometry_adapter=True` call and matching tests for wrong page/header rejection.

## What source-availability diagnostics do not prove

Step 2 proves whether a source anchor is present in its supplied packets. The existing pre-proof native trace records candidate node IDs, page/hash, selection stages, and drops, but does not consistently bind dropped nodes to each typed requirement. Without a requirement-specific validated drop record, Step 3 records `NOT_IN_RETAINED_PACKETS`; it does not upgrade that to “never retrieved.” A source passage already present but semantically unclear remains a Step 2 semantic problem, while extraction/serialization failures remain technical and do not trigger generic retrieval.
