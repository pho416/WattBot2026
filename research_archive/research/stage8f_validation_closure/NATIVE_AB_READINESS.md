# Native A/B readiness

## Decision: not ready for paid A/B

The corrected offline retrieval pipeline is operational and source-authenticated, but the independent evidence evaluation does not demonstrate a challenger gain over A. All 17 annotated source cues were already visible in A for all six evaluable questions; D/E/F/G remained at 17/17 and 6/6 complete cue bundles. E/G reduced duplicate text and request bytes relative to D/F, but no measured completeness gain or independently annotated distractor reduction is established. No native answers were generated.

## Candidate and controls

- Baseline remains `A_native` (unchanged Kohaku Dense behavior).
- No Stage 8F challenger is frozen for a paid trial. Do not substitute the byte-budgeted `A_O` for `A_native`.
- F/G do not have independently evaluable table gains. q029's verified table is UNKNOWN for answer requirements.
- O displaces baseline IDs and is not an equal-token experiment.

## Preconditions for reconsideration

A future native A/B would need a new independently source-verified development cohort or additional independently verified requirements on which a challenger actually adds necessary evidence; a validated distractor annotation method; exact native-model token accounting or a declared conservative request-byte control; an unchanged prompt/model/output/citation contract; frozen planner queries and identical question/evidence protocol; a separate explicit run-specific dollar cap; and pre-dispatch route, budget and retry controls using RunBudget. Predictions must freeze before authorized labels are read and be scored with unchanged `Score.py`.

There were zero provider calls in this closure. The separate $1 authorization was not used and does not apply to this task.
