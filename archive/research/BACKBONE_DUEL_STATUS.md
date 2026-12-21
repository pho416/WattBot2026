# Completed real backbone comparison ? 14 November 2026

All three candidates completed the same eight predeclared permitted development questions with real model responses. PaperQA leads this sample; this is a small working-development comparison, with no validation/generalization claim. Existing control and candidate predictions are preserved. No additional inference was run after grading.

## Official results

- **PaperQA:** official score **0.762500**; answer correctness **75.0%** (6/8); mean citation F1 **0.750000**. 1 wrong answered values, 1 false abstentions. 303 paid calls, **$0.019069390** confirmed charges in this comparison ledger, including repairs/retries.
- **Repaired WattBot:** official score **0.635417**; answer correctness **62.5%** (5/8); mean citation F1 **0.583333**. 0 wrong answered values, 3 false abstentions. 12 paid calls, **$0.006079094** confirmed charges in this comparison ledger, including repairs/retries.
- **KohakuRAG:** official score **0.550000**; answer correctness **50.0%** (4/8); mean citation F1 **0.625000**. 1 wrong answered values, 3 false abstentions. 16 paid calls, **$0.010427156** confirmed charges in this comparison ledger, including repairs/retries.

PaperQA exceeds repaired WattBot by 0.127083 official-score points and one correct answer. Its gains include a correct q215 pair and citation credit on an incorrect q085 answer; q338 and q514 have lower citation F1 than the control. Kohaku uniquely answers q085 correctly, but abstains on q301/q338 and emits a noncanonical q215 pair. These regressions argue for a provisional sample ranking, with the control retained.

The unchanged [official scorer](../../Score.py) uses 0.75 answer value + 0.20 citation F1 + 0.05 clean-abstention credit. Required answer units carry zero direct official weight. Source transport checks and document recall do not establish mathematical/claim correctness.

## Index failure and recovery

There was no active Python indexing worker at the initial process inventory. Indexing had failed: the preserved [failure receipt](backbone_duel_20261114/kohaku_index/bounded_parser_failure.json) records a 34,376,517,632-byte CPU allocation request after 119 completed documents. Missing IDs were **zhang2025cpu, zhang2026, zschache2025**. The first is the next document in the deterministic indexing order; the others were not reached.

A SQLite online backup preserved a consistent pre-resume database, including committed WAL state. The [before audit](backbone_duel_20261114/kohaku_index/integrity_before_resume.json) verified 119 documents / 89,886 nodes and vectors, source PDF hashes, every checkpoint count, finite 1,024D vectors, vector-to-node bindings, and reciprocal parent/child links. Section hashes are inherited from their authenticated document roots. No partial uncheckpointed document or orphan vector was found.

Native pypdf parsing put a 38,828-character diagram block on zhang2025cpu page 4 into a single leaf (19,384 content tokens; 19,386 including special tokens). The loaded configuration has 16 attention heads and a tokenizer window of 8,194. The float32 padded attention tensor is `8 ? 16 ? 8194 ? 8194 ? 4 = 34,376,517,632` bytes, exactly matching the failed allocation. See the [OOM cause receipt](backbone_duel_20261114/kohaku_index/oom_cause_receipt.json). Only this oversized leaf was split into 20 contiguous exact source fragments, each at most 1,024 native-tokenizer tokens including special tokens. The full paragraph/root text is unchanged, and stored paragraph character offsets authenticate every fragment. No token decoding, fabricated OCR, or scientific text replacement was used. This adds 19 leaves to that document and changes its native parent averages through the original propagation algorithm. The other two PDFs needed no segmentation repair. See [parse diagnosis](backbone_duel_20261114/kohaku_index/missing_pdf_diagnosis.json) and [repair receipt](backbone_duel_20261114/kohaku_index/zhang2025cpu.parse_receipt.json).

Resume indexed only the three missing documents: 511, 441, and 501 nodes respectively. The [final audit](backbone_duel_20261114/kohaku_index/integrity_after_resume.json) passed with **122 PDFs / 91,339 nodes and vectors / no missing documents**. Every original checkpoint and every original serialized node plus embedding for the 119 preserved documents has the same SHA256 digest as before recovery. The [manifest](backbone_duel_20261114/kohaku_index/manifest.json) was created only after completion; its native call trace covers the three resumed documents.

A [fresh process](backbone_duel_20261114/kohaku_index/fresh_process_retrieval.json) reloaded the genuine native store, embedded a new CPU/GPU energy query with genuine Jina, and returned eight source-linked results with original text/page/hash validation. Offline recovery and this retrieval probe used zero paid calls.

## Real upstream paths and fidelity

- KohakuRAG pin `f3d27c8d24616b75508795766355632640979e5b` executes native PDF payloads, DocumentIndexer, Jina, KVaultNodeStore, LLMQueryPlanner and RAGPipeline structured answering. Upstream declares kohakuvault>=0.7.1, but genuine 0.7.1 lacks imported TextVault; genuine **1.1.0** supplies it, including the Windows compiled extension. [Dependency/runtime probes](backbone_duel_20261114/kohakuvault_probe/receipt.json) and the successful native index/reload establish actual behavior. No Vault stub or replacement was used.
- Jina is unchanged: jinaai/jina-embeddings-v3 revision `ab036b023d30b4d1138c4c3bfa9f0c445ab455d6`, official implementation `bd55a5ec8e6c0fb1d6c26efb4b6a4a74ce8a88d3`, CPU float32, 1,024D, encode batch size 8, paragraph mode averaged, native normalized immediate-child propagation, no task/LoRA adapter. The first historically preserved document used batch size 1. The installed tokenizer emits a compatibility/regex warning; its configuration was preserved.
- Kohaku uses existing retrieval settings top_k=16, max three planner queries, retrieval deduplication and frequency reranking, parent_depth=1, child_depth=0, snippet_dedup=none, bm25_top_k=0. These are configured native options, differing from the upstream script defaults top_k=5/no rerank. OpenAI-compatible OpenRouter transport is upstream supported. Temperature remains provider default on this native backend; baseline/PaperQA request zero.
- PaperQA pin `c692d0dfeac4a0296599f7fe21a253a58b7ac12a` executes real ToolSelector, paper search, dense/MMR evidence retrieval, model evidence summaries, synthesis, citation binding and native stopping/fallback. It uses supported local BGE embeddings and preserved pre-chunked source packets for all 122 PDFs/10,765 chunks. Its 512-token embedding limit does not remove original source text from authenticated sidecars. Display aliases are mapped through immutable original source IDs.
- PaperQA q562/q516 initially used 12-step/300-second bounds; later questions used the upstream 500-second timeout without a timestep cap, bounded globally by money/requests. q516 preserves its genuine generated native timeout fallback as an unsure/abstention result. Exact paid-response/native-session reuse for adapter repairs is recorded; no mock response is a benchmark prediction.
- The baseline verifier was retained. Transport schema handling accepts categorical expression wrappers and expands explicit model-assigned multi-slot facts into singular-slot aliases without altering their original quote/value/unit/source. Bounded schema-repair charges are included.
- [PaperQA live fidelity](backbone_duel_20261114/paperqa_live_source_fidelity.json) checks every saved context against its original source packet, including IDs, text, spans, quantities, units and canonical provenance. [Kohaku live fidelity](backbone_duel_20261114/kohaku_live_source_fidelity.json) checks every retrieved snippet text and metadata against its stored native node, original PDF hash and citation IDs. These checks certify preservation, not generated summary/answer entailment.
- Existing figure/equation limitations remain disclosed separately: no exact printed Xia chart bar totals, lost Strubell equation fraction/subscript structure, incomplete table/header/footnote geometry and figure-caption certification. No new PDF audit or fabricated figure evidence was introduced; images were not sent to generation.

## Per-question outcomes

Each entry reports submitted value, official correctness, citation F1 and official row score. Scientific abstentions and the genuine PaperQA timeout fallback stay in the denominator.

### q562

- Repaired WattBot: `53`; correct; citation F1 1.000000; official row 1.000000.
- PaperQA: `53`; correct; citation F1 1.000000; official row 1.000000.
- KohakuRAG: `53`; correct; citation F1 1.000000; official row 1.000000.

### q516

- Repaired WattBot: `is_blank`; false abstention; citation F1 0.000000; official row 0.050000.
- PaperQA: `is_blank`; false abstention; citation F1 0.000000; official row 0.050000.
- KohakuRAG: `is_blank`; false abstention; citation F1 0.000000; official row 0.050000.

### q470

- Repaired WattBot: `19000`; correct; citation F1 1.000000; official row 1.000000.
- PaperQA: `19000`; correct; citation F1 1.000000; official row 1.000000.
- KohakuRAG: `19000`; correct; citation F1 1.000000; official row 1.000000.

### q514

- Repaired WattBot: `2`; correct; citation F1 1.000000; official row 1.000000.
- PaperQA: `2`; correct; citation F1 0.666667; official row 0.933333.
- KohakuRAG: `2`; correct; citation F1 1.000000; official row 1.000000.

### q338

- Repaired WattBot: `ML.ENERGY Benchmark`; correct; citation F1 1.000000; official row 1.000000.
- PaperQA: `ML.ENERGY Benchmark`; correct; citation F1 0.666667; official row 0.933333.
- KohakuRAG: `is_blank`; false abstention; citation F1 0.000000; official row 0.050000.

### q301

- Repaired WattBot: `0`; correct; citation F1 0.666667; official row 0.933333.
- PaperQA: `0`; correct; citation F1 0.666667; official row 0.933333.
- KohakuRAG: `is_blank`; false abstention; citation F1 0.000000; official row 0.050000.

### q085

- Repaired WattBot: `is_blank`; false abstention; citation F1 0.000000; official row 0.050000.
- PaperQA: `55`; incorrect value/format; citation F1 1.000000; official row 0.250000.
- KohakuRAG: `53.625`; correct; citation F1 1.000000; official row 1.000000.

### q215

- Repaired WattBot: `is_blank`; false abstention; citation F1 0.000000; official row 0.050000.
- PaperQA: `(1.65,0.5)`; correct; citation F1 1.000000; official row 1.000000.
- KohakuRAG: `1.65, 0.5`; incorrect value/format; citation F1 1.000000; official row 0.250000.

q215 is a concrete Kohaku formatting failure: its genuine retrieved IEA text contains 1.65 and 0.5 L/kWh, but native answer_value is `1.65, 0.5`. The official parser requires list syntax such as `(1.65,0.5)` and marks this value incorrect. The native output and first official score were preserved; no post-label formatting correction or rerun was performed. PaperQA q085 emits 55 instead of the correctly scored 53.625, despite citing the relevant paper. All candidates abstain on q516; Kohaku misses the relevant document, while the other two retrieve it without producing a scored answer.

## Budget and runtime deviations

Confirmed charges for the current three-candidate ledger: **$0.035575640 across 331 physical calls**. Historical conservative carry: **$0.192560432**. Global accounted liability: **$0.228136072**; **$1.571863928** remains below the $1.80 working ceiling, plus the untouched $0.20 safety reserve under the $2.00 hard cap. This recovery added **16 Kohaku calls / $0.010427156**. All new entries are completed with provider cost receipts; no pending/failed charge is omitted.

The [shared ledger](backbone_api_budget/global_budget.json) reserves before each physical request, reconciles completed reservations only against authenticated usage.cost, retains uncertain charges, disables unpriced fallbacks, and enforces the global caps across candidates and retries. The aggregate request bound was previously amended from 256 to 512 in its journal without changing dollar ceilings. There are 367 aggregate calls including 36 historical calls. LiteLLM model-cost warnings are not used as accounting. The key was checked Boolean-only in the [actual inference interpreter and spawned worker](backbone_duel_20261114/environment_recovery.json); no secret was displayed or saved.

The first Kohaku planner call completed, then its native answer request was rejected before dispatch by the original 120 KB transport ceiling. A read-only exact-paid-planner replay plus real native retrieval [measured 137,091 bytes](backbone_duel_20261114/kohaku_index/native_context_bound_diagnosis.json). Kohaku alone now selects a finite 512,000-byte ceiling; serialized byte/token context checks and conservative full-request dollar reservation remain enforced. The largest paid Kohaku request was 189,751 bytes. Native context was not truncated. The original error checkpoint was retained, and completed planner response #316 was reused only after exact full-request hashing; this is recorded in q562.

A stdin-based multiprocessing diagnostic failed because Windows spawn cannot reload <stdin>; rerunning the actual CLI preflight succeeded, with zero paid calls. This diagnostic did not alter candidate predictions. Tracing was filtered by package name during resume to avoid profiling unrelated PDF operations; original native calls remain source mapped. The bounded source-parsing repair and enlarged request bound are implementation repairs disclosed above.

Stored elapsed times for reused native sessions measure adapter reprocessing, so they cannot support a clean end-to-end speed ranking. [Cost summary](backbone_duel_20261114/cost_summary.json) records per-candidate physical HTTP wait totals and charges; those totals include different numbers of native tool/summary calls.

## Reproducible evidence

- [Paired official evaluation](backbone_duel_20261114/paired_evaluation.json), [24-row outcome CSV](backbone_duel_20261114/per_question_results.csv), [prediction hashes frozen before grading](backbone_duel_20261114/prediction_freeze.json).
- [Immutable protocol](backbone_duel_20261114/protocol.json), [question-only inputs](backbone_duel_20261114/inputs.json), [input receipt](backbone_duel_20261114/input_receipt.json). All eight IDs are permitted development data; only these selected labels were used for grading. Protected question/answer rows were not selected or surfaced.
- [WattBot predictions/submission](backbone_duel_20261114/live/repaired_wattbot/), [PaperQA predictions/submission](backbone_duel_20261114/live/paperqa_source_native/), [Kohaku predictions/submission](backbone_duel_20261114/live/kohaku_source_native/).
- [Previous status preserved](backbone_duel_20261114/BACKBONE_DUEL_STATUS.pre_recovery.md). This report supersedes its earlier missing-dependency/mock-only/zero-paid status.

Verification used native index audit/reload/retrieval, all 24 genuine prediction checkpoints, unchanged scorer identity and prediction hashes, source-adapter round-trips, and focused budget tests (22 passed, zero paid calls). No completed index document or completed WattBot/PaperQA prediction was rebuilt. No locked/frozen dataset modification, new phase directory, architecture version, commit or push occurred.
