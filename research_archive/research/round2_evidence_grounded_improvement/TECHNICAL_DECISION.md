# Pre-edit decision: retain one native page-complement experiment

## Decision and scope

Retain the existing **question-directed native page recovery** candidate rather
than implement it a second time. It was added during the preceding repository gap
check and remains disabled by default. This task will strengthen its deterministic
scientific/packing regression tests and evaluate its limits, not bundle a second
retriever, learned scope ranker, proof schema or serializer into it.

This document is written before the new regression edits. It is not a promotion
decision. Scope/operand correctness beyond the existing exact-rate guard remains
unproven; exposed diagnostic coverage is insufficient for acceptance.

## Why select A, not automatically the first proposed patch

**A: existing WattBot native recovery complement.** q243 has an indexed paragraph
and an eligible retrieved document, but lacks that paragraph in final context.
An original-tree complement directly tests this verified mechanism without new
weights or inference calls. Existing `recover_source_hierarchy` demonstrates the
native traversal/API contract, but only for explicit request-rate mismatches.
The candidate does not assume that every omission is a retrieval failure.

**B: local reference cross-encoder or MMR selection.** OpenScholar's actual
`rerank_paragraphs_bge` scores supplied title/body pairs and preserves index mapping;
PaperQA's actual `VectorStore.max_marginal_relevance_search` trades relevance for
diversity. Neither can rank a passage absent from its supplied candidates. Running
either now adds a separate ranking variable and, for the cross-encoder, an asset/
dependency/runtime gate. FinQA `convert_test` provides bounded score-based packing,
not an evidence-completeness or semantic-scope guarantee. Its row renderer and
TAGOP interval helper already exist in WattBot and should not be duplicated.

**C: external late-interaction or visual RAG.** ColBERT token MaxSim is materially
different but needs new source/asset/runtime verification. A visual index or
TableFormer is unjustified for q243 text already in the current native index.
No external clone is essential to test the first mechanism. No expected numeric
accuracy gain is assumed for any alternative.

## Exact source surface

- Existing candidate: `wattbot/kohaku_recovery.py::recover_question_pages`,
  `recover_incomplete`; `wattbot/kohaku_production.py::KohakuWattBot.__init__`,
  `refine_native`, enabled-flag provenance in `answer`.
- Original API/pattern: pinned Kohaku `KVaultNodeStore.get_node/get_context` and
  `StoredNode.child_ids`; WattBot's existing `recover_source_hierarchy` traversal.
- Current edit target: `tests/test_question_page_recovery.py`. Test genuine
  `evaluate_proof`/`evaluate_source_bound` behavior rather than replacing evidence
  validation with always-success stubs. Preserve all runtime scientific policies.
- Any new runtime correction, if tests demonstrate it is needed, must stay inside
  page-complement packing/provenance; record it in the final change manifest.

## Fixed expectations and controls

Feature flag `question_page_recovery` defaults false, requires a strict Boolean
controlled source-selection experiment, and never enables a new production policy.
Keep 8 eligible documents, 2048 hierarchy visits, 6 added packets (therefore no more
than 6 added distinct pages), 32768 added rendered UTF-8 prompt bytes, full existing
request byte/context validation and no more than two proof completions. No new
LLM planner or arithmetic/citation/abstention rules. Lexical ordering is candidate
navigation, not certification of entity, scenario, year or header alignment.

Required tests: missing operand restored before second proof; wrong source page,
wrong numeric/cell/header bindings, wrong rate scenario, explicit contradictory
proof, missing cross-document operand, context overflow, duplicate packets,
unhelpful recovery fallback, existing correct proof unchanged, ID/page/PDF
provenance and citation set derived only from used facts. Demonstrate rather than
hide any remaining wrong-entity/year distractor risk. No protected answers or paid
inference are authorized.
