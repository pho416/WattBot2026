# Frozen visual diagnostic: results

This is a 16-item source-image diagnostic, not official WattBot questions or a paid native-backbone evaluation. The inputs and independently authored labels were frozen before generation in `HOLDOUT_PROTOCOL_FROZEN.json`. **Annotation provenance correction:** the frozen label file says “Human visual inspection,” but the source images were inspected by the assistant, not an independent human reviewer. The frozen file is preserved unchanged. The reference labels were established without model predictions; they have not received separate human verification. The 16 image hashes did not occur in Stage 13 JSON/JSONL or prior Stage 14 JSONL prediction logs; the prior candidate inventory excluded known Qwen-visible xrefs. This does not exclude unlogged exposure or pretraining. Figure selection here used the frozen source images, not automatic retrieval. It does not establish end-to-end performance on native questions.

Qwen generated 15/16 complete, parsed outputs. One positive (V6H005) hit the fixed 512-token cap and did not parse; it is a failure, not retried. All four negative photo controls correctly described a lack of chart data. Their empty/null chart records fail the V6 evidence validity gate, so a correctly supplied source-bound receipt would fall back rather than inject this evidence. This is not a measurement of downstream paid-model abstentions. On the 12 positive questions, 9/12 provided evidence sufficient for the requested reference under a conservative source review. This is evidence sufficiency, not model answer accuracy. The source-matched lines and printed values are small, selective diagnostic cases.

| Case | Evidence review | Requested reference |
|---|---|---|
| V6H005 | Incomplete generation; no parseable evidence | batch 512 |
| V6H009 | Full-stack comparison and year correct | 2020 |
| V6H013 | Final labeled line point correct | 56.5 |
| V6H014 | Total-stack ranking correct; component observations wrongly label approximately total heights as industrial component values | 2020 |
| V6H016 | Row and column bound to printed value correctly | 55% |
| V6H018 | Ontario and 2021 located, but other regional values are labeled MGD despite being read on the MLD scale; comparison is not reliably supported after unit conversion | Ontario |
| V6H023 | Model size, GPU legend and bar comparison correct | A100 |
| V6H026 | Heatmap row, column and printed value correct | 119% |
| V6H032 | Describes kettle and microwave rather than requested dishwasher subplot | 100 |
| V6H033 | Correct qualitative decrease of compute fraction | fall |
| V6H036 | Correct line/year binding and geometric reading | 5.0 ± 0.12 years |
| V6H038 | Correct legend/line association and ordinal comparison | 2028 greater |
| V6H003, 006, 015, 034 | Correctly identified unsupported photographic controls; rejected by V6 chart evidence schema | unsupported |

The four numerical references V6H013, V6H016, V6H026 and V6H036 meet their predeclared diagnostic tolerances. Three are printed-label reads; only V6H036 is a geometric line-coordinate read. No official WattBot tolerance or official score applies. V6H018 illustrates a dual-unit inconsistency, but the cohort does not independently test two unrelated y-axis series or scatter-series binding; stacked proportions are also not quantified. Do not infer generalization to those classes.

All 16 used the same local frozen Qwen extractor with the correctly configured OCR and chart detectors, 524,288 maximum image pixels and 512 output tokens. The bar-detector first invocation used an incompatible 18-class config with the one-class checkpoint; its outputs are preserved in `bar_detections_rejected_config` and were never passed to Qwen. A second detector pass used the matching bar configuration. Eleven initial attempts were rejected by the GPU guard before model generation because GPU allocations were still being released; only those pre-generation failures were retried, after waiting for the guard, and original logs remain. No completed or truncated generation was repeated. Median generation receipt time, including model load but excluding OCR/detectors, was 38.9 seconds; median invocation wall time was 58.2 seconds (range 40.8–92.8). There were no paid API calls.
