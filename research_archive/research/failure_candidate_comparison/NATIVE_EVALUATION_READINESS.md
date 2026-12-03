# Native evaluation readiness (STOP GATE — nothing below was executed)

No provider, planner, answer or proof call was made in this audit. Every new-candidate performance figure is **UNMEASURED**.

## Recommendation
**BD remains the measured best arm** (Option C 20/24, score 0.8275; Stage 9 9/10, score 0.925). It is ranked on Level 1 only.

**BD_C2 is the most justified challenger.** It adds the missing answer operand in both requests it changes (q482, q516), and every other request is byte-identical to BD. That makes it the only challenger with offline-verified new evidence and zero change elsewhere.
- **BF:** not recommended. Its additions were redundant on all 4 failure questions where it differs.
- **BD_C2_V:** not ready. It inserts nothing and abstains `AMBIGUOUS_FIGURE_SCOPE` on q565.

Because q482 and q516 were the Stage 10A design cases, any gain there is **not independent**. Promotion requires a fresh untouched cohort.

## Proposed bounded experiments (each needs its own explicit authorization)
Costs are based on measured Option C charges: BD $0.00062 and planner $0.000035 mean actual per request. The worst-case reservation per answer request is about $0.0045 (≤256 kB input at $0.038/M tokens, plus 4,096 output tokens at $0.5/M).

| # | Purpose | Questions × arm | New physical requests | Worst-case USD | Pairing basis |
|---|---|---|---|---|---|
| **E1 (smallest useful)** | Does recovered evidence convert to correct answers? | Option C q482, q516 × BD_C2 | **2** (the other 22 BD_C2 requests are byte-identical to archived BD and reuse archived responses) | **≈ $0.01** | Same frozen planner and BD evidence; only C2 spans differ |
| E2 | Does the Stage 9 contract fix the 8F serialization failures? | 8F q355, q460, q469 × BD (contract) | 3 | ≈ $0.014 | Rebuilt contexts node-identical to historical D_P; only the contract differs |
| E3 (required before any promotion) | Generalization of BD vs BD_C2 | Fresh untouched development cohort (e.g. 48 questions) × {BD, BD_C2} | ~48 planner + 48 BD + only the BD_C2 requests that differ | ≤ $0.50 cap | New cohort, frozen planner shared by both arms |

## Exact commands (NOT executed)
- **Existing paid runner (B/BD/BF arms only):** `.step5-local-env\Scripts\python.exe repro\full_development_evaluation\campaign_runner.py freeze` → `… preflight --run-dir <RUN>` → `… verify --run-dir <RUN>` → `.step5-local-env\Scripts\python.exe repro\full_development_evaluation\campaign_phases.py execute --run-dir <RUN>`. This runs only after a run-specific `authorization.json`, ownership receipt and live route preflight.
- **BD_C2 (E1, E3): no command exists yet.** `wattbot/native_c2_challenger.dispatch_bd_c2_native` raises by design, and neither the Stage 9 executor nor the campaign runner has a BD_C2 arm. Minimum change: an opt-in arm in `repro/stage9_b_bd_bf_executor.py` that builds the BD body as today, applies `prepare_native_arm_request("BD_C2", …)`, and sends the result through the existing `BudgetAdapter.call`. `WaferLimit.request` is idempotent on these bodies, as verified on the archived BD body.

## Blockers
- **Code:**
  - No paid BD_C2 path (see above).
  - Stage 8F `_partial_table_candidates` passes a single relation dict to `structure_aware.render_verified_visual_subrow_group`, which expects a list (`native_multiarm_runner.py:636` → `structure_aware.py:340`). q389 cannot be built for any candidate.
  - The V prototype is untracked and handles vertical bar charts only.
- **Integration:** production (`submission_run.py` / `kohaku_production.py`, proof head) does not use BD, C2 or V. The Stage 9 contract promotion in `configs/inference/candidate.json` is an uncommitted local edit.
- **Assets:** none missing. Local Jina, KVault index (hash-verified), FTS5 sidecar and PDFs all worked offline.
- **Citation:** q220 needs two documents, and P1 proof turned its abstention into a wrong answer (citation F1 0.5). Proof-on-abstention is a measured risk.
- **Budget:** the current shared-budget headroom was not queried (stop gate). Each experiment needs fresh authorization and a fresh route preflight.
- **Evidence quality:** 25 of the 43 failure questions have no frozen planner (mock queries). Their Level 2 status is indicative only.
