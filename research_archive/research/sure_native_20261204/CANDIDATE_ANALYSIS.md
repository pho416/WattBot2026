# SuRe candidates vs all saved candidates: zero-cost analysis (2026-12-04)

Scripts:
- `pool.py`: harvests every saved `answer_value` for the 20 cohort questions from 205 prediction artifacts. Prompts are stripped and records containing gold are skipped. Output: `POOL_COVERAGE.json`.
- `rules.py`: the three deterministic discriminators tested below.

## Incremental oracle coverage (value accuracy, n=20)
| Pool | Contains a correct value |
|---|---|
| Historical final answer | 13 |
| Production E5 samples (same run) | 14 (adds q045 "365" and q291 "reducing the scale", both minority samples) |
| SuRe's two candidates | 14 |
| Historical + SuRe | 18 |
| **All saved candidates (20+ earlier experiments)** | **19** |
| All saved + SuRe | 19: **SuRe adds 0** |

- **SuRe's forced second candidate is not new information.** It surfaces alternatives from the *same* context that E5 never sampled (q011 Flan-T5-XXL, q103 evaporation, q441 renewable energy capacity). Earlier saved runs had already produced all of these, with other contexts or models (evidence_recovery, binding, m1_model_compare, sprint).
- **q432 is the only question with no correct candidate anywhere.** Every system answers "GPT-4 and Claude-3.5"; gold is "(GPT-4,Claude-3.5)". This is pure serialization.

## Failure-by-failure: semantic error vs benchmark convention
| qid | Historical | Correct candidate exists | Type | Objective discriminator? |
|---|---|---|---|---|
| q011 | GPT-4o | Flan-T5-XXL (SuRe; other contexts) | **semantic**: constrained argmax over a comparison table | Only by explicit symbolic comparison over extracted rows. All production samples agree on GPT-4o |
| q103 | consumption | evaporation (SuRe; Qwen arm) | **semantic**: domain accounting convention | None in the evidence span; both terms appear |
| q045 | [365,1825] | 365 (E5 minority, SuRe) | stated vs derived: 1825 appears nowhere in the context, it is computed (5×365) | Yes, R3 below |
| q291 | reducing the scale of its initially proposed development | reducing the scale | **convention**: minimal span; the tail repeats the question | R1, inconsistent |
| q441 | global renewable energy capacity | renewable energy capacity | **convention**: "global" repeats the question's "globally" | R1, inconsistent |
| q432 | GPT-4 and Claude-3.5 | none | **convention**: list serialization | R2, inconsistent |
| q281 | is_blank | 200 (phase2/sprint runs only) | retrieval/abstention | No |

SuRe regressions on historically correct answers:
- **Form constraints of SuRe:** q151 "True" vs 1; q215 list split across candidates; q191 3-word truncation.
- **Informativeness bias:** q052 2.907; q425 "Alphabet chairman"; q293 "income effect".
- **q029:** wrong binding.

None of these regressions reflects a defect in the historical answer.

## Deterministic discriminators tested (historical final answer as input; exposed n=75, then test impact)
| Rule | Exposed: changed / fixes / regressions | Test rows changed | Verdict |
|---|---|---|---|
| R1 question-redundancy trim | 5 / 2 / 3 (q294 "general-purpose technologies", q508 "Power Distribution Unit", q517 "idle power") | 8, e.g. "social transparency"→"social", "AI Energy Score"→"Energy Score" (clearly harmful) | rejected |
| R2 list → (a,b) | 3 / 1 / 2 (gold keeps "prefill and decode", "node and system") | 2 | rejected: gold convention inconsistent |
| R3 stated-over-derived (numeric, E5 samples disagree, no computation cue) | 2 / 1 (q045) / 0 | 4: two are magnitude-suffix artifacts ("11B" for 11000000000), two overturn existing verifier overrides (q038, q070) | not proposed: one exposed fix, unsafe on test |

A tightened R1 (lowercase leading modifiers and trailing prepositional phrases only) was fitted on the same 5 cases. It has no held-out support and changes no test row. It is not proposed.

## Conclusion
- The remaining errors are candidate-*selection* errors, and the right candidate usually already exists in saved artifacts.
- The cases split as follows:
  - genuine semantic errors: q011, q103;
  - benchmark span and serialization conventions that exposed gold applies inconsistently: q291, q441, q432 vs q293, q294, q508, q517, q055, q451;
  - one stated-vs-derived case: q045.
- No concrete discriminator that generalises was found:
  - SuRe's validity check does not discriminate (both candidates True in 17/20);
  - its ranking is anti-correlated with correctness (2 of 8);
  - every rule-based discriminator either regresses exposed answers or rests on a single exposed instance.
- No new selection mechanism is proposed. No candidate produced; 0.904 unchanged. Cost USD 0.
