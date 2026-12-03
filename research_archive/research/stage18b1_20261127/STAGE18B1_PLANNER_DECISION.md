# Stage 18B.1 — Planner Configuration Decision (R2)

## Decision: **Select `P1` (`reasoning={"enabled": false}`, `max_tokens=256`) provisionally for Stage 18C**

> [!NOTE]
> This 10-question pilot establishes **preliminary live planner behavior** only. It does **not** prove broad statistical reliability or downstream M1 answer-score improvement.

## 1. Side-by-Side Comparison (`P0` Historical vs `P1` vs `P2`)

| Criterion | `P0` (Historical Stage 17) | **`P1` (`reasoning=off, 256`)** | `P2` (`reasoning=off, 512`) |
|---|---|---|---|
| Valid JSON + schema rate | 4/10 (40%) | **10/10 (100%)** | **10/10 (100%)** |
| Completion-budget exhaustion | 3/10 (`ct == 256`) | **0/10** (`max ct = 43`) | **0/10** (`max ct = 41`) |
| Fallback rate | 6/10 (3 token-exhausted, 3 sub-256) | **0/10** | **0/10** |
| Total reasoning tokens | Unknown (not logged; default ON) | **0** | **0** |
| Total completion tokens (10q) | 1,420 | **264** (`max 43`) | **255** (`max 41`) |
| Controls preserved (`q008, q015, q025`) | 3/3 (baseline) | **3/3** (all 3-query) | 3/3 valid (2× 3-query, 1× 1-query on `q025`) |
| Semantic direct-answer leakage | 0/4 valid (6 fell back) | **2/10** (`q057`, `q138`) | **1/10** (`q138`) |
| Cross-paper decomp (`q009`) | 3 operand-splitting queries | 1 combined query | 1 combined query |
| Conservative reservation (10q) | `$0.002091` | **`$0.002091`** | `$0.003371` (+61%) |
| Actual spend (10q) | `$0.000974` | `$0.000249` | `$0.000235` |
| Mean latency | N/A | **`1.016s`** | `1.068s` |

*(Total Stage 18B.1 spend: **`$0.000483587`** across 20 requests vs **`$0.011`** hard cap; `0` M1 calls, `0` vision calls, `0` retries.)*

## 2. Selection Rationale

1. **`max_tokens=512` (`P2`) provided zero budget-driven benefit.** With `reasoning={"enabled": false}`, all 20 completions finished in `6–43` tokens (`<= 16.8%` of `P1`'s 256-token budget). The 256-token cap was never approached.
2. **Observed `P1` vs `P2` query differences were OpenRouter upstream provider routing variance, not token-budget effects.** OpenRouter routed unpinned calls across 7 upstream providers (`Cohere`, `DigitalOcean`, `Novita`, `Crusoe`, `Wafer`, `Pearl Research`, `ModelRun`). `P2` outperformed `P1` on `q057` (`31` vs `16` tokens), while `P1` preserved 3-query diversity on `q025` where `P2` collapsed to 1 query (`43` vs `14` tokens).
3. **Under the pre-specified decision rule**, `P1` is preferred over `P2`: equivalent effective query capability, **38% lower conservative budget reservation** (`$0.002091` vs `$0.003371`), slightly lower mean latency (`1.016s` vs `1.068s`), and 3/3 control preservation.
4. **Why `P1` instead of `HOLD`:** Disabling default reasoning eliminated 100% of token-exhaustion and sub-256 fallbacks on this cohort (`6/10 -> 0/10`) at ~4× lower actual cost than `P0` (`$0.000249` vs `$0.000974`), restoring clean multi-query plans on `q451`, `q149`, `q156`, and `q515`.

## 3. Remaining Failure Modes & Open Risks (Do Not Ignore)

1. **Direct-answer leakage on format-instructed questions (`q138` in P1 & P2; `q057` in P1):** Question-embedded answer constraints (`"Answer with a noun phrase of at most three words."`, `"True or False:"`) can cause the non-reasoning planner to emit an answer string rather than neutral search queries. Fixing this would require a future planner prompt guard (not implemented here; no unrequested prompt change).
2. **Cross-paper single-query collapse (`q009` in P1 & P2):** Disabling reasoning reduced `q009` from 3 operand-separating queries (`P0`) to 1 combined query.
3. **Unpinned upstream provider routing:** Minor output and cost variance occurred across OpenRouter upstream providers even at `temperature=0.0`.
4. **Historical sub-256 failures (`q149, q156, q515`):** All three succeeded live under `P1` and `P2`, but their original Stage 17 failure causes remain undiagnosed because historical raw responses were not persisted.

## 4. Stage 18C Readiness
- **Ready to begin Stage 18C** once authorized.
- All Stage 18C retrieval ablations MUST use frozen query lists (`STAGE18B1_STAGE18C_HANDOFF.json`) so planner variance cannot confound retrieval or fusion comparisons.
