# Stage 14 RAFR — Requirement-Aware Figure Retrieval Repair Report

Status: **OFFLINE VALIDATION COMPLETE — NO PAID API CALLS EXECUTED**.
All frozen Stage 14 V6 files (`IMPLEMENTATION_FREEZE_v6.json`, 8 files), A1-E0, canonical retrieval, and existing evaluation artifacts remain untouched and SHA-256 verified. The separate $2 Stage 15 reasoning budget is untouched.

---

## 1. Candidate Recall Diagnosis & Root-Cause Bugs

Evaluating figure-dependent questions separately from nonvisual controls revealed that the historical `2/6` relevance figure on `official_pair_v2` was **not** figure Recall@1 (`official_pair_v2` has only **2** figure-dependent questions, `q001` and `q504`, and **4** nonvisual controls: `q003` quote, `q007` quote, `q014` table, `q021` unanswerable `is_NA`).

Four concrete implementation bugs drove baseline failure:

1. **Paragraph-index vs physical-page bug (`visible_pages_from_node_ids`)**: Kohaku node IDs follow `<doc>:sec<physical_page>:p<paragraph_index>[:s<sent>]`. The baseline regex parsed `:p(\d+)` as a PDF page number (e.g., `patterson2021:sec9:p20` -> page `20` instead of page `9`; `wu2021a:sec10:p31` -> page `31` in a 16-page PDF), excluding the actual gold figure page from the candidate pool on `q244`, `q257`, and `q511`.
2. **Incomplete figure inventory & caption-matching bugs**:
   - `CAPTION_RE` required `[.:]` after the figure number, missing Springer-style captions (`zschache2025` `Fig. 6 Plotting...`).
   - Exact prefix matching (`startswith(label.lower())`) failed on multi-space PDF captions (`patterson2021` `Figure  4:`), returning empty captions.
   - Uncaptioned raster charts/maps in policy briefs (`wpf2026` `q264`, `q410` — both Figure-only questions) were completely absent (`0` regions).
   - Over-wide vertical figure regions leaked neighboring body prose (`xia2024` Fig. 4).
   - **Baseline inventory coverage**: `14/17` on all `Figure=1` questions (`13/17` with matched captions).
3. **No visual-need assessment**: Baseline selection triggered on any single-token overlap (including weak tokens like `"at"`, `"as"`, `"not"`, `"water"`), causing **4/4 (100%)** nonvisual enrichment on `official_pair_v2`, **39/56 (69.6%)** nonvisual candidate triggers on `stage13 R0`, and **9/10 (90.0%)** on untouched nonvisual controls.
4. **No relevance / contradiction admission gate**: Frozen V6 checked only source provenance and JSON schema, allowing authenticated but irrelevant observations (e.g., `q003` news-article donut chart, `q007` Welland Canal MGD flow, `q014` task-level boxplot missing `Flan-T5-base`, `q021` Phoenix 2019 WUE for a Google 2024 query).

### Baseline Failure-Mode Breakdown (`RECALL_DIAGNOSIS.json`)

| Cohort | Figure-Dependent | Gold Doc Visible | Recall@1 | Recall@3 | Recall@5 | Nonvisual Controls | Nonvisual Irrelevant Rate | Failure Modes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `official_pair_v2` (6q) | 2 | 2/2 (100%) | 2/2 (100%) | 2/2 (100%) | 2/2 (100%) | 4 | **4/4 (100.0%)** | 2 hit@1; **4 irrelevant accepted** |
| `stage13 R0` (61q) | 5 | 5/5 (100%) | **0/5 (0.0%)** | 1/5 (20.0%) | 1/5 (20.0%) | 56 | **39/56 (69.6%)** | **4 absent from shortlist** (`q244, q257, q511, q519`); **1 ranked incorrectly** (`q565` #3); **39 irrelevant** |
| Untouched cohort (20q) | 10 | 9/10 (90%) | **1/10 (10.0%)** | 1/10 (10.0%) | 1/10 (10.0%) | 10 | **9/10 (90.0%)** | 1 missing doc (`q274`); 3 missing inventory (`q264, q410, q387`); 5 absent/misranked; **9 irrelevant** |

---

## 2. Context-Enriched Source-Linked Figure Inventory (`figure_inventory.py`)

Built and cached `figure_inventory_v1.json` across all **122** authenticated PDFs:
- **1,148** source-linked figures (**985** captioned + **163** uncaptioned significant rasters, filtering repeated headers/logos; **20** linked to existing cached Stage 14 OCR by verified `image_sha256`).
- Every record separates `source_evidence` (authenticated caption, section title, same-document explicit-reference passages, tightened region native PDF text, nearby page context) from `generated_metadata` (cached OCR, derived entity/metric/unit/year tags).
- **Inventory coverage on all 17 `Figure=1` questions**: improved from **14/17 (82.4%)** -> **17/17 (100.0%)**.

---

## 3. Requirement-Aware Ranking, Trigger Gating & Multimodal Reranker

### Text + Context + BGE Hybrid Ranker (`rafr_ranker.py`)
- Decomposes each question into structured requirements (answer type, named entities, canonical measure families, units, temporal scopes, visual cues, sub-requirements) with Unicode NFKC normalization (`𝐶𝑂2𝑒𝑞` -> `CO2eq`).
- **Visual-need gate (`assess_visual_need`)** suppresses retrieval on pure non-visual attribution questions (`q003`) and questions already directly resolved by non-figure retrieved text/tables (`q007`, `q014`, `q001` exact prose `53%`), while automatically triggering on **5/5 (100%)** of Figure-only questions (`q264`, `q410`, `q511`, `q565`, `q566`).
- Combines four bounded signals over all inventory figures in visible documents: field-weighted lexical BM25 (`0.35`), local `BAAI/bge-small-en-v1.5` cosine similarity (`0.30`), same-document explicit-reference signal (`0.20`), and document-context + true physical-page proximity (`0.15`), with explicit entity/temporal/metric contradiction filtering (never treating missing metadata alone as proof of irrelevance).

### Multimodal Reranker Evaluation: `Qwen/Qwen3-VL-Reranker-2B` (`vl_reranker.py`)
Because RAFR-v1 achieved high Recall@5 (`15/17` overall, `9/9` visible untouched) while leaving 6 relevant figures at ranks 2–4, we tested the single authorized pretrained multimodal reranker:

- **Model**: `Qwen/Qwen3-VL-Reranker-2B` (HF revision `4bd860ac4f15ad1897a214615cccc700f8f71818`)
- **License**: **Apache-2.0** (verified)
- **Weights storage**: `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/wattbot_external/stage14_rafr/hf_cache` (75 TB free quota verified)
- **Hardware & FP16**: Single RTX 2080 Ti (`torch.float16`, `sdpa`), **4,059 MiB** loaded / **4,336 MiB** peak GPU VRAM, **44.05 s** for 102 candidates (**0.43 s/figure**).
- **Input**: Authenticated figure image + caption + source context + localized requirement; fused score `0.30 * rafr_score + 0.70 * P(yes)`.

### Retrieval Comparison (Separating Retrieval Gains from Perception Gains)

| Cohort (Figure-Dependent) | Baseline R@1 / R@3 / R@5 | RAFR-v1 (Text+BGE) R@1 / R@3 / R@5 | RAFR-v1 + Qwen3-VL-Reranker-2B R@1 / R@3 / R@5 |
|---|---:|---:|---:|
| `official_pair_v2` (2q, forced) | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | **1.00 / 1.00 / 1.00** (2/2) |
| `stage13 R0` (5q, forced) | 0.00 / 0.20 / 0.20 | 0.40 / 0.80 / 0.80 | **0.60 / 0.80 / 0.80** (3/5 @1; `q565` #1 is equivalent `Fig. 4`) |
| Untouched cohort (10q, 9 doc-visible, forced) | 0.10 / 0.10 / 0.10 | 0.50 / 0.80 / 0.90 | **0.80 / 0.90 / 0.90** (**8/9 = 88.9%** visible R@1, **9/9 = 100%** R@3) |
| **All 17 `Figure=1` (16 doc-visible)** | **3/17 (17.6%) / 4/17 (23.5%) / 4/17 (23.5%)** | **9/17 (52.9%) / 14/17 (82.4%) / 15/17 (88.2%)** | **13/17 (76.5%) / 15/17 (88.2%) / 15/17 (88.2%)** |

Notable promotions from `Qwen3-VL-Reranker-2B` (zero regressions across all 17 cases):
- `q264` (`wpf2026` uncaptioned raster Wisconsin map): Rank 2 -> **Rank 1** (`p=0.840`)
- `q387` (`zschache2025` Fig. 6 linear duration-energy plot): Rank 2 -> **Rank 1** (`p=0.648`)
- `q510` (`wu2021a` Fig. 2 BLEU scaling): Rank 2 -> **Rank 1** (`p=0.804`)
- `q519` (`erben2023` Fig. 9 Intercontinental C-4): Rank 2 -> **Rank 1** (`p=0.671`)
- `q566` (`xia2024` Fig. 6 MoE kernel breakdown): Rank 4 -> **Rank 2** (inside bounded `max_process=3` window)

**Critical safety finding**: On nonvisual controls when retrieval was forced, `Qwen3-VL-Reranker-2B` still assigned `p=0.707` on `q007` and `p=0.579` on `q014`. This confirms that reranker scores alone are **not** proof of relevance — RAFR's trigger gate and 4-layer admission gate are essential.

---

## 4. Relevance & Evidence Admission (`rafr_adapter.py`)

- **Nonvisual control suppression (candidate trigger stage)**:
  - `official_pair_v2`: **4/4 (100%) -> 1/4 (25%)** at candidate stage, **0/4 (0%)** at adapter enrichment stage (`q003, q007, q014, q021` all fall back byte-identically to baseline `BD_C2_V`).
  - `stage13 R0` (56 nonvisual controls): **39/56 (69.6%) -> 11/56 (19.6%)** at candidate stage (before receipt admission).
  - Untouched controls (10 nonvisual controls): **9/10 (90.0%) -> 5/10 (50.0%)** at candidate stage.
- **Frozen 16-case visual diagnostic admission check**: **11/12** positive receipts admitted (rejecting only truncated `V6H005`), **4/4 (100%)** negative photographic controls rejected.
- **`q001` exact-prose preservation**: Because `luccioni2025c` states `"53% of articles cite..."` verbatim in the retrieved prose, RAFR abstains from injecting the approximate `53.2%` VLM reading (which fails the official 0.1% numeric tolerance), while still enriching `q504` (`2.9x`) cleanly.
- Every admitted visual observation carries explicit numeric provenance classification (`printed_value`, `exact_textual`, `calibrated_vector`, `raster_measurement`, `approximate_vlm_estimate`) without gold-dependent rounding.

---

## 5. Updated Downstream Comparison Manifest (`RAFR_COMPARISON_MANIFEST.json`)

Preserves exact baseline Arm A (`BD_C2_V`), Arm B (`A + A1-E0`), and frozen Arm C (`A + GAVE V6`) request bodies and hashes unchanged, and adds Arm D (`A + RAFR-v1 + GAVE V6`):

| Schedule | Logical Requests | Unique Physical Requests | Max `WaferLimit` Reservation (USD) | Paid Calls Executed |
|---|---:|---:|---:|---:|
| Prior 3-arm (`A, B, C`) | 18 | 17 | `$0.096585114` | 0 |
| **Repaired 3-arm (`A, B, D`)** | **18** | **12** | **`$0.068259090`** | **0** |
| Full 4-arm (`A, B, C, D`) | 24 | 18 | `$0.102735784` | 0 |

On Arm D, `q001:D`, `q003:D`, `q007:D`, `q014:D`, and `q021:D` are byte-identical to their Arm A baselines and share response-reuse groups; only `q504:D` sends an enriched visual payload (preserving system prompt, metadata, and exact baseline user prompt prefix).

---

## 6. Stopping Decision

RAFR achieves large, clean, generalizable gains in inventory coverage (`14/17 -> 17/17`), figure Recall@1 (`3/17 -> 13/17`, `8/9` visible untouched), and nonvisual irrelevant-enrichment suppression (`4/4 -> 0/4` on `official_pair_v2`, `39/56 -> 11/56` on `stage13 R0`) using bounded local inference (`4.3 GB` VRAM, `0.43 s`/figure) with zero paid calls and zero mutation of frozen V6 / A1-E0 / canonical code. Stop Stage 14 retrieval iteration here and proceed to Stage 15 reasoning selection before authorizing any downstream paid evaluation.
