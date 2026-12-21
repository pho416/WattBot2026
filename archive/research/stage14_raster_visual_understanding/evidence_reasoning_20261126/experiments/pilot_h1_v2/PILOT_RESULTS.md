# H1 / evidence-only perception pilot

Pilot protocol and QIDs were frozen before the new model outputs in `frozen/pilot_h1_v2/`. This is an eight-question diagnostic on exposed development figures, not a generalization estimate. The same FP16, non-thinking, deterministic text-only Qwen reasoner and prompt were used for A1-S, A1-E0, and the completed A1-E1 record. Existing D/A1 predictions were reused.

## Results

| Arm | Answers correct | Fixed A1 failures corrected | Correct A1 controls retained | False abstentions | Evidence/run completion |
|---|---:|---|---:|---:|---|
| D (cached) | 5/8 | D17, D21 | 3/4 (D08 is answered `NO_CHART`) | 1 (D08) | Existing predictions reused. |
| A1 (cached) | 4/8 | — | 4/4 | 0 | Existing predictions reused. |
| A1-S | 4/8 | D21 | 3/4 | 1 (D24) | 8/8 reasoner outputs; all EOS and parseable. |
| A1-E0 | 5/8 | D17, D21 | 3/4 | 1 (D24) | 8/8 evidence and 8/8 reasoner outputs; all final outputs EOS/parseable. |
| A1-E1 | Not estimable | D06 evidence only; no downstream answer run | Not estimable | Not estimable | 2/8 visual outputs preserved. D06 is complete; D08 hit 1,800 tokens without EOS and without a complete top-level JSON object. The remaining six were stopped after this frozen control-generation gate failed. |

Correctness for A1-S/A1-E0: D06, D08, D16, D17, and D21 are correct for E0; D10, D14, and D24 are not. A1-S is correct on D06, D08, D16, and D21. The exact per-question answers are in the JSONL artifacts. D scores use the existing direct-QA output, where D08 is a positive-question false rejection.

## What changed

- **Separation alone (A1-S vs A1):** same cached evidence, new answer selection. Accuracy stays 4/8: it repairs D21 (returns ε=∞ rather than the scalar peak) and newly abstains on D24 despite A1’s correct `yes`. This is a type-reasoning improvement with an offsetting regression, not a net gain on this pilot.
- **Minimal evidence-only prompt (A1-E0 vs A1-S):** accuracy rises 4/8 to 5/8. It gives a within-tolerance x localization of 22 s for D17 (frozen target 23±1) and, with the text reasoner, returns the D21 entity. It does not repair D10 or D14 and retains the D24 false abstention. This is one additional corrected failure on eight selected items; it is a small, diagnostic benefit.
- **Requirement-guided prompt (A1-E1):** D06’s complete evidence is approximately 79 at x=0.48 on the FedClass series, with appropriate linear axes, so it is relevant and sufficient for the frozen 79.5±2.15 target. D08’s generated text reaches the cap and is truncated. A permissive parser initially mistook a nested partial observation for a complete record; the preserved raw text has no complete outer JSON and is treated as invalid. No downstream answer was generated. E1 fails the frozen advancement gate.

## Source-checked evidence quality

Review was against the SHA-pinned raster for each QID, not confidence labels or schema fill rate.

| QID | A1-S (cached A1 evidence) | A1-E0 (new evidence) | Sufficiency / downstream implication |
|---|---|---|---|
| D06 | Correct FedClass, x=0.48, about 79.5. | Correct FedClass/x binding, reads 80; correct within the frozen tolerance. | Both sufficient; reasoner answers correctly. |
| D08 | Correct GPT-3 (V100) operands, 330 W vs 300 W. | Lists the relevant measured and TDP values for all models and the comparison; source values and relation are correct. | Both sufficient; reasoner answers correctly. E0 emits much more evidence than needed. |
| D10 | Correct entity/series/x, wrong value 8 J. | Correct entity and x, but reads 10 J where the trace is around 17–21 J. | Both relevant but numerically wrong and insufficient; E0 does not improve this visual failure. |
| D14 | Misbinds Facebook’s 2016 point to the other y-axis and reads 0.5. | Repeats 0.5 as Facebook PUE with high confidence; axis binding remains wrong. | Wrong and insufficient; requirement guidance was not yet tested on this axis failure because E1 stopped early. |
| D16 | Correct 32 W at 37 s. | Correct series, coordinate, and about 32 W. | Both correct and sufficient; A1-E0 retains this control. |
| D17 | Detects 42→39 W but locates it at 21 s. | Reports the transition at 22 s; this is at the boundary of the frozen ±1 tolerance for the source transition near 23 s. | E0 improves localization enough to pass the frozen answer rule. Treat the one-second boundary as a fragile gain, not a robust margin. |
| D21 | Contains all curve maxima and correctly says ε=∞ is highest, although A1’s answer field is the scalar 95. | Contains a broad 90–100 range for ε=∞ and comparisons; its relation explicitly says ε=∞ is above the others. | Evidence is relevant and sufficient. The reasoner repairs the answer type. E0’s relation nearly states the requested answer despite the no-final-conclusion instruction; evidence-only prompting did not fully separate perception from solving. |
| D24 | Relation says log axis from scientific-notation ticks, but observation list contains unrelated GPU bars. | Lists the scientific-notation tick labels, then asserts that this is characteristic of a log scale without recording tick spacing. | A1’s provenance is defective; E0’s tick text is visible, but the stated inference is not adequately supported by the supplied observation. Both reasoner runs abstain. |

Evidence quality is mixed. E0 improves the D17 coordinate claim, but does not reduce the D10/D14 errors, and its D21 relation carries an answer-like conclusion. Removing an answer field did not guarantee evidence-only behavior or a reliable observation.

## Resource and failure measurements

| Run | Requests | Median request latency | Mean output tokens | Peak allocated memory per visible device | Notes |
|---|---:|---:|---:|---:|---|
| A1-S text reasoner | 8/8 | 4.63 s | 30.5 | 9.00 / 8.93 GiB | No parse/runtime/truncation failures. |
| A1-E0 visual perception | 8/8 | 24.00 s | 276.4 | 9.34 / 9.22 GiB | D08 106.1 s / 810 tokens; all EOS. |
| A1-E0 text reasoner | 8/8 | 4.84 s | 31.0 | 9.02 / 8.94 GiB | No parse/runtime/truncation failures. Combined E0 median per-question time is 28.31 s (mean 41.47 s). |
| A1-E1 visual perception | 2/8 | 155.65 s over the two completed records | 1,214.5 | 9.64 / 9.52 GiB | D06: 82.6 s / 629 tokens / EOS. D08: 228.7 s / 1,800 tokens / no EOS. E1 stopped; not a full-arm median. |

The first A1-E0 text-reasoner adapter pass wrote eight pre-generation failures because it expected evidence JSON as a string; visual runners passed a parsed object. The bug was corrected to accept either representation, failed rows were preserved, and eight successful results were appended. No model generation occurred in the failed pass. `RUNNER_RECOVERY.md` records this. The E1 parser’s nested-object salvage issue is also recorded; scoring must parse the top-level JSON strictly.

## Pilot decision

Advance **A1-E0 as the candidate perception interface to the frozen new-figure holdout**, with A1-S retained as a lightweight diagnostic comparator. E0 adds one answer correction over S on this selected set and source review confirms that D17’s read meets the already frozen tolerance; neither beats the direct-D baseline here (both D and E0 are 5/8). This is not evidence of a broad accuracy gain. A1-E1 is not advanced because it truncated on a correct control and failed the predeclared generation gate. Paddle remains outside the path.

Use D as the holdout’s strongest standalone answer baseline, based on prior development/holdout results. Do not revise E0’s prompt, reasoner prompt, model, decoding, or scoring after generating new-holdout predictions. The local text-only Qwen reasoner remains a proxy, not BD_C2_V validation.

