# Actual source boundary and stage observability

| Boundary | Exact current source | Verified behavior / missing functionality |
|---|---|---|
| Native setup | [pipeline](../../../wattbot/kohaku_live.py#L177) | Frozen Jina/native store; k16, max3 planner queries; BM25 disabled; no new backbone |
| Candidate retrieval | Pinned `kohakurag.pipeline.RAGPipeline.retrieve` | Independent query embeddings/search; query breadth matters; no global graph/bridge index |
| Dedup/rerank | `RAGPipeline._deduplicate_matches/_rerank_matches` | Dedup precedes frequency aggregation. Duplicate frequency can be lost, but no q222 historical causal proof; not changed |
| Native expansion | `matches_to_snippets`, `KVaultNodeStore.get_context` | Depth-one parents retain original text, nodes/doc/page identity; s279→p44 exposes Gao table |
| Evidence conversion | [native_packets](../../../wattbot/scientific.py#L307) | Source/page/text dedup, original PDF hashes. Packet count differs from snippet count; no generic six-packet native context cap |
| Recovery planning | [recover_incomplete](../../../wattbot/kohaku_recovery.py#L171) | Uses proof `recovery_queries`; rate-specific override; empty plan→whole question. q222 follows this exact empty-plan branch |
| Native follow-up | [recover_native](../../../wattbot/kohaku_recovery.py#L145) |1–2 nonempty queries≤500chars, copied pipeline/TargetedQueryPlanner; no paid planner; same retrieval/ranking/parents |
| Page/table repair | [recover_source_hierarchy](../../../wattbot/kohaku_recovery.py#L219); `Corpus.recover_tables` | Existing exact-rate source scan; up to two fact-bound table pages. q222 repairs the wrong source's geometry rather than discovering its missing model source |
| Experimental complement | [recover_question_pages](../../../wattbot/kohaku_recovery.py#L27) | Up to8 eligible documents,2048 nodes,6 **added** packets,32768 added prompt bytes. It traverses known documents; cannot locate Gao when absent from eligible sources |
| Scope selection C | [ScopeSelector](../../../wattbot/scope_selection.py#L84) | Heuristic local roles/aliases/year/scenario/rates; q222 unresolved Gemma2. Only ranks added page complements, not all old facts or the native retrieval pool |
| Proof construction | [source_prompt](../../../wattbot/source_selection.py#L89); [refine](../../../wattbot/scientific.py#L335) | Two attempts, original lines/cells, navigation-only FinQA row prose. Accepted proof returns immediately; unresolved selector roles are not a universal semantic completeness gate |
| Operand binding | [evaluate_source_bound](../../../wattbot/source_selection.py#L131); [fact_value](../../../wattbot/scientific.py#L80) | Unique source spans, original row/column/header boxes/units. General model generation/year/boundary entailment remains explicitly model-assessed |
| Numeric calculation | [calculate](../../../wattbot/numeric.py#L181) | Bounded symbolic Decimal expressions and dimensions already implemented;131/30 arithmetic is correct |
| Citations/output | `evaluate_proof`, `serialize_answer`, `submission_csv.material_sources/prediction_row` | Used-source chain/pinned URLs maintained. Wrong chosen source is not fixed by serialization |
| Budget/context | `ModelLimit.request`, canonical `SharedBudget` | Serialized request cap, conservative reservation, bounded timeout/calls. Rejects oversize requests; no silent source-text truncation |

## New replay is not end-to-end native generation

The replay uses existing native embeddings/store/ranking/parent expansion on a
byte-identical index copy. Explicit saved/question-derived plans replace the paid
query planner. A `NoPaidCalls` transport raises on any attempted completion; only
dummy offline credentials are configured. No actual key loaded, source/index rebuilt
or LLM answer produced. Query settings are controlled, not a reproduction of the
unavailable original three planner queries.

The q243 single original-question replay is also missing Dodge; production used
generated queries, so this does not contradict historical document presence.
q133 rate-query replay reaches Griggs pages1/2, not by itself the exact page10
rate statement; existing hierarchy recovery is still important.

## Context capacity: a real negative finding

[OFFLINE_CONTEXT_BOUND.json](./OFFLINE_CONTEXT_BOUND.json) reconstructs existing
native output and current scientific formatter on the replayed q222 pool:

-51 baseline B packets→88 after existing ID dedup;37 additional packets;
-137925→250008 scientific prompt bytes; **112083 extra bytes**;
-274860-byte complete guarded request; reservation **$0.014851976** under pinned
  price/output limits; fits the existing512000-byte request bound;
-Gao target at expanded positions39/40, so first-six packing fails;
-existing C profiles: footnote s279 covers no roles, table parent p44 covers both.

Thus “two extra queries” is cheap computationally but can inflate proof context.
Do not claim that this replay already meets6-slot/32KB complement acceptance.
Future bounded packing must reuse existing proven role navigation and retain full
parent/header/footnote provenance, or fail the experiment. No new packing algorithm
was implemented here.

## Opt-in diagnostic logging from the preceding ROUND2C work

[PipelineDiagnostics](../../../wattbot/diagnostic_trace.py#L54) and
[ObservedStore](../../../wattbot/diagnostic_trace.py#L22) record raw dense/sparse
candidate IDs/pages/documents/text hashes, scores and query index; pre/post dedup
and rerank lists with rejection/duplicate reasons; parent lineage; recovery queries;
scientific prompt hashes/bytes, lexical scope/entity mentions; final facts/provenance.
Attached pipeline copies preserve native behavior; default `diagnostics=None`.
Events bounded20000 with explicit dropped-event/incomplete status. Use a unique
per-run output directory; repeated qIDs in one directory overwrite that diagnostic
file, not historical prediction checkpoints.

Limitations: original initial **planner strings** are not captured by the dense
query-index hook; recovery strings are logged. Lexical matches are not semantic
entailment, selection rejection reasons are complete only for instrumented stages,
and logs cannot recover old missing events. Future acceptance requires explicit
planner strings and pre/post budget-packing receipts. Logging is not a hidden
selector or model change. Focused tests:176 PASS in1.77s.
