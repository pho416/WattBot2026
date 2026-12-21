# Official A/D score report

- Run: `run_20261121T202047Z_final_b78a5c5b`; scorer: unchanged `Score.py` SHA-256 `73f3099ae1e680f71abddc5be8a6fd462c693ad021289acf3022f261c7edd5c4`.
- Cohort: 9 frozen reserved holdout questions. Predictions SHA-256 `7a0cd80fd9b8adcee21b82cbca969620228032bc197947f5d8381bfa535841ed` was frozen before label loading.
- Official score formula is the repository scorer's unchanged weighted score (answer value 0.75, citation overlap 0.20, NA 0.05); exact score returned by `Score.py`.

| Metric | A_native | D_P | D ? A |
|---|---:|---:|---:|
| Correct | 5/9 | 5/9 | 0 |
| Answer Accuracy | 0.555556 | 0.555556 | +0.000000 |
| Citation Precision (macro) | 0.722222 | 0.722222 | +0.000000 |
| Citation Recall (macro) | 0.740741 | 0.703704 | -0.037037 |
| Citation F1 (macro) | 0.730159 | 0.711111 | -0.019048 |
| NA component | 1.000000 | 1.000000 | +0.000000 |
| Official Score | 0.612698 | 0.608889 | -0.003810 |
| False abstentions | 2 | 2 | 0 |
| Incorrect nonblank | 2 | 2 | 0 |

Paired official row-score outcomes: **A wins 2, D wins 1, ties 6**. Answer-correctness status was unchanged for all nine rows.

| ID | A answer | D answer | A refs | D refs | A correct | D correct | A/D citation F1 | Row outcome |
|---|---|---|---|---|---:|---:|---:|---|
| q446 | is_blank | is_blank | is_blank | is_blank | False | False | 0.000/0.000 | TIE |
| q016 | Scope 2 | Scope 2 | guidi2026;talukder2026;li2025b;han2026 | guidi2026;talukder2026 | True | True | 0.571/0.400 | A_WIN |
| q066 | is_blank | is_blank | is_blank | is_blank | True | True | 1.000/1.000 | TIE |
| q407 | 0.886 | 0.886 | jegham2025 | jegham2025 | True | True | 1.000/1.000 | TIE |
| q506 | system-level measurement | is_blank | mlperfpower2024 | is_blank | False | False | 1.000/0.000 | A_WIN |
| q440 | is_blank | increased water consumption required for cooling | is_blank | luccioni2025a | False | False | 0.000/1.000 | D_WIN |
| q423 | 8.2 | 8.2 | agl2025 | agl2025 | True | True | 1.000/1.000 | TIE |
| q467 | 336 | 336 | strubell2019 | strubell2019 | True | True | 1.000/1.000 | TIE |
| q393 | True | True | chung2025 | chung2025 | False | False | 1.000/1.000 | TIE |

These are exposed development labels on the frozen holdout subset, not a competition leaderboard or a generalization claim. Document-level citation validity was enforced; claim-level scientific support was not independently adjudicated.
