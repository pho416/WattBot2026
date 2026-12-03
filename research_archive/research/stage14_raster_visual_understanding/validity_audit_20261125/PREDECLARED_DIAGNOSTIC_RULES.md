# Predeclared diagnostic scoring rules (validity audit)

Frozen 2026-11-25 ~20:05 before any alternative score was computed.

**Disclosure:** the auditor had already read some raw outputs (ChartVerse P01, P04, P07, P10, P02; Qwen and ChartVerse P08) before writing these rules. The rules are therefore not blind. To limit tuning, every rule is (a) a generic format or binding convention, (b) applied to every arm and every eligible figure, (c) uses the unchanged Stage 14 tolerances, alignment and references, and (d) is reported as a separate ablation so its individual effect is visible. The original strict metric (D0) remains the primary result and is not modified.

## D0 — strict (unchanged)
`repro/stage14/evaluate.py` as executed at 19:29. Reproduced by importing the unchanged module.

## D1 — format-normalized (three independent switches, each also reported alone)

- **D1a JSON repair (VLM arms R1, R2).** Applied only when the unchanged `answer()` returns no schema object. Step 1: replace bare tokens of the form `a^b` (digits) outside strings with their numeric value. Step 2: quote bare alphanumeric tokens inside arrays that are not JSON literals (for example `7B` becomes `"7B"`). Step 3: if still unparseable, take the longest prefix ending before a top-level `,` at depth 1 and close it with `}`. The first parseable schema object is used. Outputs consisting of degenerate repeated tokens remain unparseable. A truncated output therefore contributes only fields that were completed before truncation.
- **D1b categorical tick-index resolution (VLM arms).** For categorical reference figures only: if every x of a predicted series is an integer `k` with `0 <= k < len(axes.x.ticks)` and every tick is a non-numeric string, replace x by `ticks[k]`. The mapping is provided by the same output; no reference value is used.
- **D1c symmetric single-series positional binding (all arms).** The existing table-only rule (one reference series, exactly one emitted series, figure is not P05) is extended unchanged to VLM evidence outputs.

## D2 — representation-aware, model-implied (continuous-x figures only)

For P01 (log10 x), P02, P04, P06, P08, P09, and for every arm: after D1 binding, if strict alignment leaves a reference point missing, evaluate the bound series' piecewise-linear interpolant at the reference x (log10 x for P01), only if the reference x lies strictly inside the range of the series' emitted x values (no extrapolation). If the reference x coincides with a duplicated x (vertical step) the value is ambiguous and stays missing. Use the unchanged y tolerance. Points credited this way are labelled `interpolated_model_implied`, never source-verified, and are reported separately from strict matches. Categorical figures are unaffected.

## D3 — P08 dense source trace (P08 only, diagnostic)

Compare each arm's bound P08 series, read as a piecewise-linear function within its emitted range, to the pixel-traced source curve (`experiments/P08_pixel_trace.json`) at every 0.5 s from 0 to 50 s, using the unchanged P08 tolerance of 0.8 W. Report the fraction within tolerance over the full 0–50 s domain (uncovered positions count as failures) and list the error intervals. This is single-figure evidence and cannot support a general claim.

## Reporting
Report D0, D1a, D1b, D1c, D1 (all three) and D1+D2 for every arm, both conditional on executed requests and on the full 74-point denominator. Pair arms on identical references.

## Amendment A1 (added after observation; not predeclared)
While verifying D1a, ChartVerse P10 was found to contain a complete JSON object followed by `</think>` and a free-form analysis that exhausted the budget. The unchanged `answer()` reads only text after the last `</think>`. Variant `D1_all_format_plus_prethink` additionally lets D1a parse the text before the first `</think>` when nothing parseable follows it. Because this was added after seeing the case it benefits, it is reported separately and is never used as the headline diagnostic.
