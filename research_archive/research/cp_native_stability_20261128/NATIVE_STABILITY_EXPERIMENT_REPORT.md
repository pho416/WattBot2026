# Native M1 stability experiment results

All 24 requests completed sequentially under the separate $0.08 cap. Actual settled expenditure was $0.017274508. The historical q057 reservation of $0.008842312 is separate and unchanged. Existing pinned CP bodies, model settings and request SHA-256s were preserved; each response is retained in `NATIVE_STABILITY_NEW_RESPONSES.jsonl` for a possible later Reader–Reasoner pilot. No selection, voting, prompt change or Stage 19 occurred.

The exact-body counts below include the two new requests per question and one or two previously saved responses to the identical pinned full request body. Historical model-visible matches with different routing are retained separately in `NATIVE_STABILITY_EXPERIMENT_RESULTS.json`; they are excluded from these frequencies. Scores and correctness are official scorer outcomes and do not alone establish scientific correctness. Samples are small and exposed, so frequencies are descriptive.

| Question | Correct / exact responses | Answer values (count) | Citation sets (count) | Official scores (count) |
|---|---:|---|---|---|
| q009 | 0/4 | 123.5 (1); 123 (2); [117,129] (1) | chen2025grid, shehabi2024 (3); chen2025grid, wpf2026 (1) | 0.05 (4) |
| q029 | 0/4 | 10 (4) | amazon2023, talukder2026 (4) | 0.116667 (4) |
| q052 | 1/4 | 2.9 (1); 2.907 (3) | luccioni2024 (4) | 1.0 (1); 0.25 (3) |
| q183 | 3/4 | 2.907 (3); 2.9 (1) | luccioni2024 (4) | 1.0 (3); 0.25 (1) |
| q176 | 1/3 | transparency and accountability, and the potential for public oversight and market responses (1); transparency and accountability (1); public oversight and market responses (1) | ebert2024 (3) | 0.25 (2); 1.0 (1) |
| q190 | 3/3 | CodeCarbon (3) | zschache2025 (1); morrison2025, zschache2025 (2) | 0.9 (1); 0.866667 (2) |
| q004 | 4/4 | 40 (4) | luccioni2025c (4) | 1.0 (4) |
| q061 | 3/3 | is_blank (3) | is_blank (3) | 1.0 (3) |
| q112 | 3/3 | is_blank (3) | is_blank (3) | 1.0 (3) |
| q150 | 4/4 | [304,360] (4) | hybridcluster2024, jegham2025 (2); chen2025grid, hybridcluster2024, jegham2025, li2025b, patterson2021 (1); jegham2025, li2025b (1) | 0.866667 (3); 0.88 (1) |
| q264 | 4/4 | 4 (4) | wpf2026 (4) | 1.0 (4) |
| q252 | 2/3 | 4 (2); is_blank (1) | gao2025, morrison2025 (2); is_blank (1) | 0.9 (2); 0.05 (1) |

Exact pinned-body observations show answer-value variation for 5/12 questions (q009, q052, q183, q176, q252); citation-set variation for 4/12 (q009, q190, q150, q252); and score variation for 6/12 (q052, q183, q176, q190, q150, q252). q252 produced one false abstention in three observations; q061 and q112 each remained correctly blank in all three. q004 remained 40 in four pinned observations, without waiving its historical regression. The q052/q183 two source-reported precision forms and q252 scope concern remain scientific-interpretation issues, not just scorer-format decisions.

For newly dispatched requests, billed usage totaled 747,300 prompt tokens, 13,451 completion tokens including 10,399 reasoning tokens, and 628,992 cached input tokens; summed per-request latency was 98.25 seconds. The pre-run empirical estimate was $0.033496800 before its 10% buffer; cache effects contributed to the lower settled cost. The per-request conservative reservation was $0.041844736; each request settled before the next.

The sample shows recurring and intermittent behaviors but is too small to validate selective re-inference or a candidate-selection policy. The raw native answers, token usage, source IDs, response IDs, and execution ledger are retained without changes for any later separately authorized study.
