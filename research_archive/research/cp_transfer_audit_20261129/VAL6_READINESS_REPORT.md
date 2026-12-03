# Broader validation (6 questions): offline scoring done, matched requests prepared, NOT dispatched

Frozen cohort and criteria: `VAL6_COHORT.json`, `VAL6_PREDECLARED_CRITERIA.md` (written before new scoring). q029/q004 stay separate development-screen results; q057 excluded. No paid call was made.

## Scoring (unchanged Qwen Generic, whole-block)
447 main blocks; 17 cached scores reused by exact hash, 430 new, all `ok`, none truncated, 0 invalid. Two resumable processes, 4 threads each. Mean 11.7 s/block (max 99 s), 1.39 CPU-hours total, peak 12.6 GiB.

## Frozen Qwen-v2 applied (unmodified)
| Q | scored | positive | promoted | Kendall pairs (norm.) | result |
|---|---|---|---|---|---|
| q009 | 82/82 | 16 (19%) | 16 | 390 (0.117) | changed |
| q176 | 68/68 | 10 (15%) | 10 | 98 (0.043) | changed |
| q052 | 87/87 | 18 (21%) | 18 | 215 (0.057) | changed |
| q183 | 61/61 | 15 (25%) | 15 | 98 (0.054) | changed |
| q150 | 81/81 | 15 (19%) | 15 | 285 (0.088) | **fail-closed, unchanged** |
| q025 | 68/68 | 4 (6%) | 4 | 24 (0.011) | changed |

Excessive-movement gate (>50% eligible) not triggered anywhere. Integrity for the five changed requests: original hashes equal the frozen CP hashes, multiset and multiplicity identical, length, config, system message and fixed regions identical, default-off identical, scores bound.

**New finding (defect in v2's own checks).** On q150 the frozen policy promoted the final main block, which is a terminator-less structured block delimited only by the region end. Moved mid-region, the output no longer re-parses under v2's own block rules. v2's post-checks do not re-run that rule, so it did not fail closed itself. I applied v2's documented fail-closed contract externally (request left unchanged) without modifying the policy. Consequences: q150 is not dispatched, the "citation completeness" question is lost, and a v2.1 fail-closed fix (not an ordering change) would be needed to include it. This also shows whole-block serialization integrity is not fully captured by the earlier tests; dependency closure remains unverified.

## Matched evaluation prepared (not dispatched)
`VAL6_PREPARED_REQUESTS_NOT_RUN.jsonl.gz`, `VAL6_PROPOSED_SCHEDULE_NOT_DISPATCHED.json`: 5 questions × 3 interleaved A/B pairs = **30 calls** (below the 36 maximum because q150 is unchanged). Request hashes recorded; A equals the frozen CP request. Criteria are fixed in `VAL6_PREDECLARED_CRITERIA.md` (mean official score positive; positive answer flips on at least 2 questions; control q025 no drop beyond 0.05 and no majority negative flips; no more false abstentions; citation F1 drop no more than 0.05; integrity passes).

## Budget reconciliation (`VAL6_BUDGET_FORECAST.json`)
Committed $0.266164148 (q057's $0.008842312 inside it once; all ledger entries completed).
- **Which cap:** $0.350 was the cap of the earlier level-1 matched ledger. $0.374011996 appears in your authorization for the completed 12-call screen (additional $0.12 over $0.254011996), and in that ledger. It was scoped to that screen, so I treat it as not carried over. For this experiment I retain **$0.350**: remaining **$0.083835852**.
- **Forecast, 30 calls:** hard per-call ceilings $0.0074–$0.0092 (sum $0.247, which exceeds the $0.0838 remaining); sequential peak exposure with one reservation outstanding $0.2754; expected actual about $0.030 (mean of the 12 screen calls) to $0.057 (max observed ×30). A strict worst-case guarantee under $0.350 is therefore not possible; the expected cost fits, as in the previous screen.

## Decision for you before any dispatch
1. Approve a cap and reservation basis for 30 calls (the earlier $0.12-style ceiling logic applies; a ceiling of about $0.25 would cover the strict worst case, within the $0.350 cap only if remaining spend allowed it, which it does not: $0.0838 remaining). So either authorize a higher cumulative cap, or accept an observed-cost reservation basis.
2. Decide whether to authorize a v2.1 fail-closed fix (refuse outputs that fail the terminator re-parse, ordering unchanged) so q150 can be included, which would then need its own prepared requests and a 36-call forecast.
3. Or stop here.
