# Executable official scoring analysis

The baseline **0.843 is an official score reported by the user**, not an accuracy
measurement or an independently retrieved leaderboard result. No hidden labels,
Kaggle login, paid inference, or evaluation against test gold occurred here.

Read source: [Score.py](../../../Score.py), SHA in BASELINE_MANIFEST.json. Both
the root and supplied raw scorer are fingerprinted. The executable `score`,
`row_bits`, `ref_prf`, `parse_listish`, `compare_lists`, `canon_text`,
`strip_unit_echo`, and `is_blank` govern this report; some nearby comments describe
superseded weights and are not authoritative.

## Actual headline

`mean(0.75 * value_correct + 0.20 * citation_F1 + 0.05 * clean_NA)`.

- Numeric scalars: `math.isclose`, relative **and absolute** tolerance `1e-3`.
  Near zero, absolute tolerance dominates; scaling every value by 1000 is not
  guaranteed to fail, especially zero and very small quantities.
- Categorical: lowercase, punctuation removal, collapsed whitespace and leading
  article removal. Extra semantic words and Boolean `True` versus `1` still fail.
- Parenthesized gold lists require all elements; numeric elements compare
  order-insensitively with tolerance. A single scalar cannot satisfy such a list.
- Two-number square-bracket gold ranges accept a scalar between endpoints with
  absolute endpoint tolerance. When both sides parse as collections, the same
  list comparison is used, even if submitted parentheses differ from gold square
  brackets. Preserve scientific range/list intent rather than exploit this.
- Citation sets: case-insensitive IDs; duplicates collapse to sets. Headline F1,
  **not** the Jaccard value returned by `row_bits['ref']`.
- NA: gold blank requires predicted blank for value credit. Clean-NA is always
  true on answerable rows, even on a false abstention; it is not answerability
  accuracy. On gold NA, the executable joined payload checks value/ref_id.
- Unit has zero weight; expected unit can influence numeric echo stripping.
  Physical conversion and scientific scale must still be verified independently.

## Fields that matter and important implementation caveats

`id` joins/checks row coverage; `answer_value` and `ref_id` determine weighted
credit. `answer_unit` is required and affects some parsing but has zero direct
weight. `explanation` must be nonempty but its scientific quality is not graded.
`answer`, `ref_url`, `supporting_materials`, and `Cohort` do not directly contribute
to this scorer's weighted result. The production CSV contract still validates them.

Although `row_bits` checks optional evidence fields when supplied, `score` joins
only value/unit/ref ID, so dirty URL/materials on an otherwise clean NA do not lose
official credit. This is a scorer-path observation, **not permission to fabricate
evidence**. Do not patch Score.py. Built-in per-type scores use legacy Jaccard;
DEVELOPMENT_METRICS.json instead invokes unchanged `score` separately on each
authorized subgroup to obtain official F1-weighted scores. Types overlap.

Unsupportedness is not a standalone semantic scoring component: a scientifically
unsupported but gold-matching value can receive credit. Track support independently.
Extra IDs are tolerated by the official scorer for split scoring; our CSV validator
requires the exact official set and order. Missing or duplicated IDs are rejected.

## Executed analytical marginal-loss experiments

Only 132 permitted labeled development rows were loaded after ID filtering; 64
locked and 49 frozen validation answers were never inspected. Every gold-control
row scored exactly 1.0. These are **oracle/mutation diagnostics**, not a model run.
Complete row-level results: SCORER_COUNTERFACTUALS.csv.

| Mutation of perfect authorized gold control | n | Mean score loss |
|---|---:|---:|
| Deliberately wrong value, refs preserved | 132 | 0.750758 |
| Completely wrong citation set | 132 | 0.200758 |
| Clean false abstention / answer on gold NA | 132 | 0.947727 |
| Scalar value multiplied by 1000 | 87 | 0.594828 |
| Correct Boolean encoded as True/False instead of 1/0 | 25 | 0.750000 |
| Gold bracketed range submitted as same parenthesized pair | 16 | 0.000000 |
| Dirty optional URL/materials on gold NA, value/refs blank | 2 | 0.000000 |

The first two means slightly exceed .75/.20 because two NA rows additionally
lose the .05 cleanliness term. Clean false abstention on an answerable row loses
.95; answering a gold NA with blank refs loses .80. Do not sum overlapping
counterfactual losses, interpret them as hidden error rates, or treat the zero
range mutation loss as a scientifically acceptable answer-contract policy.

Conditional score sensitivity: one percentage point of value accuracy contributes
.0075, and one point of citation F1 contributes .002, holding other terms fixed.
The single .843 leaderboard number does not identify any component or failure mix.
