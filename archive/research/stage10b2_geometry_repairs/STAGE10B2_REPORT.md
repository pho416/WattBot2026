# Stage 10B.2 — focused vector-chart geometry repairs

**Status: `STAGE10B2_PARTIAL`.** Both geometry defects are fixed with document-independent logic. q565 end-to-end figure propagation is blocked by a selection tie: a newly VERIFIED, correct Xia Fig. 4 ties Fig. 5. The Stage 10B.1 scientific result remains **`SOURCE_SPECIFIC_FEASIBILITY_ONLY`**; no generalization claim is made.

## Root causes
1. **Han2026 Fig. 6 clipping.** `figure_regions()` inferred a page *column* from the caption alone. The caption is narrow (268 pt < 0.6 × 612 pt) and its centre (305.1) is just left of the midline, so the region became x ∈ [0, 306]. The chart's drawings span x = 188–422. Drawing geometry was never used.
2. **Xia Fig. 6 merged labels.** The PDF writes `Sparse(bsz=10)`, a 4.0 pt space span and `Sparse(bsz=32)` on one text line. The label band used `get_text("dict")` lines, so 5 bar groups met 4 labels, and the panel abstained.

## Changes (`wattbot/figure_vector_extractor.py` only, among runtime code)
- **Regions from geometry.** Drawing and image boxes are clustered (8 pt gap). For each caption, the region spans the clusters inside its vertical band (previous overlapping caption → caption) that overlap the caption horizontally, grown transitively, plus a margin of 8% of page width. There is no half-page assumption.
- **Incompleteness guard.** Drawing or text objects that cross the region boundary are recorded. If any touches a panel's plot box or label band, the panel is `INCOMPLETE: region_clipped`. A partial chart can no longer be VERIFIED.
- **Word-box label association.** A label-band text line is split only when it spans ≥ 2 bar-group centres. Each boundary must fall in a word gap lying between adjacent centres. If there are several candidate gaps, the widest must be ≥ 1.5× the next; otherwise the panel abstains. Lines under ≤ 1 centre are never split, so multi-word labels stay intact.
- **Tie abstention.** A label whose nearest and next-nearest group centres are within 0.1 × pitch is ambiguous.
- All Stage 10B.1 thresholds are unchanged. The four new structural constants were set before any real chart was rerun.

## Before / after (`BEFORE_AFTER.csv`, `EXTRACTION_RESULTS_AFTER.jsonl`)
| Chart | Stage 10B.1 | Stage 10B.2 | Explanation |
|---|---|---|---|
| han2026 p49 Fig. 6 | VERIFIED (partial: region x 0–306, 2 bar columns) | INCOMPLETE `category_assignment_ambiguous` (region x 139–471, **4 bar columns**) | Clipping fixed. A third, separate defect is newly exposed: the x-axis title "Year" (8.5 pt below the baseline) lies inside the label band (band height 9.2 pt) and is equidistant from the 2013 and 2020 groups, so the tie rule abstains. Not fixed: out of scope, and it would be tuned on this chart. |
| han2026, old 10B.1 region replayed | (VERIFIED partial) | INCOMPLETE `region_clipped` | Guard works |
| xia2024 Fig. 6 Mixtral | INCOMPLETE `category_assignment_ambiguous` | **VERIFIED**, all 5 categories | Merged line split at the bar-aligned gap. Totals ≈ 1861 / 5567 / 1808 / 2637 / 5014 µs (±31); consistent with the render. No independent oracle. |
| xia2024 Fig. 6 Mamba | VERIFIED | VERIFIED, values identical | — |
| xia2024 Fig. 5 | VERIFIED | VERIFIED, values identical | — |
| xia2024 Fig. 4 (q565 collection) | INCOMPLETE | VERIFIED (Forward/Backward/Optimizer) | Values consistent with the render (Mixtral Sparse(bsz=1) ≈ 2.87 s) |
| talukder2026 Fig. 15 | VERIFIED (+1 panel `no_bars`) | VERIFIED, identical values (+2 panels `region_clipped`) | The margin reaches parts of a neighbouring chart, which now abstain |
| talukder2026 Fig. 17 | INCOMPLETE | INCOMPLETE (+`region_clipped` panel) | Same cause |
| lazzaro2023 Figs. 1–2 | `no_numeric_y_axis` | `stack_inconsistent` | Wider region now reaches the y-axis; still abstains |
| santos2022 Fig. 1 | `no_numeric_y_axis` | `category_assignment_ambiguous` | Same |
| argerich2026 Fig. 2 | `no_numeric_y_axis` | `nonlinear_or_ambiguous_axis` | Same |
| greenserv2026 Fig. 2, wang2019a, argerich Fig. 1, talukder Figs. 14/16 | INCOMPLETE | unchanged | — |

All reruns are repeat-identical. These unseen pages were already exposed in Stage 10B.1, so these results are diagnostics, not generalization evidence.

## q565 regression and integration
- Xia Fig. 5: all values identical to Stage 10B.1. Under the author oracle (applied post-extraction), 45/45 are within tolerance and 45/45 intervals cover the reference. q565 bar = 1.97018 ± 0.0195 s.
- **Integration: FAIL (selection).** Xia Fig. 4 "Mixtral" and Fig. 5 "Mixtral" both match the question on 5 tokens with unit "seconds". `select_record` abstains on ties, so no figure evidence reaches the request. The tie is semantic: Fig. 4 is per-step time (2.87 s), Fig. 5 is per-layer time (1.97 s). Preferring Fig. 5 would tune on the benchmark answer.
- Insertion mechanics are intact (`INSERTION_MECHANICS_CHECK.json`, forced Fig. 5 record, not a selection result): the final request is byte-identical to Stage 10B.1 (sha256 `a02c6f32…`, 175,617 wire bytes), and the 3/3 cross-document controls are rejected.

## Negative controls
Text-only page: `no_numeric_y_axis`. Raster image: `raster_only`. GreenServ Fig. 2a/2b: both `category_assignment_ambiguous`. Cross-document: 3/3 rejected. Synthetic: midway label, ambiguous merged line and clipped region all abstain.

## Known limitations
- Captions on the same baseline are merged into one text block by PyMuPDF, so only the first is found.
- The 8% margin can include fragments of neighbouring charts; those abstain rather than mis-measure.

## Smallest next steps (each needs its own decision)
1. q565 selection: allow inserting all tied VERIFIED records within the byte budget (currently max 1), or add a semantic disambiguator. This is a figure-evidence design decision, not a geometry fix.
2. Restrict the label band to the first text row below the baseline (the Han2026 "Year" axis-title capture). Validate on fresh, untouched charts.
