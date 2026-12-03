# PaperQA real runtime and paired benchmark ? 14 November 2026

**Real upstream inference is complete: eight PaperQA predictions, paired against repaired WattBot and genuine KohakuRAG. PaperQA leads this development sample with official score 0.762500, answer correctness 6/8 (75%), and mean citation F1 0.750000.**

The complete outcome, recovery evidence, per-question metrics, costs and runtime deviations are in the [current backbone comparison report](BACKBONE_DUEL_STATUS.md). [Official machine-readable results](backbone_duel_20261114/paired_evaluation.json) and the [per-question CSV](backbone_duel_20261114/per_question_results.csv) preserve the first evaluation after all 24 predictions were frozen. The previous mock-only/zero-paid status is obsolete and preserved in [the historical report](backbone_duel_20261114/PAPERQA_RUNTIME_STATUS.pre_recovery.md).

## Actual execution

Pin `c692d0dfeac4a0296599f7fe21a253a58b7ac12a`, genuine ToolSelector/search/dense-MMR evidence/model summaries/synthesis/citations/stopping. All real model calls use `deepseek/deepseek-v4.1-flash-1017` through the global guard. Supported local BGE embeddings use preserved source packets from 122 PDFs and 10,765 chunks. Full source text and numerical provenance survive embedding truncation in authenticated sidecars. This does not claim reproduction of the published 2024 paper/models.

All saved native contexts match their original source packets in the [live source fidelity receipt](backbone_duel_20261114/paperqa_live_source_fidelity.json). Native aliases are bound to immutable original IDs. [Prediction checkpoints and native sessions](backbone_duel_20261114/live/paperqa_source_native/) contain real responses; earlier synthetic wiring tests do not count as inference evidence.

q562/q516 initially used 12 steps/300 seconds; later questions used the upstream 500-second timeout and no timestep cap. q516 is a genuine generated native timeout fallback, retained as an abstention and an incorrect outcome. Reprocessing an exact saved native session or exact paid task-format response for adapter repairs is explicitly recorded. Saved elapsed times for those repairs are not full native runtime measurements.

PaperQA submits correct values for q562, q470, q514, q338, q301 and q215; q085 returns 55 and scores incorrect; q516 abstains. Extra/partial citations lower F1 on q514/q338/q301. The existing figure/equation extraction limits are disclosed in the full report; source preservation alone does not certify generated reasoning.

## Shared budget and Kohaku recovery

PaperQA used 303 physical calls and $0.019069390 in confirmed current-ledger charges, including all native evidence summaries and adapter repairs. Across all three candidates the current ledger records 331 calls / $0.035575640 confirmed charges. Including $0.192560432 historical conservative carry, global accounted liability is **$0.228136072**, below the $2.00 hard cap. [Budget receipts](backbone_duel_20261114/cost_summary.json) retain the breakdown.

Kohaku dependency/import, original Jina assets and native index are operational. Its interrupted 119-document index was resumed only for zhang2025cpu, zhang2026 and zschache2025. All 122 PDFs / 91,339 nodes and vectors pass integrity checks; all original 119 checkpoints and document/embedding digests are unchanged. A [fresh process](backbone_duel_20261114/kohaku_index/fresh_process_retrieval.json) reloaded the store and performed genuine Jina retrieval. All eight real Kohaku predictions are included in the comparison.

No further paid inference is needed for this deliverable. Locked/frozen data, the official scorer and completed prior candidate predictions were not modified; no new architecture version, commit or push was created.
