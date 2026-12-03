# Stage 16 — Full Evidence Loss and Propagation Audit

**Date**: 2026-11-26  
**Scope**: All 55 required evidence groups from the 61-question Stage 13 manifest + Native20c diagnostic groups across Arms `A`, `B`, `C`, and `D` (`220` group-arm rows in `EVIDENCE_SURVIVAL_MATRIX.csv`), plus full-prompt duplicate origin auditing across all 77 questions (`EVIDENCE_LOSS_TRACE.json`).  
**Constraints Respected**: Read-only diagnostic; zero retrieval/packing/perception modifications; zero paid API calls; zero model downloads.

---

## 1. Aggregate Evidence Loss-Stage Breakdown (All 55 Judged Groups)

| Outcome / Earliest Loss Stage | Arm A (`BM25 + hist`) | Arm B (`Fusion + hist`) | Arm C (`BM25 + P16`) | Arm D (`Fusion + P16`) | Affected Groups |
|---|---:|---:|---:|---:|---|
| **`NONE_PRESENT`** (exact FTS node in final prompt) | 49 | **51** | 49 | 50 | 49 baseline + `q222:G0` (`B, D`) + `q516:G0` (`B`) |
| **`C2_RECOVERED_DEHYPHENATED`** *(actually present via C2!)* | 1 | 1 | 1 | 1 | `q482:G1` (`shen2024:sec6:p8:s121` — C2 recovers `"We conduct..."` vs FTS `"We con- duct..."`) |
| **`BM25_LENGTH_PENALTY_TRUNCATION`** | 2 | 0 | 2 | 0 | `q222:G0` (BM25=35), `q516:G0` (parent missed by BM25) |
| **`PACKING_BUDGET_OR_UTILITY`** | 0 | 1 | 0 | 2 | `q220:G0` (`B, D`: `s1162` evicted by 20 KB cap; note `D` keeps `s1206` while `B` loses **both** `amazon2023` nodes!), **`q516:G0` (`D` only)** |
| **`RETRIEVAL_MISS_ALL_CHANNELS`** | 3 | 2 | 3 | 2 | `q016:G0` (BM25=144, BM25L=123), `q214:G1` (absent from top-200; answered via alt nodes), `q220:G0` (`A, C`: `s1162` BM25=31, though `s1206` is present) |
| **True Operand-Level Present Count (incl. C2 dehyphenated)** | **50 / 55** | **52 / 55** *(but lost `q220` `s1206`!)* | **50 / 55** | **51 / 55** *(+`q222`, kept `q220` `s1206`, lost `q516`)* | — |

---

## 2. Stage-by-Stage Trace of All 6 Affected Evidence Groups

| Group | Arms Present | Earliest Loss Stage | Measured Trace & Exact Mechanism |
|---|---|---|---|
| **`q516:G0`** (`greenserv2026:sec8:p9:s359`) | `A=0, B=1, C=0, D=0` | `A,C`: BM25 miss; **`D`: Packing utility & byte budget** | `s359` enters Arm `B` via its **parent section `greenserv2026:sec8:p9` (5,267 chars)** after Fusion. In Arm `D`: (1) `greenserv2026:sec2:p2` (7,064c) is selected first (`inc_b=7,226`), incrementing `supp_doc_counts['greenserv2026']=1` and immediately cutting `doc_factor` for the 2nd `greenserv2026` span to `0.741`; (2) two **completely irrelevant 5 KB off-gold tables** with `doc_factor=1.000` — `han2024:sec22:p25` (4,922c, California on-road car emissions, `util=0.3084`) and `syed2026:sec7:p9` (5,559c, `util=0.2391`) — win on un-penalized length-inflated `marg` (`0.209`, `0.133`) and consume **10,481 bytes (52%)** of the supplemental budget (`inc_b=18,615`); (3) only 1,385 B remain, so `greenserv2026:sec8:p9` (5,267c) is evicted by `supplemental_byte_budget`. |
| **`q222:G0`** (`gao2025:sec21:p44:s275`) | `A=0, B=1, C=0, D=1` | `A,C`: BM25 length penalty | Ranked BM25=35 (Q1), BM25L=5 (Q1) → **RRF=3**; both `B` and `D` recover `gao2025` Table 1 verbatim (`BLOOM 50.5a`, `Gemma2 1,247.61`). |
| **`q220:G0`** (`amazon2023:sec40:p88:s1162` + alt `s1206`) | `G0: 0/4`; alt `s1206`: `A=1, B=0, C=1, D=1` | `A,C`: BM25=31; `B,D`: Packing byte budget on `s1162` | Fusion promoted `s1162` to RRF=11 and `s1206` (`0.18 L/kWh`) to RRF=4. Arm `B` evicted **both** `amazon2023` nodes (`1/2` gold docs lost); Arm `D` **preserved `s1206`** (`2/2` gold docs, `0.18 L/kWh` present). |
| **`q482:G1`** (`shen2024:sec6:p8:s121`) | Exact FTS: `0/4`; **Dehyphenated C2: `4/4`** | **None (measurement artifact)** | C2 already recovers the un-hyphenated PDF span `"We conduct training on a cluster containing 12 nodes and 96 H100s."` in all 4 arms; the FTS node had `"con- duct"`, causing a false-negative exact substring check. |
| **`q016:G0`** (`amazon2023:sec40:p88:s1162`) | `0/4` | Retrieval miss (all channels) | BM25=144, BM25L=123, absent from dense & RRF top-96. (Alternative `amazon2023` WUE + `li2025b` + `talukder2026` are present in all 4 arms; `M1` already answers `'2'` correctly.) |
| **`q214:G1`** (`patterson2021:sec6:p12:s161`, `luccioni2025c:sec11:p12:s506`) | `0/4` | Retrieval miss (all channels) | `patterson2021:s161` absent from top-200; `luccioni2025c:s506` BM25=69, BM25L=173. (Alternative GPT-3/Llama-3 emissions passages are in dense context; `M1` scores `1.0000` on `q214`.) |

---

## 3. Specific Diagnosis of `stage16_fusion_packer_v1`

1. **Why Arm `D` lost `q516` (Measured)**: **NOT** deduplication (`greenserv2026:sec8:p9` survived dedup cleanly). The cause was the combination of **(a) premature `supp_doc_counts` diversity damping (`alpha=0.35` on the 2nd span of a primary paper)** and **(b) un-penalized byte cost / length-inflated `marg`**, which let two irrelevant 5 KB off-gold tables (`han2024`, `syed2026`) eat 10.5 KB of the 20 KB supplemental budget before `greenserv2026:sec8:p9` could fit.
2. **Is higher document diversity inherently beneficial? No.** Arm `D` increased supplemental unique docs by +51% (`6.21 → 9.38`), which preserved `q220` (`amazon2023`), **but** on `q516` that same diversity bias actively replaced useful same-document evidence (`greenserv2026:sec8:p9`) with irrelevant 5 KB tables (`han2024` car emissions, `syed2026`).

---

## 4. Full-Context Deduplication & Overlap Audit (All 77 Questions)

### 4.1 Exact Duplicate Origins and Token/Byte Cost
| Arm | Total Exact Dup Blocks (77 Qs) | Mean Dups / Q | Mean Wasted Bytes / Q | Mean Wasted Tokens / Q | % of Total Wire Bytes |
|---|---:|---:|---:|---:|---:|
| **A** (`BM25 + hist`) | 810 | 10.52 | 41,105 B | **10,817 tok** | **24.80%** |
| **B** (`Fusion + hist`) | 811 | 10.53 | 41,105 B | **10,817 tok** | **24.80%** |
| **C** (`BM25 + P16`) | 801 | 10.40 | 41,088 B | **10,813 tok** | **24.82%** |
| **D** (`Fusion + P16`) | 801 | 10.40 | 41,088 B | **10,813 tok** | **24.82%** |

- **Origin Decomposition (Verified across all 7 traced questions)**: **100.0% of the remaining 10.40 exact duplicates/question originate inside `dense_snippets` (canonical Kohaku dense retrieval + its parent expansion)** — e.g., `q220` has `15/15` duplicates (`73,096 B`!) in `dense_snippets`, `q016` has `13/13` (`46,777 B`), `q222` has `10/10` (`30,310 B`). Supplemental selection (`0`), C2 (`0`), Vector enrichment (`0`), and final serialization (`0`) contributed **zero** exact duplicates in Arm `D`.

### 4.2 Overlapping-Span Filtering Risk Assessment
- Across the 7 traced questions in Arm `D`, **59** supplemental spans were dropped by `redundant_same_doc_overlap_no_new_numbers`.
- Inspected samples (`q016` `li2025b:s117`, `guidi2026:s704`, `talukder2026:s135`, `jegham2025:s72/s75`) were child sentences strictly subsumed by their already-present parent paragraphs in `dense_snippets`.
- **Measured structural risk**: Relying on `Jaccard >= 0.72` + `cand_nums.issubset(ex_nums)` does not verify distinct entities, units, metric definitions, or table headers. Hard-dropping should be restricted strictly to **exact normalized text or strict substring containment (`cand_norm in ex_norm`)**, leaving partial overlaps to soft utility damping only.

---

## 5. Prioritized Repair Recommendations (Before Any Paid Native Run)

1. **P0 — Byte-Density / Utility-Per-KB & Softer Same-Doc Damping in Stage 16 Packer (`v2`)**:
   - Score candidates by **utility per byte** (e.g., `util / (1.0 + chars / 2500.0)` or mild log-byte normalization) so 5–7 KB off-gold tables (`han2024`, `syed2026` on `q516`) cannot consume 52% of the supplemental budget on incidental keyword overlap.
   - Delay `supp_doc_counts` damping until a document has `>= 2` supplemental spans (or reduce `alpha` from `0.35 → 0.15`), so a 2nd relevant section of a primary paper (`greenserv2026:sec8:p9`) is never outranked by an irrelevant 0-count off-gold table, while still preserving `q220` (`amazon2023`, RRF rank 4 vs 15th `li2025b` chunk).
   - Restrict hard overlap drops strictly to **exact text or strict substring containment** (`cand_norm in ex_norm`) to guarantee zero loss of distinct entities, units, or table headers.
2. **P1 — Experiment-Scoped Exact-Text Deduplication of `dense_snippets`**:
   - Removing the **10.4 exact duplicate blocks/prompt (~41 KB / ~10,800 tokens = 24.8% of wire bytes)** inside `dense_snippets` (preserving first-occurrence order and every unique `node_id`/`ref_id`) will cut native API input cost by **~25%** AND reduce prompt noise with zero loss of unique text.
3. **P2 — Hold Paid Native Evaluation Until `v2` Reaches `52/55` Judged Groups + `61/61` Full Gold-Doc Coverage**:
   - Re-verify offline that `D_v2` simultaneously captures **`q222` (1/1)**, **`q516` (1/1)**, **`q220` (`amazon2023` preserved)**, and **`q469` (`2/2` judged)** with 0 regressions before requesting authorization for the deduplicated `M1 + deterministic_v2` paired native run.

---

## 6. Artifacts Produced
- [EVIDENCE_SURVIVAL_MATRIX.csv](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/stage16_fusion_packing/stage16_20261126/EVIDENCE_SURVIVAL_MATRIX.csv) (220 rows: all 55 judged groups × Arms `A, B, C, D`)
- [EVIDENCE_LOSS_TRACE.json](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/stage16_fusion_packing/stage16_20261126/EVIDENCE_LOSS_TRACE.json) (stage-by-stage traces, `q516` competing spans, 77-question duplicate audit, overlap drop samples)
- [evidence_loss_audit.py](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/repro/stage16/evidence_loss_audit.py) (standalone read-only diagnostic script)
