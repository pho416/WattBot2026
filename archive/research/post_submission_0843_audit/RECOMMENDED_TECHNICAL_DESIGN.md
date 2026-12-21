# Implementation-level design, not yet implemented

Keep KohakuRAG + `source_bound_scientific`, exact OpenRouter model, source-bound
proof, Decimal evaluator, serializer, citation contracts and release files frozen.
First experiment: **bounded question-directed native page recovery on incomplete
evidence**. This is one intervention, not a new reranker, visual model, verifier
threshold and serializer bundled together.

## Exact reuse and modification map

| Existing function | Planned role/change |
|---|---|
| `wattbot/kohaku_production.py::KohakuWattBot.refine_native` | Existing asynchronous `recover` callback remains the sole wiring point. Add an explicit experimental recovery policy switch passed to the callback, off by default; do not change accepted proofs. |
| `wattbot/kohaku_recovery.py::recover_incomplete` | Retain original two-query native recovery and table limits. Under the experimental switch only, request a bounded source-page candidate scan after missing-evidence or scoped-operand insufficiency. Merge deduplicated original packets before the existing second proof. |
| `wattbot/kohaku_recovery.py::recover_source_hierarchy` | Reuse traversal/authentication pattern, not its exact-rate predicate as a generic classifier. A separately named `recover_question_pages` would generalize **candidate generation** based only on question/missing evidence text and native ranked docs. Preserve rate behavior unchanged. |
| Native `KVaultNodeStore.get_node/get_context` and `StoredNode.child_ids` | Read existing document/section/paragraph hierarchy; original IDs/page/PDF hashes/quotes returned. Do not use direct SQLite format decoding as production adapter; that was oracle audit only. |
| `wattbot/scientific.py::native_packets` | Existing conversion authenticates original packets; no generated prose passed as original evidence. |
| `source_selection.source_prompt/evaluate_source_bound`, `numeric.calculate`, `answer_serialization.serialize_answer`, `submission_csv` | **Unchanged** for first ablation. Existing TAGOP/FinQA helpers remain as currently wired; no trained research-model integration claimed. |

Proposed deterministic bounds to freeze **before** the experiment: at most eight
already native-retrieved document IDs, at most 2048 visited hierarchy nodes total,
at most six new original paragraph/parent-page packets, and a fixed new-evidence
byte cap fitting the existing 512000-byte total request limit. Use stable source
ID tie-breaking, lexical question/missing-metric coverage and explicit entity/year
matches for candidate navigation. Do not use question IDs, gold references,
answer values, labeled evidence flags, or audit risk CSV as runtime inputs.

The final exact limits require an offline prompt-size feasibility check, not
post-outcome adjustment to make one example pass. If candidate document ranking
excludes Dodge or another correct source, log that miss; do not inject the gold
doc. This experiment addresses **within-retrieved-document passage coverage**,
not q222's broader missing-document coverage by construction.

## Auditable trace

Future trace-only additions record initial native query candidates when accessible,
aggregation/expansion lineage, examined source docs/nodes, selected new packet IDs,
ranking inputs, bounds hit, bytes, and original vs final evidence sets. Preserve
original native prompts and replies. The trace is evaluation evidence, never a
label hint. A packet-count increase alone is not an answer-correctness result.

## Deferred alternatives

Only after the first result, compare local OpenScholar
`rerank_paragraphs_bge`/`reranking_passages_cross_encoder` with a source-preserving
adapter and isolated asset checks. Do not copy logging, popularity normalization
or external-paper search. ColBERT source/weights/license-body/scoring function review
is a distinct future candidate. FinQA `table_row_to_text` and TAGOP span grouping
are already integrated pure helpers; copying financial training labels, gold_inds,
scale heads or unrestricted PoT `safe_execute` would not be a faithful improvement.

Targeted Docling/MinerU, DePlot or UniMERNet come later only when a permitted
development trajectory proves missing geometric/visual/formula content. Crops,
derived transcriptions and uncertainties must remain distinct from original text.

No production change, new library/model, index write or inference was made here.
