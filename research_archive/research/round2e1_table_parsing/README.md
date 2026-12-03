# ROUND 2E.1 — HOLD at the structural gate

The current extracted Gao table representation is **not sufficient for verified row/column/header/caption/footnote binding**. This is not a missing-PDF or numeric-arithmetic failure. Original PDF text and cell geometry exist, but the native detector misidentifies the external header and the packet omits the table-local caption and notes.

Only offline diagnostic code and tests were added. No production parser, proof contract, model, feature policy, context budget or serializer changed. No new feature flag was added, because no structurally verified adapter was implemented. All existing experimental production flags remain OFF.

- [Source-level diagnosis](./SOURCE_STRUCTURAL_DIAGNOSIS.md)
- [Reference mechanisms](./REFERENCE_IMPLEMENTATION_COMPARISON.md)
- [Smallest compatible adapter specification](./ADAPTER_RECOMMENDATION.md)
- [Regression results](./REGRESSION_TEST_RESULTS.md)
- [Decision and pilot gate](./NEXT_DECISION.md)
- [Actual native table packet](./NATIVE_TABLE_PACKETS.json)
- [Original-page text/span coordinates](./ORIGINAL_PAGE_LINES.json)
- [Targeted native extraction comparison](./TARGETED_EXTRACTION_COMPARISON.json)
- [Preservation/source receipt](./SOURCE_CHANGE_MANIFEST.json)

These are exposed development observations, not independent validation, new model answers, or an improvement in official WattBot Score.
