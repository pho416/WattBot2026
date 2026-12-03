# Independent mechanism validation (offline)

## Independent set
29 development questions from the Option C (24) and Stage 9 B/BD/BF (10) cohorts, minus every question in the 17-question native cohort.
- None was used to design O or V.
- They are exposed development questions, **not** an untouched holdout. No holdout was used.
- **Inputs:** archived, hash-verified physical BD requests with C2 re-applied, giving exact BD_C2 bodies.
- **Labels:** read only after all mechanism outputs were frozen (`repro/stage12/probe_insertions.py`).

Diagnostic recovery (q222, q565) is reported separately from independent performance.

## Mechanism O (rare-anchor co-occurrence recall)

| | v1 DF ≤ 120 (pre-registered) | v2 DF ≤ 444 (post-diagnostic) |
|---|---|---|
| Diagnostic q222 | not recovered | recovered (`gao2025:sec21:p44:s275`) |
| Independent requests changed | 3/29 | 20/29 |
| Independent insertions: gold-document answer evidence | **0** | **0** |
| Independent insertions: other gold-document content | 1 | 8 |
| Independent insertions: non-gold document (false-positive evidence) | 2 | 24 |
| Evidence status improved / regressed (independent) | 0 / 0 | 0 / 0 |
| Cohort-17 non-gold insertions | 2 (q446) | 4 (q446, q214) |
| Determinism (repeat run) | identical | identical |
| Request limit / baseline prefix preserved | all | all |
| Mechanism time mean / max | 0.6 s / 4.4 s | 10.4 s / 332 s (one slow multi-anchor FTS query) |

**Verdict: O fails independent validation.** Its recall of answer evidence is zero, and its false-positive insertion rate grows with the threshold. It is not proposed.

## Mechanism V (scoped figure ties)
- **Insertion behaviour:** changed 1/17 cohort requests (q565) and **0/29** independent requests.
- **Negative controls:** 15/46 questions had VERIFIED figure records from figures unrelated to the question; none were inserted. Raster-only figures (q511) produce no records.
- **Synthetic controls (`tests/test_stage12_mechanisms.py`):**
  - a 2-way tie inserts both, each with its caption;
  - a 3-way tie abstains;
  - a unit conflict abstains;
  - a record from an uncited document fails closed.
- **Determinism:** identical on repeat. Growth is 2,066 B on q565; every request stays under 256,000 B.
- **Extraction accuracy** is inherited from the unchanged Stage 10B extractor: xia2024 Fig. 5 measured 45/45 within tolerance against author data. That document was the design source, so this is **not** independent.
- **Not established:** an independent *positive* case. No independent question triggered V, so V's usefulness beyond q565 is **unproven**.

## Focused tests run
`tests/test_stage12_mechanisms.py` (5), `tests/test_native_multiarm_visual_subrow_groups.py` (3) and `tests/test_native_c2_challenger.py`: 23 passed.
