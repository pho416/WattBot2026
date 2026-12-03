# Frozen salience matched screening — exposed development

Fresh native M1 only, not an Adaptive E5 evaluation. Original Score.py answer/NA scoring and document citation F1, equal weight per question and three logical observations per arm. q112's identical A/B body was sampled once per round and shared; it cannot measure an ordering effect.

| QID | Original accuracy; P / R / F1; official | Salience accuracy; P / R / F1; official | Answer flips + / − / tied | Official score wins / losses / ties |
|---|---|---|---|---|
| q004 | 3/3; 1.000 / 1.000 / 1.000; 1.000 | 2/3; 1.000 / 1.000 / 1.000; 0.750 | 0 / 1 / 2 | 0 / 1 / 2 |
| q009 | 0/3; 0.000 / 0.000 / 0.000; 0.050 | 0/3; 0.000 / 0.000 / 0.000; 0.050 | 0 / 0 / 3 | 0 / 0 / 3 |
| q025 | 3/3; 0.833 / 1.000 / 0.889; 0.978 | 3/3; 0.833 / 1.000 / 0.889; 0.978 | 0 / 0 / 3 | 0 / 0 / 3 |
| q029 | 0/3; 0.500 / 0.500 / 0.500; 0.150 | 0/3; 0.500 / 0.500 / 0.500; 0.150 | 0 / 0 / 3 | 0 / 0 / 3 |
| q052 | 3/3; 1.000 / 1.000 / 1.000; 1.000 | 3/3; 1.000 / 1.000 / 1.000; 1.000 | 0 / 0 / 3 | 0 / 0 / 3 |
| q061 | 3/3; 1.000 / 1.000 / 1.000; 1.000 | 3/3; 1.000 / 1.000 / 1.000; 1.000 | 0 / 0 / 3 | 0 / 0 / 3 |
| q104 | 3/3; 1.000 / 1.000 / 1.000; 1.000 | 3/3; 1.000 / 1.000 / 1.000; 1.000 | 0 / 0 / 3 | 0 / 0 / 3 |
| q112 (shared) | 3/3; 1.000 / 1.000 / 1.000; 1.000 | 3/3; 1.000 / 1.000 / 1.000; 1.000 | 0 / 0 / 3 | 0 / 0 / 3 |
| q150 | 3/3; 0.378 / 0.833 / 0.514; 0.903 | 3/3; 0.500 / 0.500 / 0.500; 0.900 | 0 / 0 / 3 | 1 / 2 / 0 |
| q183 | 3/3; 1.000 / 1.000 / 1.000; 1.000 | 3/3; 1.000 / 1.000 / 1.000; 1.000 | 0 / 0 / 3 | 0 / 0 / 3 |

## Changed-body questions

Questions: 9. Accuracy A→B: 0.7778→0.7407; citation precision 0.7457→0.7593, recall 0.8148→0.7778, F1 0.7670→0.7654; official score 0.7867→0.7586. False abstentions 0→0. Answer flips +/−/tie: 0/1/26; score wins/losses/ties: 1/3/23.

## Identical-body control

Questions: 1. Accuracy A→B: 1.0000→1.0000; citation precision 1.0000→1.0000, recall 1.0000→1.0000, F1 1.0000→1.0000; official score 1.0000→1.0000. False abstentions 0→0. Answer flips +/−/tie: 0/0/3; score wins/losses/ties: 0/0/3.

## Gate assessment

- FAIL: positive_official_score_delta.
- FAIL: zero_negative_answer_flips_on_historically_successful_controls.
- PASS: no_severe_question_mean_regression_using_historical_minus_0_5_threshold.
- PASS: no_false_abstention_increase.
- PASS: genuine_na_correct.
- FAIL: no_decrease_citation_recall.
- PASS: integrity.
- PASS: complete_57_calls.

Recommendation: **REJECT (failed screening gates)**. Previously successful changed controls: q004, q025, q061, q104, q150, q183; negative answer flips on those controls: [('q004', 1)]. Severe question-level mean regressions (historical <= -0.5 score threshold): []; individual paired score losses <= -0.5: [('q004', 1, -0.75)]. The new gate file did not separately specify a severity threshold; this uses the documented previous screening threshold rather than inventing one after results. q004's historical regression remains unwaived.

q029 A: r1=10 refs=['talukder2026', 'amazon2023'] score=0.150; r2=10 refs=['talukder2026', 'amazon2023'] score=0.150; r3=10 refs=['talukder2026', 'amazon2023'] score=0.150.
q029 B: r1=10 refs=['talukder2026', 'amazon2023'] score=0.150; r2=10 refs=['talukder2026', 'amazon2023'] score=0.150; r3=10 refs=['talukder2026', 'amazon2023'] score=0.150.

The salience candidate preserved the q029 Li table block at position 99 and the marked recovery blocks at positions 101–103, plus the principal Li and AWS passages at their original block positions. Other ordinary blocks moved inside their allowed regions. Thus any observed q029 answer difference cannot be attributed to moving that protected table or recovery material; neither it nor a null result isolates which other positional change mattered. Gold-reference precision is distinct from scientific source support, especially for q029's hydro/scope alternatives and q052/q183's reported precision. In q029 all six answers used the Talukder 1.8 L/kWh figure divided by Amazon's 0.18; the Talukder passage qualifies its estimate as excluding hydroelectricity, a qualification omitted in some explanations. The original question does not explicitly settle that scope. q004 B replicate 1 independently divided 11,390 by 284 and output 40.1, whereas the source describes the comparison as over 40x; the scorer marks 40.1 wrong.

For q150, scorer citation recall fell because B omitted gold `patterson2021`. The supplied `jegham2025` passage states both the 391,509–463,269 MWh range and the 1,287 MWh GPT-3 figure, while `hybridcluster2024` also states the latter. Thus the reference mismatch does not alone establish missing scientific support for the two operands; it remains an official recall regression.

- q004: A values 40, 40, 40; B values 40.1, 40, 40.
- q009: A values 123, [117,129], 123.5; B values 123.5, [117,129], 123.5.
- q025: A values 30, 30, 30; B values 30, 30, 30.
- q029: A values 10, 10, 10; B values 10, 10, 10.
- q052: A values 2.9, 2.9, 2.9; B values 2.9, 2.9, 2.9.
- q061: A values is_blank, is_blank, is_blank; B values is_blank, is_blank, is_blank.
- q104: A values 1.33, 1.33, 1.33; B values 1.33, 1.33, 1.33.
- q112: A values is_blank, is_blank, is_blank; B values is_blank, is_blank, is_blank.
- q150: A values [304,360], [304,360], [304,360]; B values [304,360], [304,360], [304,360].
- q183: A values 2.907, 2.907, 2.907; B values 2.907, 2.907, 2.907.

Physical API calls: **57**; paid cost **$0.046687296**; cumulative committed **$0.254011996** / $0.350, including q057's unresolved $0.008842312 once. No retries. Provider route `wafer/us`, fallback disabled, verified ceiling $0.036/M input and $0.50/M output. No zero-touch or Stage 19; CP + E5 frozen.

Artifacts SHA-256:

- `MATCHED_EXECUTION_LEDGER.json`: `6ece7c7882595684e2136b25abeec2e8d2d6e467af5751bc59edaaeab33b8cf1`
- `MATCHED_RESULTS_SCORED.json`: `eb5c1c6bc862c252cfb6b6fb7f838908422ffef2cc6f4d2033f6a690c10fc596`
- `MATCHED_REQUESTS_10Q.jsonl.gz`: `3f0631d1a4bc63a3683a0238b20b4a23af54d9b2ae6071fb31bdd926bc1e255c`
- `MATCHED_SCHEDULE.json`: `818e25fe0b6b3d16d293bae1b3288b385d058e7df8b5e27695b2524a60e35fab`
