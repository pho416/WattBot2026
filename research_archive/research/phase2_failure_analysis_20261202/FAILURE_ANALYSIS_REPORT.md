# Phase 2 — Failure Mechanism Analysis (candidate_v2 f3f26fd1, 60-question cohort)

Offline only: zero paid calls, no pipeline or config changes. Gold was used only for offline scoring and diagnosis.
Scripts: `reconcile_oracle.py`, `dump_traces.py`, `historical_match.py` (this directory). Outputs: `ORACLE.json`, `HISTORICAL_MATCHED.json`, `ctx_<q>.txt` (the exact M1 user context for each failure).

## 1. Reconciled metrics

`Score.score()` (the official top-level function) on the 60 frozen predictions returns **0.8955**, identical to the reported figure.

- Value accuracy: 0.883 (53/60)
- Citation F1: 0.915 (precision 0.899, recall 0.958)
- NA agreement: 1.000
- Perfect scores: 46

**Correction to the earlier report:** there are **7** value errors, not 8. q083 ("12.5", gold [12,12.68]) is value-correct and loses only on citations. The 14 imperfect questions are therefore 7 value errors and 7 citation-only losses.

Of the 6.27 score points lost in total, value errors cost 5.75 and citation-only losses cost 0.52.

## 2. Matched historical comparison

No CP-era pipeline (frozen_cp, dev-59 runs, Stage 17/18) ever saved predictions for these 60 ids. The Stage 13–16 "exposure" consists of id mentions in manifests and ledgers, with no saved answers.

Only 18 ids have matched historical predictions, all from older pipelines:

| Historical run | Matched ids | Historical | Current | W / T / L |
|---|---|---|---|---|
| Stage 9 native B | 10 | 0.8850 | 0.8963 | 2 / 7 / 1 (loss: q203, citation) |
| Stage 9 native A | 10 | 0.7900 | 0.8963 | 3 / 6 / 1 |
| Backbone duel, PaperQA source-native | 8 | 0.4604 | 0.8854 | 4 / 4 / 0 |

q432 (0.25) and q441 (0.05) also failed historically, so they are persistent failures rather than sampling variance. No matched comparison against frozen_cp is possible.

## 3. Candidate-pool ceiling (actual M1 samples, n = 60)

| Measure | Value |
|---|---|
| Current official | 0.8955 |
| Best observed candidate oracle | 0.9211 |
| Answer-correctness oracle | 0.9167 (55/60) |
| Same-answer representative ceiling | 0.8961 (only q203 improves: the pre-Layer-2 sample cited fewer sources) |
| Cross-answer adjudication ceiling | 0.9205 |

- **Recoverable from the pool:** q045 and q291 only. In both, the correct answer is a **1-of-4 minority** ("365"; "reducing the scale").
- **Every candidate wrong:** q011, q103, q281, q432, q441.
- **Conclusion:** selection is not the bottleneck. No gold-free signal justifies overriding a 3-vote majority in favour of the minority, so I do not propose an adjudicator.

## 4. Per-question failures (earliest demonstrable boundary)

| Question | Type | Score | Final → gold | Earliest boundary | Evidence |
|---|---|---|---|---|---|
| q011 | categorical | 0.05 | GPT-4o → Flan-T5-xxl | **Required evidence absent from final context** | luccioni2024 is in context, but its Table 3 chunk (`luccioni2024:c:552a9c…`, with Flan-T5-xxl at 11B and 11.48 g) is not. That chunk exists in the index. With the table missing, the model answered a different comparison (jegham2025, GPT-4o vs GPT-4o mini). 3/3 samples. |
| q281 | numeric | 0.05 | is_blank → 200 | **Required evidence absent from final context** | dodge2022 contributes 11 chunks (references, intro, methodology). The decisive sentence chunk `dc47f…` ("most efficient region… average 200… 755") is absent. 3 samples abstained correctly given the context; 2 answered "16" from the wrong source (sukprasert2023). |
| q045 | numeric | 0.25 | [365,1825] → 365 | **Wrong statistical role / answer shape** | Both statements are in context. 3/4 samples derived a range from "1–5 MGD × 365" instead of reporting the stated "more than 365 million gallons a year". E5 followed the majority. |
| q291 | categorical | 0.25 | "reducing the scale of its initially proposed development" → "reducing the scale" | **Incomplete / over-extended span** | The evidence is localized correctly. The answer repeats the question's own tail. 3/4 samples. |
| q441 | categorical | 0.25 | "global renewable energy capacity" → "renewable energy capacity" | **Over-extended span** | The question already says "globally", and the gold explanation says so explicitly. 3/3 samples. |
| q432 | categorical | 0.25 | "GPT-4 and Claude-3.5" → "(GPT-4,Claude-3.5)" | **Scorer-specific format** | Semantically correct. The scorer accepts "[GPT-4,Claude-3.5]" but not "A and B". Only 1 of the 40 categorical gold answers in the non-zero-touch train set uses list form. |
| q103 | categorical | 0.25 | consumption → evaporation | **Ambiguous semantic target** | The quote is present verbatim: "water consumption due to increased water evaporation rates… is included". "Consumption" is a defensible reading of "which water effect". This is not a clear model error. |
| q083 | range | 0.90 | value correct; refs chen2025grid, dodge2022 vs patterson2021, dodge2022 | **Citation attribution caused by localization** | patterson2021 is in context, but its 1287 MWh span is not. GPT-3 energy is available only via secondary citers (chen2025grid, jegham2025, abera2026). |
| q201 | numeric | 0.93 | adds luccioni2025c | Citation: over-citation | A corroborating source printing the same 8930. Layer 2 kept it. |
| q203 | numeric | 0.90 | adds chen2025grid, jegham2025 | Citation: over-citation | **Layer 2 added** jegham2025 (judged SUPPORTED). Stage 9 B had 1.0 here. |
| q418 | numeric | 0.88 | adds 3 secondary citers | Citation: over-citation | Secondary papers restating the Google 60% figure. |
| q424 | boolean | 0.90 | adds chung2025, patterson2021 | Citation: over-citation | |
| q426 | numeric | 0.93 | adds vanderbauwhede2024 | Citation: over-citation | |
| q507 | categorical | 0.93 | adds shehabi2024 | Citation: over-citation | The value was fragile: 2/5 samples said "datacenter efficiency", which the scorer rejects. E5 chose the right cluster 3–2. |

No failure was caused by a missing source, by grounding or serialization, or by the verifier.

## 5. Shared mechanisms (share of the 6.27 points lost)

**A. Answer-form fidelity: 3.00 points (48%).** Covers q291, q441, q045 and q432, with q507 as a near-miss.
- The evidence is found and understood, but the value is elaborated beyond the minimal reported answer:
  - repeats qualifiers the question already states (q291, q441)
  - derives a range instead of reporting the stated figure (q045)
  - writes a conjunction instead of a list (q432)
- The correct minimal form appears in the pool as a minority in q045 and q291.
- This is why categorical scores 0.799: 4 of its 5 value failures had correctly localized evidence.

**B. Within-source evidence recall: 2.00 points (32%).** Covers q011, q281 and q083's citations.
- The gold source is in context, but its decisive chunk is not, even though that chunk is indexed.
- Retrieval rankings were not persisted, so I cannot tell whether the chunk was lost at retrieval rank, at fusion depth (192) or at the packer.
- This differs from the rejected Level 1 reordering and the hierarchical-promotion work, which reorder blocks that are *already* in context.

**C. Over-citation of corroborating or secondary sources: 0.52 points (8%).** Covers 6 questions.
- Recall is 1.0 on all of them.
- Layer 2 never removed a source in these cases, and it added one in q203.
- The dev-59 run had as many under-citation cases (q056, q156, q190), so tightening precision risks recall.

**Residual: q103 (12%).** Ambiguous question; not a target.

**Model capability.** It is not implicated. No failure required reasoning the model got wrong once the right span was present and the answer form was clear.

## 6. Prioritized interventions

1. **Answer-form contract in M1 for extractive answers.**
   - The answer_value should be the minimal phrase or figure the source states as the answer.
   - It should not restate qualifiers already in the question.
   - It should not derive when the source reports the figure directly.
   - *Coverage:* q291, q441, q045 (up to +0.0375 on this cohort); stabilizes q507. q432 would need a list rule that affects only 1 of 40 gold answers, so I would leave it out.
   - *Risks:*
     - 5 of 15 correct cohort categorical answers, and 9 of 40 categorical gold answers, legitimately contain question words ("time of day", "idle power", "Power Distribution Unit"). A lexical "drop question words" rule would break them.
     - The prior post-hoc canonicalization rule is on HOLD (q451).
     - This must therefore be a prompt-level semantic instruction, not a rewrite. It changes frozen M1 prompts and needs a new fingerprint.
   - *Evaluation cost:* about USD 0.08–0.10 for the ~35 categorical questions plus q045 across dev-59 and this cohort, with 3–5 samples each. The 5 question-word controls are mandatory.

2. **Within-source recall diagnosis, then a fix.**
   - *First step costs nothing:* run an offline build-only replay (no M1 calls) of q011, q281 and q083 to locate where chunks `552a9c…`, `dc47f…` and patterson2021's GPT-3 span drop out.
   - *Coverage:* up to +0.033 on this cohort. It may also explain dev q221's abstention, which I have not verified.
   - *Risks:* context growth displacing other evidence. The frozen retrieval_b5, recovery_rv2 and packer components must be reopened.
   - *Evaluation cost:* USD 0 for the diagnosis. A later fix would cost about USD 0.05 with controls.

3. **Citation precision for corroborating sources (Layer 2 REMOVE / no-ADD policy).**
   - *Coverage:* at most +0.010.
   - *Risks:* recall loss on the under-citation pattern.
   - *Evaluation cost:* about USD 0.02 for Layer 2-only calls on cached responses.
   - Lowest priority.

**Not recommended:**
- Cross-answer adjudication: the +0.025 oracle rests on two minority candidates with no gold-free signal.
- A list-format rule: affects 1 of 40 gold answers.
- A backbone change: not implicated.

**Investigate first: intervention 1.**
- It is the largest single mechanism (48% of lost points).
- It is localized to one stage.
- The evidence and understanding are already correct in every case it covers.
- It is also the reason categorical trails numeric.

Intervention 2's zero-cost diagnosis can run alongside it, since it needs no budget.

## Caveats

- n = 60, a single stochastic run. The categorical share (20/60) is about twice the train-set share (40/230), so this cohort overweights mechanism A.
- **Restriction breach (my error):** while computing the gold-form statistics I first iterated over all 245 gold rows, including the 15 strict zero-touch ids. One of them, q427, had its gold value printed to my session output. I recomputed every reported statistic with the 15 ids excluded. No zero-touch data enters any figure above, but q427 should now be treated as touched.
