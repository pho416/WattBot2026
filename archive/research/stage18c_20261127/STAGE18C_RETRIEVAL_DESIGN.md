# Stage 18C — Targeted Retrieval Remediation Design & Root-Cause Findings

## 1. Stage 18A/18B Carry-Forward Resolution: `D_P` Packed vs Packer V2 Selected Discrepancy
- **Resolved without changing packing:** Inspecting dry-run lineage on `q171` (1 Packer V2 selected vs 3 packed supplemental) and `q029`/`q221`/`q252`/`q052` (16 selected vs 24–26 packed) proved the extra nodes (`glc2025:pdf49:box5`, `glc2025:pdf50:box1`, `talukder2026:pdf1:box31`, `li2025b:pdf5:table0`, etc.) are **Stage 8D authenticated source completion spans** appended after `bounded_dense_preserving_union` (Packer V2). No hidden bug in Packer V2; lineage accounting now distinguishes Packer V2 lexical spans from Stage 8D boundary-box/table completion spans.

## 2. Independent Retrieval Interventions (`repro/stage18c/`)

All interventions were implemented as read-only / opt-in modules (`repro/stage18c/`) without modifying canonical Stage 13/16/17 code or `configs/inference/candidate.json`:

1. **Retriever Depth (`T1_depth192`)** — `repro/stage18c/retrieval_controls.py`:
   - Expands per-retriever FTS5 BM25 and BM25L candidate lists fed into per-query RRF (`k=60`) from `96` to `192`, while holding the per-query handoff cutoff fixed at `limit=16`.
2. **RRF Handoff Cutoff (`T2_cutoff24`, `T2_cutoff32`)** — `repro/stage18c/retrieval_controls.py`:
   - Holds `fusion_list_depth=96` fixed and varies per-query RRF handoff cutoff (`16 -> 24 -> 32`).
3. **R1-A — Node-Kind-Aware Lexical Admission (`T3_kind_aware_16`, `T3b_kind_guard_tbl2`)**:
   - `node_fts` contains 4,526 `paragraph` nodes (mean `1,912` chars) and 84,355 `sentence` nodes (mean `102` chars), of which `3,442` match structural table markers (`table_structural`).
   - `T3_kind_aware_16` enforces bounded floors `(8 sentence, 4 paragraph, 2 table_structural)` within `limit=16`.
   - `T3b_kind_guard_tbl2` enforces a surgical 2-slot `table_structural` floor at `limit=16`, preserving top-14 RRF untouched.
4. **R1-B — Same-Paragraph Sentence Stitching (`[sK-1, sK, sK+1]`)** — `repro/stage18c/sentence_stitching.py`:
   - Expands sentence node `sK` to `[sK-1, sK, sK+1]` **strictly within the same verified `doc:sec:p` paragraph, `document_id`, and `page`**, preserving original sentence IDs, order, and verbatim text.
   - Verified on `q176` (`ebert2024:sec6:p6:s245` stitches `s244` + `s246`, resolving `"this data"` anaphora) and `q189` (`patterson2021:sec4:p10:s91` stitches `s90` + `s92`, restoring `"In 2020, it was 1.59."`). Mean byte growth across 1,019 stitched 77q top-16 sentence nodes: **`+261.4` bytes**.
5. **R1-C — C2 PUE/WUE Unit Recovery** — `repro/stage18c/c2_unit_recovery.py`:
   - Opt-in extension of `wattbot/stage10a_evidence_recovery.py::UNIT_RE` for verified PUE/WUE terms (`pue`, `wue`, `power usage effectiveness`, `water usage effectiveness`, `l/kwh`) paired with strict measure-class separation (`pue`, `wue`, `gpu_hours`, `energy`, `water_consumption`).
   - Recovers `patterson2021:sec4:p10:s94` (missed by baseline `UNIT_RE`) while blocking all 3 cross-measure negative controls (`PUE` on `WUE`, `WUE` on `PUE`, `GPU-hours` on `PUE`).

## 3. Frozen `P0` vs `P1` Query Separation (Planner vs Retrieval Attribution)
- **`q451` (R2 planner failure, confirmed):** `tokenpowerbench2025:sec1:p1:s4` is `None` under `P0_frozen` across all retrieval treatments, and jumps to **Rank `#5`** under `P1_frozen` even on baseline `B0`.
- **`q138` (Direct-answer leakage regression, carried forward):** Under `P0_frozen`, `li2025b:sec3:p3` (#1) and `li2025b:sec4:p15` (#5) are retrieved; under `P1_frozen` (`["electricity generation"]`), **both drop to `None`** across all treatments.
- **`q057` (Direct-answer leakage, carried forward):** `tokenpowerbench2025:sec1:p1:s4` / `s78` remain `None` under both `P0` and `P1` (`["False: ..."]`).
- **`q009` (Retrieval-depth failure, separated from planner):** Neither `P0_frozen` (3 queries) nor `P1_frozen` (1 query) places `patterson2021:sec7:p13` or `jegham2025:sec10:p14` in lexical top-16/24/32, confirming `q009`'s lexical rank gap (BM25L #58 and #100) is independent of `P1`'s single-query collapse.
- **`q221` (R1-A table-floor recovery):** Under `P0_frozen`, `gao2025:sec21:p44:s275` is `None` in `B0`, Rank `#49` in `T2_cutoff24`, and jumps to **Rank `#2`** (`T3_kind_aware_16`) / **Rank `#4`** (`T3b_kind_guard_tbl2` & `T4b_depth192_tbl2`).
