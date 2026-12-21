# Decision: A first, with an offline retention gate; production HOLD

**EXISTING REPOS SUFFICIENT.** No additional research clone is essential for the
next experiment. Static IRCoT/HippoRAG source and license files were reviewed at
verified commits; existing FinQA/TAGOP/Kohaku/PaperQA/OpenScholar source was reused
for comparison, not imported as a new pretrained model/framework.

## Evidence-backed choice

Recommend **A: IRCoT-inspired bounded, question-derived operand follow-up
retrieval**, within the existing native recovery callback. q222's whole-question
fallback misses Gao; independent named-operand probes recover its footnote and
complete table parent in the same frozen index. This is stronger evidence for a
small query fallback than for graph indexing, generic reranking or Decimal repair.

Historical earliest failure remains **missing required document by saved native
context**; original initial candidates/rerank decisions UNKNOWN. New replay
confirms query-dependent **candidate retrieval** loss in the tested whole-question
plan. Later semantic binding is also demonstrably wrong: valid Luccioni rows
Gemma2B+9B131/BLOOM30 are substituted for the Gao Gemma2/BLOOM reported chain.

B/C equality is explained by unchanged base wrong-source evidence, identical
q222 fallback queries, recovered wrong-source table geometry, and an unresolved
Gemma2 role that does not gate proof acceptance. Other B/C first-proof queries
varied and caching confounded bills, so no universal claim of identical algorithmic
behavior or selector cost advantage follows from those three answers.

## What remains unproven and must stop promotion

- A generic question-only decomposition helper is **not implemented**. Two
  hand-preplanned question-only replay queries are new diagnostic observations.
- Retrieving Gao at raw rank14/expanded position40 is not six-slot final selection.
  Unbounded native-pool append adds37 packets/112083bytes. Naive6 packing loses it.
- Existing C recognizes both roles on the Gao parent, but this profile is heuristic;
  its bounded packing and model acceptance of the correct operands are unmeasured.
- q338 already has the required Chung passage, so it is a later semantic selection
  diagnostic rather than a reason to retrieve more. Official rejection alone is
  not a universal scientific invalidity claim for every similarly named benchmark.
- No new correctness, official WattBot Score, citation F1 or independent validation
  gain. The pilot remains2/3, Score.683333, F1.666667; active C remains OFF.

## Exact smallest next source change

Proposed only: [recover_incomplete](../../../wattbot/kohaku_recovery.py#L171)'s
empty-query fallback, a pure question-only `operand_recovery_queries` helper,
and default-OFF flag plumbing in
[KohakuWattBot](../../../wattbot/kohaku_production.py#L91). Preserve rate overrides,
valid existing proof queries, native retrieval/parents, two-proof ceiling,
source-bound facts/Decimal/serializer and canonical budgeting. Add deterministic
query/source/retention regressions; do not add a new selector or semantic critic
in the same ablation. See [OFFLINE_EVALUATION_PROTOCOL.md](./OFFLINE_EVALUATION_PROTOCOL.md).

First prove bounded retention with existing local role/parent selection. If that
requires another untested packing mechanism, **HOLD and report the gap** rather
than expanding the context or pretending A already solves the question. This is
the next controlled experiment, not authorization to modify production now.

Ranked alternatives: **1 A focused retrieval;2 B semantic operand ledger;3 C
independent completeness/corrective-retrieval controller.** B is justified later
when correct source evidence reaches final context but wrong roles still bind.
C adds evaluator/self-confirmation/call risk and overlaps existing recovery; do
not combine it prematurely. HippoRAG/IndexRAG graph indexing is not justified by
a single available Gao table; no new arithmetic/visual/serialization intervention.

## Cost and stopping criteria

Current task **0 paid calls/$0**, no account-health inference. Offline first
experiment costs no API credits, at most2 native embedding/search queries per
triggered case and existing source reads. Peak/runtime needs per-case measurement;
no new GPU weights or dependencies required.

Only after offline retention and regression gates pass, propose shared-first-proof
three-question paired second-proof evaluation: **$0.25 total ($0.20 working,
$0.05 reserve),≤8 new physical calls**, maximum reservation$0.190906368 under
the existing pinned limits. **Not authorized now.** Stop for cap/unknown liability,
provider failures, provenance mismatch, context overflow, or correct-case evidence
regression. No all317 rerun or next Kaggle submission recommendation until actual
paired correctness/citation improvements and separate independent validation.

## Preservation and engineering status

CSV/all317 checkpoint hashes,130 pinned data/source/index files, Score.py and
protocol verified unchanged. Historical1939 canonical entries retained as exact
prefix; only the existing12 paid-pilot records follow. Submission ledger/reserve
unchanged. [PRESERVATION_VALIDATION.json](./PRESERVATION_VALIDATION.json) records hashes.
Optional logging-only instrumentation from preceding ROUND2C has176 focused tests
PASS; no candidate retrieval/selection code implemented in this task. No reindex,
protected-label use, paid call, model change, Kaggle or production flag activation.
