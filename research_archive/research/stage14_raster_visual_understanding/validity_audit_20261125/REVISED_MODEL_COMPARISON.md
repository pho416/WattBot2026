# Revised model comparison

All rows use the same 74 frozen independent points (P01–P10). q511 is diagnostic only and excluded. The unchanged Stage 14 evaluator gives **D0**. D1 / A1 / D2 are the diagnostic rules in `PREDECLARED_DIAGNOSTIC_RULES.md`. Sources: `experiments/FINAL_COMPARISON.json`, `experiments/FINAL_COMPARISON_PER_POINT.json`.

Corrected rows are audit diagnostics, not replacements for the published Stage 14 results:
- **R2c (ChartVerse, corrected runtime):** original Stage 14 records, except that the 8 runtime-invalid requests (P03, P05, P06, N04 classification and evidence: NaN or OOM) are replaced by reruns using a BF16 language model, FP16 vision tower and a 16/20 layer split. P05 additionally uses the predeclared 2 MP OOM recovery. Task, prompt, prefill, greedy decoding and budgets are unchanged. 69 of the 74 points still come from the original FP16 outputs.
- **R3c (PP-Chart2Table, FP32):** all 18 extraction requests rerun in FP32 on the same GPU, with the official PaddleX pipeline unchanged otherwise.

## Numerical recovery (full 74-point denominator)

| Arm | D0 strict | D1 format | D1 + A1 (pre-think JSON) | D1 + A1 + D2 (model-implied interpolation) | Wrong aligned (D0) | Non-chart/unsupported controls emitting numbers |
| --- | --- | --- | --- | --- | --- | --- |
| R0 DePlot (archived) | 21 | 21 | 21 | 24 | 12 | 7/7 |
| **R1 Qwen3.5-9B** | **57** | 57 | 57 | 64 | 3 | 1/7 (N05, an out-of-scope box plot) |
| R2 ChartVerse, as run | 8 (8/69 executed) | 26 | 32 | 38 | 4 | 0/6 executed |
| R2c ChartVerse, corrected runtime | 13 | 41 | 48 | 54 | 4 | 0/6 executed (N06 not executed) |
| R3 PP-Chart2Table, as run (FP16) | 2 | 2 | 2 | 2 | 8 | 5/7 |
| **R3c PP-Chart2Table, FP32** | **51** | 51 | 51 | 53 | 2 | 5/7 |

Post-hoc only (`experiments/D4_POSTHOC_UNIT_SUFFIX.json`): stripping a trailing unit from series names moves R3c from 51 to 52. P10 gains 6 (correct values under `V100 (Watts)` headers) and P05 loses 5 (MGD/MLD header collision). With P10 bound and P05 kept, R3c reaches 57, tying Qwen. P04 x-scale normalization (`0.5e9` vs billions) would add more. Neither adjustment was predeclared.

## Paired overlap on identical references

| Pair (rule) | Both | Only first | Only second | Neither |
| --- | --- | --- | --- | --- |
| Qwen vs ChartVerse-as-run (D0) | 4 | 53 | 4 | 13 |
| Qwen vs ChartVerse-corrected (D0) | 9 | 48 | 4 | 13 |
| Qwen vs ChartVerse-corrected (D1+A1) | 42 | 15 | 6 | 11 |
| Qwen vs Paddle-FP32 (D0) | 40 | 17 | **11** | 6 |
| Qwen vs DePlot (D0) | 20 | 37 | 1 | 16 |

Per-figure D0 (correct/points):

| Figure | Qwen | ChartVerse-corr. D0 | Paddle-FP32 | DePlot |
| --- | --- | --- | --- | --- |
| P01 log-x, 2 series | 10/10 | 0/10 (6 under D1) | 8/10 | 0/10 |
| P02 3 series | 5/12 | 0/12 (6 under D1) | **10/12** | 0/12 |
| P03 printed labels | 10/10 | 0/10 (10 under D1) | 10/10 | 9/10 |
| P04 | 5/6 | 0/6 | 1/6 (x in raw units) | 4/6 |
| P05 dual-axis bars | 5/5 | 0/5 | 5/5 | 4/5 |
| P06 dual-axis lines | 4/6 | 0/6 (1 under A1) | 2/6 | 1/6 |
| P07 | 4/4 | 0/4 (2 under D1) | 4/4 | 3/4 |
| P08 step profile | 0/5 (4 under D2) | 4/5 | 4/5 | 0/5 |
| P09 5 series | 8/10 | 4/10 | 7/10 | 0/10 |
| P10 | 6/6 | 0/6 (6 under A1) | 0/6 (6 post-hoc) | 0/6 |

## Classification (ChartVerse vs Qwen)
On the 31 classification requests where both produced valid output in Stage 14: Qwen F1 0.977 (P 1.00, R 0.955) and ChartVerse F1 0.957 (P 0.917, R 1.00). The corrected reruns add P03/P06 (correct type), N04 (correct rejection) and P05 (chart, correct). The 20 OOM'd CLS items were not rerun.

## Question-conditioned QA (Test C; n = 6, frozen; single run)
| Arm | Score | Errors |
| --- | --- | --- |
| Qwen, direct (screening config) | 6/6 | — |
| ChartVerse, official reasoning mode (published template, sampling, 16k budget) | 4/6 | RedPajama 45 J (truth 56); P08 drop at 20 s (the red guide; truth 23) |
| Qwen extraction-derived (post-hoc read-out) | 3/5 numeric | P08 at 37 s; ε=5 end |
| ChartVerse extraction-derived | 1/5 numeric | — |

## Reading of the ranking
1. **Qwen remains the strongest single feasible model** in every variant: D0 57, highest, with only 3 wrong aligned points; best rejection of non-charts; 6/6 QA. Its lead over ChartVerse shrinks from 49 points (D0 as run) to 9 (D1+A1, corrected runtime) but does not disappear. ChartVerse's QA mode does not close it.
2. **PP-Chart2Table is not a weak model.** In FP32 it is a close second (51, and ~57 with fair name binding), with the fewest wrong aligned points (2). It contributes 11 points Qwen misses under D0: P02 (+7) and P08 (+4). The P08 four are representation-driven, since Qwen's own polyline matches them under D2, so the source-grounded complementary signal is mainly P02 (3-series line with markers). Qwen's 17 unique points are P10 (6, binding), P04 (4, x units), P01 (2), P02 (2), P06 (2) and P09 (1). It has **no rejection behavior** (numeric tables on 5/7 controls), so it cannot be used without an upstream chart gate.
3. **ChartVerse's Stage 14 score mostly measured runtime and format failures.** Its corrected, format-tolerant score (48) is in the same range as Paddle-FP32. Its remaining genuine errors include the P06 dual-axis binding, P07 RedPajama and the P08 transition times.
4. **DePlot is unchanged** and remains clearly weakest among valid runs.
