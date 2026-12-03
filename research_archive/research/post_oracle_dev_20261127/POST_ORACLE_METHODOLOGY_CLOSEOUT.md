# WP1 — Post-Oracle Methodology Closeout

**Date (UTC):** 2026-11-27  
**Scope:** Forensic audit of the completed 28-request Post-Stage 18 oracle diagnostic (`$0.036691`, 0 new paid calls here).

---

## 1. Explicit Methodological Correction on `O2` (Front-Loaded Augmentation, NOT Minimal Context)

Inspection of the actual serialized payloads in `outputs/research/post_stage18_b5_rafr_20261127/built_oracle_diagnostic_requests.jsonl.gz` confirms:

- In the native WattBot request format, `Question:` appears **above** the `[ref_id=...]` evidence blocks (`m_end < m_start`). Consequently, `_build_o2_o3()` executed its fallback branch (`verified_block + "\n\n" + msg`), prepending the verified spans to the **top** of the full `B5+RAFR` prompt while retaining **all original context and distractors** (e.g., `q009`: `O0_fresh = 116,335 B`, `O1 = 120,282 B`, `O2 = 120,282 B`, `O3 = 120,660 B`, all with 22 visible refs).
- Therefore:
  - **`O1`** = actual `B5+RAFR` context + verified spans **appended** at the end.
  - **`O2`** = verified spans **front-loaded** at the top of the actual `B5+RAFR` context (full-context front-loaded augmentation, **NOT** minimal distractor-free context).
  - **`O3`** = strictly identical source evidence to `O2`, adding only the `[SOURCE-GROUNDED OPERAND STRUCTURE]` block.
- **No pure ordering claim for `q029` or `q252`:** Because neither `q029` nor `q252` received a matched `O1` (appended) condition, the flip from `O0_fresh` (`0.1167` / `0.0500`) to `O2` (`1.0000` / `1.0000`) **confounds evidence duplication/salience with front-loaded position**. We therefore do **not** claim pure ordering causality for `q029` or `q252`; WP4 explicitly separates (1) evidence addition, (2) duplication/salience, and (3) ordering without duplication.

---

## 2. Audit of `q009` `O3` Provenance vs Implicit Oracle Operand Assignment

Inspection of `q009`'s `O3` `[SOURCE-GROUNDED OPERAND STRUCTURE]` block:
> *"Operand A (numerator): GPT-3 training electricity consumption in MWh (patterson2021). Operand B (denominator): annual electricity consumption per average U.S. residential household derived from the household total and household count (jegham2025). Relation: Operand A / Operand B in household-years."*

- **Authentic provenance check:** Contains zero gold answer strings (`116.9`, `121.7`, `119.27`) and zero calculated outputs.
- **Critical scientific caveat (Oracle Selection Leakage):** Naming `(patterson2021)` and `(jegham2025)` explicitly inside `O3` **implicitly supplies oracle-selected source assignments** that disambiguate between `patterson2021` (`1,287 MWh`) vs `chen2025grid` (`1.29 GWh`) and `jegham2025` (`10,791 kWh/hh-yr`) vs `shehabi2024` (`10,448 kWh/hh-yr`) / `wpf2026`!
- **Implication for WP5:** `q009 O3` proves that M1 executes the calculation cleanly once candidate operands are structured, **not** that a deployable non-oracle organizer can guarantee selecting `patterson2021` + `jegham2025` over `chen2025grid` + `shehabi2024`. WP5 therefore preserves **all** authentic candidate operands and leaves ambiguous multi-source bindings explicit rather than oracle-selecting a single pair.

---

## 3. Reproduced Correctness Failures vs Generation Variability

| QID | `O0_hist` | `O0_fresh` | Reproduced Failure? | Generation Variability Observed |
|---|---:|---:|---|---|
| `q009` | `0.0500` (`123`, `chen2025grid+shehabi2024`) | `0.0500` (`107.5`, `chen2025grid+iea2025`) | **Yes** (`val=False` both) | Different distractor household benchmark chosen |
| `q029` | `0.1167` (`10`) | `0.1167` (`10`) | **Yes** (exact repeat) | None |
| `q156` | `0.1167` (`1.52`) | `0.1167` (`1.52`) | **Yes** (exact repeat) | None |
| `q176` | `0.0500` (wrong qualitative) | `0.0500` (`is_blank`) | **Yes** (`val=False` both) | Wrong qualitative vs abstention |
| `q189` | `0.0500` (`is_blank`) | `0.0500` (`is_blank`) | **Yes** (exact repeat) | None |
| `q221` | `0.0500` (`is_blank`) | `0.1167` (`468.314`, wrong diff) | **Yes** (`val=False` both) | Abstention vs wrong `520 - 51.686` diff |
| `q252` | `0.0500` (`is_blank`) | `0.0500` (`is_blank`) | **Yes** (exact repeat) | None |
| `q451` | `0.0500` (wrong levels) | `0.0500` (wrong levels) | **Yes** (exact repeat) | None |

All `8/8` text-verifiable failures reproduced as `val=False` under `O0_fresh`; variability only affected *how* `q009`, `q176`, and `q221` failed when missing required evidence.

---

## 4. Reconciliation of Originally Planned Successful Controls

- Originally planned `4` controls: `q264` (RAFR win), `q293` (B5 win), `q219` (VL-reranker win), and `q057` (correct answer `0`, wrong citation).
- Under the revised `$0.05` budget cap with fresh `O0_fresh` controls added for all 9 treated questions (`28` total calls), only `q057` received an oracle treatment (`O1`) and thus only `q057` appeared in `ORACLE_DIAGNOSTIC_RESULTS.csv`.
- `q264`, `q293`, and `q219` remained zero-cost `O0_hist` reference controls (`1.0000` each in `STAGE18_60Q_RAFR_PAIRED_MATRIX.csv`) because they received no new oracle treatment. In WP9's matched paid screening manifest, successful controls (including `q264`, `q293`, `q219`, `q025`, `q057`, `q469`, `q516`) are explicitly included under matched fresh evaluation.
