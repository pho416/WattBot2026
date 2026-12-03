# S1 — original score-aware C vs original CP (exploratory, one fresh sample per arm)

**Decision: HOLD.** The run stopped at 46 of 50 calls because the next USD 0.041844736 reservation would exceed the USD 0.450 cap. **23 of the 25 planned valid pairs are complete.** q471 and q499 (both stable-success samples) were never run. The frozen cohort is 26 questions; q150 is structurally ineligible (fail-closed, no C dispatched). No retries, no cap increase, no S2, no E5 continuation, and no Qwen inference. Frozen CP and Exact Adaptive E5, historical failed gates, q004's unwaived regression and q150's fail-closed behavior are unchanged.

## Budget
Prior committed USD 0.345948620 (q057 once), reconciled through the ledger chain before the first call. S1 actual cost **USD 0.062411556** over 46 calls (mean 0.001357 per call, above the 0.00096 planning mean). Cumulative committed **USD 0.408360176**, under USD 0.450. Headroom USD 0.041640 is below one reservation, which caused the stop. All 46 responses completed with provider Wafer, finish `stop`, no malformed outputs. Ledger: `EXECUTION_LEDGER.json`. Full results: `S1_RESULTS.json`.

## Aggregates (official unchanged scorer; one sample per arm; not an unbiased full-59 estimate)
| Set | pairs | A official | C official | Δ official | Δ accuracy | Δ citation F1 | answer transitions (I→C / C→I / C→C / I→I) | official W/L/T |
|---|---:|---:|---:|---:|---:|---:|---|---|
| All valid complete (incl. q112) | 23 | .828 | .862 | +.034 | +.043 | +.009 | 3 / 2 / 17 / 1 | 5 / 4 / 14 |
| **Changed-context only (excl. q112)** | 22 | .820 | .856 | **+.036** | +.045 | +.009 | 3 / 2 / 16 / 1 | 5 / 4 / 13 |
| q112 unchanged control (A≡C bytes) | 1 | 1.0 | 1.0 | 0 | 0 | 0 | C→C | tie |
| Baseline failures | 10 | .753 | .832 | +.079 | +.100 | +.020 | 2 / 1 / 7 / 0 | 4 / 3 / 3 |
| Baseline uncertainty | 8 | .656 | .745 | +.089 | +.125 | −.025 | 2 / 1 / 4 / 1 | 3 / 1 / 4 |
| Sampled stable successes | 8 | 1.0 | .906 | −.094 | −.125 | 0 | 0 / 1 / 7 / 0 | 0 / 1 / 7 |
| Guards q004/q025/q061 | 3 | 1.0 | .728 | −.272 | −.333 | −.111 | 0 / 1 / 2 / 0 | 0 / 2 / 1 |

Strata overlap (F∩U, guards inside S/F), so rows are not additive. Citation F1 went up in 6 pairs and down in 5; the rest tied.

## Per-question transitions
- **Incorrect→correct:** q009 (A `[117,129]` → C 119), q029 (A 10 → C 17.2), q293 (A "income effect" → C "real income effect").
- **Correct→incorrect:** q004 (40 → 40.1), q252 (4 → `is_blank`).
- **Both wrong:** q176 (identical answers).
- All other pairs correct in both arms. Per-question answers, citations, scores, positions and costs are in `S1_RESULTS.json`.

## Guards
- **q004:** A answers 40; C answers 40.1. Both explanations compute 11,390/284 ≈ 40.1 and the evidence is unchanged in kind, so this is a precision/generation-variability regression and not demonstrably evidence displacement. The historical 40-vs-40.1 regression stays unwaived.
- **q025:** both answers are correct (30). Citation F1 falls from 1.0 to .667 because C cites Wu in addition to Luccioni. This is the same Wu citation regression seen historically.
- **q061:** the NA answer is preserved under the changed C context (`is_blank` in both arms).
- **q112:** unchanged-context control. Both independent responses were `is_blank` and correct. This shows no variability here and does not test evidence ordering.
- **q150:** not dispatched.

## Attribution (one sample per arm: observations, not proof)
1. **Useful long-range promotion / competing measurement, q029:** C placed Li's 3.1 L/kWh evidence far earlier (Li blocks to positions 12–16) and divided 3.1 by 0.18 = 17.2. A used Talukder's hydro-excluded 1.8 (the competing-scope measurement) and got 10. This matches the earlier historical q029 diagnostics, but it is one sample and cannot be attributed to rank change alone.
2. **Scope/denominator choice and generation variability, q009:** C moved Jegham's blocks from ~28 to 3. It then used the Jegham household denominator and was scorer-accepted at citation F1 .40 (it also cites Abera and Chen). The question has an ambiguous household denominator, and the historical C stream also mixed accepted and rejected answers.
3. **Citation attribution, q025:** reproduces the historical Wu citation regression without changing the answer.
4. **Numerical precision / generation variability, q004:** no evidence of necessary-evidence displacement.
5. **Abstention failure, q252 (new in S1):** C returned `is_blank`, saying no source "directly supports" a 2024 GPU lifetime, even though the context holds the 4-year figure A used. Gao's blocks moved earlier. Competing lifetime values (5.7 and ~5 years) may contribute, but the mechanism is unresolved.
6. **q293:** the two explanations are substantively identical; "income effect" vs "real income effect" is exact-string generation variability, so I do not count it as an ordering recovery.
7. **q176:** both arms give the same wrong answer, so there is no evidence of an ordering effect.

No recurrent complementary-information failure is evidenced, so Conditional Residual Reranking is **not** recommended. Competing-measurement issues appear in only two cases (q029, q025), one already known historically, so Contrastive Scope Audit is **not** recommended on this evidence.

## Decision: HOLD
Changed-context official +.036 comes from three transitions that are at most partly attributable to C (q029 plausibly, q009 ambiguous, q293 variability) against two regressions (the known q004 variability/precision case and a new q252 false abstention) in a failure-enriched cohort. Both guard questions regress in the previously seen ways. Net signal is slightly positive but within one-sample noise, and two pairs are missing. Do not start S2 automatically.

## If S2 is separately authorized (not started)
Confirm only the discordant and guard questions, with two further matched samples per arm and no E5 continuation: q004, q009, q025, q029, q052, q252, q293 (7 questions × 2 arms × 2 samples = **28 calls**). At the observed S1 mean this costs about **USD 0.038**; the cumulative cap would need to be **≥ USD 0.50** (committed 0.408360 + 27 mean calls + one 0.041845 reservation ≈ 0.487). The four unrun q471/q499 calls would cost about USD 0.005 and need a cap above 0.4502.
