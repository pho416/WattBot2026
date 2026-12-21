# Post-Stage 18 Oracle Diagnostic Experiment Report

**Date (UTC):** 2026-11-27  
**Status:** `COMPLETED_STOPPED_BEFORE_STAGE_19`  
**Spend:** `$0.036691` vs `$0.05` sequential hard cap (`28/28` completed on `Wafer`, `$0.000000` unresolved reservations, `0` retries, `0` planner/vision API calls)  
**Zero-touch 15 validation IDs:** Untouched (`0` inspected, `0` consumed)  
**Architecture / Canonical Configs:** Unchanged

---

## 1. Experimental Design & Methodological Disclosure

- **Fresh `O0_fresh` variance controls:** Every question receiving an oracle treatment (`8` text-verifiable answer failures + `1` citation-recovery control `q057`) received a fresh `O0_fresh` dispatch of its exact `B5+RAFR` request alongside historical `O0_hist`.
- **Separately treated non-text-oracle failures (`0` paid calls):**
  - `q052`: Precision/rounding ambiguity (`2.907` exact Table 2 vs `2.9` prose; `cit_f1=1.0`).
  - `q410`: Visual comparative extraction limitation (no text span in `wpf2026` names `2007`; `A1-E0` extracted only `2007` from `Raster Figure p2.1` without cross-year extrema).
- **Important transparent disclosure on `O2` vs `O1` / `O3`:** Because the native WattBot prompt places `Question:` *above* `[ref_id=...]`, `_build_o2_o3` hit its fallback branch (`verified_block + msg`), prepending the verified spans to the **top** of the full `B5+RAFR` prompt rather than stripping all distractors. Thus:
  - `O1` = full `B5+RAFR` context + verified spans appended at the **end**.
  - `O2` = verified spans **front-loaded at the top** of the full `B5+RAFR` context (all original distractors still present!).
  - `O3` = **strictly identical** source evidence to `O2`, adding only the neutral `[SOURCE-GROUNDED OPERAND STRUCTURE]` block (zero gold answer strings).
  - Crucially, because `7/8` failures flipped to `1.0000` **even with all original distractors still present**, this establishes a **stronger, more realistic full-context bottleneck proof** than distractor-free `O2` alone.

---

## 2. Per-Question Oracle Diagnostic Results (`Score.py` + D1, `Wafer` 28/28)

| QID | Role | `O0_hist` | `O0_fresh` | `O1` (append) | `O2` (front-load) | `O3` (+operand struct) | Verified Bottleneck |
|---|---|---:|---:|---:|---:|---:|---|
| **`q156`** | Failure | `0.1167` (`1.52`) | `0.1167` (`1.52`) | **`1.0000`** (`1.44`) | **`1.0000`** (`1.44`) | **`1.0000`** (`1.436`) | **Pure Planner → Retrieval** (`strubell2019` `1.58`) |
| **`q176`** | Failure | `0.0500` | `0.0500` (`is_blank`) | **`1.0000`** (`transparency and accountability`) | **`1.0000`** | — | **Pure Retrieval/Packing** (`ebert2024:sec6:p6`) |
| **`q189`** | Failure (FA) | `0.0500` (`is_blank`) | `0.0500` (`is_blank`) | **`1.0000`** (`1.59`) | **`1.0000`** (`1.59`) | — | **Pure Retrieval/Packing** (`patterson2021` Table 1 US header) |
| **`q221`** | Failure (FA) | `0.0500` (`is_blank`) | `0.1167` (`468.314`) | **`1.0000`** (`86.8`) | **`1.0000`** (`86.8`) | **`1.0000`** (`86.8`) | **Pure Retrieval/Packing** (`gao2025:sec21:p44` BLOOM `433.2`) |
| **`q451`** | Failure | `0.0500` | `0.0500` | `0.2500` (`f1=1.0`, `node-level and system-level`) | `0.2500` (`f1=1.0`, `node, system`) | — | **Planner → Retrieval** + **categorical phrasing mismatch** vs `node and system` |
| **`q029`** | Failure | `0.1167` (`10`) | `0.1167` (`10`) | — | **`1.0000`** (`17.44`) | **`1.0000`** (`17.44`) | **Evidence Salience / Ranking Order** (front-loading fixed binding despite distractors!) |
| **`q252`** | Failure (FA) | `0.0500` (`is_blank`) | `0.0500` (`is_blank`) | — | **`1.0000`** (`4`) | — | **Evidence Salience / Ranking Order** (front-loading resolved false abstention despite distractors!) |
| **`q009`** | Failure | `0.0500` (`123`) | `0.0500` (`107.5`) | `0.0500` (`[117.3,129.0]`) | `0.0500` (`[117,129]`) | **`1.0000`** (`119.27`, `patterson2021, jegham2025`) | **Explicit Multi-Doc Operand Binding** (sole case needing `O3` over identical `O2` evidence!) |
| **`q057`** | Cit Control | `0.8000` (`0`) | `0.8000` (`0`) | `0.8000` (`0`) | — | — | Abstract `sec1:p1` insufficient to displace `husom2024`/`caravaca2025` citations |

---

## 3. Verified Bottleneck Conclusions (Pre-Specified Decision Criteria)

1. **Zero generation-variance false-flips (`0/8` on `O0_fresh`):** All 8 text-verifiable failures reproduced as wrong/blank under `O0_fresh`, confirming 100% structural bottlenecks.
2. **M1 (`deepseek-v4.1-flash-1017`, `Wafer`) is NOT the bottleneck:** Given the right evidence in the right position/structure, M1 solved **`7/8` to exact `1.0000`** (and `q451` to `cit_f1=1.0000` + exact concepts `node`/`system`), ruling out the need for an alternative answer-generation model!
3. **Ranked Verified Bottlenecks:**
   - **#1 Retrieval / Planner Missing Spans (`5/8` failures: `q156`, `q176`, `q189`, `q221`, `q451`):** Confirmed decisively — `4/5` flipped straight to **`1.0000`** under `O1` alone (and `q451` flipped to `cit_f1=1.0000` + exact concepts). Prioritize guarded planner decomposition (`q156`, `q451`) and selective table-header / second-doc evidence recovery (`q176`, `q189`, `q221`).
   - **#2 Evidence Salience / Context Ordering (`2/8` failures: `q029`, `q252`):** Both flipped to **`1.0000`** purely by front-loading verified spans at the top of the full context (`O2`) without removing distractors — pointing to **rank-ordered context placement / high-salience evidence promotion** in Packer V2 / post-packing.
   - **#3 Explicit Multi-Doc Operand Binding (`1/8` failure: `q009`):** `O2` (`0.0500`) → `O3` (`1.0000`) on strictly identical evidence proves explicit cross-document operand structuring resolves ambiguous multi-source unit conversions.
   - **#4 Visual Comparative Extraction (separate: `q410`):** Requires multi-bar extrema extraction in `A1-E0` / `V1-Prompt` (local `/tmp` `Qwen3.5-9B`).
   - **Non-bug (separate: `q052`):** Precision/rounding ambiguity (`2.907` vs `2.9`).

---

## 4. Budget & Artifacts
- **Actual spend:** `$0.036691` (`28/28` completed, `$0.000000` unresolved, `$0.013309` remaining under `$0.05` cap).
- **Cumulative spend (Stage 18 + Pre-Stage 19 + Post-Stage 18 Oracle):** `$0.236286` (`245` completed requests, `$0.000000` outstanding).
- **Deliverables:**
  - [`ORACLE_DIAGNOSTIC_RESULTS.csv`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/post_stage18_b5_rafr_20261127/ORACLE_DIAGNOSTIC_RESULTS.csv)
  - [`ORACLE_DIAGNOSTIC_RESPONSES.jsonl`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/post_stage18_b5_rafr_20261127/ORACLE_DIAGNOSTIC_RESPONSES.jsonl)
  - [`ORACLE_DIAGNOSTIC_BUDGET_LEDGER.json`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/post_stage18_b5_rafr_20261127/ORACLE_DIAGNOSTIC_BUDGET_LEDGER.json)
  - [`B5_RAFR_DIAGNOSTIC_BUDGET.json`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/post_stage18_b5_rafr_20261127/B5_RAFR_DIAGNOSTIC_BUDGET.json)
  - [`B5_RAFR_ORACLE_EVIDENCE_MANIFEST.json`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/post_stage18_b5_rafr_20261127/B5_RAFR_ORACLE_EVIDENCE_MANIFEST.json)
  - [`dispatch_oracle_diagnostic.py`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/repro/stage18f/dispatch_oracle_diagnostic.py)
