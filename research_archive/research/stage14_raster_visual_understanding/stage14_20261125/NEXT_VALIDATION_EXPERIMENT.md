# Proposed controlled validation ablation

Use the selected VLM's saved Stage 14 predictions as fixed inputs. Run every ablation arm on the same claims and authenticated source images. Reuse the existing 18 extraction fixtures for the pilot. Report q511 and P03 as diagnostics, the remaining frozen supported charts as nondiagnostic evidence, and the seven controls by source class. Freeze atomic claim IDs and source adjudications before inspecting validator decisions. Use an independently annotated holdout if the pilot supports a follow-up.

## Ablation arms

| Arm | Treatment |
| --- | --- |
| C0 | Raw claims from the selected VLM. Apply the same basic JSON decoding and claim segmentation used by all arms. Preserve unavailable, truncated and malformed responses as coverage failures. |
| C1 | C0 plus source-grounded legend validation. Check that a name appears in the legend and that its swatch or an explicit trace label binds it to the claimed series. Reject ambiguous bindings and unrelated in-plot callouts. Read the source crop independently of repeated model claims. |
| C2 | C0 plus deterministic numerical consistency validation. Recompute relations using source-verified values, compatible units, the same axis, the same categories or x positions, and verified series bindings. Check internal contradictions separately. An internally consistent assertion stays unverified until it has source evidence. |
| C3 | C0 plus relation and scope validation. Verify the domain and extent of the claim against the source. Distinguish discrete ordering, sampled continuous order and assertions over a whole interval. Require source support across the claimed interval for global non-crossing and reject extrapolation. |
| C4 | Combine only validators with individually demonstrated benefit over C0 and acceptable losses. Predeclare the composition after reviewing the C1–C3 pilot. Use the same frozen inputs and check paired regressions. Abstain when accepted validators give incompatible decisions. |

C1, C2 and C3 each act on C0 independently. C2 receives no outputs from C1. Its input-value verification uses the authenticated source and is independent of the locked scoring annotations. If a validator relies on a human source check, record that supervision and cost. Any run that supplies gold values to C2 is an oracle analysis and stays outside the primary ablation. Keep reference values out of model inputs.

## Source checks and diagnostic cases

Split claims into series identity, numerical point, or scoped relation. Keep immutable claim IDs and include paired parent IDs for corrections. Annotate the source region, axis, units, series, relevant category or interval, and the decision of supported, contradicted, unsupported, or undecidable. Review candidate corrections and any new claims against the same source with arm labels hidden. Treat undecidable claims as a separate count.

- **q511.** The blue legend entry is Transformer, while Base Transformer labels a point. Compare legend correction and valid evidence loss under C1. C3 assesses non-crossing within the common plotted interval. A few ordered samples support only a sampled statement.
- **P03.** For GPT-3, Measured System Power is 330 W and Peak Chip Power is 300 W. Other audited categories have the opposite ordering. C2 should correct the universal ordering claim only when those inputs and their bindings are source-verified. C3 should preserve the categorical ordering statement within its categories.
- **Other fixtures.** Use supported categorical, continuous, log-scale, and dual-axis charts to check whether a validator loses useful evidence or silently changes units or series. Use the five non-charts and two out-of-scope charts to check new admissions.

## Paired measurements and selection

| Measure | Denominator or accounting rule |
| --- | --- |
| Corrected claims | Baseline contradicted or unsupported claims changed to independently source-supported claims. Distinguish corrections from removals. |
| Rejected unsupported claims | Baseline contradicted or unsupported claims rejected or narrowed to abstention. Divide by the applicable C0 unsupported and contradicted claims. |
| Preserved correct claims | C0 source-supported claims retained with their correct binding, units and scope, divided by all C0 source-supported claims. |
| Lost valid evidence | C0 source-supported claims rejected, narrowed unnecessarily, or made incorrect. Report the counts and exact claim IDs. |
| Newly introduced errors | Unsupported or contradicted assertions added by a validator, including new incorrect series, values, scope, and bindings. Report any new accepted claims on controls. |
| Overhead | Per-figure added wall time, CPU and GPU use, and p95 latency. Exclude the shared generation time from incremental work and report end-to-end overhead separately. |

Proposed pilot gates are zero newly introduced errors and zero new accepted claims on controls, preservation of at least 95% of C0's verified claims, and at least a 50% reduction in unsupported or contradicted accepted claims for C4 if the baseline count supports that comparison. Target at most 10% added median end-to-end wall time. Publish per-figure counts and uncertainty. Prefer the smallest successful individual validator if C4 adds no measured benefit. Confirm any pilot-selected combination on a newly frozen holdout before drawing a generalization conclusion.

Keep Paddle, additional VLMs, general-purpose OCR, and geometry outside C0–C4. Reconsider a targeted technique only after an identified residual failure shows that the available source check is insufficient. This is a proposed ablation. Screening ends before validator implementation or retrieval integration.
