# S1 completion and targeted S2 replication — final report

**Decision: KEEP AS CHALLENGER.** All 32 authorized calls completed (4 S1 + 28 S2), each with provider Wafer, finish `stop`, no malformed outputs, no retries. Cost this phase **USD 0.022742904**; cumulative committed **USD 0.431103080** (q057 once), under the USD 0.500 cap. No E5 continuation, no new Qwen inference, no production change, and no historical gate is waived. Results: `S2_RESULTS.json`; ledger: `EXECUTION_LEDGER.json`; frozen manifest: `FROZEN_S2_MANIFEST.json`.

## S1 completed (frozen 26-question cohort; 25 valid pairs; q150 fail-closed, not dispatched)
| Set | pairs | A official | C official | Δ official | Δ acc | transitions I→C / C→I / C→C / I→I | official W/L/T |
|---|---:|---:|---:|---:|---:|---|---|
| All valid | 25 | .841 | .873 | +.032 | +.040 | 3 / 2 / 19 / 1 | 5 / 4 / 16 |
| Changed context only | 24 | .835 | .868 | +.033 | +.042 | 3 / 2 / 18 / 1 | 5 / 4 / 15 |
| q112 unchanged control | 1 | 1.0 | 1.0 | 0 | 0 | C→C | tie |
| Baseline failures | 10 | .753 | .832 | +.079 | | 2 / 1 / 7 / 0 | 4 / 3 / 3 |
| Baseline uncertainty | 8 | .656 | .745 | +.089 | | 2 / 1 / 4 / 1 | 3 / 1 / 4 |
| Stable successes (10) | 10 | 1.0 | .925 | −.075 | | 0 / 1 / 9 / 0 | 0 / 1 / 9 |
| Guards q004/q025/q061 | 3 | 1.0 | .728 | −.272 | | 0 / 1 / 2 / 0 | 0 / 2 / 1 |

q471 and q499 were correct in both arms. This is an exposed, failure-enriched cohort and is not an unbiased estimate of full-59 performance.

## Targeted S2 (7 questions chosen after S1: replication, not independent confirmation)
| Pool (7 questions) | A official | C official | Δ | A acc | C acc | A / C citation F1 | false abstentions A / C | mean exact consistency A / C |
|---|---:|---:|---:|---:|---:|---|---|---|
| S1 sample only | .626 | .730 | +.104 | .571 | .714 | .738 / .724 | 0 / 1 | — |
| **Replication only (2 new samples/arm)** | .680 | .673 | **−.007** | .643 | .643 | .738 / .702 | 0 / 2 | .857 / .857 |
| All first three samples | .662 | .692 | +.030 | .619 | .667 | .738 / .710 | 0 / 3 | .857 / .762 |

The apparent S1 gain shrinks to about zero in replication. Both gains and losses repeat, but they are concentrated in a few questions.

## Per-question findings (three chronological samples per arm)
1. **q029 — the recovery reproduces.** C answered 17.2, 17.2 and 17.22 (all correct, citations Li + Amazon, F1 1.0) in 3/3 samples. A answered 10 in 3/3 samples using Talukder's competing 1.8 L/kWh. Visible explanations show C using Li's 3.1 L/kWh table/prose measurement. Automatic Qwen ordering, with no manual context change, reproduces the recovery here. The exact string `17.22` differs from `17.2`, which matters for exact-vote aggregation.
2. **q009 — improved but highly variable.** C: 119 ✓, 119.3 ✓, `[117,129]` ✗; A: 0/3 correct (`[117,129]`, 123, 123.5). Two C samples use the Jegham residential-household denominator; the third reverts to the WPF single-family range. The alternatives are source-grounded and not hallucinations. Exact-answer consistency is 0 for both arms.
3. **q025 — the Wu citation regression persists.** All 6 answers are correct (30). C cites Wu in 3/3 samples (F1 .667); A cites Wu in 1/3. Correct numbers do not establish correct citation attribution, and this guard stays failed.
4. **q004 — the precision regression did not replicate.** C gave 40.1 once, then 40 twice; A gave 40 in 3/3 samples. Both arms' explanations compute about 40.1 and then round or state "over 40x". This is precision or generation variability, not evidence displacement. The historical gate stays unwaived.
5. **q252 — the false abstention reproduces 3/3 under C.** A answers 4 in 3/3 samples (citing Gao). C returns `is_blank` in 3/3 samples. The raw outputs and explanations are well-formed, so these are intentional abstentions, not format failures. C's explanations cite the 4-year expert estimate, a 5.7-year server assumption and a ~5-year theoretical lifetime, and say none "clearly" supports a 2024 AI-data-center average. The mechanism is unresolved, but it points to competing qualifiers or scope sensitivity under C's ordering. It is a repeatable regression risk.
6. **q052 — preserved.** 6/6 answers are 2.9, correct, citing Luccioni.
7. **q293 — primarily exact-string variability.** A: income / income / real income. C: real income / income / income. Both arms get 1/3 correct, and all explanations describe the same "real income effect" concept. I did not normalize answers.

## Offline aggregation inventory (unchanged Exact Adaptive E5, saved observations only; no suffixes inferred)
- A-only and C-only streams are complete where the first three answers agree (A: q004, q025, q029, q052, q252; C: q025, q052, q252). They are INCOMPLETE otherwise (q009 and q293 for both arms, q004 and q029 for C — the latter only because 17.22 ≠ 17.2).
- The historical Multi-View schedule A1, C1, A2, C2, C3 is complete for all seven. Selections:
  - q004: 40 (correct).
  - q025: 30.
  - q052: 2.9.
  - q029: 10 (wrong; no answer reaches three votes, so the earliest A response is chosen despite two 17.2 answers).
  - q009: `[117,129]` (wrong; prefix oracle .90 vs selected .05).
  - q293: income effect (wrong).
  - q252: is_blank (wrong).
- The mixed pools therefore contain correct candidates for q029, q009 and q293, but unchanged E5 does not select them. This is a selection opportunity, not a recovery.

## Answers to the research questions
1. q029 recovery: **reproducible** (3/3 C vs 0/3 A).
2. q009: **improved but highly variable** (2/3 C vs 0/3 A).
3. q025 Wu citation regression: **persists** (C 3/3 vs A 1/3).
4. q004 precision regression: **one-sample anomaly** (1/3 C).
5. q252: **repeats** (3/3 abstentions).
6. q293: **exact-string variability**.
7. Complementary candidate generation: **yes for q029, q009 and q293**, where C or the A+C pool contains correct candidates the A-only stream lacks. This justifies further context-diversity research, but the current E5 cannot exploit it.
8. A gold-free selective-activation investigation is **justified as offline research only**. Replicated gains (q029, q009) and replicated losses (q252, plus q025 citations) give a small contrast set. The cohort is post-selected and tiny, and no policy is proposed.

## Recommendation
Keep original continuous C as a **challenger**, not a candidate for promotion. The aggregate gain is mostly the S1 sample, and the 7-question replication shows no net gain (−.007). The clearest replicated benefit is q029. The replicated risks are the q252 false abstention and the q025 Wu citation regression. Further work should stay offline: first study what distinguishes the q029/q009 contexts from q252/q025 using existing scores and positions. Do not start another experiment automatically.
