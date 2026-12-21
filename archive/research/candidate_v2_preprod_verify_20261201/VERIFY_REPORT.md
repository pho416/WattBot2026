# Candidate v2 pre-production verification

**Verdict: NO-GO for a full 59-question production run.** q009’s tolerance-aware result was a sample-1 fallback, not a three-vote consensus; q176 also fell back to sample 1 and retained the scorer-incorrect answer. The q171 citation lock improved the score, but does not resolve the answer-selection and guard failures. Earlier q029 and q052 misses remain unresolved.

## Phase 1

The isolated policy defaults to 0.002 tolerance, uses complete-link clusters and earliest winning member, preserves exact string matching and requires zero to match zero. `119.5`/`119.3` match; `2.9`/`2.907` do not. The 59-question historical backtest at 0.002 had **0 wins / 59 ties / 0 losses**. The host trigger accepts `grounding.kept` and stringified citation lists, deduplicates, and blocks blanks. The isolated Layer 2 helper uses the supplied transport, frozen lock and proposal adapter. **9 tests passed**. The model-generated verdict is not an independent trusted semantic verifier.

## Tolerance-aware votes

### q009

| Sample | Answer value | Citations | Official score |
|---:|---|---|---:|
| 1 | `119.5` | `['chen2025grid', 'jegham2025']` | 0.900 |
| 2 | `119.3` | `['jegham2025']` | 0.933 |
| 3 | `[117,129]` | `['chen2025grid', 'wpf2026']` | 0.050 |
| 4 | `123.5` | `['chen2025grid', 'shehabi2024']` | 0.050 |
| 5 | `[117,129]` | `['chen2025grid', 'wpf2026']` | 0.050 |

Decision: **FALLBACK_SAMPLE_1**; selected sample **1**, answer `119.5`. Clusters (zero-based sample indices): `[{'indices': [0, 1], 'values': ['119.5', '119.3']}, {'indices': [2, 4], 'values': ['[117,129]', '[117,129]']}, {'indices': [3], 'values': ['123.5']}]`. No cluster reached three; the unchanged five-sample fallback selected the first response.

### q176

| Sample | Answer value | Citations | Official score |
|---:|---|---|---:|
| 1 | `public oversight and market responses` | `['ebert2024']` | 0.250 |
| 2 | `transparency and accountability, and public oversight and market responses` | `['ebert2024']` | 0.250 |
| 3 | `public oversight and market responses` | `['ebert2024']` | 0.250 |
| 4 | `transparency and accountability, and public oversight and market responses` | `['ebert2024']` | 0.250 |
| 5 | `transparency and accountability` | `['ebert2024']` | 1.000 |

Decision: **FALLBACK_SAMPLE_1**; selected sample **1**, answer `public oversight and market responses`. Clusters (zero-based sample indices): `[{'indices': [0, 2], 'values': ['public oversight and market responses', 'public oversight and market responses']}, {'indices': [1, 3], 'values': ['transparency and accountability, and public oversight and market responses', 'transparency and accountability, and public oversight and market responses']}, {'indices': [4], 'values': ['transparency and accountability']}]`. No cluster reached three; the unchanged five-sample fallback selected the first response.

## q171 answer-locked citation verification

Trigger: **True**. Before citations `['agl2025', 'glc2025']`, F1 **0.667**, score **0.933**. After citations `['agl2025']`, F1 **1.000**, score **1.000**.

Receipt: `{"changed": true, "status": "applied", "operations": [{"operation": "KEEP", "source_id": "agl2025"}, {"operation": "REMOVE", "source_id": "glc2025", "verdict": "UNSUPPORTED"}], "rejected_operations": []}`. Raw `answer_value`, `answer`, and `explanation` remained identical. One verifier call was made. The semantic verdict originates from the verifier model, so this one case does not independently establish safe behavior across the dev set.

## Budget

Calls **7/7**; incremental spend **$0.005341340**; cumulative committed **$0.647068157**; remaining below $0.750 **$0.102931843**. q057 is counted once. Each call passed the committed + $0.041844736 guard; all calls settled with `finish_reason=stop`.

| Order | QID | Phase | Sample | Cost |
|---:|---|---|---:|---:|
| 1 | q009 | M1_SCOPE_V2 | 4 | $0.001027256 |
| 2 | q009 | M1_SCOPE_V2 | 5 | $0.000648756 |
| 3 | q176 | M1_SCOPE_V2 | 2 | $0.000454368 |
| 4 | q176 | M1_SCOPE_V2 | 3 | $0.000421368 |
| 5 | q176 | M1_SCOPE_V2 | 4 | $0.000427368 |
| 6 | q176 | M1_SCOPE_V2 | 5 | $0.000449368 |
| 7 | q171 | LAYER2 | 1 | $0.001912856 |

Raw provider responses, requests, usage, parsed evaluations, votes, and receipt are retained in `EXECUTION_LEDGER.json`. No follow-up calls were made.
