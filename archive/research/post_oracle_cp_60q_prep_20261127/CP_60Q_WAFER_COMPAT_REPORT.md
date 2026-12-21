# CP vs Wafer backbone: matched 60q result

All 60 paired answers are available. Settled spend is $0.052125372, with $0.008842312 reserved for the interrupted q057 request; total committed $0.060967684, highest observed pre-dispatch committed-plus-reservation $0.070725288, under the $0.09 cap. The q057 request was not retried, and its outcome/charge remains unresolved. A compatible historical Wafer response supplies both matched q057 cells.

## Primary paired results

| Measure | Matched backbone | CP |
|---|---:|---:|
| Official weighted score | 0.9184 | 0.9234 |
| Answer correctness | 56/60 | 56/60 |
| Mean citation F1 | 0.8611 | 0.8889 |
| False abstentions | 1 | 0 |

Paired score delta is +0.0050. The frozen unpinned PRV + R_v2_tbl historical reference is 0.8934; it is not the primary matched comparator. The new backbone comparator is mixed fresh and conditional historical reuse, not 60 newly generated pinned responses.

## All paired wins and losses

| QID | Backbone → CP score | Backbone answer → CP answer | Finding |
|---|---:|---|---|
| q052 | 1.0000 → 0.2500 (-0.7500) | 2.9 → 2.907 | Regresses under official tolerance: gold 2.9, CP outputs 2.907. |
| q176 | 0.0500 → 1.0000 (+0.9500) | estimation of AI energy consumption and informed energy-efficiency choices → transparency and accountability | Corrects the answer and source; screened CP response reused. |
| q183 | 1.0000 → 0.2500 (-0.7500) | 2.907 → 2.9 | Regresses under official tolerance: gold 2.907, CP outputs 2.9. |
| q252 | 0.0500 → 0.9000 (+0.8500) | is_blank → 4 | Corrects abstention; adds Morrison citation alongside gold GAO; screened CP response reused. |

There are 2 answer corrections (q176, q252) and 2 regressions (q052, q183). No false-abstention regressions occurred. Numerical canonicalization remains on HOLD; no output was rewritten.

## Reuse sensitivity

Excluding 15 pairs with a selected screening response leaves 45 exposed development questions. Backbone 0.9474; CP 0.9141; delta -0.0333; correct answers 43/45 vs 41/45; mean citation F1 0.9185 vs 0.9185; false abstentions 0 vs 0. The sensitivity excludes both gains and retains both losses. The excluded IDs and full per-cell results are in the JSON artifact. This is not a held-out set.

## Guards and limitations

q004 returned 40 in both matched cells (score 1.0000 each), whereas the historical frozen backbone response was 40.1 (score 0.2500). Its historical regression remains unwaived and unresolved; the new responses do not erase it.

Of 99 unique request groups, 15 use exact pinned-SHA responses, 57 use historical Wafer responses accepted as conditionally compatible, and 27 are newly generated pinned Wafer responses. Historical model-visible messages and requested inference parameters match, but their endpoint/backend revision was not attested. Screening reuse, routing uncertainty and generation variance limit causal interpretation. The four accepted 77q proxy evidence displacements (q092, q194, q241, q437) remain risks; aggregate recall did not detect a gold-group loss.

CP remains unchanged. S, B and numerical canonicalization remain on HOLD. No promotion, architecture change, zero-touch exposure, retry or Stage 19.
