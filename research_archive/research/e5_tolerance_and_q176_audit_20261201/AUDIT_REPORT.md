# q176 historical split and offline tolerance backtest

Zero paid calls and zero local inference; cumulative committed spend remains **$0.571698360**. This is an offline counterfactual over the previously exposed 59-question historical sample pools; production E5 was not changed.

## q176 frozen request

**Question:**

> What does limited availability of energy-reporting data weaken, in an analysis of AI regulation?

**answer_unit:** `is_blank`

| Sample | answer_value | answer | official_score |
|---:|---|---|---:|
| 1 | `transparency and accountability` | Limited availability of energy-reporting data weakens transparency and accountability, and thereby the potential for public oversight and market responses. | 1.0 |
| 2 | `public oversight and market responses` | It weakens public oversight and market responses. | 0.25 |
| 3 | `transparency and accountability, and the potential for public oversight and market responses` | Limited availability of energy-reporting data weakens transparency and accountability, and the potential for public oversight and market responses. | 0.25 |
| 4 | `transparency and accountability` | Limited availability of energy-reporting data weakens transparency and accountability, and thereby public oversight and market responses. | 1.0 |
| 5 | `transparency and accountability` | Limited availability of energy-reporting data weakens transparency and accountability, and thereby public oversight and market responses. | 1.0 |

**The baseline was not unanimous.** The first three samples were three distinct answers: `transparency and accountability`, `public oversight and market responses`, and a combined formulation. Samples 4 and 5 repeated the first answer, giving it a third exact vote at sample 5. Historical E5 selected sample 1 after consuming all five.

## Method

Within each question, process samples in original order; scalar decimal syntax only; greedily assign to the first existing scalar cluster if within tolerance of every member (complete-link), otherwise create a cluster. Non-scalars use exact parser-output string equality. Stop on the first cluster reaching three; at five without a third vote use sample 1. Median-closest uses median of the winning cluster at stopping and earliest member on equal distance. Selection keeps the entire chosen response.

Complete-link prevents a chain of near numbers from merging endpoints that exceed tolerance; first matching cluster and earliest-member tie rules resolve otherwise ambiguous overlaps. Scalar detection accepts signed decimals and scientific notation; ranges, lists, categorical answers and `is_blank` remain exact parser-output strings. Numeric proximity does not imply equivalent precision or correctness. We use each saved response’s precomputed official score, so selected citations and other fields remain attached to that response. Baseline A0 selections and stopping counts were independently checked against all 59 saved historical prefixes.

| Tolerance | Member | Wins | Ties | Losses | Net Δ official score | Changed questions |
|---:|---|---:|---:|---:|---:|---:|
| 0.005 | earliest | 0 | 59 | 0 | 0E-17 | 3 |
| 0.005 | median_closest | 0 | 59 | 0 | 0E-17 | 3 |
| 0.01 | earliest | 0 | 59 | 0 | 0E-17 | 4 |
| 0.01 | median_closest | 0 | 59 | 0 | 0E-17 | 4 |
| 0.02 | earliest | 0 | 59 | 0 | 0E-17 | 4 |
| 0.02 | median_closest | 0 | 59 | 0 | 0E-17 | 4 |

### Tolerance 0.005, earliest

| QID | Old sample / answer / calls / score | New sample / answer / calls / score | Δ official |
|---|---|---|---:|
| q009 | 1 / `[117,129]` / 5 / 0.05 | 2 / `123` / 4 / 0.05 | 0.00 |
| q052 | 1 / `2.907` / 4 / 0.25 | 1 / `2.907` / 3 / 0.25 | 0.00 |
| q137 | 1 / `14.1` / 5 / 1.0 | 2 / `14` / 5 / 1.0 | 0.0 |

### Tolerance 0.005, median_closest

| QID | Old sample / answer / calls / score | New sample / answer / calls / score | Δ official |
|---|---|---|---:|
| q009 | 1 / `[117,129]` / 5 / 0.05 | 2 / `123` / 4 / 0.05 | 0.00 |
| q052 | 1 / `2.907` / 4 / 0.25 | 1 / `2.907` / 3 / 0.25 | 0.00 |
| q137 | 1 / `14.1` / 5 / 1.0 | 2 / `14` / 5 / 1.0 | 0.0 |

### Tolerance 0.01, earliest

| QID | Old sample / answer / calls / score | New sample / answer / calls / score | Δ official |
|---|---|---|---:|
| q009 | 1 / `[117,129]` / 5 / 0.05 | 2 / `123` / 4 / 0.05 | 0.00 |
| q052 | 1 / `2.907` / 4 / 0.25 | 1 / `2.907` / 3 / 0.25 | 0.00 |
| q137 | 1 / `14.1` / 5 / 1.0 | 1 / `14.1` / 3 / 1.0 | 0.0 |
| q156 | 1 / `1.45` / 5 / 0.9 | 1 / `1.45` / 3 / 0.9 | 0.0 |

### Tolerance 0.01, median_closest

| QID | Old sample / answer / calls / score | New sample / answer / calls / score | Δ official |
|---|---|---|---:|
| q009 | 1 / `[117,129]` / 5 / 0.05 | 2 / `123` / 4 / 0.05 | 0.00 |
| q052 | 1 / `2.907` / 4 / 0.25 | 1 / `2.907` / 3 / 0.25 | 0.00 |
| q137 | 1 / `14.1` / 5 / 1.0 | 1 / `14.1` / 3 / 1.0 | 0.0 |
| q156 | 1 / `1.45` / 5 / 0.9 | 1 / `1.45` / 3 / 0.9 | 0.0 |

### Tolerance 0.02, earliest

| QID | Old sample / answer / calls / score | New sample / answer / calls / score | Δ official |
|---|---|---|---:|
| q009 | 1 / `[117,129]` / 5 / 0.05 | 2 / `123` / 4 / 0.05 | 0.00 |
| q052 | 1 / `2.907` / 4 / 0.25 | 1 / `2.907` / 3 / 0.25 | 0.00 |
| q137 | 1 / `14.1` / 5 / 1.0 | 1 / `14.1` / 3 / 1.0 | 0.0 |
| q156 | 1 / `1.45` / 5 / 0.9 | 1 / `1.45` / 3 / 0.9 | 0.0 |

### Tolerance 0.02, median_closest

| QID | Old sample / answer / calls / score | New sample / answer / calls / score | Δ official |
|---|---|---|---:|
| q009 | 1 / `[117,129]` / 5 / 0.05 | 2 / `123` / 4 / 0.05 | 0.00 |
| q052 | 1 / `2.907` / 4 / 0.25 | 1 / `2.907` / 3 / 0.25 | 0.00 |
| q137 | 1 / `14.1` / 5 / 1.0 | 1 / `14.1` / 3 / 1.0 | 0.0 |
| q156 | 1 / `1.45` / 5 / 0.9 | 1 / `1.45` / 3 / 0.9 | 0.0 |

## q009 M1-Scope v2 samples

The values are `119.5`, `119.3`, and `[117,129]`. Their scalar relative difference is **0.1673640167364016736401673640%**; `119.5` and `119.3` cluster at all three tolerances, while the range remains a separate exact-string cluster. At all three tolerances and for both representative rules, the observed clusters contain two and one samples: **no cluster reaches three**, so E5 would request samples 4–5 and no response has yet been selected. A two-vote scalar cluster does not satisfy the unchanged three-vote stopping rule.

The JSON includes the per-scenario changed questions, their original and counterfactual selected samples, stop counts, exact score deltas and cluster membership. No additional calls were made.
