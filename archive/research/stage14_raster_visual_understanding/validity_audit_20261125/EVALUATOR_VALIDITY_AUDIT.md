# Evaluator validity audit

Pipeline traced: raw output → `answer()` / `table_series()` → `generation_status()` → `bind()` (exact normalized name + `ALIASES`, table-only positional fallback) → `points()` → `align()` (one-to-one DP, 5% of reference x span, log10 for P01, duplicates dropped) → y tolerance → aggregates (`repro/stage14/evaluate.py`, with `SPEC`/`norm`/`parse_deplot` from `repro/stage13/raster_eval.py`).

The evaluator was **not modified**. Every alternative score in this audit comes from `scripts/rescore.py`. That script imports the unchanged module, reproduces the published totals exactly (D0: R0 21, R1 57, R2 8, R3 2; test `test_strict_totals_reproduce`), and applies the switches frozen in `PREDECLARED_DIAGNOSTIC_RULES.md`. Focused tests: `tests/test_evaluator_findings.py` (12 passed).

## Findings

| # | Issue | Status | Evidence | Affected | Layer | Measured impact |
| --- | --- | --- | --- | --- | --- | --- |
| E1 | A whole extraction is discarded when any numeral is invalid JSON (`10^3`, bare `7B`) | **confirmed** | R2 P01 `unparseable`; R2 P10 bare `7B` (tests F1, F2) | R2 P01, P10 | parsing | Recovers R2 P01 +6 (D1a); P10 +6 only with A1 |
| E2 | A complete JSON object is discarded when a later `</think>` + free text exhausts the budget (`truncated` ⇒ no claims; `answer()` reads only after the last `</think>`) | **confirmed** | R2 P10: complete JSON in ~300 tokens, then `</think>` and 1,200-token analysis (test F2) | R2 P10 (P02 also truncated inside `relations` after complete `series`) | parsing / budget | P02 +6 (D1a), P10 +6 (A1) |
| E3 | Categorical series given as tick indices (`[0,55]` + `ticks`) never align | **confirmed** | R2 P07 (test F3) | R2 P07 | scoring convention | +2 (D1b) |
| E4 | Single-series positional credit is table-only | **confirmed asymmetry** | `numeric(..., table)`; R2 P04 named `passes` scores 0, the same points as a table score (test F4) | R2 P04 (R0/R3 benefit; R0 P07 scored via this rule) | binding | +4 for R2 (D1c); 0 for R1 |
| E5 | Alias table matches exactly the legend strings emitted by R0/R1 (`… (Watts)`, `[p.p.]`, `(MGD)`) | **partially supported** (could be post hoc; legend text is legitimate) | No-alias ablation: R0 21→8, R1 57→42, R2 8→8, R3 2→2 | R0, R1 | binding | Symmetric between R0 and R1; the R1 lead remains under no-alias (42 vs 8/8/2) |
| E6 | A step drawn as duplicated-x vertices is dropped; sparse transition-style sampling misses anchors | **confirmed** (by design, but representation-sensitive) | R1 P08 duplicates at x=7 dropped (test F5); 4/5 R1 P08 anchors missing under strict, correct under D2 | R1 P08 (and any step representation) | scoring | R1 P08 0/5 strict → 4/5 D2; see P08 trace |
| E7 | No unit/scale normalization for x (`1e9` vs billions) or y units (MLD vs MGD) | **confirmed limitation** | test F6; Paddle FP32 P04 emits `0.5e9`, … | R3 (FP32) P04; potentially any arm | scoring | 1/6 for Paddle-FP32 P04, would be ≥4/6 with scale normalization (not applied) |
| E8 | Points can be matched more than once | **ruled out** | `align()` is a one-to-one DP; categorical requires a unique category match | — | — | none |
| E9 | Unrelated values counted correct | **not observed** | Every correct point was manually checked against its nearest reference for R1, R2 and R3 (see `experiments/RESCORE_PER_POINT.json`). Paddle FP16 P07's 2 correct points come from a mangled-name positional table (`pythia.2.8B 58`), which is weak identity evidence | R3 | scoring | 2 points, weak |
| E10 | Missing/unsupported outputs dropped from denominators | **partially supported** | `CAPABILITY_COMPARISON.csv` reports R2 as `8/69`, which silently excludes P05 (OOM) | R2 | aggregation | Report 8/74 alongside |
| E11 | Retry selection hides a success behind a later failure | **ruled out** | `latest` = last record per key; no ok→failed sequence exists in any raw file | — | — | none |
| E12 | Asymmetric tolerances | **ruled out** | Tolerances are per figure/series, independent of arm | — | — | none |
| E14 | Points emitted beyond a series' true plotted extent are never penalized (only "unverified extra") | **confirmed limitation** | Both VLMs extend ε=5 in P09 to step 200 (it ends at 145); both answer 150 when asked directly | R1, R2 | scoring | Extrapolated claims escape the precision metric; relevant to Claim Validation scope checks |
| E5b | Alias asymmetry demonstrated on corrected Paddle | **confirmed** | Paddle-FP32 P10 headers `V100 (Watts)` / `A100 (Watts)` carry correct values (6/6 after unit-suffix stripping) but score 0/6. The `(Watts)` alias exists only for P03, where R0/R1 used it. Post-hoc D4 (`experiments/D4_POSTHOC_UNIT_SUFFIX.json`): P10 0→6, P05 5→0 (MGD/MLD collision) | R3c | binding | Strict understates Paddle-FP32 by up to 6 points |
| E13 | Degenerate NaN streams scored as visual errors | **confirmed presentation issue** | R2 P03/P06 (16 points) are classified `truncated` and counted as missing points in recall | R2 | attribution | 16 of R2's 61 missing executed points are runtime NaN, not perception |

## Arm-by-arm conclusion

- **Qwen (R1).** None of the format switches (D1a/b/c) changes its score (57 → 57). Its lead is not produced by permissive parsing. It does depend on aliases (−15 without them), as does DePlot (−13). Strict point matching *understates* Qwen on P08 (step representation).
- **ChartVerse (R2).** The strict 8/69 combines three non-perceptual losses: runtime (P03, P06 NaN; P05 OOM), parsing (P01, P02, P10) and binding/format conventions (P04, P07). Only P08 and P09 were scored on perception in the original run. D1: 26/69. D1 + A1: 32/69.
- **Paddle (R3).** No evaluator rule recovers anything (2 → 2 under all variants). The failure is upstream of the evaluator (FP16 numerics; see `HARDWARE_RUNTIME_FINDINGS.md`).
- **DePlot (R0).** Format rules leave it unchanged. Only D2 adds +3 on continuous figures.

## Conditional vs full-coverage recall (independent 74 points)

| Arm | D0 executed | D0 full | D1 executed | D1 full | D1+A1 full | D1+D2 full |
| --- | --- | --- | --- | --- | --- | --- |
| R0 DePlot | 21/74 | 21/74 | 21/74 | 21/74 | 21/74 | 24/74 |
| R1 Qwen | 57/74 | 57/74 | 57/74 | 57/74 | 57/74 | 64/74 |
| R2 ChartVerse | 8/69 | 8/74 | 26/69 | 26/74 | 32/74 | 32/74 (38 with A1) |
| R3 Paddle (as run, FP16) | 2/74 | 2/74 | 2/74 | 2/74 | 2/74 | 2/74 |

The corrected-precision reruns of R2 and R3 are reported in `REVISED_MODEL_COMPARISON.md`. D2 credits are model-implied, not source-verified, and must not replace D0.

## Recommended corrective actions (not applied)
1. Report coverage failures, runtime-invalid (NaN) outputs, parse failures and visual errors as separate denominators. Never fold NaN streams into perceptual recall.
2. Make the evaluator's JSON tolerance explicit and arm-agnostic: accept numeric literals such as `10^3`, quote bare categorical tokens, and recover complete fields from budget-truncated outputs. Freeze these rules before any rerun.
3. Either extend single-series positional binding to all arms or remove it from tables. Keep it symmetric.
4. Freeze the alias table from legend text read from the source images, independent of model outputs, and record its provenance.
5. Add a representation-aware secondary metric (segment/interpolation, D2/D3 style), and add dense source-trace checks where a figure contains steps. Keep strict D0 as primary.
6. Add explicit x-scale normalization (`e9` ↔ billions) only if declared before rerunning.
