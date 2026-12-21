# Failure analysis: native A vs BD_C2 on previously failed questions

Run `a_vs_bd_c2_2aeaacdc_916e0bcb`. Both arms share, per question: the original question, the same genuine planner queries, the model (`deepseek/deepseek-v4.1-flash-1017` via Wafer, served model verified on every response), temperature 0, reasoning off, 4,096 max output tokens, the Stage 9 answer contract, citation normalization and serializer. Proof head is off. Only the evidence context differs:

- **A:** Stage 8F `A_native` canonical Kohaku dense context.
- **BD_C2:** Stage 8F `D_P` (bounded BM25 + source completion, dense baseline preserved) plus Stage 10A C2 spans.

Scored with unchanged `Score.py` (`73f3099a…`). Labels were read only after `PREDICTION_FREEZE.json`.

## Scope and denominators
- **Intended:** 12 primary + 5 optional.
- **Optional inclusion:** decided before any answer call; all 5 were included under the pre-registered rule (genuine planner and valid paired requests).
- **Completed pairs:** 17/17. No primary question was blocked and no request failed.
- **Physical requests:** 40 (6 new genuine planners + 34 answers). q482's two answers were replayed from the run ledger after a checkpoint-directory crash, not re-billed (EXECUTION_AMENDMENT_002).
- **Request identity:** the 11 frozen-planner questions are byte-identical to the independent failure-candidate-comparison build. A additionally equals the archived Option C B physical request on q482, q516, q220 and q565.

## Results (official scorer, same question IDs per arm)

| Cohort | Arm | Official score | Correct / n | Citation F1 | False abstentions | Incorrect nonblank |
|---|---|---|---|---|---|---|
| Primary (12) | A | 0.4625 | 5/12 | 0.500 | 5 | 2 |
| Primary (12) | BD_C2 | **0.6375** | **7/12** | **0.750** | 2 | 3 |
| Optional (5) | A | 0.2800 | 1/5 | 0.400 | 3 | 1 |
| Optional (5) | BD_C2 | **0.6120** | **3/5** | **0.560** | 2 | 0 |
| Combined (17) | A | 0.4088 | 6/17 | 0.471 | 8 | 3 |
| Combined (17) | BD_C2 | **0.6300** | **10/17** | **0.694** | 4 | 3 |

There were no correct abstentions in either arm; no question in the cohort has a blank gold answer.

**Paired outcome (official row score):** BD_C2 wins 5 (q482, q516, q469 primary; q216, q214 optional). A wins 0. Ties 12. **Accuracy:** 4 fixes (q516, q469, q216, q214), 0 regressions.

**Cost and latency:** total $0.035126. Answer cost was $0.01344 for A and $0.02145 for BD_C2. BD_C2 used +17% prompt tokens (733k vs 625k) and +15% completion tokens. Mean latency was 2.08 s for A and 2.16 s for BD_C2.

## Per-question earliest supported failure mechanism

| Q | A → BD_C2 (gold) | C2 inserted | Mechanism / note |
|---|---|---|---|
| q482 | blank → 13.02 (13) | yes (shen2024 p6, "96 H100s") | **C2 recovered the missing operand.** The abstention turned into the correct computation 30,000/96/24 = 13.02 d. It is still scored wrong: 13.02 vs 13 exceeds the ±0.1% tolerance, a rounding/precision mismatch rather than a reasoning error. Row 0.05 → 0.25 (citation credit). |
| q516 | blank → **64** (64) | yes (greenserv2026 p8, "largest (64%)") | **C2 fix.** A's request lacks the Section 6.3 sentence and says "no mention of an energy-aware router"; BD_C2 quotes it. |
| q220 | 8.87 → [4.35,4.52] ([3.21,3.35]) | no | **Missing operand + distractor, unchanged by C2.** Neither request contains amazon2023's 0.18 L/kWh. Both arms combine the shehabi2024 US averages (distractors). The answer difference comes from hybrid retrieval and provider nondeterminism, not C2 (see below). No q220-specific patch was made. |
| q446 | correct → correct | no | Resolved in both (historical 8D failure was context selection). |
| q469 | blank → **0** (0) | no | **Hybrid (D_P) fix.** BD supplies both argerich2026 and wattgpu2026 findings. A abstains for lack of the second study. |
| q565 | blank → blank ([1.85,2.1]) | no | Figure-only value; control. No chart values were injected; both abstain. Earliest failure: figure geometry. |
| q511 | blank → blank (0) | no | Figure-only trend; control. Both abstain. |
| q519 | 0.8 → 0.8 (0.64) | no | **Native reasoning error with evidence present** (coverage 1.0 in both). Both compute the C-4 vs B-4 ratio instead of C-4 vs local A-4. Identical to the archived Stage 9 answers. |
| q289 | correct → correct | no | Resolved in both under the Stage 9 contract. |
| q355 | 0 → 0 (0) | no | **Stage 9 format obeyed by both** (numeric 0/1, not "False"). The old 8D/8F failure was serialization. |
| q393 | 1 → 1 (1) | no | Same as q355: Stage 9 format fixed in both arms. |
| q389 | 280 → 280 (280) | no | **Request build repaired**; both arms correct (see below). |
| q216 | 1 → **0** (0) | no | **Fragile.** Both arms give the same reasoning ("not materially wrong"), but A emits 1 (True), contradicting its own explanation. This is an answer-value/explanation inconsistency, not new evidence. Treat it as a single-run flip. |
| q222 | blank → blank ([24.21,25.2]) | no | Retrieval/table miss: the Gemma2 value from the gao2025 table is not in either request. A lacks the gold document entirely. |
| q085 | 53.625 → 53.6 ([52.5,54.7]) | no | Resolved in both (historical kohaku native also passed). |
| q214 | blank → **20.6** ([20.2,21.1]) | no | **Hybrid fix.** BD carries GPT-3's 552.1 tCO2e beside Llama 3's 11,390 t. A only had the 502 t figure and abstained. BD_C2 adds an extra gao2025 citation (F1 0.8). |
| q578 | blank → blank (1) | no | **False abstention with evidence present** (coverage 1.0 both). The model rejects the two-analysis framing. A reasoning/abstention-threshold problem. |

## Special cases
- **q482 / q516:** recovered evidence converted both abstentions into evidence-grounded answers. q516 is fully correct. q482 is the correct arithmetic but loses the value component on rounding. Both are the Stage 10A design cases, so they are **not independent** evidence.
- **q220:** BD_C2's answer differs from A's, but C2 inserted nothing, so the difference comes from D_P hybrid evidence and/or sampling. The byte-identical requests do not reproduce across runs:
  - A answered 4.52 in Option C and 8.87 now.
  - BD abstained in Option C and now answers [4.35,4.52].

  (`HISTORICAL_IDENTICAL_REQUEST_REPLAYS.json`; the other 6 identical-request replays kept the same answer value.)
- **q565 / q511:** controls behaved as expected. Neither arm can read figure geometry and both abstain.
- **q519 / q289:** q289 is correct in both. q519 is a stable reasoning error, identical in both arms and in history.
- **q355 / q393:** both arms obey the common Stage 9 format. The historical failures were serialization ("False"/"True"), which the contract fixes for both arms equally. This is therefore not an arm difference.
- **q389:**
  - The generic visual-subrow grouping fix let both requests build.
  - Both arms answered 280 correctly with kim2025.
  - The fixed code path feeds only F_P/G_P table relations, so A and D_P content is the ordinary Stage 8F output. The improvement is "buildable at all", not new table evidence in these arms.

## Remaining problems
1. **Missing operand / distractor (q220):** amazon2023's 0.18 L/kWh is not retrieved and C2 does not recover it.
2. **Figure-only values (q565, q511):** no figure evidence in either arm.
3. **Table retrieval miss (q222).**
4. **Reasoning with evidence present:** q519 (wrong ratio) and q578 (false abstention).
5. **Answer-precision mismatch (q482):** 13.02 vs gold 13 under ±0.1%.
6. **Answer/explanation inconsistency on booleans (A on q216).**
7. **Provider nondeterminism at temperature 0** makes single-run paired differences on borderline questions unreliable.

## Historical context (not pooled)
On Option C, BD scored 20/24 (0.8275) and failed q482, q516, q220 and q565. In this run, BD_C2 fixes q516, recovers q482's operand, and still fails q220 and q565. Earlier 8D/8F failures on q355, q393, q446, q289 and q469 used pre-Stage-9 arms. They are not comparable to these paired results beyond showing that the common contract now handles the format cases.
