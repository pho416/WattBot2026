# Native SuRe (ICLR 2024) on saved WattBot contexts (2026-12-04)

- **Code:** official `bbuing9/ICLR24_SuRe` @6320590 (`references/upstream/sure_iclr24`). The `functions` package is imported unchanged: candidate generation, conditional summarization, True/False verification, order-swapped pairwise ranking, and `get_final_pred_sure`.
- **The local `sure_rag` clone is a different project** (SURE-RAG, a sufficiency verifier). The ICLR'24 SuRe was never cloned before this run.
- **Backend:** production M1 model (deepseek-v4.1-flash, wafer/us, reasoning effort medium).
- **Context:** the saved production context, all passages, `n_articles` = passage count.

## Adaptations
- **Transport only:**
  - Each prompt is sent as the single *user* message.
  - Reason: SuRe sends a system-only message. On this backend that puts the reasoning into `content` and breaks SuRe's parsers (`smoke_v0_system_role/`).
- **Unit hint:** " (answer unit: U)" is appended to the question when a measurement unit applies.
- **Answer mapping:** one fixed rule maps SuRe's ≤3-word answers to `answer_value` (`eval.py`).
- **Not changed:** none of SuRe's prompts or selection logic.

## Cohort
20 exposed questions (`COHORT.json`):
- the 7 historical wrong answers;
- 4 measurement-binding diagnosis questions that were historically right;
- 9 controls chosen deterministically.

## Results (value accuracy)
| Group | n | Historical final | SuRe candidate oracle | SuRe final |
|---|---|---|---|---|
| Historical failures | 7 | 0 | 5 | 2 (q011, q441) |
| Binding diagnosis (historically right) | 4 | 4 | 3 | 1 |
| Numeric controls | 5 | 5 | 4 | 4 |
| Categorical controls | 4 | 4 | 2 | 1 |
| **All** | 20 | **13** | 14 | **8** |

- **Official-score projection** (historical citations kept): historical 0.7175, SuRe 0.5300.
- **Net effect:** 2 fixes (q011, q441), 7 regressions (q052, q425, q151, q215, q293, q029, q191).

## Generation or selection?
- **Generation is adequate on the failures.** For 5 of the 7 historical errors, a correct candidate is among SuRe's two (q011, q045, q103, q291, q441).
- **SuRe's generation format breaks WattBot answers in 6 cases:**
  - multi-value answers are split across the two "candidates" (q215, q432);
  - the 3-word limit shortens names and terms (q191: "Edward Markey" vs "Edward J. Markey");
  - "True" vs gold 1 (q151);
  - wrong binding with no right candidate (q029, q281).
- **Selection is the failure:**
  - Verification answered True for both candidates in 17 of 20 questions, so it does not discriminate.
  - The decision falls to the "more relevant and informative" pairwise ranking.
  - Where exactly one candidate was right, ranking chose it 2 times in 8. That is below chance.
  - It favours the more detailed or broader candidate: 2.907 over 2.9, "Alphabet chairman" over "John Hennessy", "1,825" over 365, "scaling back".
  - A tie falls back to candidate 1.

## Information preservation (40 conditional summaries)
| Kept in the summary | Count |
|---|---|
| Candidate's exact value | 33/40 |
| Unit | 39/40 |
| Any `ref_id` | **1/40** |

SuRe's summaries are free text written to support the prediction. They drop provenance, and in 7 cases they paraphrase or round the value.

## Conclusion
- Native SuRe is worse than the historical final: 8 vs 13 of 20.
- Its candidates do contain the right answer for 5 of 7 errors. The answer-selection failure is real, but SuRe's selector (summary informativeness ranking) does not fix it.
- No candidate produced. 0.904 is unchanged.

## Budget
- Committed USD 0.087616 (`SHARED_CAP.json`, cap 0.15). This includes conservative charges of 0.016 for two failed smoke-test calls.
- Provider-reported cost: 0.071551 over 145 calls.

## TAGOP and FinQA (source inspection)
- **Mechanisms:**
  - TAGOP: a supervised RoBERTa tagger, an operator classifier (SPAN-TEXT/TABLE, MULTI_SPAN, COUNT, SUM, DIFF, DIVIDE, AVERAGE, CHANGE_RATIO, TIMES) and a scale classifier (none, thousand, million, billion, percent).
  - FinQA: a BERT fact retriever plus a generated DSL program, executed symbolically.
- **No native run is possible:** both need training on their own datasets, and they have no LLM form.
- **Transferable idea:** predict the answer *type* explicitly (single span / multi-span / range / arithmetic) and execute arithmetic deterministically.
- **Fit with the observed errors:**
  - multi-span form: q432, q215 under SuRe;
  - range vs scalar: q045;
  - span length: q291, q441.
