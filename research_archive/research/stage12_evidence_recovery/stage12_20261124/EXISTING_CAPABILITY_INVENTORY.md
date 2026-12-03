# Existing capability inventory (Stage 12, Phase 0)

Sources: code read in this stage (file:line where useful), plus exact frozen requests from `native_a_vs_bd_c2_failure_eval/a_vs_bd_c2_2aeaacdc_916e0bcb`. Narrative reports were used only as pointers.

## Local PDF / ML stack
- PyMuPDF 2.1 (`fitz` 1.28.6). **`pymupdf_layout` 2.1 is installed**, so `Page.find_tables()` runs an ONNX layout model; under memory pressure it prints `find_tables: … bad allocation`.
- Also installed: pymupdf4llm 2.1, onnxruntime 1.31, torch 2.9 CPU, transformers 4.57, Pillow 13.
- No OCR engine and no local chart/vision model.

## Active in the BD_C2 runtime path (`repro/native_a_vs_bd_c2/eval.py` → pinned Stage 8F `_build_contexts` → Stage 10A C2)

| Capability | Where | Parameters actually executed |
|---|---|---|
| Dense retrieval (canonical Kohaku, local Jina 1024-d, KVault) | `RAGPipeline.retrieve` with frozen planner queries | top_k 16, frequency rerank, parent_depth 1 |
| Lexical retrieval (FTS5 sidecar over authenticated Kohaku nodes) | `run_offline.search_sidecar` | plain OR-BM25 over all question tokens, **16 hits per query** |
| Dense-preserving hybrid union | `stage8d_hybrid.dense_preserving_union` | candidate budget 128 |
| Bounded supplement selection | `bounded_dense_preserving_union` | 20,000 B supplemental budget, 16 spans, ranked by lexical overlap |
| Source completion (atomic boundary pairs) | `_atomic_boundaries` | dense documents only |
| Raw table snippets (D_P) | `run_evidence_quality.relevant_tables` | **dense documents/pages ±2 only**; requires a question "anchor" token (digit, hyphen or dot) in the table text; cap 2 |
| Whole-snippet packing | `run_offline.fit_snippets` | baseline dense nodes never removed |
| Stage 9 answer contract | `kohaku_live.render_native_prompt` | identical system prompt for every arm |
| C2 authenticated source-span recovery | `native_c2_challenger.prepare_native_arm_request` | ≤2 spans, ≤10,000 B; documents already cited; GPU-count operand completion |

## Implemented but NOT executed by BD_C2 (experimental or other arms)
- **F_P / BF verified table relations:** `_partial_table_candidates` and `structure_aware.verified_table_row_relations` / visual subrows. Fed only to F_P and G_P. The q389 grouping fix lives in `repro/native_a_vs_bd_c2/table_group_fix.py`.
- **E_P / G_P setwise group selection:** `structure_aware.select_groups`.
- **V vector bar-chart extraction:**
  - `wattbot/figure_vector_extractor.py`: Stage 10B.1/10B.2, untracked.
  - `wattbot/figure_evidence.py`: `collect_records`, `select_record`, `insert_figure_evidence`; max 1 record; abstains on ties.
- **Table geometry adapter:** `wattbot/table_geometry.py`, used by `pdf_tables.extract_table_packets(geometry_adapter=True)`.
- **Production proof head / scientific path:** `kohaku_production.py` → `scientific.refine/proof_prompt/evaluate_proof`, `semantic_proof_integration`, `kohaku_recovery.recover_geometry_tables`. This is a separate production pipeline that does not use BD or C2.
- **Other untracked or unused helpers:** `evidence_gap_recovery.py`, `operand_verification.py`, `question_requirements.py`, `evidence_chains.py`. None are imported on the BD_C2 path.

## Previously evaluated mechanisms (measured, not inferred)
| Mechanism | Prior outcome |
|---|---|
| BD (hybrid) | Paid fixes q430, q296, q536; native A vs BD_C2 run fixes q469, q214, q216 |
| BF | Option C: 23/24 requests identical to BD; additions redundant |
| C2 | Inserted only q482 and q516; q516 fixed, q482 operand recovered |
| V (10B.2) | q565 Fig. 4 and Fig. 5 VERIFIED; integration blocked by a selection tie |

## Missing capabilities identified in this stage
1. Retrieval of **long multi-entity nodes** (tables flattened into one text node) that BM25 length normalization pushes below the 16-hit cut.
2. Any **raster chart** reading: no OCR or vision model locally.
3. A **scope-aware figure representation** (captions are omitted by `render_record`).

## Reusable assets (all read-only, hashes unchanged)
- KVault `backbone_duel_20261114/kohaku_index/native.db` (`3ce039bb…`)
- FTS5 sidecar `stage8d_hybrid_evidence/offline_run_20261121_v13` (88,881 nodes)
- `parsed_documents.jsonl`, `parse_manifest.json`, PDFs
- Frozen genuine planners for the 17-question cohort, plus Option C and Stage 9 planners
