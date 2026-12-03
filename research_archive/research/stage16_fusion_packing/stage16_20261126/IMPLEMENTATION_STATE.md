# WattBot 2026 — Experimental Implementation State (`IMPLEMENTATION_STATE.md`)

**Updated**: 2026-11-26  
**Canonical `candidate` & Historical Ledgers**: Untouched.

| Layer | Active Promoted / Frozen Component | Status | Key Artifact / Module |
|---|---|---|---|
| **Dense Retrieval + Index** | Kohaku KVault (`native.db`) + persistent offline Jina v3 snapshot (`17ca06ef...`) | **Restored & Verified** | `repro/stage16/builder_restore.py` |
| **Lexical Sidecar (F)** | Per-query RRF (`k=60`) of FTS5 BM25 (`:96`) + BM25L (`δ=0.5`, `:96`), top-16 | **Promoted** (part of `D_v2_dedup`) | `repro/stage13/lexical_e2e.py` |
| **Evidence Selection & Packing (Step 6)** | **`stage16_fusion_packer_v2`** + **Safe Same-Doc Dense Deduplication** | **PROMOTED** (`+0.0105` on 77 Qs → **0.9279**, `+0.0162` on Stage 13 → **0.9120**, `+0.0382` on Native20c → **0.9057**, `0` answer regressions, `-25.2%` cost) | `repro/stage16/fusion_packer_v2.py` |
| **Source & Vector Recovery** | Stage 10A C2 + Stage 12 scoped figure ties (`V`) | **Preserved** | `wattbot/stage10a_evidence_recovery.py`, `repro/stage12/figure_ties.py` |
| **Raster Visual Understanding** | Stage 14 Structural-First GAVE V6 + RAFR-v1 gating | **Frozen & Modular** (wired via `enable_rafr_visual` flag in `unified_pipeline.py`; `6/6` verified with `M1`) | `repro/stage14_gave/native_integration_v6.py`, `repro/stage14_rafr/` |
| **Native Scientific Reasoning** | **`M1`**: `deepseek/deepseek-v4.1-flash-1017`, `reasoning={"effort":"medium"}`, `max_tokens=8192`, `temp=0.0`, `deterministic_v2=True` | **Frozen & Validated** (`71/77 = 92.21%` acc, `0.9316` Cit F1, `1.0000` NA, `0` parse errors) | `repro/stage15/stage15_runner.py` |
| **Answer Contract & Citation Grounding** | Original `D_v2_dedup` Answer Contract (`--no-contract-v2`) + `metadata.csv` `ref_id`/`ref_url` grounding | **Gate 1 Verified (`--contract-v2` REJECTED)** (`-0.006389` official score, `-17.4 pp` Cit Rec on 24q Dev, `\$0.034399` spent, `0` unresolved; disabled by default) | `repro/stage17/submit_pipeline.py`, `outputs/research/stage17_finalization/stage17_20261126/gate1_contract_v2_eval/GATE1_PAIRED_SUMMARY.json` |
| **Unified Experimental Pipeline** | `submit_pipeline.py` + `live_visual_runtime.py` + `STAGE17_FROZEN_UNIFIED_CONFIG.json` | **Gates 1–3 Complete** (Gate 3 60q unseen: **0.8136** official, `48/60=80.0%` Acc, `0.8178` Cit F1, `100%` NA, `\$0.0782` spent, `0` unresolved; Gate 2 Arm B `A1-E0` `0.9917`; Gate 1 `--contract-v2` rejected; `34/34` tests) | `repro/stage17/submit_pipeline.py`, `outputs/research/stage17_finalization/stage17_20261126/gate3_ind_val_60q/GATE3_OFFICIAL_SUMMARY.json` |
