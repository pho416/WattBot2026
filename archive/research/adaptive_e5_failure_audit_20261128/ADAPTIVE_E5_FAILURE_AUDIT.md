# Frozen Adaptive E5: 59-question offline failure audit

**Metric and scope.** Original `Score.py` document-level citation F1, on the 59 exposed development questions with q057 excluded. Re-scoring the selected adaptive E5 responses gives **0.9428974979822438** (56/59 correct answers). This is neither the 60-question CP F1 score 0.9278 nor the historical Jaccard score 0.9234. The exact selected prediction is scored below; the five-sample distribution is separately shown later.

Eleven of 59 selected outputs are imperfect. Total shortfall is 3.369047619 score points across questions, or 0.057102502 in the cohort mean: answer-value loss 2.25, citation-F1 loss 1.119047619, answerability loss 0. The fixed [classification rule](RECOVERABILITY_RULE.md) predates this row-level audit. Gold-reference mismatch does not itself prove a citation factually incorrect.

## Selected E5 scores and exact loss

Loss columns are per-question weighted components, before division by 59. Missing and extra IDs are relative to the gold reference set.

| Q | Answer correct | Citation P / R / F1 | Official | Answer loss | Citation loss | NA loss | Missing gold refs | Extra refs |
|---|---|---|---:|---:|---:|---:|---|---|
| q009 | no | 0 / 0 / 0 | 0.05 | 0.75 | 0.2 | 0 | jegham2025, patterson2021 | chen2025grid, wpf2026 |
| q025 | yes | 0.5 / 1 / 0.666667 | 0.933333 | 0 | 0.066667 | 0 | — | wu2021b |
| q029 | no | 0.5 / 0.5 / 0.5 | 0.15 | 0.75 | 0.1 | 0 | li2025b | talukder2026 |
| q052 | no | 1 / 1 / 1 | 0.25 | 0.75 | 0 | 0 | — | — |
| q086 | yes | 0 / 0 / 0 | 0.8 | 0 | 0.2 | 0 | shehabi2024, wpf2026 | gao2025, guidiburden2024 |
| q138 | yes | 0.333333 / 0.333333 / 0.333333 | 0.866667 | 0 | 0.133333 | 0 | bolaoszuiga2026, shehabi2024 | guidi2026, morrison2025 |
| q150 | yes | 0.4 / 1 / 0.571429 | 0.914286 | 0 | 0.085714 | 0 | — | chen2025grid, hybridcluster2024, li2025b |
| q156 | yes | 0.5 / 0.5 / 0.5 | 0.9 | 0 | 0.1 | 0 | strubell2019 | dodge2022 |
| q171 | yes | 0.5 / 1 / 0.666667 | 0.933333 | 0 | 0.066667 | 0 | — | glc2025 |
| q190 | yes | 0.5 / 0.5 / 0.5 | 0.9 | 0 | 0.1 | 0 | luccioni2024 | morrison2025 |
| q252 | yes | 0.5 / 1 / 0.666667 | 0.933333 | 0 | 0.066667 | 0 | — | morrison2025 |

## Evidence, mechanism and recoverability

Rank is the first occurrence among distinct source tags in the exact frozen CP context, not the rank of a supporting passage. Presence of a tag, including a bibliography entry, does not prove passage support.

| Q | Class | Evidence and source visibility | Primary mechanism and potential |
|---|---|---|---|
| q009 | gold ambiguous | Gold `patterson2021` absent; `jegham2025` rank 8 contains both 1,287 MWh and the 35,000-household/377,685 MWh benchmark. E5’s chen/wpf inputs also support a different estimate. | Competing household benchmarks; question does not uniquely name a study. Source-supported B2 candidates exist but no reliable gold-independent choice is established. |
| q025 | citation-only fix within present docs | `luccioni2025a` rank 1 directly supports 30% of corporate PPAs. `wu2021b` discusses renewable-energy capacity, a related but different measure. | Extraneous citation against gold; primary evidence is present. Citation-only opportunity subject to claim-support review. |
| q029 | gold ambiguous | `amazon2023` rank 2 and `li2025b` rank 9 contain 0.18 and the Li water-intensity estimates; selected `talukder2026` gives 1.8 with an excluding-hydro qualifier. | Competing numerators and scopes; 17.22/17.44 candidates exist but no question-established unique study or safe selection policy. |
| q052 | gold ambiguous | `luccioni2024` rank 1 supplies prose range endpoint 2.9 and Table 2 mean 2.907. Both are visible. | Reported range endpoint versus source-table mean/precision, not missing citation or invented number; no verified general precision policy. |
| q086 | citation-only fix within present docs | Gold `shehabi2024` rank 3 and `wpf2026` rank 10 are present. Their examples/range do not by themselves verify the claim about “most” facilities. | Gold-reference mismatch, with unresolved claim support; no citation-only semantic fix assumed. |
| q138 | gold doc absent from context | Gold `li2025b` rank 2 and `shehabi2024` rank 8 are visible; `bolaoszuiga2026` is absent. Generation/cooling pathways are present but “mostly” is not independently quantified. | Missing gold source plus extra references; source scope and degree remain unverified. |
| q150 | citation-only fix within present docs | `jegham2025` rank 1 gives projected energy and `patterson2021` rank 13 gives GPT-3 training energy; both required numeric roles are present. | Extra references against gold; both gold source operands are present. A citation-only change is a bounded opportunity, not an automatic deletion rule. |
| q156 | citation-only fix within present docs | `patterson2021` rank 1 contains 1.58, 1.59 and 1.10; `strubell2019` rank 32 is a bibliography entry, not its supporting passage. | Gold-ID presence is misleading. Selected 1.59 concerns a different time/scope from the specified 1.58; score accepts 1.45 but semantic support is qualified. |
| q171 | citation-only fix within present docs | `agl2025` rank 1 directly gives the capacity-based registration threshold; extra `glc2025` discusses a 30-day reporting measure. | Extra citation against gold and potentially different regulatory trigger; direct threshold support present. |
| q190 | gold doc absent from context | `zschache2025` rank 20 supports CodeCarbon inference measurement; gold `luccioni2024` is absent. `morrison2025` is a second study that also mentions CodeCarbon. | Missing gold reference and possible useful corroborating secondary source; no source-grounded reason to delete it has been established. |
| q252 | citation-only fix within present docs | `gao2025` rank 4 gives one expert’s four-year estimate; `morrison2025` gives a separate four-year assumption. Neither alone establishes a 2024 population average. | Extra citation against gold, but the question’s population and year generalization is not established; deletion not counted as safe. |

## Five saved responses, separate from selected E5

The samples include historical reuse; 38 of 295 reused responses lack provider response IDs, so independence and serving comparability are not guaranteed. Counts below are outcomes, not a deployable oracle.

| Q | Selected E5 answer / score | Five answers in stored order | Five official scores |
|---|---|---|---|
| q009 | `[117,129]` / 0.050000 | `[117,129]`, `123`, `123.5`, `123`, `[117,129]` | 0.050, 0.050, 0.050, 0.050, 0.050 |
| q025 | `30` / 0.933333 | `30`, `30`, `30`, `30`, `30` | 0.933, 0.933, 1.000, 1.000, 0.933 |
| q029 | `10` / 0.150000 | `10`, `10`, `10`, `10`, `10` | 0.150, 0.150, 0.150, 0.150, 0.150 |
| q052 | `2.907` / 0.250000 | `2.907`, `2.907`, `2.9`, `2.907`, `2.9` | 0.250, 0.250, 1.000, 0.250, 1.000 |
| q086 | `0` / 0.800000 | `0`, `0`, `0`, `0`, `0` | 0.800, 0.800, 0.800, 0.800, 0.800 |
| q138 | `electricity generation` / 0.866667 | `electricity generation`, `electricity generation`, `electricity`, `electricity generation`, `electricity generation` | 0.867, 0.867, 0.117, 0.867, 0.867 |
| q150 | `[304,360]` / 0.914286 | `[304,360]`, `[304,360]`, `[304,360]`, `[304,360]`, `[304,360]` | 0.914, 0.900, 0.900, 0.900, 0.900 |
| q156 | `1.45` / 0.900000 | `1.45`, `1.45`, `1.44`, `1.44`, `1.45` | 0.900, 0.900, 0.933, 0.933, 0.900 |
| q171 | `100000` / 0.933333 | `100000`, `100000`, `100000`, `100000`, `100000` | 0.933, 0.933, 0.933, 0.933, 0.933 |
| q190 | `CodeCarbon` / 0.900000 | `CodeCarbon`, `CodeCarbon`, `CodeCarbon`, `CodeCarbon`, `CodeCarbon` | 0.900, 0.900, 0.933, 0.880, 0.900 |
| q252 | `4` / 0.933333 | `is_blank`, `4`, `4`, `4`, `is_blank` | 0.050, 0.933, 0.933, 0.933, 0.050 |

## q052 and q183: precision and source geometry

Both questions use `luccioni2024` and the same task quantity. Original-PDF geometry previously verified Table 2’s image-generation **mean 2.907 kWh**, standard deviation 3.31; the prose reports **0.06–2.9 kWh** as a rounded range across multimodal tasks. These are reported forms, not an independently computed 2.907. q052 gold cites the prose range endpoint; q183 gold cites the table mean. q052 asks for “the very top of the range,” but also calls it an average; q183 asks for the average without specifying source precision. The 0.007 difference exceeds Score.py tolerance.

q052 selected 2.907 (0.25); its five samples were 2.907, 2.907, 2.9, 2.907, 2.9. q183 selected 2.907 (1.00); its samples were 2.907, 2.907, 2.907, 2.9, 2.9. A QID-agnostic *candidate* rule can distinguish “reported range endpoint” from “mean” and would separate these two wordings, but q052 also asks for an average and the two published numbers describe the same task mean at different precision. No broadly validated rule establishes which printed precision a similarly worded question requires or protects all numeric controls. Treat general precision recovery as **unproven / non-recoverable by a demonstrated general rule**; no global rounding.

## Category contribution and ceilings

Ceilings are sums of per-question score opportunities, then divided by 59. “Evidence-backed conditional ceiling” counts only q025, q150 and q171 where the required gold passages are visibly direct and the extra references can be investigated; it is an optimistic upper bound for this small identified subset, not a measured performance prediction or proof of safe automatic deletion. Other unverified cases are excluded from this conservative figure, not declared physically impossible. Ambiguous gold/source choices are excluded unless a gold-independent adjudication and zero-regression method are established. No selector has been validated.

| Primary class | Questions | Theoretical point gain / mean gain | Evidence-backed conditional point gain / mean gain |
|---|---|---:|---:|
| Gold ambiguous | q009, q029, q052 | 2.55 / 0.043220 | 0 / 0 |
| Citation-only, gold IDs present | q025, q086, q150, q156, q171, q252 | 0.585714 / 0.009927 | 0.219048 / 0.003713 |
| At least one gold doc absent | q138, q190 | 0.233333 / 0.003955 | 0 / 0 |
| Answer change required (secondary flag) | q009, q029, q052 | 2.25 / 0.038136 | 0 / 0; overlaps gold-ambiguous row |

The three answer-failure rows have an answer-change flag even though the predeclared precedence assigns them to `gold ambiguous`. q009 also has an absent gold document, and q156 has a present bibliography tag but not the supporting primary passage. Potential categories and experiments overlap: do not add their bounds together. The present conditional citation subset would reach only about 0.946610 if every identified gain were realized without regressions. Reaching 0.96 needs **1.009048 aggregate question-points**, about 0.017103 mean improvement, so that subset alone cannot reach it.

## Smallest proposed experiments — exposed development only

All three proposed next steps have **$0 paid API cost**, so max-gain-per-paid-dollar is tied/undefined; ordering below breaks the tie by theoretical maximum. They require human review time, which is not priced here. None is implementation or promotion approval.

1. **Independent blinded source/scope adjudication, q009 and q029.** Review the already available competing passages without gold or source-priority labels, then independently annotate whether the question selects a unique interpretation. Theoretical maximum is 1.80 aggregate points / **0.030508 mean**; q009’s missing gold reference limits an answer-and-citation-only change using present gold docs to 0.883333 aggregate for q009. Realistic automated gain is unestablished. Require zero correct-to-wrong transitions, no citation/NA regression on all 59 exposed cases, and preserve q004. No further B2/P3 or candidate selector is implemented. Cost: offline, $0 API.
2. **Precision adjudication, q052/q183 plus all existing numeric controls.** Independently label question-requested statistic, source form and precision without using the expected value as the instruction. q052’s maximum is 0.75 / **0.012712 mean**; currently justified general-rule gain is 0. Require q183 and all previously correct numeric answers—including q004—to remain correct, with no citation or NA regressions. Cost: offline, $0 API.
3. **Passage-supported citation review/replay, q025/q150/q171; q086/q138/q156/q190/q252 as stress cases.** Preserve answers and inspect whether each retained reference supports an asserted claim or operand, using existing passage audits rather than a new selector. The three direct-passage opportunities total 0.219048 / **0.003713 mean**; expanding to all citation-class rows is an oracle bound, not an evidence-backed achievable number. Require no correct-to-wrong answer transitions, no loss of semantically necessary support or aggregate citation recall, no NA regressions, and no per-control official regression. Cost: offline, $0 API.

No recommendation to implement a question-specific rule, global rounding, forced citation selection, new architecture, or another P3 variant follows from these bounds. q057 liability remains untouched; no reserved-question content or Stage 19 was accessed.
