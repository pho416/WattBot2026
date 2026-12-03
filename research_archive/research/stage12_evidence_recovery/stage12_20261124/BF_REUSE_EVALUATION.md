# BF reuse evaluation (Stage 12B, offline, genuine planners)

**Inputs:** BD (D_P + Stage 9 contract), BF (F_P + Stage 9 contract, the Stage 9 executor mapping) and BD_C2. All were rebuilt with the unchanged native-run `Builder` and genuine frozen planners. The q389 visual-subrow fix was applied experiment-scoped; the shared runner hash `022cda2c…` is unchanged.

**Controls:** zero network attempts. All five rebuilt BD_C2 requests that are in the native cohort match their frozen hashes. q496 is not in that cohort.

| Q | BF = BD? | Table candidates (D_P raw) | BF additions | Values new vs BD | Wire bytes BD → BF |
|---|---|---|---|---|---|
| q222 | **identical** | none (gao2025 not a dense document) | 0 | — | 138,411 → 138,411 |
| q085 | no | patterson2021 p6, p5 | 20 row relations (12.4 kB) | none: 423/523 numeric tokens already in BD; the rest are hash/row/page provenance (spot-checked row 16) | 179,020 → 192,446 |
| q214 | no | patterson2021 p6, li2025a p4 | same 20 rows | none (483/523 already) | 196,339 → 209,765 |
| q389 | no | kim2025 p9 tables 1 and 0 | 4 visual subrow groups (3.1 kB) | none (80/104 already; g6e.xlarge row already in BD) | 122,614 → 125,838 |
| q496 | no | mehlin2023 p8/p9, luccioni2024 p12 | 9 rows (9.3 kB) | none (157/184 already) | 159,389 → 169,157 |
| q511 | no | wang2019 p7 (unrelated to the question's patterson2021 figure) | 3 rows from the unrelated table (1.3 kB; 45/66 numeric tokens already in BD) | irrelevant | 156,482 → 157,893 |

## Answers
1. **Did BF recover q222's Gemma2 cell?** No. BF equals BD byte for byte. Neither contains the Gemma2 (1,247.61) or BLOOM (50.5) row.
2. **Why not?** The table *exists* as one authenticated text node (`gao2025:sec21:p44:s275`). But D_P/F_P table logic only scans dense documents, and gao2025 never enters the dense set or the lexical candidate pool. The failure is earlier than any table mechanism (see `TABLE_FAILURE_TRACE.json`).
3. **Useful F capabilities:** explicit header→cell binding (`'GPT-3'='1,287'`) and atomic visual subrow groups. Both are correct and provenance-bound. On these questions they restate values that D_P's raw table snippet already carries, and every question where they change the request was already answered correctly by both arms.
4. **Selective integration into BD_C2?** Technically possible, but **not justified**. There is no measured or offline evidence gain, a 3–13 kB growth, and one irrelevant-table addition (q511). **BD_C2_T was not created.**
