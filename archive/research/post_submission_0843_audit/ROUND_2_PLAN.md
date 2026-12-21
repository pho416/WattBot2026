# ROUND 2: one controlled intervention, approval required

**Not executed.** Implement only bounded question-directed native page recovery
specified in RECOMMENDED_TECHNICAL_DESIGN.md. Do not bundle learned reranking,
broader proof schemas, changed abstention thresholds, parsing or serialization.

## Baseline and expected mechanism

The .843 submission/source/index/checkpoints are immutable historical baseline.
Current dense/frequency native retrieval plus two proof-planned queries may omit
answer-bearing pages in an already retrieved document; the general hierarchy scan
currently applies only to explicit request-rate failures. Hypothesis: adding a
small authentic page candidate complement before the second proof recovers scoped
operands without losing current correct answers. No quantitative gain predicted.

## Code surface and tests

Modify only `KohakuWattBot.refine_native` policy wiring and
`kohaku_recovery.recover_incomplete`, introducing `recover_question_pages` beside
the existing `recover_source_hierarchy`. Experimental policy off by default.
Tests go in a focused new recovery test file and existing Kohaku production/source
tests. Keep `Score.py`, source proof/numeric/serializer and existing index unchanged.

Offline tests: source identity/page/lineage authenticity, stable tie ordering,
dedup, original text preservation, absent metric/entity, unrelated year/scenario,
empty missing list, traversal/byte cap, mixed document IDs, Boolean/NA/pair/zero
preservation, unchanged behavior when off, max two proof calls, no gold hints,
question-ID mutation invariance, untouched index hashes and source packet citations.
Use synthetic fixtures and permitted exposed q243/q222/q133 source traces only.
Oracle source injection can diagnose coverage but is never the deployable candidate.

## Paired development evaluation

1. Reconcile exposure IDs/hashes and select a fixed development-only eligible
   input cohort **before** inference; exclude all 64 locked and 49 validation.
   Prefer remaining previously unexposed permitted cases for a fresh development
   comparison; flag all subsequent result-driven tuning as exposure.
2. Seal question-only inputs and baseline native trajectories. Compare exactly
   the same model/provider/decoding/settings, source hashes and questions. Preserve
   native evidence as the paired control; rerun only changed head/recovery calls
   when necessary under a separately approved guarded budget.
3. Report both fixed-response analytical replay and genuine fresh paired generation
   separately. Fixed-response replay cannot establish new candidate reasoning
   accuracy when the prompt/evidence changes.
4. In a grading-only process join permitted labels; invoke unchanged official
   `Score.score` on copied frames, plus value correctness, citation precision/
   recall/F1, false abstentions/false answers, source scope and operand reviews.
5. Report initial candidate recall if newly logged, selected passage recall,
   new-page coverage, independently reviewed required operands, score/value/F1
   changes and **every regression**. Overlapping evidence flags retain denominators.
6. Use paired question bootstrap intervals or an appropriate exact paired test;
   no version duplicates counted as independent questions. Small/noisy gains are
   inconclusive, not automatic promotion. Keep a per-question mechanism table.

No protected set is used for experiment selection, error analysis or tuning.

## Costs and rollback

This round spent **zero new inference dollars**. Future traversal requires CPU and
existing native storage, no new weights or infrastructure. LLM call ceiling remains
native planner/synthesis + at most two scientific calls; added passages increase
input tokens. Use actual measured token distributions plus serialized-byte
reservation bounds, canonical ledger liabilities and provider price cap for a
preflight quotation; do not authorize paid evaluation here or assume remaining
submission allowance funds research. Record per-question calls/latency/exposure.

If value correctness, citation F1, NA behavior or runtime regresses without a
prespecified justified trade-off, keep the intervention off. Rollback means selecting
the preserved policy/source snapshot, not Git reset, rewriting predictions or
deleting experiment artifacts. No new full 317-question inference until ROUND 3.
