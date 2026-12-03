# Candidate decision: `SELECT_BD_C2_EXPERIMENTAL`

BD_C2 becomes the **next experimental development backbone**. It is **not** a production promotion. `configs/inference/candidate.json` and the production pipeline are unchanged.

## Selection criteria (matched 17-question cohort; primary 12 shown first)

| # | Criterion | Result |
|---|---|---|
| 1 | Higher paired official score | **Met.** Primary 0.6375 vs 0.4625 (+0.175); combined 0.630 vs 0.409. |
| 2 | Accuracy not worse | **Met.** Primary 7/12 vs 5/12; combined 10/17 vs 6/17. 0 accuracy regressions. |
| 3 | No serious citation/provenance regression | **Met.** Citation F1 primary 0.75 vs 0.50. One extra citation on q214 (gao2025, F1 0.8 vs A's 0 from abstaining). All C2 spans are hash-authenticated source spans. |
| 4 | Gains not solely unsupported numeric guesses | **Met.** q516 is a quoted value. q469 is a two-source boolean. q214 is a ratio of two cited operands. q482 is a correct computation from the recovered operand. |
| 5 | Runtime and cost acceptable | **Met.** +$0.0008 per question (+60% answer cost, +17% prompt tokens). Latency +0.08 s. |
| 6 | Equivalent generation conditions | **Met.** Same planner queries, model/route, decoding, contract, serializer and system prompt (hash-checked). Only evidence differs. Arm order was randomized per question by hash and recorded. |

## Paired outcomes (official row score)
- **BD_C2 wins (5):**
  - q482 (+0.20, citation only; 13.02 vs 13 fails tolerance)
  - q516 (+0.95)
  - q469 (+0.95)
  - q216 (+0.75, optional)
  - q214 (+0.91, optional)
- **A wins (0).**
- **Ties (12):**
  - Both correct: q446, q289, q355, q393, q389, q085.
  - Both wrong: q220, q565, q511, q519, q222, q578.

## Why the decision is limited to "experimental"
1. **Not independent.** These are previously exposed failures, and q482/q516 were the Stage 10A design cases.
2. **Source of gains.** C2 itself changed only q482 and q516. The other wins (q469, q214, q216) come from the D_P hybrid evidence that BD already had; q216 is a fragile boolean flip.
3. **Single stochastic run.** Byte-identical requests changed answers across runs on q220. A one-question swing is within noise.
4. **Unresolved mechanisms remain:** missing operand (q220), figure-only values (q565, q511), table retrieval (q222), reasoning with evidence present (q519, q578).

## Required before any production promotion
1. A fresh **untouched** development cohort (e.g. 48 questions) × {A, BD_C2}, ideally also BD to isolate C2. Use a shared frozen planner and the same harness.
2. Repeat answer calls (≥2 per request) or a nondeterminism estimate, to size noise.
3. An integration plan for the production path (`submission_run.py` / `kohaku_production.py` use neither BD nor C2) and a proof-head interaction study. The Option C proof-on-abstention risk is documented.
4. Upstream the q389 visual-subrow fix into `repro/stage8f/native_multiarm_runner.py` with an explicit re-pin of its source hashes.
