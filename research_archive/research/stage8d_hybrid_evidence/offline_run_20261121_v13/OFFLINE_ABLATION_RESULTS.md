# Offline hybrid evidence ablation

Run `offline_run_20261121_v13` used the frozen Stage 8C query lists and the pinned Kohaku KVault. No provider calls, answer generations, labels, or index writes occurred.

## Arms

- A_dense: exact frozen Stage 8C dense/model-visible evidence and unchanged prompt rendering.
- U_union: preserve all frozen dense context snippets/order; append novel same-store BM25 nodes.
- H_rrf: exact-node RRF (k=60) over frozen model-visible dense order and same-store BM25 aggregate ranks.
- E_completion: dense context plus only structurally adjacent same-page paragraphs when source text ends at an open punctuation boundary.
- U_plus_E and H_plus_E: the respective retrieval policy plus that same bounded completion.

This is retrieval/context measurement only. There are no accuracy or official-score claims. The exact local Jina tokenizer was not loaded because its remote-code dependency was unavailable offline; UTF-8 prompt bytes and exact serialized request bytes are recorded instead.

## Coverage and packing metrics

See `QUESTION_LEVEL_EVIDENCE.csv`. It reports dense baseline candidates, BM25 candidate availability/use, new prompt-visible IDs, completion, baseline retention/displacement, exact duplicate counts, context/prompt hashes, serialized request bytes and local retrieval/packing latency.

## Summary by arm

| Variant | Qs | Mean BM25 candidates used | Mean novel visible nodes | Mean displaced baseline nodes | Mean exact-text duplicates | Mean request bytes | Mean BM25 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| A_dense | 12 | 0.00 | 0.00 | 0.00 | 9.00 | 119498 | 296.3 |
| U_union | 12 | 36.00 | 31.83 | 0.00 | 9.42 | 164210 | 296.3 |
| H_rrf | 12 | 36.00 | 38.92 | 20.92 | 20.42 | 189220 | 296.3 |
| E_completion | 12 | 0.00 | 0.00 | 0.00 | 9.00 | 119498 | 296.3 |
| U_plus_E | 12 | 36.00 | 31.83 | 0.00 | 9.42 | 164210 | 296.3 |
| H_plus_E | 12 | 36.00 | 38.92 | 20.92 | 20.42 | 189220 | 296.3 |

Novel prompt-visible counts use exact node IDs in packed context. A is the frozen Stage 8C model-visible dense evidence, not a fresh dense retrieval replay; each saved node ID, text and document identity was checked against the pinned native store. The Stage 8C receipts preserve planner queries and final prompt-visible snippets but not all raw dense match ranks; RRF therefore fuses the frozen prompt-visible dense order with per-query BM25 ranks and is a context-level RRF comparison, not a replay of the lost raw dense ranking.

## Interpretation guardrails

Candidate discovery is not evidence delivery: only node IDs in the final context count as prompt-visible. Exact node identity is used for overlap; document-only matches are not merged. BM25 additions authenticate to a unique manifest document and actual PDF hash. These checks authenticate source identity, not claim support.

The experimental limit is the locked Stage 8C serialized request envelope (200,000 bytes). The 128-node cap is shared across U/H/E combinations; BM25 returns at most 16 exact-node candidates per frozen planner query (48 before aggregation). A and all baseline evidence remain protected in U/E; H may displace passages and reports that count. Token counts are not claimed because the answer-model tokenizer was unavailable without remote-code/model access; exact request bytes and the locked ModelLimit byte/context contract are preserved.

No new native answer was generated, so whether any evidence delta changes answer accuracy, citations, abstention, or scientific reasoning remains unmeasured.
