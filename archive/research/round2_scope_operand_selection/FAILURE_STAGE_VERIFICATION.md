# Failure-stage verification

The .843 score is a historical user-reported composite, not value accuracy.
Only existing exposed development traces and source-only native records were
inspected; no locked64/frozen49 labels, hidden answers or paid inference.

| Case | Frozen index | Initial retrieval candidates | Aggregated/selected candidates | Preserved final context | Required evidence; established boundary |
|---|---|---|---|---|---|
| q243 | `dodge2022:sec1:p1` contains pretraining a 6.1-billion parameter language model | Not logged | Native selected Dodge contexts, primarily pages2/3; original per-query scores unavailable | 48 deduplicated native packets omit the parameter passage | Benchmark's analyzed model parameter count, not another model's size. Lost no later than native selected context; dense-search vs later selection loss cannot be separated. B/C hierarchy recovery adds the original passage. |
| q222 | `gao2025:sec21:p44`, PDF page21, contains Gemma2 1247.61 tCO2e and BLOOM50.5, header/footnote | Not logged | Gao absent from saved native contexts and eligible hierarchy documents | 44 packets omit required source; proof tried other-source operands/header cells | Both named models' comparable training emissions and their ratio. Missing document is confirmed in final context, **not proven an initial retrieval failure or post-retrieval dropping failure**. No invented candidate hit or oracle doc injection. |
| q133 | `griggs2024:sec10:p23`, PDF page10, explicit1–2req/s H100 underutilization | Not logged | Historical wrong A100 page7; later saved scope-ablation contexts include correct rate passage | 99 packets may include prior recovery | Correct serving scenario/rate, not generic low-rate A100 prose. Historical semantic selection error; current exact-rate guard/tree recovery already exists. C preserves that passage, not a newly solved answer. |

Sources: previous ROUND2 SOURCE_LEVEL_DIAGNOSIS and the exact saved question-only
inputs/predictions under production_serialized_development, production_development
and source_native_integration/scope_ablation. New A/B/C traces are in
[verified_probe/SELECTION_TRACES.json](./verified_probe/SELECTION_TRACES.json).
Native index read in SQLite mode=ro using installed native decoder, without search,
embeddings, index changes or original-PDF reparse. Stored snippets retain doc/page.

## Current intervention location

This change targets **post-candidate complement ranking/packing**: the prior
same-year wrong-entity fixture placed six distractors ahead of Cedar's operand.
Neither Kohaku search nor its native dedup/frequency semantics changes. B and C
walk identical eligible document/node pools; C prioritizes uncovered scope/operand
roles instead of generic token overlap. A is preserved final context, not a fresh
production rerun. Synthetic A is a fixed initial fixture, not model retrieval.

The six-slot limit is for added recovery packets. Full contexts remain their
original44–99 packets plus additions; claiming a six-packet production context
would be incorrect. Frozen native source still has no durable initial-candidate
telemetry. A future research harness must record query-wise scores and expansion
lineage before q222 can be classified more finely.

The original CSV,317 checkpoint hashes, frozen protocol, scorer/ledger/other
source/data hashes and native DB before/after match preservation receipts in
verified_probe/OFFLINE_RESULTS.json. Only the two experimental runtime files and
new selector/tests are changed; historical policy hashes are not repinned.
