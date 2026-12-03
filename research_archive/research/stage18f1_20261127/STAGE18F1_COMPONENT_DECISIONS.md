# Stage 18F.1 (WP2, WP3, WP5) — Independent Component Isolation & Decisions

## 1. Runtime 24-Question Component Isolation (`STAGE18F1_COMPONENT_ABLATION_24Q.csv`)

| Config | Components | `sha == A` | Gold Docs (24q) | Supp Added / Removed vs A | Orig Supp Preservation | C2 Spans | Mean Wire Bytes | `q516` (`64%`) | `q469` |
|---|---|---:|---|---:|---:|---:|---:|---|---|
| **`A`** | Native baseline + D1 | `24/24` | `32/32` (`1.00`) | `0 / 0` | `1.0000` | `4` | `138,707` | **PASS** | **PASS** |
| **`B1`** | `A + T1_depth192` | `12/24` | `32/32` (`1.00`) | `12 / 12` | `0.9669` | `4` | `138,558` | **PASS** | **PASS** |
| **`B2`** | `A + pre-Packer R1-B` | `0/24` | `32/32` (`1.00`) | `56 / 63` | **`0.8260`** | **`2`** | `138,394` | **FAIL** | PASS |
| **`B3`** | `A + R1-C (C2 PUE/WUE)` | `24/24` | `32/32` (`1.00`) | `0 / 0` | `1.0000` | `4` | `138,707` | **PASS** | **PASS** |
| **`B4`** | `A + T1_depth192 + R1-C` | `12/24` | `32/32` (`1.00`) | `12 / 12` | `0.9669` | `4` | `138,558` | **PASS** | **PASS** |
| **`B`** | Stage 18F Combined (`T1 + pre-Packer R1-B + R1-C`) | `0/24` | `32/32` (`1.00`) | `66 / 67` | **`0.8149`** | **`2`** | `138,201` | **FAIL** | PASS |
| **`B5`** | **`B4 + WP3 Protected Post-Packer Expansion (4KB cap)`** | `0/24` | `32/32` (`1.00`) | `12 / 12` | **`0.9669`** | `3` | `140,899` (`+2.2 KB`) | **PASS** | **PASS** |

- **77q Offline Regression Gate for `B5` (`STAGE18F1_77Q_B5_GATE.json`):** `B5_T1_ProtectedPostPack` achieves `gold_doc_recall_77q = 0.9767` (`+0.0116` vs `A`), `gold_group_recall_49q = 0.7455` (`36/49`, `+2` full judged Qs vs `A`), `mean_off_gold_spans = 11.06` (`-0.02` vs `A`), `mean_expansion_bytes = 3,244 B` (inside separate `4,000 B` cap), and **`q469_pass = True`**.

## 2. WP5 — Independent Component Decisions

| Intervention | Verified Mechanism | Offline Evidence Changes | Evidence Preservation | Runtime Integration | Known Regressions | Downstream Measured? | Decision |
|---|---|---|---|---|---|---|---|
| **D1 (Stage 18A Serializer)** | Shape-only numeric scalar/list normalization | Fixes `q171`, `q515` | `100%` (raw preserved) | Integrated (`stage15_runner.py`) | `0` across 293 historical M1 + 36 tests | Yes (`+2` Gate 3 answers) | **KEEP_BASELINE** |
| **`T1_depth192` (`B1`)** | Expands BM25/BM25L list depth `96->192` before RRF (`limit=16`) | `77q` `docRec 0.965->0.977`, `grpRec 34/49->36/49`; changes `12/24` requests | `96.7%` (no `q516` or `q469` loss) | Opt-in (`run_stage18f1_ablation.py`) | None observed | Not isolated live yet | **SELECT_FOR_SCREENING** |
| **Pre-Packer `R1-B` (`B2`, `B`)** | Stitches `[sK-1, sK, sK+1]` *before* Packer V2 scoring | Inflates stubs, evicts `63` spans (`pres=0.826`), drops 2 C2 spans | **BROKEN (`0.815–0.826`)** | Reverted / not in canonical | **`q516` (`1.00 -> 0.05`)** | Yes (`-0.0340` in B) | **REJECT** |
| **WP3 Protected Post-Packer `R1-B` (`B5`)** | Stitches `[sK-1, sK, sK+1]` *after* Packer V2 in separate `4KB` cap | Preserves `100%` of `B4` selected IDs/order; fixes `q516` `64%`; retains `q176`/`q189` stitching | **`96.7%` vs A (`100%` vs B4)** | Opt-in (`protected_expansion.py`) | None observed (`q516=PASS`, `q469=PASS`) | Not yet (WP4 manifest ready) | **SELECT_FOR_SCREENING** |
| **`R1-C` C2 PUE/WUE (`B3`)** | Adds verified PUE/WUE tokens to `UNIT_RE` with measure guard | `24/24` identical to `A` on 24q dev; recovers `patterson2021:s94`, blocks 3/3 neg controls | `100%` | Opt-in (`c2_unit_recovery.py`) | None observed | Not triggered on 24q | **SELECT_FOR_SCREENING** |
| **V1-Layer2 (`shows X, not Y`)** | Rejects self-disclaimed irrelevant charts (`q515` `p3.1`) | Rejects `q515` revenue chart; uncertain OCR never rejected | `100%` on valid figures | Opt-in (`visual_v1.py`) | `0` on cached Gate 3 figures | Offline cached only | **SELECT_FOR_SCREENING** (separate visual ablation) |
| **R2 Planner `P1`** | Disables default reasoning (`max_tokens=256`) | Eliminates `6/10 -> 0/10` pilot fallbacks | N/A | Opt-in (`planner_controls.py`) | Direct-answer leak (`q138`, `q057`); `q009` collapse | Pilot only (planner-only) | **HOLD** (needs prompt guard) |
| **R1-A (`T3`/`T3b`), ECLL Bundles, S1, N1, V1-Prompt** | See Stage 18C–18E reports | `q469` disp/fail (`T3`/bundles), `q150` risk (`S1`), `q183` reg (`N1`), no VLM weights (`V1-Prompt`) | N/A | Shadow / unintegrated | Verified regressions or blocked | Offline verified | **HOLD / REJECT** |
| **Observational ECLL (M1/M2/M4/M5)** | Read-only lineage, demand manifest, citation integrity | Diagnostic only — **zero answer-quality gain attributed** | `100%` | Shadow / offline | `0` | N/A (observational) | **KEEP_BASELINE** (diagnostic only) |

## 3. WP4 — Minimal Fresh M1 Screening Manifest (`STAGE18F1_MINIMAL_SCREENING_MANIFEST.json`)
- **Status:** **PREPARED — NOT DISPATCHED** (requires explicit authorization; unused Stage 18F budget is NOT automatic authorization).
- **Cohort (12 exposed questions, `0` zero-touch overlap):** `q516`, `q469`, `q176`, `q189`, `q468`, `q301`, `q438`, `q454`, plus 4 exposed matched controls (`q222`, `q016`, `q088`, `q214`).
- **Requests:** Up to `16` fresh M1 calls (`12 × B5` + `4` fresh `A` provider-variance controls on `q516, q469, q176, q189`; exact-SHA cache reuse for the other 8 `A` controls).
- **Estimated actual cost:** **`$0.0232`** (recommended hard cap: **`$0.045`**).
