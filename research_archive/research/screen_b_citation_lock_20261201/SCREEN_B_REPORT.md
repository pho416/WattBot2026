# Screen B: answer-locked citation verifier

**Verdict: TUNE_VERIFIER_PROMPT.** One change recovered 0.066667 question-points and no controls regressed, but the final control produced an invalid duplicate-operation proposal and was preserved via failure fallback. The positive-net/no-regression numbers alone do not establish a clean 13-case pass. The verifier also retained the incompatible-scope citation on q025. A targeted prompt fix should require one operation per source, explicitly return an empty operations list for an abstaining locked answer, and compare each cited measurement’s actual scope with the locked claim before KEEP. No broader run or integration was performed.

Thirteen physical calls settled in authorized order; 12 proposals parsed and reached the lock. q061 failed `parse_citation_proposal` with **`ValueError: duplicate operation`**, so processing stopped, its original response was retained, and that unchanged fallback was scored. There was no retry. All 13 before/after pairs were scored with the frozen parser and official scoring workflow. For q061, lock invariance follows from reusing the identical original response; it is not a successful proposal application.

## Aggregate results

Macro-averaged citation metrics; W/T/L counts use official score. The 0.57905 figure is an earlier conditional, optimistic ceiling for the citation-loss set, not a guaranteed achievable gain.

| Group | Cases scored | Precision before → after | Recall before → after | F1 before → after | Net points | W/T/L | Lock violations |
|---|---:|---|---|---|---:|---|---|
| citation_loss | 8 | 0.4042 → 0.4667 | 0.6667 → 0.6667 | 0.4881 → 0.5298 | +0.066667 | 1/7/0 | 0/8 |
| control | 5 | 0.7000 → 0.7000 | 0.7000 → 0.7000 | 0.7000 → 0.7000 | +0.000000 | 0/5/0 | 0/5 |

Citation-loss gain **+0.066667** versus conditional ceiling **+0.57905**. Total answer-lock violations: **0/13** (raw and parsed answer, value, explanation, and abstention; q061 was identical fallback).

Accepted operations: **ADD 0, REMOVE 1, KEEP 25**. Per-operation `rejected_operations`: **0**, so there are no per-operation rejection reasons. Separately, one entire proposal failed parser validation: **`ValueError: duplicate operation`** on q061; it is not counted as an applied or per-operation rejected operation. The q061 response repeatedly proposed operations for the same source and attempted edits for an abstention.

## Per-question results

| QID | Group | Before citations | After citations | Accepted operations | Rejected operations | F1 before → after | Δ official | Status |
|---|---|---|---|---|---|---|---:|---|
| q086 | citation_loss | `['guidiburden2024', 'gao2025']` | `['guidiburden2024', 'gao2025']` | KEEP:guidiburden2024, KEEP:gao2025 | — | 0.0000 → 0.0000 | +0.000000 | completed |
| q138 | citation_loss | `['li2025b', 'morrison2025', 'guidi2026']` | `['li2025b', 'morrison2025', 'guidi2026']` | KEEP:li2025b, KEEP:morrison2025, KEEP:guidi2026 | — | 0.3333 → 0.3333 | +0.000000 | completed |
| q150 | citation_loss | `['jegham2025', 'li2025b', 'hybridcluster2024', 'patterson2021', 'chen2025grid']` | `['jegham2025', 'li2025b', 'hybridcluster2024', 'patterson2021', 'chen2025grid']` | KEEP:jegham2025, KEEP:li2025b, KEEP:hybridcluster2024, KEEP:patterson2021, KEEP:chen2025grid | — | 0.5714 → 0.5714 | +0.000000 | completed |
| q156 | citation_loss | `['dodge2022', 'patterson2021']` | `['dodge2022', 'patterson2021']` | KEEP:dodge2022, KEEP:patterson2021 | — | 0.5000 → 0.5000 | +0.000000 | completed |
| q171 | citation_loss | `['agl2025', 'glc2025']` | `['agl2025']` | KEEP:agl2025, REMOVE:glc2025 | — | 0.6667 → 1.0000 | +0.066667 | completed |
| q190 | citation_loss | `['zschache2025', 'morrison2025']` | `['zschache2025', 'morrison2025']` | KEEP:zschache2025, KEEP:morrison2025 | — | 0.5000 → 0.5000 | +0.000000 | completed |
| q252 | citation_loss | `['gao2025', 'morrison2025']` | `['gao2025', 'morrison2025']` | KEEP:gao2025, KEEP:morrison2025 | — | 0.6667 → 0.6667 | +0.000000 | completed |
| q025 | citation_loss | `['luccioni2025a', 'wu2021b']` | `['luccioni2025a', 'wu2021b']` | KEEP:luccioni2025a, KEEP:wu2021b | — | 0.6667 → 0.6667 | +0.000000 | completed |
| q004 | control | `['luccioni2025c']` | `['luccioni2025c']` | KEEP:luccioni2025c | — | 1.0000 → 1.0000 | +0.000000 | completed |
| q029 | control | `['talukder2026', 'amazon2023']` | `['talukder2026', 'amazon2023']` | KEEP:talukder2026, KEEP:amazon2023 | — | 0.5000 → 0.5000 | +0.000000 | completed |
| q009 | control | `['chen2025grid', 'wpf2026']` | `['chen2025grid', 'wpf2026']` | KEEP:chen2025grid, KEEP:wpf2026 | — | 0.0000 → 0.0000 | +0.000000 | completed |
| q052 | control | `['luccioni2024']` | `['luccioni2024']` | KEEP:luccioni2024 | — | 1.0000 → 1.0000 | +0.000000 | completed |
| q061 | control | `is_blank` | `is_blank` | — | — | 1.0000 → 1.0000 | +0.000000 | proposal_parse_error |

## Mandatory spot-checks

- **q025:** No. It kept both `wu2021b` and `luccioni2025a`; incompatible-scope Wu was not removed.
- **q171:** Yes. `glc2025` was removed and `agl2025` retained; F1 rose from 0.6667 to 1.0000.
- **q150:** No non-gold citations were pruned; `patterson2021` was preserved.
- **q252:** Both `gao2025` and `morrison2025` were kept, preserving the locked explanation’s attribution; F1 was unchanged.
- **q156:** No bibliography-only source was added; citations were unchanged.
- **All five controls:** Zero observed official-score regressions. Four proposals were successfully processed; q061 was unchanged because parsing failed, so this is a fallback result, not evidence of a valid verifier decision.

## Cost and selective scaling

Screen B spend **$0.016635624**; starting committed **$0.533090584**; updated cumulative **$0.549726208**; remaining under $0.600 **$0.050273792**. All 13 costs settled; no uncertain reservations remain. Every pre-call guard used committed plus $0.041844736 ≤ $0.600.
The observed mean is **$0.001279663385 per call** across these 13 selected cases. Illustrative incremental spend for N selected dev questions is N × $0.001279663385: 10 ≈ $0.01279663; 20 ≈ $0.02559327; all 59 ≈ $0.07550014. Trigger prevalence, packet size, output lengths and actual costs for the 59 are unknown; these are simple sample-average projections, not a budget guarantee. Any future sequential replay would need to check the reservation before every call.

The model-generated semantic verdicts were passed through the explicitly authorized opt-in adapter; they are not an independent trusted semantic verifier. Receipts, rejected operations, raw outputs, provider usage and settlement records are retained in `EXECUTION_LEDGER.json`.
