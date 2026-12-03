# Experiment protocol revision 002

- Run: `run_20261121T211524Z_multiarm_9539c7dc`
- Frozen cohort manifest SHA-256: `a4837527cc2d59fc948ecce7a4ffe8cd3fe7fe1739e68714d6f00767a800fd67`
- Prior protocol SHA-256 (preserved): `b27dca3aa391dd831f3fba5b9f415dd87a94b92c0f840d62d473d2298a683edd`
- Revised protocol SHA-256: `e86903f6cc20aa70f3edaed086d8900968d1a07f89a0a29b0ef6c5320a2a1bb7`
- Questions, order, arms, prompts, model/provider, retrieval logic, answer schema, output limits, source set and scorer: unchanged.
- Change: request transport ceiling only, 200,000 ? 512,000 bytes. The exact canonical A_native request exceeded 200,000 before any answer generation. The 512,000 ceiling remains below the previously verified context guard and does not authorize dispatch by itself.
- Exact serialized requests will be assembled offline; unique-body reservations at locked price ceilings must fit the remaining shared budget and the new $1 experiment cap before the first answer POST.
- The full theoretical ceiling is `1.7886336` and exceeds the applicable caps; it is not used as the dispatch estimate. Any exact schedule exceeding a cap will fail closed with zero answer calls.
- Existing 12 planner responses remain authenticated and reused; no planner call is repeated.
- No answers or labels have been accessed.
