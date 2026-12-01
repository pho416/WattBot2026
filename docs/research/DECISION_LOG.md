# Decision log

Convention: append one entry per experiment or restoration. Fields: **Date | Changed | Held fixed | Executed | Result | Decision | Authoritative configuration afterwards**. Statuses follow `configs/authoritative_pipeline.json`. A component never becomes PROMOTED because it was implemented, committed or looked good in one run.

| Date | Changed | Held fixed | Executed | Result | Decision | Authoritative config after |
|---|---|---|---|---|---|---|
| 2026-11-26 | n/a | n/a | Stage 17 Gate 3 live planner, 60 questions, P0 (256 tokens, reasoning omitted) | 13-14/60 planner calls truncated at 256 tokens | P0 recorded as the executed planner (FROZEN_BASELINE) | P0 |
| 2026-12-01 | candidate_v2 live profile (Scope v2 + tolerance E5 + Layer 2) | frozen upstream (P0, B5, RAFR, recovery, pinned M1) | 59 exposed dev questions, 257 paid calls, USD 0.1653 | 0.917684 vs 0.942897498 baseline; 7 wins/48 ties/4 losses; planner-repair status flipped vs history on 12 questions | candidate_v2 stays ACTIVE_CHALLENGER; not promoted | frozen_cp unchanged |
| 2026-12-01 | none (offline diagnosis) | all | representative oracles, component isolation, q221/q293 root cause | representative selection ceiling +0.0011; q221/q056 lost evidence after P0 truncation | Representative selection REJECTED; adjudication HOLD; Layer 2 KEEP as challenger | unchanged |
| 2026-12-01 | none (restoration audit) | all | P0 request parity 60/60 vs Gate 3 ledger; 59-question offline replay 49/59 identical | 256-token P0 confirmed as historical; no construction drift found; routing parity UNVERIFIED | restore nothing; add registry, effective-config fingerprint, override protection; P1 planner kept as EXPERIMENTAL opt-in | P0 / frozen_cp as registered |
