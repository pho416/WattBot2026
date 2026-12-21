# Raster method comparison (Stage 13B)

## Setup
- **Benchmark:** `RASTER_BENCHMARK_MANIFEST.json`. References were frozen before any method ran. It holds:
  - q511 (the diagnostic case);
  - 10 independent positives, P01–P10, across 9 documents (line, bar, bar+line, dual-axis, log-axis and multi-series charts);
  - 7 negative controls, N01–N07: a photo, a diagram, a UI screenshot, a map, a box plot, a fractal and a donut chart.
- **Extractor inputs:** the lossless embedded PNG plus the caption. References and gold answers were never given to an extractor. Gold was read only after scoring (q511).
- **Scoring:** `repro/stage13/raster_eval.py`. Per-figure results are in `RASTER_EVALUATION.json`; raw outputs are in `RASTER_EXTRACTION_RESULTS.jsonl`.

## Methods actually run
| Family | Method | Run | Notes |
|---|---|---|---|
| 1 Classical | `classical_hue_tracking_v1` (`repro/stage13/raster_classical.py`) | yes, all 18 images | numpy + Pillow; no OCR, so no axis calibration and no values |
| 2 Chart-to-table | DePlot `google/deplot@6e76d624`, CPU, greedy, model-card prompt | yes, all 18 images | 0.3 B Pix2Struct |
| 3 VLM | Qwen2-VL / ChartGemma class | **not run** | user approved DePlot only; GPU plan in `RASTER_RESOURCE_FEASIBILITY.md` |

## Results (independent positives P01–P10 unless stated)
| Metric | Classical | DePlot |
|---|---|---|
| Figures with any series output | 5/10 (line charts only; NO_PLOT_FRAME on P03, P06; bars on P05, P07, P10 unsupported) | 10/10 |
| Mean series recall | 0.34 (colour-level) | 0.85 (name-level) |
| Values within tolerance | not produced | **32/61 (52%)** |
| Trend direction correct | 6/6 (where a track was found) | 9/10 |
| Pairwise relations correct | 0/2 (P01 orange series not tracked; P10 bars) | 1/2 (P10 correct, P01 wrong) |
| **Negative controls with false output** | **2/7** (N01 photo, N03 UI screenshot) | **7/7** (every negative yields a numeric "table") |
| Latency per image (CPU) | median 0.12 s, max 3.8 s | median 144 s, max 844 s |
| Peak RSS | <0.2 GB | ~2.4 GB |

### Per-figure notes (DePlot)
- **P03, exact printed labels:** 9/10 correct. GPT-3 peak chip power was emitted as 330 instead of 300. The model copied the neighbouring measured value, so the one relation that matters (330 > 300) is lost.
- **P05, bar chart:** 5/5 values within tolerance.
- **P06, dual axis:** fails.
  - Google and Facebook drop to 0.12–0.13 from 2013 onward, which is impossible for PUE.
  - Industry Average was read on the left axis (~1.3–1.5) instead of the right axis (2.5 → 1.57), the documented hazard.
  - The multi-line header also breaks the parser, so series recall scores 0. The values are wrong regardless of parsing.
- **P10, log y-axis:** values emitted as 2.2/3.7/4.4 (×100 magnitude lost), so 0/6 values. It also adds a spurious "GPU" column duplicating V100. The ordering A100 > V100 is correct.
- **P08, step profile:** 23 rows, 1/5 plateaus within tolerance, 844 s.
- **Negatives:** DePlot always emits a table.
  - N01 (mineral photo): "1241.0, 1235.0, …".
  - N06 (fractal): a 2-row table.
  - N05 (box plot): plausible-looking per-model numbers.
  - N07 (donut): printed labels transcribed; acceptable content, but still not x-y data.
  - It has no abstention behaviour.

### Per-figure notes (classical)
- It finds coloured line tracks and their vertical ordering with pixel precision when a plot frame is detected.
- It names series only when the caption states "<colour> line … represent(s) X". Only q511 had such a caption among the 11 line figures.
- Failure modes:
  - multi-series legends outside the plot (P09: 1/5 colours tracked);
  - marker-only or short series (P01 orange);
  - frameless or dual-axis plots (P06);
  - all bar charts.
- False positives: orange mineral veins in a photo (N01) and a blue UI bar (N03) pass the frame and colour gates.

## q511 (diagnostic)
See `Q511_FIGURE_TRACE.json`.
- Both methods recover the decisive relation: Evolved Transformer above Transformer throughout the plotted range.
  - Classical: 322/322 columns, 0 crossings, both increasing, names from the caption.
  - DePlot: 5/5 rows, but with an invented x grid and a spurious late decline, and 4/8 values in tolerance.
- The post-hoc gold answer (FALSE) is consistent.
- **Evidence level: diagnostic-case improvement only.**

## Verdict
| Method | Diagnostic (q511) | Independent positives | Negative rejection | Integrable? |
|---|---|---|---|---|
| Classical | recovered | trend/order only on simple line charts (5/10 figures) | 5/7 | **No.** Too narrow, no values, 2 false positives |
| DePlot | relation recovered, values approximate | 52% values; fails on dual axis and log axis; flips a printed-label relation | **0/7** | **No.** Hallucinates on every non-chart; inserting its output would inject fabricated numbers |
| Classical gate → DePlot | — | gate drops P03 and P06 | still admits N01 and N03 | **No** |

**BD_C2_VR is not proposed.** No raster method validated on both independent positives and negatives. A chart/non-chart classifier with measured precision would be a prerequisite, plus OCR axis calibration for values. Neither is available offline here.

---
## Addendum (final focused run): Small VLM, a larger classification set, and a trend-scorer audit

### Classification set (new, frozen before any VLM run): `RASTER_CLASSIFICATION_SET.json`
- **Contents:** the 18 benchmark images plus **40 images drawn uniformly at random** (seed 20261124) from the 539 inventory images outside the benchmark, all labelled by visual inspection.
- **Classes:** 24 supported charts (line, bar or line+bar on Cartesian axes), 12 unsupported charts (scatter, area, box, donut, radar, heatmap), 22 non-charts.
- **What this fixes:** 7 negatives cannot support a 95%-precision claim. Rejecting 6/7 negatives is not 95% precision.

### SmolVLM-500M-Instruct
- **Setup:** `HuggingFaceTB/SmolVLM-500M-Instruct@753c1752`, Apache-2.0, sha-verified. CPU, greedy, default processor, bounded generation.
- **Inputs:** image plus a fixed generic prompt; no caption and no reference.
- **Prompts:** pre-declared and not revised after outputs were seen.
- **Results:** `RASTER_VLM_RESULTS.jsonl` (raw) and `RASTER_VLM_EVALUATION.json` (scored).

| Capability | Result |
|---|---|
| A. Data chart vs non-chart (58 images) | precision 0.571, recall 0.556 (chance level). **It never answered "no"**: 0/22 non-charts rejected; photos got a bare "Yes." |
| A. Chart type / eligibility | 33/58 outputs copied the whole TYPE option list; 23 ignored the format. Supported-chart eligibility recall 0/24 |
| A. Dual / log axis flags (on true charts) | dual 0/3; log 3/5 detected, with 16 false log flags |
| B. Structure (11 benchmark charts) | free prose ignoring the format; y-axis title 0/11; legend–colour association 0/23; axes swapped (P03: "x-axis is labeled Power (Watts)") |
| C. Qualitative (11) | trends 0/21, highest series 0/7, crossing 0/5. q511 alternates "decreasing / increasing" in a loop; P05 degenerates into repeating "WATER" |
| D. Numeric (11) | header rows only, 0 values. P03 prose misreads T5 as 330 W (reference 310) |
| Latency / memory (CPU, 4 threads) | median 32 s per prompt (A), max 70 s; peak RSS 3.38 GB; about 900–1,000 input tokens per image |

**Verdict.** SmolVLM-500M runs on this CPU, but it cannot classify, describe structure, give qualitative relations or produce values. It fails each capability independently.
- **Classical + VLM structure combination: not tested.** The prerequisite failed: VLM structural metadata (series names, colours, axis orientation) was 0% correct, so there is nothing reliable to pass to the geometry extractor.
- **Agreement between two methods** was not used as evidence anywhere.

### Trend-scorer audit (local reversals)
The original DePlot trend scorer compared endpoints only. Re-auditing DePlot's tables against references that are monotone:

| Figure / series | Endpoint scorer | Local reversals the figure does not have |
|---|---|---|
| q511 Transformer | "correct" | **2** (28.91 → 28.77 → 28.54) |
| q511 Evolved Transformer | "correct" | **2** |
| P02 FedClass | "correct" | 1 |
| P09 eps=0.5 / eps=5 / eps=15 | 2 "correct" / 1 wrong | 1 each |
| P01 (both), P04 | correct | 0 |

The endpoint scorer **does not detect** spurious local declines. DePlot's trend score of 9/10 overstates trend fidelity. Counting any reversal as an error makes DePlot's trend accuracy **6/10** (FedClass, eps=0.5 and eps=5 become errors; eps=15 was already wrong).

## Final raster comparison
| | Classical | DePlot | SmolVLM-500M |
|---|---|---|---|
| Non-chart rejection | 5/7 (benchmark) | 0/7 | 0/22 (larger set) |
| Chart coverage | simple coloured lines only (5/10) | all types emitted, often wrong | format-noncompliant |
| Legend / series binding | only from caption colour phrases | names from legend (0.85 recall) | 0/23 |
| Trend fidelity | 6/6 on tracked lines (pixel-exact) | 6/10 when reversals count as errors | 0/21 |
| Values | none (no OCR) | 32/61 within tolerance; dual- and log-axis failures | 0 |
| CPU latency | 0.1 s | 144 s median | 32 s median |

**No validated raster mechanism. BD_C2_VR is not built.** Vector figure recovery (BD_C2_V) is retained alone.

**Implemented and supported figure capabilities, exactly:** Stage 12 scoped figure ties for **vector** figures whose values exist in the PDF text layer (BD_C2_V). No raster capability is integrated.
