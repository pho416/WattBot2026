# Stage 18F.2 (WP1) — Mandatory `B5` Closeout Report

## 1. Exact `B4` vs `B5` C2 Span Discrepancy (`4` vs `3` C2 Spans)
- **Question:** `q220`
- **Missing C2 span in `B5`:** `li2025b:pdf3:box10` (`physical_page=3`, `source_sha256=eb2cb167...`, `text_sha256=180d020d...`)
- **Verified removal mechanism — Redundant with newly expanded evidence (NOT budget eviction, NOT trigger loss):**
  - Both `B4` and `B5` had **identical** `scanned_documents` (`['shumba2024', 'han2026', 'li2025b', 'morrison2025']`) and **identical** `visible_source_pages` (`li2025b: [3, 15, 21]`).
  - Both `bd_bytes` (`210,859 B` in `B4`, `213,309 B` in `B5`) were well below C2's `256 KB` hard limit.
  - `B5`'s protected post-Packer-V2 expansion expanded **`li2025b:sec3:p3:s77`** into `[s76, s77, s78]`, which brought `li2025b:pdf3:box10`'s numeric values directly into the `BD` context before C2 ran — so C2's `novel_numbers` filter (`wattbot/stage10a_evidence_recovery.py:L204`) skipped `li2025b:pdf3:box10` (`eligible_candidate_count: 1 -> 0`) as **redundant with newly expanded evidence**.
- **Verdict on `B5` evidence preservation:** **PASS** — no material evidence-loss defect remains in `B5`.

## 2. Reconciliation of `B5` 77q Document Recall (`0.9767` vs `0.9884`)
- In Stage 18C (`STAGE18C_CLOSURE_ADDENDUM.md`), `T1_depth192_R1B_PackerV2` (pre-Packer `R1-B`) achieved `docRec=0.9884` (`85/86` gold docs) vs `T1_depth192_PackerV2` (`B1`/`B4`) and `B5_T1_ProtectedPostPack` at `0.9767` (`84/86` gold docs), both with **identical** `49q` judged group recall `0.7455` (`36/49`) and `q469=PASS`.
- **Why the 1-doc difference (`85/86` vs `84/86`)?** Pre-Packer `R1-B` mutated Packer V2's scoring inputs (admitting a different candidate on 1 of the 77 questions, at the exact same mechanism that evicted `greenserv2026:sec7:p8` on `q516` and dropped `orig_supp_preservation` from `0.9669` to `0.8149`). Because `B5` intentionally preserves 100% of `B4`'s Packer V2 selection untouched, `B5` has the exact same `docRec` (`0.9767`) and `grpRec` (`0.7455`, `36/49`) as `B4`, with zero eviction risk.

## 3. Verification of `B1 == B4` Identity & Final Context Budget
- **`B1 == B4` exact `request_sha256`:** Verified **`24/24`** on the 24q dev cohort (`R1-C` did not alter any non-PUE/WUE question on the 24q dev set).
- **Final context budget compliance:** Across all 12 WP3 questions, `B5`'s `4,000 B` protected expansion stayed well within C2's `256 KB` limit and M1's 1M-token context window (max `B5` wire size on 12q: `~163 KB`).

## 4. WP4 Budget Gate Status (NOT DISPATCHED — Awaiting Authorization)
- **Frozen cohort (12 exposed questions, `0` zero-touch overlap):** `q516, q469, q176, q189, q468, q301, q438, q454, q222, q016, q088, q214`.
- **Total arm-question pairs:** `36` (`12q × {fresh A, B4, B5}`).
- **Exact shared-request deduplication:** `B4 == A` on `5/12` questions (`B5 == B4` on `0/12`), yielding **`31` unique fresh M1 requests** (`0` planner calls, `0` vision calls, `0` retries).
- **Cost & reservation accounting (`STAGE18F2_REQUEST_MANIFEST.json`):**
  - **Estimated actual spend (31 reqs):** **`$0.051492`**
  - **Sequential `Stage15BudgetLedger` peak committed** (`cumulative_actual + 1 active reservation`): **`$0.058434`** (`<= $0.08` suggested cap!)
  - **Sum of all 31 simultaneous worst-case 8,192-tok reservations:** `$0.189680` (exceeds `$0.08` only if all 31 were reserved simultaneously rather than sequentially settled).
  - **Reduced option if simultaneous-reservation cap `<= $0.08` is strictly required:** Drop `B4` from live dispatch (test `fresh A` vs `B5` only, or test `6` core questions `q516, q469, q176, q189, q468, q301` × `{A, B4, B5}` ≈ `15` unique reqs, simultaneous reservation `~$0.09` / est. actual `~$0.025`).
