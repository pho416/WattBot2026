# Stage 18F — Cost & Latency Report

## Budget Accounting (`STAGE18F_BUDGET_LEDGER.json`)
- **Authorized hard cap:** `$0.080000`
- **Confirmed actual spend:** **`$0.033109`** (41.4% of cap)
- **Remaining unused budget:** **`$0.046891`**
- **Dispatched fresh requests:** `24` (Treatment B only; Treatment A achieved `24/24` exact-SHA cache reuse at `$0.000000`; Treatment C `$0.000000` incremental)
- **Planner calls / Vision calls / Retries:** `0 / 0 / 0`
- **Unresolved reservations:** `$0.000000` (`24/24` settled)

## Cost & Latency Comparison
| Treatment | Total M1 Cost (24q) | Incremental New Spend | Mean Latency / Q | Notes |
|---|---:|---:|---:|---|
| **A (Native Baseline)** | `$0.032350` (cached Stage 16) | `$0.000000` | **`3.62s`** | 24/24 exact-SHA cache reuse |
| **B (`T1 + R1-B + R1-C`)** | `$0.033109` (`+2.3%`) | `$0.033109` | `4.05s` (`+11.9%`) | Longer stitched supplemental passages slightly increased prompt tokens & latency |
| **C (B + Obs. Certificate)** | `$0.033109` | `$0.000000` over B | `4.05s` | Offline deterministic audit adds negligible (<5ms) local CPU overhead |

## Recommendation on 60q Expansion
**DO NOT spend additional budget expanding Treatment B to 60q.** Treatment B regressed on the 24q screen (`-0.0340` Official Score, `+1` false abstention on `q516`, `0` answer wins), saving the remaining `$0.046891` and avoiding further paid spend on an uncompetitive retrieval bundle.
