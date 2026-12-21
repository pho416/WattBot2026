# Broad contextualized group-promotion diagnostic

**Decision: HOLD; no promotion.** Native outcomes suggest whole-block promotion B has recoveries on this exposed cohort, but contextualized C loses q009 correctness relative to B and adds an extra citation in the separate q025 competitor stress case. The seed roles were selected with gold-assisted development annotations and are not a deployable gold-free policy. Five questions and three fresh observations per promoted body cannot establish generalization. The historical A controls were not contemporaneously matched. All historical failed gates remain failed.

## Prior q029 diagnostic — preserved, incomplete

Before this evaluation six of eight authorized L/LW/LD/LDW calls completed, costing **$0.008378108**. Chronological responses were L: 17.46; LW: 17.46; LD: 17.46, 17.46; LDW: 17.46, 17.46. Each was scorer-correct with official score 1.0 and citation precision/recall/F1 1/1/1, citing `li2025b` and `amazon2023`. The supplied explanations bind Li's 3.142 L/kWh off-site EWIF to AWS 0.18 L/kWh on-site WUE; they do not show whether the moved hydro qualifier influenced selection or how competing evidence was weighed. LD and LDW have two samples; L and LW have one, so the planned two-round factorial effects are **incomplete**. The first complete round has zero observed factor contrasts, with one response per arm. No continuation was dispatched. See [all six scored records](../q029_contextualized_native_20261130/PARTIAL_NATIVE_RESULTS.json).

## Collection and accounting

All **30/30** authorized broad calls completed in the frozen three cohort-wide rounds, each with a provider response ID and `stop`. No retries, budget interruption, extra continuation calls or uncertain requests occurred. The broad calls cost **$0.026648848**; committed expenditure is **$0.334843600** against the experiment-only **$0.400** cap, leaving **$0.065156400**. This includes the historical q057 $0.008842312 liability exactly once. Each call was sequentially reserved at $0.041844736 and settled before the next; provider route/prices were checked at dispatch. Ledger: [BROAD_EXECUTION_LEDGER.json](BROAD_EXECUTION_LEDGER.json).

Five questions were eligible: q029, q004, q025, q052 and q009. q176 remained ineligible. The primary summary uses one pre-existing S1 seed set per question; q025 S2 and q052 S2 are reported separately to avoid double counting. Fifteen distinct complete request bodies represent 21 logical A/B/C instances. A reuses the frozen five-response historical stability stream per question, with its first three native observations; B/C are fresh and interleaved with each other, **not** freshly matched to historical A. The q025 S1 A/B/C bodies are identical and share the same historical observations. q052 S2 B/C are both the S1 C body and share its fresh responses. Shared observations are not independent. The 25 historical records include five without provider IDs, one within the selected first-three native controls; response independence and backend revision are not fully established.

## Native primary results

Each mean weights the five S1 questions equally after averaging each question's first three observations. Citation statistics are official document-reference matches, not independent judgments of scientific support. The best-of-three oracle is gold-assisted, uses intact responses, and is not deployable. Consistency is the largest exact-value count divided by three, averaged over questions.

| Arm | Official score | Answer accuracy | Citation precision / recall / F1 | Answerability | False abstentions | Exact consistency | Best-of-three oracle |
|---|---:|---:|---|---:|---:|---:|---:|
| A historical original | .531111 | .466667 | .633333 / .700000 / .655556 | 1.000 | 0 | .800000 | .640000 |
| B whole-block | .915333 | .933333 | .822222 / .866667 / .826667 | 1.000 | 0 | .933333 | .986667 |
| C contextualized group | .801111 | .800000 | .733333 / .800000 / .755556 | 1.000 | 0 | .866667 | .810000 |

| Comparison | Official | Answer accuracy | Citation F1 | Interpretation |
|---|---:|---:|---:|---|
| B − A | +.384222 | +.466667 | +.171111 | Historical-control difference, not a freshly paired A/B effect |
| C − B | −.114222 | −.133333 | −.071111 | Fresh B/C rounds; q009 drives the aggregate difference |
| C − A | +.270000 | +.333333 | +.100000 | Historical-control difference, not a freshly paired A/C effect |

| Q / primary S1 | A answers; accuracy / score | B answers; accuracy / score | C answers; accuracy / score | Best-of-three oracle A / B / C |
|---|---|---|---|---|
| q029 | 10, 10, 10; 0/3 / .150 | 17.2, 17.2, 17.2; 3/3 / 1.000 | 17.2, 17.5, 17.2; 3/3 / 1.000 | .150 / 1 / 1 |
| q004 | 40, 40, 40; 3/3 / 1 | 40, 40, 40; 3/3 / 1 | 40, 40, 40; 3/3 / 1 | 1 / 1 / 1 |
| q025 | 30, 30, 30; 3/3 / .955556 | identical A body and responses | identical A body and responses | 1 / 1 / 1, one shared stream |
| q052 | 2.907, 2.907, 2.9; 1/3 / .500 | 2.9, 2.9, 2.9; 3/3 / 1 | 2.9, 2.9, 2.9; 3/3 / 1 | 1 / 1 / 1 |
| q009 | [117,129], 123, 123.5; 0/3 / .050 | 123, 119.3, 119.3; 2/3 / .621111 | [117,129], 123.5, [117,129]; 0/3 / .050 | .050 / .933333 / .050 |

Against the historical A distribution, B shows scorer-answer recovery on q029, q052 and q009; C shows recovery on q029 and q052, while q009 remains scorer-rejected. q004 and q025 answers were correct in the historical native sample and remain correct; q025 S1 is byte-identical A, so it is not an intervention control. There is no primary S1 question with a previously all-correct historical A answer degraded by B or C. This statement does not waive q004's earlier documented regression. Exact numerical answer variation is visible in q029 C (17.2/17.5): both are scorer-accepted forms derived from reported 3.1 or 3.142, but they fail exact consensus. q052's 2.9 versus 2.907 reflects the existing endpoint/table-mean precision ambiguity; scorer rejection is not proof the source-reported alternative is scientifically invalid.

In the fresh B/C matched rounds, q009 has **two negative answer transitions** from B-correct to C-scorer-rejected (rounds 2 and 3), zero positive transitions; the other primary questions have no answer transitions. Pairing A's old samples by replicate number with fresh outputs would be artificial, so historical A→B/C changes above are question-distribution comparisons, not matched flips. No false abstentions were observed.

## Citation and stress controls

Primary q009 B citation P/R/F1 is .444444/.333333/.355556, versus C 0/0/0. B's scorer-correct answers use Jegham for the training and household operands; C uses Chen/WPF or Chen/Shehabi. The alternative household benchmarks are source-grounded interpretations with differing scope; a gold-reference mismatch alone is not proof of unsupported reasoning. The saved [q009 evidence audit](../factorial_evidence_selection_audit_20261130/EVIDENCE_GROUNDED_SELECTION_REPORT.md) describes the ambiguity.

The separate q025 **S2** stress case intentionally promotes the Wu competitor: A/B/C all answer 30 correctly. Native score is .955556/1.000/.933333 and citation F1 .777778/1.000/.666667. Fresh C−B therefore regresses citation F1 by **.333333** and official score by **.066667**: B cites Luccioni alone in all three samples, while C adds Wu in all three. Prior [source authentication](../e5_answer_conditioned_citation_audit_20261128/TARGETED_PASSAGE_AUTHENTICATION.json) shows Luccioni directly states the corporate PPA share; Wu discusses renewable-energy capacity, a related but different measure. The additional citation is an official mismatch and scope mismatch for this direct claim, not proof every statement in Wu is scientifically false. The stress case is gold-informed, not a deployable source-exclusion rule.

q052 S2 B and C are exactly the same body as S1 C; both reproduce the same three observations and must not be counted twice. Complete per-response answers, references, explanations, scores and per-seed deltas are in [BROAD_EVALUATION_RESULTS.json](BROAD_EVALUATION_RESULTS.json).

## Exact Adaptive E5

The unchanged replay has completed **12 of 15 distinct streams** using available chronological observations; three are unfinished after the authorized three samples:

- q029 S1 C: 17.2, 17.5, 17.2 — two exact votes for 17.2, no decision at k=3.
- q009 S1 B: 123, 119.3, 119.3 — two votes for 119.3, no decision at k=3.
- q009 S1 C: [117,129], 123.5, [117,129] — two votes for the range, no decision at k=3.

No fallback or future candidate was fabricated. The **12 completed unique streams** are the five historical A bodies; q029 S1 B; q004 S1 B and C; q025 S2 B and C; and q052 S1 B and C. The q025 S1 logical arms share its historical A body, while q052 S2 B/C share the q052 S1 C body. Completed outcomes and prefix oracles are recorded per unique body. For example q029 B stops at k=3 with 17.2 and q052 B/C stop at k=3 with 2.9. Because required B/C streams remain unfinished, **there is no complete cohort-level E5 comparison**. No additional calls beyond the authorized 30 were made.

## Recommended next step

If separately authorized, complete only the three unfinished E5 streams under the unchanged chronological three-vote/max-five rule, at most six additional calls, with the remaining capped budget and no selective continuation based on correctness. Then report the full fixed-cohort E5 comparison; this still would not turn gold-assisted seeds into a deployable policy or waive historical regression gates. No further experiment is initiated here. q004's unwaived regression and q150's fail-closed status remain unchanged.
