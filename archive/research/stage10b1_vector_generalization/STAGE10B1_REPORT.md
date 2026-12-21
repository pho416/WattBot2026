# Stage 10B1 — vector bar-chart generalization

**Decision: `SOURCE_SPECIFIC_FEASIBILITY_ONLY`** (mechanical result of the frozen rule in `PREREGISTRATION.json`; see `EVALUATION_RECEIPT.json`).

The independent extractor reproduces the seen Xia Fig. 5 exactly within its stated uncertainty, abstains on every negative control, and its q565 evidence reaches the final serialized BD+C2 request. Generalization is **not** demonstrated: no independent chart that it VERIFIED has an independent numerical oracle, and 3 of the 4 non-seen target figures, plus most unseen corpus pages, abstain.

## What was built
- `wattbot/figure_vector_extractor.py` — `extract_bar_charts(pdf, sha256, page, region=None)`, `figure_regions(page)`. It discovers numeric y-axes (tick labels + tick marks or gridlines, or label centres as a fallback), linear scale and fit residual, plot boxes, filled bar rectangles, stacks, groups, category labels (horizontal or rotated), legend colours, axis title/unit and caption. It has no document, page, coordinate, label or value constants. It fails closed with typed reasons.
- `wattbot/figure_evidence.py` — `FigureEvidenceRecord`, `records_from_extraction`, `render_record`, `select_record` (unit-gated, overlap-ranked, ties abstain), `collect_records` (cited documents × BD-visible pages only) and `insert_figure_evidence` (C2 insertion point, ≤4,000 extra bytes, ≤256,000 total, cross-document and hash guards).
- `repro/stage10b1/`: `scan_corpus.py` (frozen unseen selection), `run_extraction.py` (no oracle), `integrate_q565.py`, `evaluate.py` (oracle side only).

## Per-chart results (`EVALUATION_RECEIPT.json`, `CHART_VALUES.csv`, `POST_EXTRACTION_COMPARISON.csv`)
| Group | Chart | Status | Oracle | Result / reason |
|---|---|---|---|---|
| seen | xia2024 p5 Fig. 5 (2 panels) | VERIFIED | author table | 45/45 within tolerance, interval coverage 100%; q565 bar 1.9702 ± 0.0195 s vs 1.97018 |
| held-out | xia2024 p5 Fig. 6 | Mamba panel VERIFIED; Mixtral panel INCOMPLETE | none locally (author kernel table never transcribed) | Mixtral: PDF text merged two adjacent category labels → 4 labels / 5 groups → `category_assignment_ambiguous` |
| held-out | greenserv2026 p8 Figure 2 (a,b) | INCOMPLETE | — | 2a: hatch/overlay rectangles create overlapping bar spans, legend is hatch-only; 2b scatter: a square marker plus numeric x labels → ambiguous (abstained) |
| unseen | han2026 p49 Figure 6 | VERIFIED (partial) | no data labels | region truncated by the column heuristic on a single-column page |
| unseen | talukder2026 p10 Figure 15 | VERIFIED | no data labels | 20 bars; unit not discovered |
| unseen | talukder2026 p10 Figures 14, 16, 17 | INCOMPLETE | — | line charts / diagram / ambiguous |
| unseen | lazzaro2023 p7, santos2022 p9, argerich2026 p14, wang2019a p4 | INCOMPLETE | — | `no_numeric_y_axis`, `no_bars`, `nonlinear_or_ambiguous_axis` |
| control | xia2024 p1 text-only | INCOMPLETE | — | `no_numeric_y_axis` |
| control | xia2024 p5 embedded raster | INCOMPLETE | — | `raster_only` |
| control | cross-document (uncited doc, foreign PDF hash, manifest mismatch) | rejected | — | `ContractError` ×3 |

All runs are repeat-identical. There were zero false-VERIFIED values among the 45 oracle comparisons.

## Integration (`INTEGRATION_RECEIPT.json`, `FINAL_REQUEST_q565_BD_C2_FIGURE.json`) — PASS
The frozen BD+C2 q565 request (hash-matched to Stage 10A) gains one block, inserted before the answer-format tail: `[ref_id=xia2024] … figure evidence Fig. 5 panel "Mixtral"`, containing `Mixtral / Sparse(bsz=1): total 1.970 seconds (±0.020)`. The following were all verified on the decoded final wire request:
- original evidence prefix identical
- answer-format tail and Stage 9 contract identical
- system prompt and provider settings identical
- citation is an already-cited document with matching manifest hash
- inserted text equals render(record)
- no author or label strings present
- extra bytes within the figure budget; wire size ≤ 256,000
- deterministic

## Integration limitations
- Selection relies on lexical overlap and an exact unit-token match. "s" vs "seconds" would not match, and records without a discovered unit (talukder Fig. 15) are never selected.
- Only pages that BD already retrieved are scanned, so figures on unretrieved pages are unreachable.
- Values are rendered rounded to the uncertainty; the component uncertainty (2u) is not printed per component.
- Only one record is inserted, and it is inserted after C2 evidence. This was tested on q565 only; no paid native evaluation was run.

## Minimum next steps (new pre-registration required before any re-run)
1. Fix `figure_regions` for single-column pages: use the drawing-cluster extent instead of the caption's half-column.
2. Split merged category-label lines at span gaps, instead of trusting PDF line grouping.
3. Deduplicate overlay/hatch rectangles and recognise scatter markers as non-bars.
4. Discover units from axis titles split across spans.
5. Obtain independent oracles (author tables for Xia Fig. 6; unseen charts with printed data labels) and evaluate a fresh, untouched unseen sample.
