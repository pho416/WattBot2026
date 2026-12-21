# WattBot Stage 16 — Fusion-Preserving Evidence Selection and Packing Report

**Date**: 2026-11-26  
**Packer Version**: `stage16_fusion_packer_v1` (`repro/stage16/fusion_packer.py`)  
**Status**: **Offline controlled evaluation complete (`n = 77` unique questions: 61 Stage 13 + 20 Native20c; 308 offline builds). Deduplicated `M1 + deterministic_v2` paired native manifest prepared; ZERO paid API calls executed. Promotion held pending authorized downstream native validation.**

---

## 1. Implementation Summary

1. **Live Request-Builder Restoration** (`repro/stage16/builder_restore.py`):
   - Restored offline `Builder` execution strictly from persistent local assets: Jina v3 snapshot (`data/phase2/models/hub/models--jinaai--jina-embeddings-v3/snapshots/ab036b023d30b4d1138c4c3bfa9f0c445ab455d6`, verified `model.safetensors` SHA-256 `17ca06efd886a065d0081912b04c9e27ef5086a9dd09659cce32aa9c84587f23`), dynamic modules (`data/phase2/models/hf_native/modules`), and `wattbot_external/stage13_extraction_cache`.
   - Resolved Windows-exported relative blob pointers (`../../blobs/...`) for `xlm-roberta-flash-implementation` in a ~150 KB temporary Hub cache without duplicating the 1.08 GiB safetensors file or modifying canonical files.
   - **Equivalence verification**: **59/61** exact request SHA-256 matches on both Arm `A` (`BD_C2_V`) and Arm `B` (`BD_C2_F_V`) against frozen Stage 13 artifacts (only `q212` and `q216` differed due to Linux vs Windows CPU embedding tie-breaking, with zero change in judged evidence or gold-document coverage).
2. **Versioned Experimental Packer** (`repro/stage16/fusion_packer.py`):
   - Preserves canonical `dense_snippets` byte-for-byte untouched and enforces the exact `20,000`-byte / `16`-span supplemental budget.
   - **Safe deduplication**: drops trivial page/footer stubs (`"Page 57"`), exact normalized-text duplicates, and same-document overlapping spans (`Jaccard >= 0.72` or containment) **only when the span introduces no new distinct numerical tokens**.
   - **Preserved retrieval-rank provenance**: `RankTracker` captures per-query lexical ranks (`1..16`) and aggregated RRF ranks, propagating best child ranks onto parent snippets expanded via `matches_to_snippets(parent_depth=1)`.
   - **Marginal-utility selection**: combines retrieval rank (`R`), normalized uncovered sub-query/C2 requirement coverage (`M`), baseline sub-query relevance, soft document-diversity damping (`max(0.35, 1 / (1 + 0.08*dense_cnt + 0.35*supp_cnt))`, no rigid per-doc hard cap), and soft same-doc overlap penalty.

---

## 2. Controlled 4-Arm Offline Comparison (Dense, Planner, C2, and V Fixed)

### 2.1 Stage 13 Manifest (`n = 61`, 49 judged questions / 55 judged groups)

| Arm | Configuration | Judged Qs Covered | Judged Groups | Full Gold-Doc Coverage | Mean Exact Dups | Mean Same-Doc Overlap | Mean Unique Docs (Supp) | Mean Wire Bytes (Est. Tok) | Mean Supp Bytes | Mean Packer (ms) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **A** | BM25 + historical packer (`BD_C2_V`) | 45 / 49 | 49 / 55 | **61 / 61** | 10.30 | 3.89 | 13.33 (6.21) | 162,220 (42,690) | 19,122 | 460.3 |
| **B** | Fusion + historical packer (`BD_C2_F_V`) | **47 / 49** | **51 / 55** | 60 / 61 *(-1: q220)* | 10.31 | 4.02 | 13.16 (6.02) | 162,227 (42,691) | 19,129 | 453.2 |
| **C** | BM25 + Stage 16 packer (`BD_C2_P16_V`) | 45 / 49 | 49 / 55 | **61 / 61** | **10.15** | 3.48 | **17.00 (9.72)** | 162,054 (42,646) | 18,956 | 503.0 |
| **D** | **Fusion + Stage 16 packer (`BD_C2_F_P16_V`)** | **46 / 49** | **50 / 55** | **61 / 61** *(0 losses)* | **10.15** | **3.46** | **16.61 (9.38)** | **161,990 (42,629)** | **18,887** | **452.3** |

### 2.2 Native20c Manifest (`n = 20`: 4 diagnostics + 16 untouched controls)

| Arm | Configuration | Judged Groups | Full Gold-Doc Coverage | Mean Exact Dups | Mean Same-Doc Overlap | Mean Unique Docs (Supp) | Mean Wire Bytes (Est. Tok) | Mean Supp Bytes | Mean Packer (ms) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **A** | BM25 + historical (`BD_C2_V`) | 2 / 3 | 20 / 20 | 10.85 | 2.65 | 15.50 (6.80) | 178,524 (46,980) | 19,802 | 543.2 |
| **B** | Fusion + historical (`BD_C2_F_V`) | **3 / 3** | 20 / 20 | 10.90 | 2.70 | 15.35 (6.60) | 178,611 (47,003) | 19,889 | 541.6 |
| **C** | BM25 + Stage 16 (`BD_C2_P16_V`) | 2 / 3 | 20 / 20 | 10.85 | 2.45 | 20.00 (10.75) | 178,192 (46,893) | 19,470 | 529.3 |
| **D** | **Fusion + Stage 16 (`BD_C2_F_P16_V`)** | **3 / 3** | **20 / 20** | **10.85** | **2.40** | **19.50 (10.30)** | **178,264 (46,912)** | **19,542** | **474.9** |

### 2.3 Key Diagnostic Outcomes (`A` vs `B` vs `C` vs `D`)
- **`q220`**: **Preserved by `D`** (`amazon2023` `0.18 L/kWh` + `li2025b` BOTH present, `2/2` gold docs; `B` dropped `amazon2023` to `1/2`).
- **`q222`**: **Recovered by `D`** (`gao2025` Table 1 BLOOM `50.5` + Gemma2 `1,247.61` in request, `1/1` judged group, `0` added duplicates vs `B`'s `+1`, `supp_bytes = 19,622`).
- **`q469`**: **Both judged groups preserved by `D`** (`2/2` `argerich2026` + `wattgpu2026`), and `D` eliminated the 5,313-char `cottier2024` distractor that `B` injected.
- **`q516`**: `B` gained `q516` (`0 → 1/1`), whereas `D` remained `0/1` (tied with `A`, zero regression vs `A`).
- **Control regressions**: **0 judged-group losses** and **0 gold-document losses** across all 77 questions for both `C` and `D` vs `A`! Same-doc overlap dropped `-11.1%` (`3.89 → 3.46`) and supplemental document diversity increased **+51%** (`6.21 → 9.38` docs) with slightly *lower* total wire bytes (`161,990` vs `162,220`) and zero runtime overhead (`452.3ms` vs `460.3ms`).
- *Note on baseline exact duplicates*: The remaining ~10.15 exact duplicate blocks/prompt originate inside the untouched canonical `dense_snippets` backbone (which Stage 16 intentionally preserves byte-for-byte); Stage 16 eliminated all supplemental exact-text duplicates.

---

## 3. Prepared Deduplicated Native Evaluation Manifest (Not Executed)

Saved to `outputs/research/stage16_fusion_packing/stage16_20261126/STAGE16_NATIVE_EVAL_MANIFEST.json`:
- **Frozen Model**: `deepseek/deepseek-v4.1-flash-1017`, `reasoning={"effort": "medium"}`, `max_tokens=8192`, `temperature=0.0`, `deterministic_v2=True`, visual enrichment disabled consistently across arms.
- **Paired Arms**: `A (BM25 + historical packer)` vs `D (Fusion + Stage 16 packer)` across all 77 questions (`77/77` differ → **154** unique deduplicated requests).
- **Cost Estimate (No Paid Calls Executed)**: Expected **\$0.2741** (at `M1`'s Stage 15 observed mean \$0.00178/q); conservative reservation **\$0.8470**.

---

## 4. Verification & Artifacts

- **Implementation**: `repro/stage16/builder_restore.py`, `repro/stage16/fusion_packer.py`, `repro/stage16/run_controlled_eval.py`.
- **Artifacts**: `STAGE16_CONTROLLED_ABLATION.csv`, `STAGE16_SUMMARY.json`, `STAGE16_NATIVE_EVAL_MANIFEST.json`, `STAGE16_BODIES.jsonl.gz` in `outputs/research/stage16_fusion_packing/stage16_20261126/`.
- **Focused Tests**: `pytest -q tests/test_stage16_fusion_packer.py tests/test_stage15_reasoning.py tests/test_stage14_v6.py tests/test_stage14_rafr.py` → **22/22 passed**. Canonical `candidate`, historical packer, frozen Stage 14/15 artifacts, and budget ledgers remain untouched.
