# Stage 10B1 deviations and exposure log

## Changes after the pre-registration, before the extractor freeze (`EXTRACTOR_FREEZE.txt`)
1. `CAPTION_RE` now requires `.` or `:` after the figure number. Reason: a body paragraph beginning "Fig. 6 shows ..." on the *seen* page was detected as a caption. Generic; made before any held-out/unseen extraction.
2. Caption-bounded `figure_regions()` added. Reason: on the *seen* page, a whole-page legend pool made Fig. 5/Fig. 6 legend colours ambiguous (correctly fail-closed). Generic; made before held-out/unseen extraction.
3. Two synthetic test fixtures fixed (log fixture was not log-spaced; offset fixture drew bars above the plot). The extractor's behaviour on both was already correct.

## Changes after held-out / unseen results were seen
- **None to the extractor, sidecar or thresholds.** `EXTRACTOR_FREEZE.txt` hashes verify unchanged.
- `repro/stage10b1/integrate_q565.py`: one Python syntax error fixed before its first successful run (helper extracted). No logic change.

## Exposure disclosure
- Xia Fig. 5 is a seen case (old stage10b scripts read; geometry inspected to understand matplotlib PDF encoding).
- Xia Fig. 6 shares page 5: one whole-page debug run printed its extraction output (no reference values). No change was made in response; its Mixtral-panel abstention is unpatched.
- Low-resolution renders of xia2024 p5 and greenserv2026 p8 were viewed before freezing (chart-type classification only).
- While transcribing Xia Fig. 5 author values (after freeze) the old `AUTHOR_DATA_AVAILABILITY.md` quoted the benchmark q565 label row. It is not used by any pipeline code and appears nowhere in the integrated request (checked).
- Unseen pages were viewed only *after* `EXTRACTION_RESULTS.jsonl` and `EVALUATION_RECEIPT.json` were written, for the informational visual audit below.

## Informational visual audit (not a pre-registered oracle; does not change the decision)
| Chart | VERIFIED values | Visual check |
|---|---|---|
| xia2024 Fig. 6 / Mamba | 5 totals (±10.5 µs) | consistent with render; components unnamed (legend colour conflict) |
| han2026 p49 Figure 6 | 2005 total + 3 named components | consistent with render, **but region truncated**: single-column page, caption assigned to left half-column, so 2020/2024 bars were never seen |
| talukder2026 p10 Figure 15 | 20 totals (±0.25) | all categories and heights consistent with render; **y-axis title/unit not discovered** (record has unit = null) |
