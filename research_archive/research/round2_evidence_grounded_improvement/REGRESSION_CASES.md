# Regressions, counterexamples and unresolved boundaries

## Demonstrated candidate limitation: wrong-entity slot saturation

`test_scope_distractor_saturation_is_an_explicit_candidate_limitation` uses only
synthetic source fixtures. The question asks Cedar's 2022 energy. One original
paragraph states `Cedar consumed 4 kWh during 2022.` Seven wrong-entity paragraphs
share the year and more generic question words. Current lexicographic score is:

1. Count numeric/alphanumeric question anchors present.
2. Count all non-stopword question tokens present.
3. Count missing-description tokens present, then stable source IDs.

The wrong paragraphs beat Cedar on generic overlap. All six added packet slots
are filled by wrong-entity evidence; the target paragraph is omitted despite
being traversed. This directly falsifies an unconditional claim that bounded
lexical recovery prevents irrelevant scope from dominating. The test deliberately
asserts this limitation so it is not hidden by a broad "154 tests passed" claim.
It is **not** a measured deterioration of an original Kaggle answer.

## Existing proof boundary: general entity/year/header semantics

Two synthetic cases show `evaluate_source_bound` can accept a source-valid 9 kWh
for Birch instead of Cedar, or 2021 instead of requested 2022, when the supplied
proof claims relevance. Membership/numeric/unit tests are not semantic entailment.
Same-unit wrong header labels can have the same limitation. The incompatible-unit
column test correctly rejects liters-as-kWh, but cannot certify every table row.
No false promise that pure TAGOP interval grouping imported the trained tagger.

## Contradictions and fallback

The conflict test preserves both original contradictory contexts and an injected
insufficient scientific proof. It verifies no answer is manufactured by recovery;
it does not establish that the LLM detects all contradictions. Existing
`unverified_native_fallback` may return the old native answer after proof failure.
This behavior was deliberately not relaxed or tightened in this intervention.

## q222 unresolved source-document boundary

The recovered packets add 11976 prompt bytes without adding the required Gao
table. No new answer/citation gain is measured. A new reranker over those same
eligible documents cannot by itself repair absent-document recall. Initial query
candidates must be logged before selecting a broader recall intervention.

## No demonstrated gain for q133

The target rate passage already exists in saved proof contexts. Additional 13598
prompt bytes are not a new successful repair and may be unnecessary cost.
The existing exact-rate check remains tested; do not duplicate it.

## q243 coverage gain, not an accepted answer improvement

The correct Dodge passage is recovered for +18158 rendered bytes. No fresh model
answer, official score or citation F1 was generated. The source-only result is
the strongest support for testing the mechanism, not proof it is competitive.

## Final status

- Final focused software suite: no failed assertions (154 passed).
- New paid answer regressions: **not measured**, not zero.
- Known candidate safety/selection limitations: explicit above.
- Production acceptance: **HOLD / NOT ACCEPTED**. Do not promote, repin frozen
  source policies or rerun the 317 questions. Next scope-aware candidate selection
  should be a separately documented intervention, not an automatic addition here.
