# Real-Context Utility Scoring Transfer Audit

Builds on the accepted 24-pair diagnostic (`../utility_scorer_24pairs_20261129/DECISION.md`, REJECT on "replace Jina with Qwen"). This audit does not revisit that decision; it tests whether the near-ceiling result transfers to actual CP evidence.

## Task 1 — Diagnostic vs real CP evidence

The 24-pair cohort used short (121–675 char), standalone source-grounded sentences built directly as contrasts, with mostly coarse negatives (different topic area, not same-source competitors). Real CP wire blocks are full emitted `[ref_id=...]` segments from the production prompt: median length is much larger (70–10,285 chars here; several single blocks exceed the entire 24-pair cohort's range), frequently contain tables/multi-paragraph context around the target sentence, and the realistic negative class is same-topic, same-source-family material (e.g., a different statistic from the *same* paper/table) rather than an unrelated passage. This is a materially harder and more structurally diverse regime than the frozen diagnostic.

## Task 2–5 — Frozen cohort

32 distinct question-evidence pairs (`FROZEN_CP_COHORT.json`, frozen before scoring), drawn from exact wire blocks of 7 frozen CP requests (`cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz`, per-block offsets from `context_position_ablation_20261128/WIRE_BLOCK_INVENTORY.json`):

- q052, q183 (image-generation energy; the pair already examined) — each with the source's two parallel reported values (2.9 prose range-endpoint vs 2.907 table mean), a same-paper competing statistic (per-model worst case 11.49 kWh), and a same-topic different-source passage.
- q029 (water off-site/on-site ratio) — 4 candidate operand blocks (Amazon WUE 0.18, Li U.S. table EWIF 3.142, both short and long/table forms), a competing-scope Han U.S. WUE 0.14, a topical hard negative.
- q004 (Llama 3 "40x five cars") — the direct answer sentence, the Strubell NAS underlying-basis operand, Patterson's unrelated 88x ratio (plausible competing figure, not an error), two topical negatives.
- q009 (GPT-3 training household-years) — two independently reported operand values (1.29 GWh, 1,287 MWh), two plausible alternative household-baseline passages, one topical negative.
- q025, q171 — citation-style controls with a direct answer sentence and one plausible competing/overlapping statistic each (no fabricated negative label).

Roles (S = directly answer-bearing, O = necessary operand, P = partial, C = scientifically plausible competing measurement — never scored as an error, H = topical hard negative) and the frozen evaluation (S/O vs H pairwise win/tie/loss, common scored subset, missing never counted wrong) are recorded in the same file before any scoring. Scorers received only question text + raw evidence text (including the emitted `[ref_id=...]` tag, as it appears on the real wire); no roles, gold, or labels were exposed.

## Task 6–7 — Execution

Arms A (salience) and B (Jina) were scored with the existing cached-model scripts; arms C and D reused the frozen diagnostic's Qwen3-VL-Reranker-2B adapter and its two frozen instructions unmodified, one process, CPU fp32. All 32×2(C,D) + 32×2(A,B) = 128 scorer calls succeeded (0 missing/invalid), full coverage on all four arms, no truncation (max input 5,052 tokens, well under the 32,768 cutoff). The 2-item repeat subset reproduced exactly (diff 0.0). Mean Qwen latency 15.7 s/pair (max 182 s on the 10,285-char table block), peak RSS 15.6 GiB.

## Task 8–9 — Results

**Primary (S/O-vs-H pairwise, common subset, n=18 comparisons where both a direct/operand candidate and a hard negative exist for the question):**

| Arm | W | T | L | Acc |
|---|---|---|---|---|
| A Salience | 12 | 1 | 5 | 0.694 |
| B Jina | 12 | 0 | 6 | 0.667 |
| C Qwen generic | 17 | 0 | 1 | 0.944 |
| D Qwen answer-support | 17 | 0 | 1 | 0.944 |

This is a clear separation, not a ceiling tie: on real CP evidence, both Qwen arms substantially outscore both existing arms (A, B), reversing the "no gain over Jina" conclusion from the short-contrast diagnostic.

**C vs D paired:** 17 both-win, 1 both-lose, zero discordant pairs — identical to the short-contrast finding that the answer-support instruction adds nothing over generic relevance, now replicated on real evidence.

**The one shared loss (q004):** the Strubell NAS operand block (role O, rank -1.02/-1.24) scored below two topical negatives in both C and D. This operand block is a dense multi-model cost table where the specific NAS/"626,155 lbs CO2e" figure is one row among many unrelated model rows — i.e., an instance of "answer-bearing content buried in long/structured evidence," not a contrast failure.

**Ranking patterns within questions:**
- q052/q183 (direct support): both S/S′ candidates (prose-range and table-mean) rank at the top in C and D, ahead of the competing per-model-worst statistic (C) and the topical negatives — correct answer-vs-topic discrimination, and the two legitimately different reported values (2.9 vs 2.907) were NOT penalized relative to each other; both outrank negatives.
- q029 (operands): all 4 operand candidates outrank the hard negative in both arms; the competing-scope Han value ranks between the long-table operand and the short-prose operands rather than at the top or bottom — a defensible middle placement for a legitimately different quantity.
- q009: both operand values rank above the topical negative; the two plausible alternative-household-baseline passages (C) rank lowest, below even the negative — this is the diagnostic's only clear instance where a scientifically plausible competing interpretation was pushed down, not merely not-promoted. No label was changed because of it (role C is never scored as a loss), but it is reported as a soft downgrading of a competing interpretation.
- q025/q171: single-negative-free citation controls both show the direct sentence outranking the plausible-overlap statistic.

**Length:** Pearson r between evidence length and C/D score is -0.32/-0.40 (n=32) — longer blocks score lower on average, opposite of a "longer wins" shortcut. Combined with the q004 loss, this points toward a real degradation on long/structured evidence containing the needed fact as one sub-span, rather than toward any length-based inflation bias.

**Runtime/memory:** latency scales with block length (up to 182 s for the 10k-char table on CPU); peak memory 15.6 GiB, comparable to the short-contrast run.

## Task 10 — Distinguishing failure modes

- Identifying individually answer-bearing evidence: strong on both diagnostics (short contrasts and real CP blocks).
- Distinguishing competing measurement scopes: largely preserved — competing-but-legitimate quantities (q029 Han, q004 Patterson, q052/q183 per-model worst case) were ranked below direct support/operands but mostly above hard negatives, i.e., not conflated with the answer but also not excluded outright.
- Long/structured evidence: the one failure (q004) and the negative length-score correlation both implicate this specifically — a dense multi-row table diluted a needed operand's score.
- Pointwise independence: not tested in isolation here (each candidate was still scored alone), so this audit cannot speak to whether a different failure mode emerges only when evidence utility is evaluated relative to co-selected passages (e.g., two redundant positives, or an operand that only matters paired with another specific block). That remains an untested hypothesis, not a finding.

## Decision

**Qwen demonstrates a meaningful advantage on actual CP evidence and warrants a later bounded investigation.** The short-contrast diagnostic's REJECT stands for that cohort (near-ceiling, no C/D-vs-B gap there), but it does not generalize: on real, longer, structurally diverse, same-topic-hard-negative CP evidence, both Qwen arms separate clearly from Jina and salience (0.944 vs 0.667–0.694), while the C vs D non-difference replicates. This is a positive, evidence-based signal for pointwise scoring specifically, not a claim about downstream answer quality, arrangement, or multi-passage conditional utility — the long/structured-evidence weakness (q004, length correlation) should be treated as a known limitation to probe (e.g., on more and larger table-heavy blocks) before any ordering work, not as a reason to reject the scoring signal itself. This audit does not establish or rule out a complementary conditional-utility/arrangement problem; that remains open and untested.

No new models, no instruction tuning, no broad sweep (32 pairs), no ordering changes, no paid calls. Frozen CP, Exact Adaptive E5, q004's unwaived regression and q057's liability untouched.
