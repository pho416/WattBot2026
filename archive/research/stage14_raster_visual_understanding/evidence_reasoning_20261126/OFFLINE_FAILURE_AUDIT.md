# Offline A1 and Paddle evidence audit

Date: 2026-11-26. This audit used only the preserved Stage 14 raw predictions, frozen question/gold records, and their SHA256-pinned source rasters. It launched no inference. The exposed development questions are diagnostics, not independent validation.

Inputs:

- `../fusion_20261125/experiments/dev_main.jsonl` (A1 and A3t raw outputs)
- `../fusion_20261125/experiments/SCORES_dev_reconciled.json`
- `../fusion_20261125/frozen/QUESTIONS_FROZEN.json`
- `../fusion_20261125/FAILURE_ANALYSIS.md` (prior source review)
- Source rasters under `outputs/research/stage13_table_raster_research/stage13_20261124/figures/benchmark/`; the four error figures have frozen hashes in `QUESTIONS_FROZEN.json`.

## Hypothesis: are A1 errors mainly incomplete evidence coverage?

No, not on this cohort. All four incorrect positive A1 answers are answerable and parseable. Three have evidence for the asked entity/coordinate but a wrong visual read or binding; the fourth has sufficient correct evidence but emits the wrong answer type. None is a false abstention, and none is primarily missing evidence. This rejects “coverage alone” as an adequate explanation for these four errors. It does not establish the error distribution outside this small, exposed cohort.

| QID | Frozen target | A1 evidence/output | Failure class | A3t outcome and what Paddle contributed |
|---|---|---|---|---|
| D10, P04 | GPU/request at 0.41B: 21 J (±8.5) | Binds the 0.41B coordinate and `100`-pass series, but reads 8 J. The source curve is around 17–21 J in this neighborhood. | Incorrect extracted value | Recovered: Paddle gives neighboring points 0.25B=10 J and 0.5B=21 J; interpolation yields 17.04 J, inside the deliberately broad frozen tolerance. The numeric anchors improve precision; they do not expose an otherwise absent series or coordinate. |
| D14, P06 | Facebook PUE in 2016: 1.1 (±0.03) | Names Facebook/2016 but reports 0.5, reading the co-located tick from the other y-axis. Google/Facebook use the left PUE scale; Industry Average uses the right scale. | Incorrect series/axis/value binding | Not recovered: A3t reports 1.15, still outside tolerance. Paddle's table is closer but does not meet the frozen criterion. |
| D17, P08 | First high-to-next-lower power step: about 23 s (±1) | Correctly identifies the 42→39 W transition, but locates it at 21 s. The raster transition is about 23 s. | Incorrect extracted value (x-coordinate localization) | Recovered: Paddle's samples place the first lower level at 24 s, within tolerance. The visual event is present; Paddle improves its localization. |
| D21, P09 | Curve with highest train accuracy: ε=∞ | A1 lists the maxima for all five curves and correctly identifies ε=∞ at about 95, then returns the scalar `95` instead of the requested curve label. | Correct evidence, incorrect reasoning/answer type | Recovered despite inaccurate intermediate evidence: A3t returns ε=∞, while its table claims a peak of 96 at step 25 (raster is about 95 at step 20). No new series identity was needed; this is an answer-type/reasoning repair, not evidence completion. |

The two A3t recoveries plausibly benefiting from table detail are D10 and D17. D21 is a reasoning/type improvement. None of these three demonstrates genuinely missing image evidence. D14 remains wrong.

## Were the twenty correct A1 answers supported by correct, sufficient evidence?

At the frozen answer tolerances, source review found answer-supporting evidence for all 20 correct answers. The support is not uniformly exact, and answer correctness must not be treated as proof of perfect evidence or provenance.

| Correct A1 questions | Source-backed sufficiency summary |
|---|---|
| D01–D02 | Names and compares the Transformer/Evolved Transformer curves; D02 binds Evolved Transformer at about 131M to about 28.9 BLEU. |
| D03–D05 | Binds the requested mean-carbon series and station coordinate (D03), compares the two requested series at 5,000 (D04), and binds Federated FlexTrain at 0.2 (D05). D03's 0.5 is an adequate rounded read for 0.47 under the frozen tolerance. |
| D07–D09 | Identifies the labeled GPT-3 TDP (D07), correctly compares measured system power with TDP for GPT-3 (D08), and binds the 6.9B model to the 100-pass energy series (D09). |
| D11–D13 | Identifies 2020 water flow (D11) and the maximum year (D12); binds Industry Average in 2007 to the right PUE axis (D13). The numeric readings are approximate but within the frozen tolerances. |
| D15–D16 | Names RedPajama-3B's mean bar (D15; approximate 55 vs gold 56) and correctly reads 32 W at 37 s (D16). D16 is especially important: Paddle's table says 39 W and A3t overwrites the correct visual evidence. |
| D18–D20 | Binds the requested time/value on the power trace (D18), ε=2 endpoint and accuracy (D19), and ε=5 curve endpoint (D20). These are approximate chart reads within frozen tolerances. |
| D22–D24 | Binds V100/13B to about 360 W (D22), both 65B GPU bars and their difference (D23; rounded values within the broad tolerance), and correctly infers a log y-axis from tick notation (D24). D24's `observations` are unrelated GPU bars: its relation supports the answer, but the structured observation provenance is defective. |

Thus the evidence-coverage hypothesis is too simple: the four errors arise from value reading, axis binding, x localization, and answer-type selection. There is also at least one correct answer (D24) whose structured evidence record is not itself trustworthy enough to support an evidence-quality pass without inspecting the relation and raster.

## How Paddle regresses correct A1 answers

| QID | Correct A1 evidence | Paddle/A3t damage | Regression type |
|---|---|---|---|
| D06 | Correctly reads FedClass at 0.48 as 79.5. | Table-first output runs to the 1,200-token cap without EOS or parseable final JSON. | Generation/representation failure; no evidence that the table value itself forced a wrong answer. |
| D16 | Correctly reads about 32 W at 37 s, after the trace's drop near 36 s. | Paddle table assigns 39 W to 37 s; A3t accepts it and falsely claims the raster confirms a 39 W plateau through 37 s. No conflict is reported. | Direct source overwrite / anchoring on an incorrect table entry. |

Paired outcomes over the 24 chart questions: both correct 18; A3t-only correct 3 (D10, D17, D21); A1-only correct 2 (D06, D16); both wrong 1 (D14). A3t is 21/24 versus A1 20/24, a net +1 with five changed outcomes and a severe truncation on one formerly correct item. This does not justify unconditional fusion.

## Additive evidence and no-gold routing

An additive representation can preserve complementary material without source overwrite: keep Qwen observations and Paddle rows as separate, source-tagged claims (including page/image/table identity, axis/series binding, units, and uncertainty); let downstream reasoning cite or compare them. That is a safe data-preservation rule, but it is not yet a validated rule for *choosing* which source is right. D16 proves that an apparently corroborating narrative can endorse a bad table value; D14 has a high-confidence Qwen axis error; and the prior A3v conflict detector missed D16. Confidence and disagreement alone therefore do not justify automatic Paddle routing.

At inference time, a question-conditioned checklist can detect *declared coverage gaps*: e.g. a requested entity, x/category, axis, operand, unit, comparison partner, or curve domain is absent, ambiguous, or marked unreadable in the evidence record. This uses the question and extracted evidence, not gold answers. However, it cannot detect a confidently wrong value or confidently wrong axis binding when all requested slots are filled. The current A1 record has no calibrated completeness signal, and the observed failures are not coverage gaps. Consequently no Paddle router is deployable from these data. Preserve Paddle as an optional, separately sourced research challenger; do not make it the main path or overwrite A1 evidence.

A narrow question/answer type check could detect D21 (`which curve` asks for an entity, answer is a scalar) without Paddle. That is a plausible minimal downstream guard, but its benefit should be checked on a new unseen-figure cohort before selection.

## Operational status

No Stage 14 inference process was active during this audit. The workspace could not query the NVIDIA driver (`nvidia-smi` reported that it could not communicate with it); no new GPU request was launched. The earlier thinking-mode work remains intentionally bounded at 9/54 in the screening matrix and 2/6 in the balanced pilot, as recorded in `../fusion_20261125/RESULTS_AND_RECOMMENDATION.md`. This audit does not expand that pilot.

