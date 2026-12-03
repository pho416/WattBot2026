# Failure-driven candidate comparison — root cause report

The three evidence levels are kept separate throughout. **Level 1** is measured: archived native responses, unchanged `Score.py` (sha `73f3099a…`), and comparisons paired only within a cohort. **Level 2** is offline request and evidence verification of exact request bytes, with no generation. **Level 3** is hypothesis only. No new native answer was generated in this audit, so every new-candidate performance statement below is **UNMEASURED**.

## Level 1 — historical measured (official scorer; never compare across cohorts)
| Cohort (questions) | Arms: correct · citation F1 · official score · false abstentions / incorrect nonblank |
|---|---|
| Stage 8C A/B/C (12) | A: 11 · 0.867 · 0.911 — B: 9 · 0.722 · 0.757 — C: 9 · 0.722 · 0.757 |
| Stage 8D A vs D_P (9) | A_native: 5 · 0.730 · 0.613 · 2/2 — D_P: 5 · 0.711 · 0.609 · 2/2 |
| Stage 8D AX five-question (5) | A: 4 — X: 4 (X fixed q153, regressed q057) |
| Stage 8F multi-arm (12) | A_native 8 · 0.667 · 0.683 · 4/0 — D_P 8 · 0.833 · 0.717 · 2/2 — E_P 7 · 0.750 · 0.638 — F_P 8 · 0.833 · 0.717 — G_P 7 · 0.750 · 0.638 |
| Stage 9 A vs B (20) | A 16 · 0.750 · 0.800 · 4/0 — B 17 · 0.800 · 0.848 · 3/0 |
| Stage 9 B/BD/BF (10) | B 8 · 0.900 · 0.830 · 1/1 — BD 9 · 1.000 · 0.925 · 0/1 — BF 9 · 1.000 · 0.925 · 0/1 |
| **Option C B/BD/BF (24)** | B 19 · 0.736 · 0.791 · 4/1 — **BD 20 · 0.763 · 0.8275 · 4/0** — BF 20 · 0.763 · 0.8275 · 4/0 |
| Option C proof phase (24) | P0_BD 20 — P1 proof-on-abstention 20 (P1 turned q220's abstention into a wrong answer) |

Pre-Stage-8 cohorts (round 2b/2e2 pilots, final-pipeline simplification, native-vs-proof 20q, backbone duel) are in the registry as separate cohorts with different architectures.

**Paired fixes (same cohort):**
- BD over B: q430 (Option C), q296 (Stage 9)
- D_P/E_P/F_P/G_P over A_native: q536 (8F)
- Stage 9 contract B over A: q381
- 8D X over A: q153

**Paired regressions:**
- 8F: q460 (A correct; D_P/F_P over-long answer; E_P/G_P abstain) and q289 (E_P/G_P abstain; D_P/F_P correct)
- 8C: q027, q014 and q416 (locator arms B/C abstain where A was correct)
- 8D AX: q057 (X)
- Proof head: q389, q187
- Backbone duel: q301, q338

## Level 2 — offline evidence in the exact request
Requests were built for 43 failure questions × 6 candidates. 252/258 were built; q389 failed for all candidates. All 14 rebuilt Option C B/BD/BF requests are **byte-identical** to the archived physical requests.

| | A | B | BD | BF | BD_C2 | BD_C2_V |
|---|---|---|---|---|---|---|
| Answer evidence in final request | 11 | 11 | 15 | 15 | 15 | 15 |
| Partial answer evidence | 4 | 4 | 6 | 6 | 7 | 7 |
| Gold document absent | 6 | 6 | 1 | 1 | 1 | 1 |
| Requests changed vs BD | — | — | — | 4 (redundant table relations) | 2 (q482, q516) | 0 inserted; 1 `AMBIGUOUS_FIGURE_SCOPE` (q565) |
| Mean / max wire bytes | 102 k / 215 k | 102 k / 216 k | 127 k / 240 k | 128 k / 240 k | 127 k / 240 k | 127 k / 240 k |

25 of the 43 questions have no frozen planner, so they use `MOCK_ORIGINAL_QUESTION` queries. Their Level 2 status is indicative only.

## Requested cases
- **q482 (Option C, all arms abstained):** the exact BD request contains "30,000 H100 GPU hours" but not the GPU count. BD's explanation says the GPU count is missing. **BD_C2 adds shen2024 p6 "…12 nodes and 96 H100s"**, so both operands are now in the request (30,000/96/24 ≈ 13 d). Earliest failure: *missing source continuation*. Level 3: may now answer. UNMEASURED.
- **q516 (all arms abstained):** greenserv2026 is cited in BD, but the Section 6.3 sentence is absent, and the model wrote "no mention of an energy-aware router". **BD_C2 adds greenserv2026 p8 "…largest (64%)…"**. Earliest failure: *context selection / missing source continuation*. UNMEASURED.
- **q565 (all arms abstained):** the value exists only as figure geometry. V abstains with **`AMBIGUOUS_FIGURE_SCOPE`**: Fig. 4 (per-step stages) and Fig. 5 (per-layer) both fit the question. Earliest failure: *figure geometry + semantic measurement ambiguity*. Not forced.
- **q220 (B wrong, BD/BF abstain, P1 wrong):** the BD request contains li2025b "3.1 L/kWh" (off-site operand). It does **not** contain amazon2023's "0.18 L/kWh WUE", although amazon2023 is cited, and it carries competing US averages (4.52 / 4.35 L/kWh, shehabi2024). B answered with the distractor. C2 recovers nothing. Earliest failure: *missing source continuation*, with *conflicting evidence* (the distractor effect is a hypothesis). Mainly an evidence problem, not pure reasoning.
- **q430:** the measured BD fix is confirmed against archived paid predictions: B abstained, BD answered "4" with khan2025. The exact BD request contains the "(b = 4)" quote (coverage 1.0), while B's request lacks it. Cause: *BM25 retrieval* recovery.
- **q496:** the only Option C question where BF ≠ BD (+9 table-relation nodes). B, BD and BF were all already correct, and "204,592,592" is in all requests. **BF's relations are duplicate, not new, answer-bearing information.** Across all 42 failure questions BF differs from BD on 4 (q085, q214, q496, q511); in every case the operands were already in BD.

## Unresolved failures: earliest supported failure point
| Question | Unresolved under | Earliest failure point | Basis |
|---|---|---|---|
| q482 | BD/BF (Option C) | Missing source continuation | Observed (exact request); C2 recovers (L2) |
| q516 | BD/BF (Option C) | Context selection / source continuation | Observed; C2 recovers (L2) |
| q565 | BD/BF (Option C) | Figure geometry + semantic measurement ambiguity | Observed; V abstains |
| q220 | BD/BF (Option C) | Missing operand + conflicting evidence | Operand absence observed; distractor effect hypothesis |
| q519 | BD/BF (Stage 9) | Native reasoning (0.8 vs 0.64) | Answer quote in exact request (coverage 1.0) |
| q355, q393 | all 8D/8F arms | **Answer serialization** ("False"/"True" vs 0/1) | Predictions in registry; pre-Stage-9-contract arms |
| q460, q440, q506 | D_P (8D/8F) | **Answer serialization** (over-long categorical), plus abstentions | Predictions; evidence present (0.72–1.0) |
| q469 | all 8F arms | Context selection (cross-study evidence partial, 0.19) + serialization (E/G) | Exact requests |
| q446 | A & D_P (8D) | Context selection (answer sentence partial, 0.4) | Exact requests |
| q511 | all 8F arms | Figure-only (True/False trend from a chart), unsupported by V | Exact requests; V does not select |
| q578, q216 | A & B (Stage 9) | Incorrect abstention (q578) / cross-document operands (q216) | Hypothesis: mock-planner rebuild only |
| q222 | pre-Stage-8 | Retrieval: gold gao2025 table absent even in BD | Mock-planner rebuild (hypothesis) |
| q085, q214 | pre-Stage-8 | Numeric reasoning (operands present in BD) | Mock-planner rebuild (hypothesis) |
| q389 | all | **Request build failure** (Stage 8F code bug) | Traceback: `native_multiarm_runner.py:636` → `structure_aware.py:340` |
| q027, q014, q416, q057 | 8C B/C, 8D X | Prompt-arm regressions; A was correct | Measured within cohort; not BD-family |

## What later candidates recover, preserve or lose
- **BD (BM25 + source completion)** is the only evidence change with measured paired gains: q430, q296 and q536. It reduces gold-document misses from 6 to 1 in Level 2. It also preserves every dense node (by construction). Measured risk: in 8F, adding BM25 evidence coincided with verbose or abstaining answers on q460, while the A arm was correct (distractor hypothesis).
- **BF** adds verified table relations on 4/42 failure questions, all redundant. In Option C, 23/24 requests were byte-identical to BD. No measured or offline benefit.
- **BD_C2** changes exactly 2 requests (q482, q516) and adds the missing operand in both. Every other request is byte-identical to BD, so it carries no regression risk on unchanged requests. Both changed cases were the Stage 10A design cases, so they are **not independent evidence**.
- **BD_C2_V** inserts nothing. It abstains on q565 and selects nothing elsewhere.
- **Serialization dominates the older failures.** Several 8D/8F "failures" are 0/1 vs False/True or over-long categorical strings. The Stage 9 contract targets exactly this, but it is UNMEASURED on those questions.
