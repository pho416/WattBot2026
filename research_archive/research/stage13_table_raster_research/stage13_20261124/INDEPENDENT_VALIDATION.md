# Independent validation (Stage 13)

**Rule from the brief:** independent evidence, not repair of q222 or q511 alone, decides integration.
- Independent sets were frozen before any configuration or method ran.
- Untouched answer-evaluation holdouts were **not** used.
- Gold answers were read only post hoc (q511).

## 13A: table / lexical retrieval
| Item | Value |
|---|---|
| Set | `EVAL_MANIFEST.json`: 50 independent in-scope questions (39 node-judged), 5 regression controls, 5 out-of-scope (reported only) |
| Diagnostic repairs | q222 via depth 64 (R2) and via BM25L (L1) |
| Independent end-to-end gains | **R2: 0. L1: 0** |
| Independent end-to-end regressions | **R2: 0. L1: 1** (q469: second operand group lost) |
| Control regressions | 0 / 0 |
| Request churn (independent) | R2 46/50 changed, 134 off-gold-document additions; L1 50/50 changed, 194 off-gold additions |
| Lexical-stage independent recall@16 | FTS5 0.773 → BM25L 0.909 (no @16 losses). **Does not transfer:** every gained question already had its evidence in the R0 request |
| Verdict | **Not validated.** No BD_C2_R |

## 13B: raster chart understanding
| Item | Value |
|---|---|
| Set | `RASTER_BENCHMARK_MANIFEST.json`: 10 independent positives (P01–P10, 9 documents, line / bar / dual-axis / log / multi-series) + 7 negatives (N01–N07) |
| Diagnostic repair | q511: both methods recover "Evolved Transformer above Transformer throughout the plotted range" (gold FALSE, consistent, read post hoc) |
| Classical, positives | series found on 5/10 (line charts only); trends 6/6 where found; relations 0/2; no values |
| Classical, negatives | **2/7 false positives** (photo N01, UI screenshot N03) |
| DePlot, positives | 10/10 emitted; values 32/61 within tolerance; trends 9/10; relations 1/2; fails dual-axis P06 and log-axis P10 values; flips the P03 GPT-3 printed label (330 vs 300) |
| DePlot, negatives | **7/7 false positives** (a numeric table for a photo, a fractal, a map, …) |
| Verdict | **Not validated.** No BD_C2_VR |

**Figures understood (independent):**
- DePlot reads the tables of simple bar charts well: P05 5/5 values, P07 3/4, P03 9/10 printed labels.
- Classical recovers trend and ordering on simple coloured line charts: P02, P04, P08.
- No method handled dual axes (P06), log axes (P10 values), or legends outside the plot (P09: classical 1/5 colours; DePlot 3/8 values).
- Neither method can tell a chart from a non-chart reliably. Usable output would therefore need a gate with measured precision, which does not exist here.

## 13C: integrated
See `INTEGRATED_OFFLINE_ABLATION.csv`. It rebuilds BD_C2, BD_C2_V, BD_C2_R and BD_C2_R_V on the verified extraction cache, with each rebuild hash-checked against the uncached run. BD_C2_L rows are included as rejected references.

---
## Final addendum
**13A.**
- F1 (BM25+BM25L RRF) gains q516 and recovers q222, with 0 losses on independent, control and out-of-scope questions, and less churn than depth 64.
- L2 (BM25L@64) repeats the q469 regression.
- **F1 is selected as the only retrieval challenger.** Independent evidence: 1 gain out of 39 judged in-scope questions, 0 regressions.

**13B.**
- SmolVLM-500M fails classification on a 58-image set (it never rejects a non-chart), and fails structure, qualitative and numeric extraction on the 11 benchmark charts.
- The trend-scorer audit shows endpoint scoring hides local reversals (DePlot's trend accuracy drops from 9/10 to 6/10 when local reversals count as errors).
- No raster mechanism validated.
