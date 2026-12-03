# Stage 17 Gate 3 — Audit Gaps and Evidence Boundaries

## 1. Purpose

This document records every intermediate execution artifact that was not persisted to disk during the blind 60-question Stage 17 Gate 3 evaluation (`outputs/research/stage17_finalization/stage17_20261126/gate3_ind_val_60q/`), explains why it is unavailable under the audit-only zero-inference constraints, and draws a strict boundary between **100% verified execution facts** and **bounded structural inferences**.

---

## 2. Inventory of Persisted vs. Unavailable Artifacts

### 2.1 Available and Inspected Persisted Artifacts

| Artifact | Location | Coverage | Integrity / Hash |
|---|---|---|---|
| Official summary | `gate3_ind_val_60q/GATE3_OFFICIAL_SUMMARY.json` | All 60 questions, official metrics, breakdowns | SHA-256 `711b9c1ca92137467d1e2131c867e1f026c45991556db95e8c65987b285fd246` |
| Per-question score table | `gate3_ind_val_60q/GATE3_PER_QUESTION.csv` | All 60 rows (`val_ok`, `cit_prec`, `cit_rec`, `cit_f1`, `na_ok`, `weighted_score`, tokens, cost, latency) | Verified against `Score.py` |
| Budget & call ledger | `gate3_ind_val_60q/ledger_validate.json` | All 120 API calls (`60` planner + `60` M1), `request_sha256`, `wire_bytes`, `prompt_tokens`, `completion_tokens`, settled cost (`$0.078162`), `0` unresolved | Verified |
| Planner query cache | `gate3_ind_val_60q/planner_cache_validate.jsonl` | Exact `planner_queries` list executed for all 60 questions | Verified |
| Execution checkpoint | `gate3_ind_val_60q/checkpoint_validate.jsonl` | All 60 questions: `config_sha256`, `request_sha256`, `receipt` (`input_sha256`, `dense_dedup`, `rafr_visual`, `contract_v2`, `visible_ref_ids`, `final_request_sha256`, `final_wire_bytes`, `vector_policy`, `planner_mode`, `planner_query_count`, `citation_audit`), verbatim M1 `raw_content`, `prediction` | `config_sha256 = 060b937a4e8a72aa51a5e96fb6ab727ee5622d1f0538ad45b1bbe96ff35b0d2a` |
| Final Kaggle submission | `gate3_ind_val_60q/submission_validate.csv` | All 60 submitted predictions | Verified |
| Frozen Gate 3 manifests & config | `STAGE17_FRESH_IND_VAL_MANIFEST.json`, `STAGE17_GATE3_IND_VAL_MANIFEST_V2.json`, `STAGE17_FROZEN_UNIFIED_CONFIG.json` | Cohort definition (`60q`), blind input hashes, selected Arm B config | Verified |
| Live `Qwen3-VL-Reranker-2B` cache | `gate3_ind_val_60q/v6_live_cache/vl_reranker/{in_*.json,out_*.json}` | All 13 triggered candidate-reranking calls (`q057, q086, q104, q221, q252, q264, q410, q515`, etc.) | Verified |
| Live `A1-E0` receipts & PNG renders | `gate3_ind_val_60q/v6_live_cache/a1_e0_receipts/*.json` and `images/*.png` | All 20 live `Qwen3.5-9B` visual extractions and authenticated 144-DPI PDF region renders | Verified |
| Lexical FTS5 & corpus store | `outputs/stage4_hybrid/index/` (`lr.FTS`) + `data/processed/parsed_documents.jsonl` + `data/raw/metadata.csv` | Deterministic offline `FTS5_bm25_reimpl` + `BM25L_default` RRF rankings and exact node spans | Read-only verified |

### 2.2 Unavailable / Ephemeral Intermediate Artifacts

1. **Full Serialized `D_P`, `BD_C2`, and `final_req` Prompt Bodies (`messages[0..1]`)**:
   - **Why unavailable**: `repro/stage17/submit_pipeline.py` (line 715) instantiated `Builder().open(proto_dir)` and `builder.build(q, queries, td_path / qid)` inside `tempfile.TemporaryDirectory(prefix="wattbot-stage17-submit-")`. It persisted the cryptographic hashes (`input_sha256`, `final_request_sha256`), `final_wire_bytes`, `dense_dedup` block/byte counts, and the sorted list of all cited documents in the prompt (`visible_ref_ids`), rather than writing ~9 MB of serialized prompt JSON bodies to `gate3_ind_val_60q/`.
   - **Why not regenerated during this audit**: Reconstructing `D_P` byte-for-byte requires running `JinaEmbeddingModel` (`jinaai/jina-embeddings-v3`) over the 60 question/planner-query sets. Section 8 strictly prohibits performing new model inference (`"Do not perform new model inference"`).

2. **Per-Node Dense Retrieval (`D_P`) Ranking List & Packer V2 `union_audit` Receipt**:
   - **Why unavailable**: `fusion_preserving_select_and_pack_v2` returns `(selected_snippets, union_audit)` inside `Builder.build(...)`, which lived inside the ephemeral `td_path / qid` build directory and was not copied into `checkpoint_validate.jsonl`.

3. **Per-Question Stage 10A `c2_receipt` (`selected_source_spans`)**:
   - **Why unavailable**: `builder.c2.prepare_native_arm_request` returned `(bd_c2_body, c2_rcpt)` in memory during `Builder.build(...)`; `submit_pipeline.py` recorded `input_sha256 = digest(built["bodies"]["BD_C2"])` after C2 + Vector Ties, without persisting `c2_rcpt` separately. (However, C2's exact eligibility predicates in `wattbot/stage10a_evidence_recovery.py` are purely deterministic regex/set functions over `question`, `answer_unit`, and `visible_ref_ids`.)

4. **Raw Planner Provider Responses (`reasoning` trace on 256-token truncated planner calls)**:
   - **Why unavailable**: `_generate_live_planner_queries` (`submit_pipeline.py` lines 599–616) persisted the parsed `planner_queries` to `planner_cache_validate.jsonl` and token/cost counts (`prompt_tokens`, `completion_tokens`) to `ledger_validate.json`, without saving the raw OpenRouter JSON envelope for planner calls. Nonetheless, `completion_tokens == 256` combined with fallback `planner_queries == [question]` on 21/60 questions (`q004, q023, q057, q134, q138, q171, q451`, etc.) deterministically proves `max_tokens=256` truncation during internal reasoning.

5. **Raw M1 OpenRouter Envelope (`reasoning` chain-of-thought text, provider name)**:
   - **Why unavailable**: `checkpoint_validate.jsonl` persisted verbatim `choices[0].message.content` (`raw_content`) and `ledger_validate.json` persisted `prompt_tokens`, `completion_tokens`, and `actual_cost_usd`, but `choices[0].message.reasoning` was not stored. All M1 JSON `explanation`, `answer`, `answer_value`, and `ref_id` fields are 100% preserved verbatim.

---

## 3. Exact Verification Status on Specific Audited Questions

Every document-level omission (`doc not in visible_ref_ids`) is **100% cryptographically verified** from `checkpoint_validate.jsonl` (`receipt.visible_ref_ids`), because `extract_visible_ref_ids(final_req)` scans the exact `final_req` sent to OpenRouter. Specifically:

- **100% Verified Absent from Final M1 Prompt (`doc not in visible_ref_ids`)**:
  - `q009`: `patterson2021` is absent from `visible_ref_ids`.
  - `q156`: `strubell2019` is absent from `visible_ref_ids`.
  - `q451`: `tokenpowerbench2025` is absent from `visible_ref_ids`.
  - `q138`: `bolaoszuiga2026` and `shehabi2024` are both absent from `visible_ref_ids`.
  - `q190`: `luccioni2024` is absent from `visible_ref_ids`.

- **100% Verified Present/Absent at Span Level via M1 Verbatim Quotes, Receipts, or Deterministic Rules**:
  - `q171` & `q515`: Exact gold values (`100,000` and `15,14.6`) and gold citations (`agl2025`, `wpf2026`) emitted by M1 -> State C 100% verified PRESENT; parser/scorer defect 100% verified in `stage15_runner.py` and `Score.py`.
  - `q052`: Both `2.9` (prose `s116`) and `2.907` (Table 2 `s119`) reside in the same paragraph `luccioni2024:sec6:p7` (`RRF #3`), and M1 cited Table 2's `2.907` -> State C 100% verified PRESENT.
  - `q252`: M1 explicitly wrote `"The context mentions a 4-year GPU lifetime according to one industry expert"` -> State C 100% verified PRESENT (`gao2025:sec24:p52:s318`).
  - `q410`: Full `A1-E0` JSON receipt (`3c42dc297fc910105a4b2b74.json`) and rendered PNG (`ee10e5e1...png`) are persisted on disk, and M1 explicitly wrote `"The visual evidence only gives 2007 values, not a maximum across reported years"` -> State C 100% verified INCOMPLETE VISUAL EXTRACTION.
  - `q189`: M1 explicitly enumerated the PUE values visible in its prompt (`"1.58 for the 2018 US average, 1.59 for the 2020 global average, and 1.53 for total global PUE in 2020"`), matching `patterson2021:sec4:p10:s91` (`RRF #5`) + `bakhtiarifard2022:sec7:p8:s264` while proving `patterson2021:sec4:p10:s92` (`"In 2020, it was 1.59."`, `BM25 #895`) and `sec3:p8:s73` (`RRF #20`) were absent -> State C 100% verified MISSING.
  - `q221`: `gao2025:sec21:p44:s275` (`433.2 MWh`) verified dropped at `RRF #20` (`BM25 #72 + BM25L #1 > limit=16`), C2 verified page-ineligible, and M1 bound `luccioni2024` Table 5 (`51,686 kWh` for `BLOOMz-7B`) -> State C verified MISSING `433.2 MWh` (with a negligible residual unverified possibility that dense `D_P` retrieved `gao2025:sec21:p44` and M1 ignored it; classified High confidence `FUSION_SELECTION` because `RRF #20` drop + M1's explicit search for a second BLOOM figure are directly observed).

- **Bounded Uncertainties Explicitly Flagged (Medium-High Confidence Cases)**:
  1. **`q029` (`li2025b` span granularity in final prompt)**:
     - **Verified fact**: Both `li2025b` (`sec10:p21:s361` at `RRF #6`, `sec10:p21` at `RRF #12`) and `amazon2023` (`RRF #4`) reached `fused_top16` and `visible_ref_ids`, and M1 bound `talukder2026`'s `"1.8 L/kWh (excluding hydroelectricity)"`. Also verified in `node_fts` that sentence splitting cleaved `"U.S."` off the front of both `li2025b:sec10:p21:s361` (`"average electricity water withdrawal... 3.14 L/kWh"`) and `li2025b:sec4:p15:s106` (`"national average water withdrawal... 3.1 L/kWh"`).
     - **Unverified detail**: Without the ephemeral `BD_C2` prompt text, we cannot verify with 100% certainty whether full paragraph `li2025b:sec10:p21` (which retains `"U.S."` before `s361`) was also packed alongside `s361` or damped out by Packer V2's same-doc overlap penalty (`overlap_penalty_beta=0.50`) after `s361` (`RRF #6`) was packed first. Either way, `SOURCE_BINDING` remains the primary diagnosis because `talukder2026` explicitly states `"excluding hydroelectricity"` while `li2025b` is in context.
  2. **`q176` (`ebert2024:sec6:p6:s245` in dense `D_P`)**:
     - **Verified fact**: `ebert2024:sec6:p6:s245` (`"The limited availability of this data significantly reduces transparency and accountability..."`) missed lexical top-96 on all 3 queries (`BM25 #164–16043`) due to anaphoric `"this data"`, `ebert2024:sec6:p6` missed `limit=16` (`RRF #82`), C2 was disabled for `answer_unit="is_blank"`, and `ebert2024` entered `visible_ref_ids` via 17 other sentences (e.g., `s250` at `RRF #10`).
     - **Unverified detail**: Without running `jina-embeddings-v3`, we cannot strictly rule out that dense `D_P` retrieved `s245` or `sec6:p6` and M1 preferred `iea2025:sec44:p61:s844`. Hence confidence is marked **Medium-High** (`RETRIEVAL_RANKING` primary, `FUSION_SELECTION` + `SOURCE_BINDING` contributing).
  3. **`q057` (`tokenpowerbench2025` `prefill/decode` span in dense `D_P`)**:
     - **Verified fact**: Planner truncated at 256 tokens to 1 literal query; `tokenpowerbench2025:sec1:p1:s4` (`BM25 #6221`) and `sec2:p2` (`BM25 #3661, BM25L #590`) missed lexical top-96, while `tokenpowerbench2025:sec5:p6:s188` (`LongBench`) entered at `RRF #14`.
     - **Unverified detail**: Whether dense `D_P` retrieved `tokenpowerbench2025:sec5:p6` (the parent paragraph of `s188`, which mentions `prefill` and `decode`) cannot be confirmed without `jina-embeddings-v3` inference; confidence is marked **Medium-High**.
