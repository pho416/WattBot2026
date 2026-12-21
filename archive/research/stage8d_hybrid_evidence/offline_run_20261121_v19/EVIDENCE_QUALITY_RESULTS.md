# Stage 8D evidence-quality validation

Run `offline_run_20261121_v19` is an offline, no-label replay of the exact Stage 8C frozen retrieval. Historical result identity remains `stage8c_fresh_abc_native_only_v1` / `run_stage8c_abc_20261120T172445Z_703a1ca2`. No inference or provider calls occurred.

## q153 cross-page source trace

Pinned `iea2025.pdf` SHA-256: `3956b80152d4aac6b659a09d0cd7671a4bd53efeeb067e4d50df4230701b33e4`. The PDF and parsed cache agree on physical/printed pages 249–250. Page 249's last body block ends `...would need to be scaled up to around`; page 250's first body block begins `a third of energy-intensive industries, a quarter of high-tech industries and 15% of other light industries`. The new adjacency sidecar links only those exact source spans because they are consecutive body spans in same-document reading order, previous span is open-ended, continuation begins lowercase, and page 250 does not begin a new section. The full relation becomes prompt-visible in Completion and BU+Completion; original dense and U did not contain the full continuation pair.

## Retrieval/context measurements

See `QUESTION_LEVEL_EVIDENCE.csv` for A, U, bounded U, Completion and the combined arm. U remains the original 128-candidate dense-preserving union; bounded U has a predeclared 20,000 serialized-request-byte supplemental budget and 16-span cap. It ranks by deterministic query-term overlap, deduplicates only exact authenticated paragraph/node spans, never removes dense evidence, and logs each omitted candidate/reason in JSONL trace. Candidate relevance and prompt-visible evidence are reported separately.

No model tokenizer was loaded. Serialized request bytes are exact under the locked Stage 8C request serializer; no token count or latency for a provider call is claimed. Sidecar extraction latency is local-only and is not inference latency.

## Table structure

The new `TABLE_CELL_SIDECAR.jsonl` stores original PDF cell text, row/column indices, cell boxes, page, pinned PDF hash, and an overlap check against the canonical parser's table region. Parser text is attached to cells only where its pipe grid aligns in row/column cardinality (or a trailing embedded table caption is recognized). No numeric formatting is repaired. A geometry grid with unaligned text remains explicitly marked and is not promoted to verified parsed-cell text.

## Independent source-boundary controls

The offline source-structure scan froze 2 open-sentence boundary examples from `agl2025` and `abera2026` based on structure-only selection. These are authenticated source continuity controls, not model answer evaluations; exact spans and hashes are in `INDEPENDENT_BOUNDARY_CONTROLS.json`.

## RRF limitation

Stage 8C retained prompt-visible dense snippets and order, not the retriever's raw dense candidate ranks. Recomputing dense ranks would require query embeddings and the local embedding model; no raw-rank checkpoint was found. Therefore this run does not claim a genuine candidate-level RRF comparison. Stage 8D v13's H remains its separately labeled context-level fusion diagnostic.

## Scientific completeness limitations

Additional IDs alone are not completeness. Question-level evidence and per-source-cell mappings are preserved so entity/metric/value/unit/scope/relationship can be inspected. q085 and q389 table sidecars recover geometry-linked rows/columns from original PDFs; q085's GPT-3/GShard energy column relationship is present in structured cell grid, while the source table records GShard at 24.1 MWh and surrounding prose rounds it to 24 MWh. q389's table layout distinguishes 400 TPS from 600 TPS and associates selected instance and total-cost columns, but raw extraction remains separately visible. q214's CO2/CO2e and net/gross scopes are not resolved by retrieval. No answer correctness was measured.

## Next experiment boundary

The only proposed live candidate is A vs bounded U + authenticated completion, subject to a fresh predeclared cohort and normal RunBudget authorization. Completion recovered the complete q153 cross-page relation and independent source-continuity controls are selected from other source documents, with no dense evidence displaced. This is an evidence-preparation result, not an answer-quality result. No paid authorization is present.
