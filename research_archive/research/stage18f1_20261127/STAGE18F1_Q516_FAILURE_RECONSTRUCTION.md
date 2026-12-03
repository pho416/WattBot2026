# Stage 18F.1 (WP1) — Exact `q516` Failure Reconstruction

## 1. Exact Supporting Source Span for `64%`
- **Corpus sentence:** `greenserv2026:sec8:p9:s359` (and PDF span **`greenserv2026:pdf8:box15`**, physical page 8):
  > *"Compared to the static baselines, improvements become even more prevalent with GreenServ reducing energy consumption substantially compared to the random (31%), **largest (64%)**, and accuracy (77%) baselines..."*

## 2. Stage-by-Stage Comparison (`Arm A` vs `Arm B`)

| Execution Stage | `Arm A` (Native Baseline) | `Arm B` (Stage 18F Combined) | Divergence? |
|---|---|---|---|
| Frozen planner queries | 3 identical queries | 3 identical queries | None |
| Per-query lexical hits / fused | `[16, 16, 16]` / `44` fused | `[16, 16, 16]` / `44` fused | None |
| Dense baseline (`A_native`) | `60` nodes (`155,843 B`) | `60` nodes (`155,843 B`) | None |
| Packer V2 candidates / stub filter | `82` cands; **`11` `trivial_boilerplate_stub` omits** | `81` cands; **`8` `trivial_boilerplate_stub` omits** | **YES — pre-Packer stitching inflated 3 stubs past the stub threshold** |
| Packer V2 selection (16-span cap) | Includes **`greenserv2026:sec7:p8`** (slot #14), `argerich2026:sec1:p1:s9`, `wattgpu2026:sec12:p14:s396` | **EVICTS `greenserv2026:sec7:p8`**; admits 3 stitched sentences (`argerich2026:sec3:p5:s78`, `chen2025grid:sec12:p17:s408`, `husom2024:sec12:p16:s436`) | **YES — root-cause eviction** |
| Packer V2 byte counter | `155,843 B -> 175,603 B` (`+19,760 B`, `2` byte omits) | `155,843 B -> 171,887 B` (`+16,044 B`, `1` byte omit) | **NOT byte overflow** (Arm B was `3,716 B` *smaller*!) |
| Stage 8D source completion | `9` boundary boxes/tables (identical) | `9` boundary boxes/tables (identical) | None |
| C2 PDF-span recovery | **1 span recovered: `greenserv2026:pdf8:box15`** (contains **`64%`**!) | **0 spans recovered** (page 8 no longer in `visible_pages_from_node_ids`) | **YES — downstream consequence of evicting `greenserv2026:sec7:p8`** |
| Safe Dense Dedup | `86 -> 77` blocks (`-45,684 B`) | `85 -> 76` blocks (`-45,684 B`) | Exact same 9 dense dups removed |
| Final M1 wire bytes & `64%` visibility | `137,821 B`; **`64%` present (1 occurrence)** | `132,987 B`; **`64%` absent (0 occurrences)** | **Evidence lost before M1** |
| Raw M1 response | `answer_value = "64"` (`val_ok=True`, `1.00`) | `answer_value = "is_blank"` (honest abstention on missing evidence, `0.05`) | Caused by missing C2 span |

## 3. Root-Cause Classification & Byte-Budget Reconciliation
- **Classification:** **(3) Evicted during packing** (`greenserv2026:sec7:p8` evicted from Packer V2's 16-span cap by pre-Packer stitched sentences), which cascaded into **C2 non-recovery** of `greenserv2026:pdf8:box15`. M1 did NOT ignore visible evidence; the `64%` span was completely absent from Arm B's prompt.
- **Byte-budget reconciliation:** Packer V2's `baseline_request_bytes` (`155,843 B`) and `final_request_bytes` (`175,603 B` vs `171,887 B`) are measured *before* Safe Dense Dedup (`-45,684 B`) and C2/Vector Ties framing, yielding final M1 wire sizes `137,821 B` (A) vs `132,987 B` (B).
- **Isolated proof (WP2):** `B2` (pre-Packer stitching **alone**, without `T1` or `R1-C`) reproduced the exact `q516` failure (`q516_has_64%=False`, `63` original spans evicted, `c2` dropped `4 -> 2`), whereas `B1` (`T1_depth192`), `B3` (`R1-C`), `B4` (`T1 + R1-C`), and **`B5` (`B4 + WP3 Protected Post-Packer Expansion`)** all preserved `q516_has_64% = True`!
