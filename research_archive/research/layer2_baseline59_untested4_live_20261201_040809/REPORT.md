# Baseline 59: four untested Layer 2 cases

**NO-GO for production promotion: four exact-match controls are too small to establish general semantic safety.** The saved Screen B requests used **8,192** max output tokens; the four new calls used the existing helper’s **4,096**, as explicitly approved after the mismatch was identified. The combined results are therefore a mixed-protocol observation, not exact runtime parity.

## Four new exact-match cases

| QID | Status | Before citations | After citations | Proposed ADD / REMOVE | Applied ADD / REMOVE | Score delta | False prune / add | Prompt / completion | Cost |
|---|---|---|---|---|---|---:|---|---|---:|
| q056 | unchanged | `['mlperfpower2024', 'tokenpowerbench2025']` | `['mlperfpower2024', 'tokenpowerbench2025']` | — | — | +0.000000 | `[]` / `[]` | 14211 / 304 | $0.000663596 |
| q134 | unchanged | `['vanderbauwhede2024', 'luccioni2025c']` | `['vanderbauwhede2024', 'luccioni2025c']` | — | — | +0.000000 | `[]` / `[]` | 33124 / 2210 | $0.002297464 |
| q149 | unchanged | `['luccioni2025c', 'jegham2025']` | `['luccioni2025c', 'jegham2025']` | — | — | +0.000000 | `[]` / `[]` | 16985 / 486 | $0.00085446 |
| q221 | unchanged | `['luccioni2025c', 'gao2025']` | `['luccioni2025c', 'gao2025']` | — | — | +0.000000 | `[]` / `[]` | 7820 / 665 | $0.000607364 |

## Combined 14 triggered cases

REMOVE effect is remove-only counterfactual minus baseline; ADD effect is observed live score minus that counterfactual. Interactions are assigned to ADD in this decomposition. The counterfactual applies the actually accepted REMOVE operations only, and if all originals would be removed, respects the lock’s nonempty constraint by falling back to the original citations.

| QID | Bucket | Baseline | Live | Remove-only | REMOVE points | ADD points | Status |
|---|---|---:|---:|---:|---:|---:|---|
| q009 | DISJOINT | 0.050000 | 0.050000 | 0.050000 | +0.000000 | +0.000000 | saved_Screen_B |
| q025 | SUPERSET_ONLY | 0.933333 | 0.933333 | 0.933333 | +0.000000 | +0.000000 | saved_Screen_B |
| q029 | MIXED_OVERLAP | 0.150000 | 0.150000 | 0.150000 | +0.000000 | +0.000000 | saved_Screen_B |
| q056 | EXACT_MATCH | 1.000000 | 1.000000 | 1.000000 | +0.000000 | +0.000000 | unchanged |
| q086 | DISJOINT | 0.800000 | 0.800000 | 0.800000 | +0.000000 | +0.000000 | saved_Screen_B |
| q134 | EXACT_MATCH | 1.000000 | 1.000000 | 1.000000 | +0.000000 | +0.000000 | unchanged |
| q138 | MIXED_OVERLAP | 0.866667 | 0.866667 | 0.866667 | +0.000000 | +0.000000 | saved_Screen_B |
| q149 | EXACT_MATCH | 1.000000 | 1.000000 | 1.000000 | +0.000000 | +0.000000 | unchanged |
| q150 | SUPERSET_ONLY | 0.914286 | 0.914286 | 0.914286 | +0.000000 | +0.000000 | saved_Screen_B |
| q156 | MIXED_OVERLAP | 0.900000 | 0.900000 | 0.900000 | +0.000000 | +0.000000 | saved_Screen_B |
| q171 | SUPERSET_ONLY | 0.933333 | 1.000000 | 1.000000 | +0.066667 | +0.000000 | saved_Screen_B |
| q190 | MIXED_OVERLAP | 0.900000 | 0.900000 | 0.900000 | +0.000000 | +0.000000 | saved_Screen_B |
| q221 | EXACT_MATCH | 1.000000 | 1.000000 | 1.000000 | +0.000000 | +0.000000 | unchanged |
| q252 | SUPERSET_ONLY | 0.933333 | 0.933333 | 0.933333 | +0.000000 | +0.000000 | saved_Screen_B |

## 59-question scoreboard

| Policy | Mean score | Raw point delta | Wins / ties / losses |
|---|---:|---:|---|
| Baseline E5 | 0.942897498 | 0 | — |
| Baseline + observed Layer 2 | 0.944027441 | +0.066666667 | 1/58/0 |
| Baseline + REMOVE-only counterfactual | 0.944027441 | +0.066666667 | 1/58/0 |

REMOVE-only ties ADD+REMOVE on these 14 observations. This is an offline counterfactual rather than a live enforced REMOVE-only run; source attribution and model verdicts still need independent validation.

Live run status `completed`; settled spend **$0.004422884**; shared-ledger committed **$0.651491041**; remaining below $0.750 **$0.098508959**; pending reservation `None`. No other QIDs were called. The shared budget lock was held for the sequential run; the local guard checked incremental spend before each next call. Raw outputs, proposals, receipts, token usage and score calculations are in `results.json` and `EXECUTION_LEDGER.json`.
