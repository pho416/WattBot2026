# Source-level diagnosis: reuse the audit, do not invent missing telemetry

Baseline: user-reported official composite WattBot Score **0.843**, not 84.3%
answer correctness. The original CSV and all 317 checkpoints remain historical
artifacts, not tuning targets. No protected answers or hidden-test labels used.

Read the prior audit README, taxonomy, evidence recall, solution matrix, technical
design, repository inventory and ROUND 2 plan, plus the preceding gap-check
implementation and diagnostic receipts. This is a focused source verification.

## Production dataflow actually inspected

| Stage | Actual source/functions | Observation |
|---|---|---|
| Native retrieval | `wattbot/kohaku_live.py::pipeline`; pinned `kohakurag.pipeline.RAGPipeline.retrieve` | Existing Jina/native store; three queries, k=16 per query; sentence/paragraph dense search; BM25=0; no rebuilt index. |
| Native ranking | `RAGPipeline._deduplicate_matches`, `_rerank_matches` | Active dedup removes repeated IDs **before** frequency aggregation; duplicates therefore cannot contribute their original multi-query frequency. This is a source-level interaction, not proof it caused q243/q222. No change made to upstream semantics. |
| Native expansion/packing | `matches_to_snippets`, `KVaultNodeStore.get_context`, `format_snippets` | Depth-one parent expansion, child depth zero, no snippet tree filtering. `top_k_final` defaults None and is not supplied by WattBot. Formatter strips boundary whitespace but has no passage-size truncation. No evidence that this path sliced off the diagnosed answer text. |
| Native trace | `kohaku_live.answer` | Saves expanded `retrieval.snippets`, not query-wise raw vector candidates/scores. `retrieval_queries` contains `result.retrieval.question`, not the original query list. It cannot establish initial candidate recall. |
| Proof input | `scientific.native_packets`, `source_selection.source_prompt` | Dedup by document/page/text, preserve native source text/page/PDF identity, render all packet lines. FinQA row prose is navigation, never substituted as source quotation. |
| Existing recovery | `kohaku_recovery.recover_native`, `recover_incomplete`, `recover_source_hierarchy` | Proof-planned native queries; exact-rate tree recovery; up to two fact-bound table pages and cache. General page complement already exists experimentally from the preceding task. |
| Scope/operands | `source_selection.evaluate_source_bound`, `require_rate_evidence`; `scientific.fact_value/evaluate_proof` | Unique original quotes/coordinates, numeric transcription, dimensions, used facts and explicit request-rate guard. Arbitrary entity/year/scenario entailment remains model assessed. |
| Calculation/final output | `numeric.calculate`, `answer_serialization.serialize_answer`; `submission_csv.material_sources/prediction_row` | Existing bounded symbolic Decimal operations; used-source IDs, original pages, pinned URLs and official fields. No new arithmetic, serializer or citation policy. |
| Context ceiling | `api_budget.ModelLimit.request` | Rejects an oversize serialized request; does not silently truncate it. Conservative input-token bound = serialized UTF-8 bytes +8192, with explicit output cap. |

## Prioritized exposed diagnostics

### q243 — B, insufficient final-context coverage

Historical `production_serialized_development/questions/q243.json` retains Dodge
contexts but omits the original 6.1-billion-parameter passage already indexed in
`dodge2022:sec1:p1`. The relevant document is second in preserved native order and
within the experiment's fixed eight-document bound. The general recovery gap is
real; initial search versus later aggregation loss remains **unobservable**.
It is not justified to call it an embedding defect, context truncation bug or
scientific arithmetic error. New read-only coverage results are in OFFLINE_RESULTS.

### q222 — B/C, missing document and wrong table/source operand

Historical `production_development/questions/q222.json` lacks Gao in selected
native documents. The audit verified original indexed `gao2025:sec21:p44` contains
the required table quantities/header/footnote. Other-source quantities and invalid
header/cell bindings were attempted. A complement restricted to eligible selected
documents does **not** solve this omission. Native proof-planned recovery may add
new documents, but that success is not demonstrated by the source-only probe.
The arithmetic oracle from the earlier audit is not deployed or repeated as gold.

### q133 — C, historical wrong operating scenario, already specifically repaired

Historical A100 low-rate prose was selected instead of the original explicit
1–2 requests/s H100 passage on page 10. Current `require_rate_evidence` and
`recover_source_hierarchy` already handle that exact pattern. The source probe
uses saved scope-ablation proof context, which may contain prior recovery; the
desired passage is already present. Do not claim a new accuracy win or add another
rate-range mechanism.

## Classification of proposed causes

- **A, bug/threshold:** dedup-before-frequency interaction verified in source,
  but causal passage loss unproven; leave native ranking unchanged in this trial.
- **B, insufficient evidence:** directly supported for missing selected passages;
  q222 adds an unresolved eligible-document recall boundary.
- **C, wrong scope/operand:** established historically for q133/q222; fresh synthetic
  tests also show general entity/year entailment is not enforced by membership.
- **D, truncation/excess filtering:** no demonstrated silent prompt truncation in
  inspected formatters. Fixed document/packet caps can exclude useful evidence;
  new saturation fixture demonstrates this in the experimental complement.
- **E, citation propagation:** used-fact references are preserved by code/tests.
  Selection of every necessary support fact is not guaranteed. q135's different
  reference set alone does not establish a propagation bug or invalid science.

No corpus-wide error prevalence, hidden component score or exact earliest vector
failure can be inferred from these three exposed examples.
