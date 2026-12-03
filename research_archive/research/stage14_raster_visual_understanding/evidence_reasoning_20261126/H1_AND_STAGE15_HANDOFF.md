# Stage 14 H1 evidence interface and Stage 15 handoff

Date: 2026-11-26

## Decision scope

This work compares separating perception from reasoning with changing the visual perception prompt. It does not reopen Paddle fusion or thinking-mode research. The frozen selection remains **A1-E0 as the Stage 15 raster-evidence candidate**, with the native **BD_C2_V** answerer unchanged. This is a candidate for a controlled downstream comparison, not a production promotion. The local text-only Qwen reasoner is only a proxy for BD_C2_V.

## H1 diagnostic pilot

The same eight frozen development questions were used in every arm. Existing D and A1 predictions were reused. A1-S reused A1 evidence after removing its predicted answer. A1-E0 generated new question-conditioned evidence with the final-answer requirement removed. Both evidence arms used the same deterministic FP16 text-only Qwen reasoner.

| Arm | Correct downstream answers | What the contrast supports |
|---|---:|---|
| D direct QA | 5/8 | Direct visual QA reference. |
| A1 evidence plus answer | 4/8 | Existing perception-and-answer interface. |
| A1-S cached evidence plus reasoner | 4/8 | Separating reasoning alone did not improve aggregate accuracy: it repaired D21 and newly abstained on D24. |
| A1-E0 evidence-only perception plus same reasoner | 5/8 | Prompt change recovered D17 and D21; it still missed D10 and D14 and abstained on D24. This is a one-item diagnostic advantage over A1-S, not robust evidence of a general gain. |
| A1-E1 requirement-guided evidence | Not run to completion | It failed the frozen generation gate: D08 reached 1,800 tokens without EOS or a complete outer JSON record. The run was stopped after 2/8; six questions remain uncovered. |

This separates the two hypotheses. **Separating perception from final reasoning alone was not beneficial on aggregate in this pilot.** The modest A1-E0 change was associated with the extra recovery, but the cohort is small and failure-enriched. The E1 expansion was not justified after its control-output truncation.

## New figure cohort and exposure audit

The first proposed new cohort was rejected before inference because all six raster hashes had prior Qwen/ChartVerse classification outputs. It remains preserved under `frozen/new_figure_holdout_e0_v1/` and was not run.

The replacement set was frozen before candidate prediction in `frozen/new_figure_holdout_e0_v2/`. It contains six distinct local-paper figures, with questions and a separate sealed key for stacked-bar composition, measured-vs-peak/axis binding, signed flow, legend and year binding, regional comparison, and normalized grouped bars. Exact xrefs were excluded from the logged R1 figure inventory, and selected raster SHA-256 values had no matching source-hash records in the Stage 14 JSONL outputs. This establishes no prior *logged experiment* exposure, not absence from the Qwen pretraining corpus. The questions target marks and relationships in the figures rather than answers printed in surrounding prose.

The inputs, key, protocol and prompt hashes are frozen in `frozen/new_figure_holdout_e0_v2/FREEZE_SHA256.txt`. The model saw only the image and question for D/E0, then only the E0 evidence record and question for the local reasoner. It never saw the answer key.

## New figure results

All 18 generation stages completed: six D, six A1-E0, six text-only reasoner. Every generation reached EOS. All six E0 outputs parsed as top-level evidence JSON. There were no runtime, OOM, generation, or JSON parse failures.

| Stage | Median latency | Mean latency | Max latency | Mean output tokens | Max measured peak allocated VRAM |
|---|---:|---:|---:|---:|---:|
| D direct | 2.51 s | 2.58 s | 4.03 s | 5.7 | 9.82 GiB |
| A1-E0 evidence | 42.95 s | 42.45 s | 65.84 s | 319.2 | 9.93 GiB |
| Text-only reasoner | 4.84 s | 4.98 s | 6.42 s | 33.7 | 8.98 GiB |

Evidence was judged against the frozen source-figure rubric, not confidence fields or schema completion:

| ID | Evidence finding | Downstream local reasoner finding |
|---|---|---|
| NH01 stacked composition | Correctly names Public Water Supply as the largest 2023 segment, but reports Other Self Supply as 800 MGD and total as about 900 MGD; those values are inconsistent with the raster. The requested share is not established. Partial target evidence; record contains material value errors. | Abstains. Appropriate for the complete category-plus-share request because the evidence is internally inconsistent and lacks a reliable share. |
| NH02 measured vs peak | Correctly binds the minimum blue measured bar to GPT-3 (V100), 25 TFLOPS/s, and distinguishes it from the peak line. Sufficient. | Gives GPT-3 (V100) and unit, but omits the requested value; incomplete answer. |
| NH03 signed flow | Reads 2023 as about -700 and 2022 as +1300 cfs; sign and year bindings are correct and value is within the frozen tolerance. Sufficient. | Returns -700 cfs, but omits the explicit comparison/sign-change part of the question; incomplete answer. |
| NH04 source-series binding | Incorrectly assigns a 50 g CO2eq/kWh point to Nuclear at 2019. The lowest 2019 source is Hydro at about 110. This is a year/series binding error. | Answers Nuclear; wrong. |
| NH05 regional comparison | Correctly identifies Asia as greatest and Europe as least on the shared axis. Sufficient. | Abstains despite explicit supported relation in evidence; false abstention. |
| NH06 normalized metric | Correctly reports v3.1 values 1.28, 0.99, 0.77 for Energy Efficiency, Performance and Power and their relation to the 1.00 baseline. Sufficient. | Abstains despite complete evidence; false abstention. |

Four of six evidence records were clean and sufficient for the question (NH02, NH03, NH05, NH06); NH01 had a correct category identity but contradictory numerical claims and missing share evidence; NH04 was wrong. The local reasoner produced two clearly false abstentions (NH05/NH06), one supported abstention on a partly unsupported question (NH01), two incomplete answers (NH02/NH03), and one wrong answer (NH04).

The frozen questions ask for multiple atoms in several items, while the existing D prompt instructs D to return a single value. Accordingly, strict all-atoms answer completeness is not a fair paired accuracy estimate for D versus the reasoner, and neither arm receives a headline holdout accuracy here. The raw outputs are retained unchanged for audit. The cohort is an unseen-figure diagnostic and evidence-quality check, not a population accuracy estimate or a basis to tune the frozen selection.

For exact raw-output audit, D returned: NH01 `Public Water Supply` (category only); NH02 `25` (value only); NH03 `-750` (value only); NH04 `50` (incorrect for the requested 2019 minimum); NH05 `Asia` (greatest only); NH06 `1.28` (value only). These outputs are consistent with D's frozen single-value instruction but incomplete for the multi-atom question text. The local reasoner outputs are stored verbatim in the JSONL alongside each evidence record.

## Architecture decision

Keep the raster method **outside the main answer path** until it passes a native-backbone paired evaluation. A1-E0 is the selected interface because it has the simpler evidence-only boundary and the only bounded-pilot signal above A1-S; the new figures show both useful evidence (four clean records) and real extraction failures. Do not claim the local reasoner validated H1 downstream accuracy: it has false abstentions and answer-completeness limits. Do not send raw image evidence directly to the native model; propagate a provenance-tagged textual evidence snippet and retain the image/extraction artifacts locally.

Do not add Paddle as a default source. There is no new evidence here that unconditional table fusion should replace image evidence. A raster snippet may be tested as an optional supplemental context source while native text retrieval and BD_C2_V remain unchanged.

## BD_C2_V integration for a controlled Stage 15 comparison

The existing native request body has two messages: the unchanged Answer Contract system message, then a user message containing the question, `additional_info` (including `answer_unit`), and retrieved context snippets marked with `[ref_id=...]`. BD_C2_V requests use the existing model route and output budget. No production file or request was changed.

For the challenger, generate A1-E0 locally and attach a provenance wrapper outside the generated JSON. The offline-only body composer at `repro/stage15/raster_evidence_context.py` implements this delta; it requires the caller to supply the existing canonical `ref_id` and refuses evidence objects containing a final-answer field:

```text
[ref_id=<existing canonical document ref_id>; source_type=raster_figure; page=<page>; figure=<figure>; image_sha256=<sha256>; producer=A1-E0/Qwen3.5-9B/FP16/no-thinking]
Machine-generated visual evidence (may be incomplete or wrong):
<the A1-E0 chart_type, observations, relations, conflicts JSON; no answer field>
[/ref_id]
```

Append that snippet to the existing user-message `Context:` after retrieved snippets. Keep the system message, question text, `additional_info`, retrieval results, answer contract, model route and generation settings byte-identical. Do not add the original bitmap to the paid request. The native answerer sees the proposed visual reading as another source-bound context snippet, can reconcile it with retrieved scientific text, and still owns the final answer and ref_id. Retain source-image hash, unmodified model output, prompt/model identity, and request-body diff in the offline audit trail. A control arm sends the original BD_C2_V body unchanged.

Proposed paired cohort: 24 WattBot questions, 12 with a pre-verified raster figure relevant to the answer and 12 matched no-raster/non-chart controls; freeze membership, gold values, units, references and scoring before perception generation. Report official answer-value scoring proxy separately from chart evidence correctness, final answer completeness, citation/ref_id validity, abstentions, unsupported answers, and the actual end-to-end WattBot score. Report raster-dependent and control strata separately. Only an authorized evaluation may send paid requests.

The configured route is `deepseek/deepseek-v4.1-flash-1017` through Wafer, at the frozen config rates `$0.038/M input tokens` and `$0.50/M output tokens`; no fallback route. Assuming 4,500 input + 300 output tokens per request and 500 extra input tokens on the 12 raster cases, the 24 paired questions (48 requests) estimate to about **$0.016 total**. A conservative output-cap bound with all 4,096 output tokens generated on all 48 requests is about **$0.107 total**, including the estimated input tokens (about **$0.11** rounded). These are estimates from the frozen config, not live pricing. Paid calls remain unauthorized and none were made.

## Limitations and remaining work

- The eight-item pilot and six-figure diagnostic are too small for an accuracy claim.
- The replacement cohort is new to logged Stage 14 Qwen runs, but could be familiar from model pretraining.
- The reasoner is local Qwen text-only, not the native BD_C2_V backbone.
- The new cohort's multi-part questions do not align cleanly with D's single-value output contract; keep it descriptive and do not tune or re-score it as an independent accuracy set.
- A1-E1 is incomplete (2/8); its output-length issue is preserved as a failure, not repaired by expanding inference.
- No paid paired native evaluation has run. It requires a separate authorization.
- Stage 14 is ready to hand off a frozen raster-evidence candidate to Stage 15 evaluation. It is not ready for production integration or a claim that it improves WattBot's >0.96 objective.
