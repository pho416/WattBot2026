# A1 and Paddle fusion failure analysis

Audit scope: all 24 positive development questions, the three A1 control questions, and the paired A3t predictions for the five changed A1 cases. I reviewed the frozen source-figure raster assets and the raw structured predictions. The runner checked each image SHA256 against the frozen question record before inference.

## A1's four incorrect positive answers

| QID | Class | Source-backed diagnosis | A3t effect |
| --- | --- | --- | --- |
| D10 | Incorrect extracted value | A1 binds the 0.41B x coordinate and the `100` pass series, but reads 8 J. The curve is around 21 J. The relevant evidence is present; the y value was misread. | Paddle supplies nearby anchors (0.25B=10 J, 0.5B=21 J). A3t interpolates to 17.04 J, which passes the frozen ±8.5 tolerance. This repairs the bad read with sampled numerical evidence; it does not reveal a missing chart or series. |
| D14 | Incorrect axis/value binding | A1 identifies Facebook and 2016 but returns 0.5 PUE, assigning the low right-axis tick to the Facebook point. The plotted Facebook point is about 1.1 on the left PUE scale. A1 marks the wrong value high confidence. | A3t returns 1.15 from the table, closer but still outside the frozen ±0.03 tolerance. It is not a recovered question. |
| D17 | Incorrect x-coordinate extraction | A1 identifies the 42→39 W step but places it at 21 s. The source raster places the transition at about 23 s; the table's sampled transition is at 24 s. The signal is visible, but its x position is misread. | The table supplies the time/value samples and A3t answers 24 s, at the edge of the frozen ±1 tolerance. This corrects a localization error; it is not evidence absent from the image. |
| D21 | Correct evidence, incorrect answer reasoning/type | A1 lists the maxima for all five curves and correctly records ε=∞ as the highest at 95, then returns `95` although the question asks which curve. This is not missing evidence or a parsing failure. | A3t returns ε=∞, but its table says ε=∞ peaks at 96 at step 25; the raster shows about 95 at step 20. It gets the categorical answer right despite inaccurate intermediate table evidence. The table adds no needed series identity. |

There are no false abstentions, missing-evidence failures, or parse failures among these four A1 errors. Three contain incorrect visual values/bindings; one contains sufficient correct evidence but answers with the wrong type. This rejects the claim that A1's main weakness on this cohort is merely incomplete evidence coverage.

## Evidence behind A1's 20 correct positive answers

All 20 pass the frozen answer rule, and source-figure review found answer-supporting information in the A1 observations or relations for all 20. The evidence is not uniformly exact: D03, D11, D13, D15, D19, D22, and D23 use rounded/approximate chart readings that pass their stated tolerances. D24 answers the log-axis question from the correct scientific-notation tick labels in its relation, but its `observations` array contains unrelated bar values; the answer evidence is sufficient while its structured provenance is incomplete. The remaining correct cases correctly bind the requested series/entity, axis, and x/category and provide sufficient support at the frozen scoring precision.

The three non-chart controls are rejected by A1. A1 also has zero false abstentions on the 24 chart questions. These are answer-level findings; D24 shows why answer accuracy alone does not validate every evidence/provenance field.

| QID | Evidence sufficiency review |
| --- | --- |
| D01 | The raster shows Evolved Transformer above Transformer; the named series and cross-size relation support `False`. |
| D02 | Evolved Transformer at about 131M is about 28.9 BLEU. |
| D03 | Mean carbon-intensity change at 1,000 is about 0.47%; A1 rounds to 0.5 within tolerance. |
| D04 | At 5,000, the blue mean-carbon line is above the orange coal-share line. |
| D05 | The green Federated FlexTrain series is about 84 at fraction 0.2. |
| D06 | The orange FedClass series is about 79.5 at fraction 0.48. |
| D07 | GPT-3 (V100)'s labeled TDP is 300 W. |
| D08 | GPT-3 (V100) system power (330 W) exceeds its 300 W TDP; the other shown models do not. |
| D09 | The 6.9B point on the 100-pass series is about 165 J/request. |
| D11 | The 2020 bar is the water-flow series at about 5,800 MGD (gold 5,720; within tolerance). |
| D12 | The compared 2019–2023 bars support 2020 as the maximum. |
| D13 | The green Industry Average series is about 2.5 in 2007 on the right axis; A1's 2.4 is within tolerance. |
| D15 | The RedPajama-3B mean bar is about 55 J, supporting the gold 56 within tolerance. |
| D16 | The image line at 37 s is about 32 W; this is correct and the Paddle table's 39 W is wrong. |
| D18 | At 15 s the plateau is about 41.7 W; A1's 42 W is within tolerance. |
| D19 | The ε=2 endpoint at step 200 is about 67–68%; A1's 68 is within tolerance. |
| D20 | The ε=5 series ends near step 145–150; A1 reads 150 within the frozen endpoint tolerance. |
| D22 | The V100 13B bar is about 360–365 W; A1's 360 is within tolerance. |
| D23 | At 65B, A100 is about 600–620 W and V100 about 480 W; A1's 120 W difference is within the broad ±35 W tolerance, though approximate. |
| D24 | Scientific-notation ticks support a log y-axis; the relation is sufficient, but the observation list incorrectly records unrelated GPU bars. |

## What A3t adds and what it damages

Across the positive development questions, A1 scores 20/24 and A3t 21/24. Paired outcomes are 18 correct for both, 3 A3t-only correct (D10, D17, D21), 2 A1-only correct (D06, D16), and 1 wrong for both (D14).

- **D10:** the table gives useful sampled anchors and changes a bad image value into a tolerance-correct interpolation. The image itself contains a continuous line, but the numeric table makes the relevant neighborhood easier to quantify.
- **D17:** the table makes the step time explicit and corrects A1's x-coordinate localization, with a one-second offset from the frozen point estimate still inside tolerance.
- **D21:** no genuinely missing evidence is supplied. The A1 evidence already names the winning curve. A3t improves the mapping from a numeric maximum to the requested curve label, even though its tabular maximum/time are inaccurate.
- **D06 regression:** A1 returns the correct 79.5. A3t reaches its 1,200-token limit without EOS or a parseable final JSON answer. This is a generation/representation failure from the longer table-first response, not a wrong table value.
- **D16 regression:** A1 correctly reads 32 W at 37 s. Paddle's table assigns 39 W to that time (the raster has already stepped down to about 32 W); A3t adopts 39 W and claims the image confirms it. It reports no conflict. This is direct propagation of an incorrect table value over correct visual evidence.

## Can we route to Paddle without gold answers?

No deployable router is justified by this cohort. A1 marks all four wrong answers answerable; it does not expose a missing-evidence/abstention signal. Confidence is not enough: D14 and D17 are high-confidence errors, and D16 is a high-confidence correct image answer contradicted by Paddle. A3v's conflict detector also fails to flag D16. Routing on disagreement would therefore trade the D17 correction for the D16 regression without knowing which source is right.

An additive evidence record could preserve both source claims for a later reasoner, but this run does not validate a selector that can safely choose between them. A narrow answer-type check could catch D21 without Paddle because the question asks for a curve while A1 returns a scalar; that is a final-answer formatting/selection fix, not table-based evidence recovery. For now, use A1 evidence without unconditional Paddle fusion. If Paddle is explored later, retain it as separately sourced candidate evidence and never overwrite A1's observation or answer.
