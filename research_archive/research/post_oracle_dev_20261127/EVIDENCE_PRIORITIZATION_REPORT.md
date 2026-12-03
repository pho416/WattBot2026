# WP4 — Evidence Prioritization Report

**Date (UTC):** 2026-11-27  
**Implementation:** [`repro/post_oracle/evidence_prioritization.py`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/repro/post_oracle/evidence_prioritization.py)  
**Decision:** **`HOLD_INCONCLUSIVE`** (cleanly implemented with 4 controlled modes and 100% block preservation, but held pending controlled ordering causality evidence).

## 1. Controlled Modes Distinguishing Addition, Salience/Duplication, and Ordering
1. `native`: frozen `B5+RAFR` request untouched.
2. `append`: supplemental evidence appended at end of evidence section (isolates addition).
3. `front_load_augmented`: supplemental evidence placed at top of evidence section (addition + front-load prominence).
4. `reorder_no_duplication`: reorders existing `[ref_id=...]` blocks by deployable question-conditioned salience (`entities`, `distinctive_terms`, `years`, `answer_unit`, `scope`) without duplicating or evicting any block (isolates pure ordering).

## 2. Offline Verification & Hold Rationale
- **Contract checks:** `test_wp4_prioritization_preserves_all_blocks_without_duplication` passes (`orig_block_count == final_block_count`, `original_blocks_preserved=True`, message boundaries intact, zero hard-filtering).
- **Why marked `HOLD`:** Per WP1's methodology closeout, `q029` and `q252` were not tested under matched `O1` (appended) vs `O2` (front-loaded), so pure ordering causality is not yet established. Additionally, native WattBot snippets use single-newline `[ref_id=...]` boundaries without closing tags, meaning safe delimiter parsing requires integration directly inside Packer V2's snippet serializer rather than post-hoc regex rewriting.
