# V2-F Reduce-only replay

**Verdict: STOP_V2F.** The seven-call replay retains the q029 miss, falsely abstains on q252, and regresses q183. Those three misses occurred despite the relevant cards and source evidence being present in the filtered requests. q009 also misses the official answer and citations; its gold Patterson source was already absent from Original CP. These observations do not establish that an augmented-context replay would correct the failures.

Exactly seven sequential V2-F Reduce calls were made in the authorized order; no Map, V2-A, retry, E5 continuation or local inference calls were made. Before dispatch, all seven bodies were regenerated from the saved raw maps and verified identical to the requests, with READY status and frozen provider settings. The pinned endpoint was verified before calls. Every call finished `stop` and settled under the reservation. The unchanged frozen parser and official scoring/grounding workflow evaluated each response.

| QID | New V2-F answer | Score | Citation P/R/F1 | Finish | Blank | Historical E5 answer / score / P/R/F1 | Step 2 answer / score / P/R/F1 |
|---|---|---:|---|---|---|---|---|
| q029 | 10 | 0.150 | 0.500/0.500/0.500 | stop | False | 10 / 0.150 / 0.500/0.500/0.500 | 10 / 0.150 / 0.500/0.500/0.500 |
| q252 | is_blank | 0.050 | 0.000/0.000/0.000 | stop | True | 4 / 0.933 / 0.500/1.000/0.667 | 4 / 0.933 / 0.500/1.000/0.667 |
| q025 | 30 | 1.000 | 1.000/1.000/1.000 | stop | False | 30 / 0.933 / 0.500/1.000/0.667 | 30 / 1.000 / 1.000/1.000/1.000 |
| q052 | 2.9 | 1.000 | 1.000/1.000/1.000 | stop | False | 2.907 / 0.250 / 1.000/1.000/1.000 | 2.9 / 1.000 / 1.000/1.000/1.000 |
| q183 | 2.9 | 0.250 | 1.000/1.000/1.000 | stop | False | 2.907 / 1.000 / 1.000/1.000/1.000 | 2.907 / 1.000 / 1.000/1.000/1.000 |
| q009 | 123.5 | 0.050 | 0.000/0.000/0.000 | stop | False | [117,129] / 0.050 / 0.000/0.000/0.000 | [117,129] / 0.050 / 0.000/0.000/0.000 |
| q061 | is_blank | 1.000 | 1.000/1.000/1.000 | stop | True | is_blank / 1.000 / 1.000/1.000/1.000 | is_blank / 1.000 / 1.000/1.000/1.000 |

Historical E5 and Step 2 are saved historical controls, not matched-budget contemporaneous samples. The JSON includes raw responses, grounded parsed outputs, exact scores and citations, and grounding receipts.

## Question-level diagnosis

- **q029 — Reduce selection/reasoning and citation error.** The filtered request contains Li’s 3.1 and Amazon’s 0.18, but the response selected Talukder’s hydro-excluding 1.8 and answered 10 with Talukder/Amazon, not approximately 17.2 with Li/Amazon. No missing-context loss is demonstrated for the relevant operands.
- **q252 — Reduce answer selection / false abstention.** Gao’s direct 4-year GPU evidence and Shehabi’s distinct server assumption were present. The response explicitly acknowledged the 4-year expert claim but abstained because it considered the 2024 average unsupported. The official target is 4; no filtering loss of the direct evidence is demonstrated.
- **q025 — preserved.** Answer 30, citing only Luccioni; official score and citation F1 are 1.000.
- **q052 and q183 — Reduce precision/selection error on q183.** q052 correctly returned 2.9. On q183, the response explicitly recognized Table 2’s 2.907 but returned 2.9; both values were present in the filtered request, so the requested split was not preserved.
- **q009 — Reduce operand selection and citation error, with an upstream source-availability limitation.** The response divided 1.29 GWh by an annual household estimate inferred from Shehabi and returned 123.5, citing Chen and Shehabi; the official target range is [116.9, 121.7] and gold citations are Patterson and Jegham. The filtered request contained Jegham, including the household comparison and 1,287 MWh, but the response did not use or cite it. Patterson was absent even from the saved Original CP request, so its absence cannot be attributed to this filter or assumed recoverable by V2-A.
- **q061 — preserved.** The response returned `is_blank`, correctly distinguishing general data-center PUE estimates from the requested global 2023 AI-dedicated figure despite 23 recovered cards.

## Budget and execution

Starting committed: **$0.528327436**; settled replay: **$0.004763148**; cumulative committed: **$0.533090584**; cap: **$0.580**; remaining: **$0.046909416**. q057 is counted once in starting spend. There are no uncertain reservations.

| Order | QID | Settled cost | Committed after |
|---:|---|---:|---:|
| 1 | q029 | $0.000737704 | $0.529065140 |
| 2 | q252 | $0.00038582 | $0.529450960 |
| 3 | q025 | $0.0004261 | $0.529877060 |
| 4 | q052 | $0.00072364 | $0.530600700 |
| 5 | q183 | $0.000511308 | $0.531112008 |
| 6 | q009 | $0.001158744 | $0.532270752 |
| 7 | q061 | $0.000819832 | $0.533090584 |

The guard required committed spend plus $0.041844736 to remain at or below $0.580 before each call. Full request bodies, raw provider responses, usage, finish reasons, parsed outputs, and settlement records are in `EXECUTION_LEDGER.json`.
