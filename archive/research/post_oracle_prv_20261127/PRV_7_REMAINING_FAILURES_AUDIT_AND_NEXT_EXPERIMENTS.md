# `PRV` Remaining 7-Failure Forensic Audit & Prioritized Next Experiments

**Date (UTC):** 2026-11-27  
**Provisional Backbone:** `PRV` (`0.8776`, `53/60` Acc, `2/58` FA) | **Primary Comparator:** Frozen `A0` (`B5+RAFR`, `0.8319`, `50/60` Acc; `delta = +0.0457`, `q004` `-0.75` unwaived) | **Immutable Fallback:** `A+RAFR` (`0.8208`).  
**Paid API calls spent:** `$0.00` | **Zero-touch 15 IDs:** Untouched | **Stage 19:** Not started.

---

## 1. Joint Precision Audit (`q004` + `q052` + All 12 Exact-Decimal Controls in 60q)

| Case | Gold | `PRV` Pred | Cause |
|---|---|---|---|
| **`q004`** (`P+R`, `-0.75`) | `40` | `40.1` (`cit_f1=1.0`) | In `A0`, M1 quoted `"over 40x"` from `luccioni2025c` → `40`. In `PRV`, `P+R` also surfaced the `"284 metric tons"` basis alongside `"11,390 tons"`, so M1 computed `11,390 / 284 = 40.1056 → 40.1` (`0.25%` delta > `Score.py` `0.1%` tolerance). |
| **`q052`** (`0.25`) | `2.9` | `2.907` (`cit_f1=1.0`) | `luccioni2024` Table 2 gives exact `2.907 kWh`; prose rounds to `"approximately 2.9 kWh"` (`0.24%` delta > `0.1%`). |
| **`q183` (CRITICAL CONTROL)** | **`2.907`** | **`2.907`** (`1.0000`) | **Exact same `luccioni2024` Table 2 number `2.907` is scored as `2.907` on `q183`!** |
| **Other 9 decimal controls** | `1.33, 0.1, 0.42, 86.8, 178.97, 1.5, 6.7, 0.002, 1.3` | **9/9 Exact (`1.0000`)** | All preserve exact source precision cleanly. |

**Conclusion:** Post-hoc numeric rounding is **strictly unsafe** — rounding `2.907 → 2.9` would immediately regress `q183` (`-0.75`). The only source-grounded distinction on `q004` is that `luccioni2025c` explicitly states the requested multiplier (`"over 40x"`) in prose; keep precision handling on **`HOLD`** (no rounding heuristics).

---

## 2. Deep Bottleneck Audit: `q009`, `q176`, and `q189`

| QID | Missing / Buried Target | Existing FTS5 BM25 Paragraph Rank | Exact Verified Bottleneck | Alternative Retrieval Model Needed? |
|---|---|---|---|---|
| **`q009`** | `patterson2021:sec7:p13` (`1,287 MWh`) & `jegham2025:sec10:p14` (`377,685 MWh / 35k hh`) | **`#1`** (already in `PRV` prompt at `47.6%` & `42.4%`!) | **Evidence Representation / Multi-Source Salience** (`chen2025grid` `1.29 GWh` sits at `0.7%` and `shehabi2024` `6.7M hh` sits at `41.6%`, ahead of `patterson2021`/`jegham2025`). | **No** (existing retrieval already succeeded). |
| **`q176`** | `ebert2024:sec6:p6` (`s245`: *"significantly reduces transparency and accountability"*) | **`#52`** (because `sec6:p6` is a **`6,601`-char whole-page paragraph!**) | **Evidence Representation (coarse 6.6 KB page-as-paragraph node) + `R` filtering (`kind='paragraph'` + `len > 2600` cap rejected `sec6:p6`)**. Sentence node `ebert2024:sec6:p6:s245` is only `168` chars and already indexed in FTS5! | **No** (existing FTS5 `kind='sentence'` index already holds `s245`). |
| **`q189`** | `patterson2021:sec3:p8` (Table 1 `"US Average"` + `1.59`, `len=2742`) | **`#16`** (`R` score = **`8.40`** >= `7.5` threshold!) | **Selective Recovery `T_table_header` bug (`vis_docs[:10]` doc-list truncation + `shehabi2024:sec26:p98` tie-break)**. | **No** (existing FTS5 + `R` scorer already ranked it `8.40`). |

---

## 3. Reassessment of Existing `S` (WP4) and `B` (WP5) on `q029`, `q252`, and `q009`

Actual character-position audit inside the `PRV` prompts:
- **`q029` (`166,006` chars):** `amazon2023` (`0.18`) is at **`3.0%`**, distractor `talukder2026` (`1.8`) is at **`10.6%`**, and target `li2025b` (`3.14`) is buried at **`70.4%`** (`pos=116,827`).
  - *Reassessment of `S`:* `S` (`evidence_prioritization.py`) previously made `0/60` changes only because native snippets use single-newline `[ref_id=...]` delimiters without closing tags. Testing **pure `reorder_no_duplication` (`S`)** inside Packer V2's snippet list on `q029` is directly motivated without duplicating any component.
- **`q252` (`105,572` chars):** Target `gao2025:sec24:p52` (`4 years`) is ALREADY near the top at **`7.1%`** (`pos=7,463`), immediately adjacent to the competing `5.7 years` span (`7.1%`, `pos=7,511`).
  - *Reassessment of `S`:* `q252` is **not** a lost-in-the-middle ordering failure; pure reordering (`S`) will not separate `4 years` from adjacent distractors. `q252` is an over-strict temporal-qualifier abstention issue.
- **`q009` (`112,978` chars):** `chen2025grid` (`1.29 GWh`) is at **`0.7%`**, `shehabi2024` (`6.7M hh`) at **`41.6%`**, `jegham2025` (`377,685 MWh`) at **`42.4%`**, `patterson2021` (`1,287 MWh`) at **`47.6%`**.
  - *Reassessment of `B`:* Existing `B` (`operand_organization.py`) extracts all competing values non-destructively, but without primary-vs-secondary source provenance cues it cannot disambiguate `patterson2021` + `jegham2025` from `chen2025grid` + `shehabi2024`. Keep `B` on **`HOLD`**.

---

## 4. Alternative Retrieval Review
**Zero** of the 7 remaining failures demonstrate a failure of the underlying BM25/BM25L + Jina-v3 retrieval models (`5/7` are already in the `PRV` prompt; `q189` is BM25 rank `#16`; `q176` is a 6.6 KB page-chunking artifact already indexed at sentence granularity in FTS5). **BM42, SPLADE, ColBERT, and new dense encoders are NOT justified.**

---

## 5. Prioritized Next Experiments (Offline First, Not Yet Implemented)
1. **Priority 1 — Surgical `R` v2 Refinement (`q176` + `q189`, `+0.0316` 60q headroom, `0` new models):**
   - Remove the `vis_docs[:10]` truncation in `T_table_header` (scans all visible docs, targeting `q189` `patterson2021:sec3:p8` `score=8.40`).
   - Add sentence-level FTS5 (`kind='sentence'` + ±1 sentence window) fallback inside `T_off_passage_section` for coarse `> 2,600`-char page-paragraphs (targeting `q176` `ebert2024:sec6:p6:s245`).
   - Offline gate on 60q + 77q (`q469`/`q516` preserved) before any paid screening.
2. **Priority 2 — Controlled Pure-Ordering Test of `S` (`q029`, `+0.0147` headroom):**
   - Fix single-newline `[ref_id=...]` snippet splitting in `evidence_prioritization.py` (`reorder_no_duplication`, zero duplication/eviction) and run a tiny matched offline + paid test on `q029` + controls (checking whether promoting `li2025b` from `70.4%` fixes `q029` with `0` regressions).
3. **Priority 3 — `HOLD` / Do Not Over-Engineer:**
   - Keep `q004`/`q052` precision rules on **`HOLD`** (preserves `q183` and `11/12` decimal controls), keep `B` on **`HOLD`**, and keep `q252` abstention calibration untouched to preserve `100%` NA accuracy.
