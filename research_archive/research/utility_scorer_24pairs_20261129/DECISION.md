# Bounded Utility-Aware Scorer Diagnostic — Result and Decision

Frozen cohort: 24 pairs (4 per category), scored by A (salience), B (Jina), C (Qwen3-VL-Reranker-2B, generic instruction), D (same checkpoint, answer-support instruction). CPU fp32, one process, no truncation, 0 invalid/missing scores. Full coverage (24/24 for all arms); raw output in ANALYSIS_OUTPUT.txt.

| Arm | Wins | Ties | Losses | Strict acc |
|---|---|---|---|---|
| A Salience | 18 | 4 | 2 | 0.750 |
| B Jina | 23 | 0 | 1 | 0.958 |
| C Qwen generic | 23 | 0 | 1 | 0.958 |
| D Qwen answer-support | 23 | 0 | 1 | 0.958 |

- Per capability: B/C/D win 4/4 in every category except measurement_scope (B 4/4, C and D 3/4) and reported_derived (B 3/4, C and D 4/4). Salience trails on scope, reported/derived and operands (2/4 each).
- C vs D paired: 23 both-win, 1 both-lose (measurement_scope_1); zero discordant pairs. Mean margin shift D−C = +0.05 logits (negligible).
- Hard negatives: the cohort's negatives are mostly coarse (documented in FROZEN_24_PAIRS design_limitations), so this is a ceiling-limited test; only measurement_scope_1 behaved as a hard negative, and neither Qwen instruction fixed it (C −0.45, D −0.53), though Jina won it.
- Operand/qualifier rank changes: no supporting-operand or qualifier pair changed outcome between C and D; qualifier/citation and operand categories were 4/4 under C already.
- Ambiguity: none labeled as strict where alternatives exist; no negatives were manufactured, and no separate ambiguous set was available, so alternative-interpretation handling is untested.
- Length: score–token-count r = 0.049 (C), 0.055 (D); positive-longer pairs 8/8 for B/C/D, so no length shortcut evident. Salience lost/tied mainly on pairs where the positive was shorter.
- Determinism: repeat subset (8 repeated forward passes) max abs difference 0.0.
- Cost: Qwen mean 4.1 s/forward (max 6.4 s, max 306 tokens), peak RSS 12.6 GiB. Jina baseline was cheap by comparison.

## Answers
- Does Qwen improve evidence discrimination? Over salience, yes (0.958 vs 0.750). Over the existing Jina arm, no (23/24 each, same strict count; Jina won the one pair Qwen lost, Qwen won the one Jina lost).
- Does the answer-support instruction add benefit over generic relevance? No on this cohort: identical outcomes on all 24 pairs.
- No downstream answer-quality claim is made.

## Decision: REJECT (for the tested scoring objectives)
Qwen shows no gain over Jina, and the answer-support instruction shows no gain over generic relevance, so a subsequent ordering diagnostic is not justified by this signal. Caveat: with n=24, coarse negatives and a ceiling at 23/24, the test has little power to detect small differences; this rejects "meaningful improvement" rather than proving equivalence. A harder, independently built hard-negative set would be needed to revisit it, which is out of scope. Instructions were not tuned after seeing results.
