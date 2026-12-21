# Targeted E5 selection headroom and integration closure

No paid calls or local inference. Committed spend remains **$0.651491041** under the $0.750 cap. The analysis uses the existing 59 exposed Baseline pools, complete saved v2 q009/q176 trajectories and existing single-sample v2 controls; the 15 strict zero-touch IDs were excluded.

## Decision

**Highest-leverage next action: design and evaluate a gold-blind, evidence-grounded answer selector on the already consumed prefixes only.** In this saved set, the largest intact-response opportunity is answer selection on q052 (+0.750 raw points), with an additional +0.750 in the separate v2 q176 pool. Both better responses already exist in consumed prefixes. Those are oracle ceilings from two cases, not a validated selector or expected production gain. No prompt tuning, new inference, production patch or promotion is proposed.

## Definitions and scope

Every archived Baseline question has five saved, individually authenticated and rescored candidate responses. Exact is the saved A0 adaptive selection; tolerance uses the current 0.002 complete-link, earliest-member and sample-1 fallback policy. Same-answer and tolerance-cluster oracles are relative to the tolerance-selected response. The exact-answer oracle can choose any of five candidates with exactly its answer. The cluster oracle uses the selected member’s greedy complete-link cluster over all five saved candidates, so is a fixed-pool diagnostic, not necessarily available at the adaptive stopping time. The full-pool oracle selects the highest-scoring intact saved response. Prefix oracle is restricted to candidates up to the tolerance stop. Gold is used for scoring/oracles only; no synthetic response or citation union is constructed. Ties select earliest candidate.

The saved five-candidate archive is complete as a fixed pool; its reuse of historical responses and selection replay do not prove a new five-call online trajectory or independent identical-distribution samples. q009 and q176 v2 have complete saved five-sample trajectories. Other 13 v2 questions have one sample each; an adaptive E5 selection is incomplete and a one-item fixed pool has no measurable selection headroom.

## Baseline 59 aggregate

| Metric | Mean official score |
|---|---:|
| Actual exact E5 | 0.942897498 |
| Actual tolerance E5, 0.002 | 0.942897498 |
| Best intact, exact selected answer, fixed five | 0.944592413 |
| Best intact, selected tolerance cluster, fixed five | 0.944592413 |
| Best intact, consumed tolerance prefix | 0.957869249 |
| Best intact, all five | 0.957869249 |

The 0.002 policy changes the selected response for q137 (`14.1` → `14`), but both score 1.000; aggregate exact and tolerance scores tie. The all-five oracle improves four questions by **0.883333 raw points** total, or **0.014972 mean**. The same-answer oracle improves two questions by **0.100000 raw**, or **0.001695 mean**; both improvements reflect citation differences. All four better full-pool candidates were already in their consumed tolerance prefixes. These oracle categories overlap and must not be added.

| QID | Actual tolerance | Same exact answer | Same tolerance cluster | Best consumed prefix | Best all five | Interpretation |
|---|---:|---:|---:|---:|---:|---|
| q025 | 0.933333 (#1) | 1.000000 (#3) | 1.000000 (#3) | 1.000000 (#3) | 1.000000 (#3) | same-answer citation representative |
| q052 | 0.250000 (#1) | 0.250000 (#1) | 0.250000 (#1) | 1.000000 (#3) | 1.000000 (#3) | answer-value selection (2.907 vs 2.9) |
| q156 | 0.900000 (#1) | 0.900000 (#1) | 0.900000 (#1) | 0.933333 (#3) | 0.933333 (#3) | different-answer candidate, both value-correct; citation F1 differs |
| q190 | 0.900000 (#1) | 0.933333 (#3) | 0.933333 (#3) | 0.933333 (#3) | 0.933333 (#3) | same-answer citation representative |

**Fallback:** Baseline q009 is the only 59-case no-three-vote fallback, and all five candidates score 0.050, so its fixed pool shows no first-response fallback score loss. This does not imply its answer is correct.

## v2 complete trajectories

| QID | Exact E5 | Tolerance E5 | Best same exact answer | Best same cluster | Best all five | Decision / interpretation |
|---|---:|---:|---:|---:|---:|---|
| q009 | 0.900000 (#1, `119.5`) | 0.900000 (#1, `119.5`) | 0.900000 (#1, `119.5`) | 0.933333 (#2, `119.3`) | 0.933333 (#2, `119.3`) | FALLBACK_SAMPLE_1; near-numeric representative/citation difference |
| q176 | 0.250000 (#1, `public oversight and market responses`) | 0.250000 (#1, `public oversight and market responses`) | 0.250000 (#1, `public oversight and market responses`) | 0.250000 (#1, `public oversight and market responses`) | 1.000000 (#5, `transparency and accountability`) | FALLBACK_SAMPLE_1; fallback answer-value loss |

q176’s v2 fallback selects the incorrect first answer (0.250); sample 5 is the scorer-correct `transparency and accountability` (1.000). This is a **first-response fallback and answer-selection loss**; citation F1 is already 1.000 in both. In the Baseline pool, q176 selected a 1.000 response and has no within-pool oracle improvement.

q150’s v2 run has **one sample only**, so no actual v2 E5 trajectory or within-v2 representative headroom can be measured. Its single score is 0.900. Baseline E5 selected 0.914286; all five Baseline answers match and the first is already the best intact response (0.914286). The gap is **citation attribution / candidate composition across runs**, not a demonstrated within-Baseline representative-selection loss. The excluded Patterson citation is visible in the original context, but a gold mismatch alone does not establish that every non-gold source is unsupported.

Other v2 single-sample questions: `q004`, `q025`, `q029`, `q052`, `q061`, `q086`, `q138`, `q171`, `q183`, `q190`, `q252`, `q293`. A single response cannot establish a completed adaptive vote or selection headroom. Pro-model and citation-verifier outputs are different arms/tasks and are not silently merged into these E5 pools.

## Citation-attribution context

The prior Baseline Layer 2 inventory reports a **gold-assisted subtractive ceiling +0.419048 raw points** over 14 triggered cases; the mixed-protocol live sample produced +0.066667 raw points, solely q171. These are separate from, and overlap with, the intact-response oracles above. Gold-reference agreement is not semantic proof: removing a non-gold source that supplies an operand can be harmful. The existing lock permits ADD and is not intrinsically removal-only.

## Per-question Baseline fixed-pool table

Each entry is official score and selected one-based sample index. Prefix is the available score-maximizing intact response through the observed tolerance stop; remaining candidates are fixed-pool-only. Exact and tolerance are adaptive replay selections, not score oracles.

| QID | Calls | Exact E5 | Tolerance E5 | Best exact answer | Best tolerance cluster | Best consumed prefix | Best all 5 |
|---|---:|---|---|---|---|---|---|
| q004 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q008 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q009 | 5 | 0.050000 (#1) | 0.050000 (#1) | 0.050000 (#1) | 0.050000 (#1) | 0.050000 (#1) | 0.050000 (#1) |
| q015 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q023 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q025 | 3 | 0.933333 (#1) | 0.933333 (#1) | 1.000000 (#3) | 1.000000 (#3) | 1.000000 (#3) | 1.000000 (#3) |
| q027 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q029 | 3 | 0.150000 (#1) | 0.150000 (#1) | 0.150000 (#1) | 0.150000 (#1) | 0.150000 (#1) | 0.150000 (#1) |
| q032 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q052 | 4 | 0.250000 (#1) | 0.250000 (#1) | 0.250000 (#1) | 0.250000 (#1) | 1.000000 (#3) | 1.000000 (#3) |
| q056 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q061 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q086 | 3 | 0.800000 (#1) | 0.800000 (#1) | 0.800000 (#1) | 0.800000 (#1) | 0.800000 (#1) | 0.800000 (#1) |
| q097 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q104 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q108 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q112 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q134 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q137 | 5 | 1.000000 (#1) | 1.000000 (#2) | 1.000000 (#2) | 1.000000 (#2) | 1.000000 (#1) | 1.000000 (#1) |
| q138 | 4 | 0.866667 (#1) | 0.866667 (#1) | 0.866667 (#1) | 0.866667 (#1) | 0.866667 (#1) | 0.866667 (#1) |
| q149 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q150 | 3 | 0.914286 (#1) | 0.914286 (#1) | 0.914286 (#1) | 0.914286 (#1) | 0.914286 (#1) | 0.914286 (#1) |
| q153 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q156 | 5 | 0.900000 (#1) | 0.900000 (#1) | 0.900000 (#1) | 0.900000 (#1) | 0.933333 (#3) | 0.933333 (#3) |
| q171 | 3 | 0.933333 (#1) | 0.933333 (#1) | 0.933333 (#1) | 0.933333 (#1) | 0.933333 (#1) | 0.933333 (#1) |
| q175 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q176 | 5 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q183 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q189 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q190 | 3 | 0.900000 (#1) | 0.900000 (#1) | 0.933333 (#3) | 0.933333 (#3) | 0.933333 (#3) | 0.933333 (#3) |
| q191 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q193 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q219 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q221 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q249 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q252 | 4 | 0.933333 (#2) | 0.933333 (#2) | 0.933333 (#2) | 0.933333 (#2) | 0.933333 (#2) | 0.933333 (#2) |
| q264 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q266 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q272 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q293 | 4 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q324 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q326 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q334 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q390 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q392 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q410 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q415 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q416 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q425 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q444 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q451 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q471 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q474 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q499 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q515 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q529 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q541 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q555 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |
| q574 | 3 | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) | 1.000000 (#1) |

## Production and experimental integration map

The concrete active CLI path inspected is `wattbot/cli.py:108` → `wattbot/submission_run.py:canonical_main` → `canonical_run` → `SubmissionKohakuWattBot.answer` / `KohakuWattBot.answer` → `wattbot.kohaku_live.answer`. The `candidate` profile selects `kohaku_source_native`, `source_bound_scientific`, and `answer_contract_clarity_v1`; this is a native retrieval/proof route, not proof that the Frozen-CP E5 experiment is already in the active production graph. Deployment state beyond this checked-in CLI/config was not provided.

| Integration point | Actual production path / function | Experimental or offline path | Classification |
|---|---|---|---|
| M1 prompt | `wattbot/kohaku_live.py:native_answer_system_prompt`, `answer`, `render_native_prompt`; contract chosen in `KohakuWattBot.answer` | `experiments/m1_scope_and_citation_v1/scope_prompt_v2.py:make_scope_v2_request` | KEEP_UNCHANGED baseline; ADD_OPT_IN only after validation |
| Adaptive Exact E5 | No Exact Adaptive E5 wired in the inspected canonical native path | `repro/m1_scn/replay_adaptive_e5.py:_replay_policy` is an offline replay | BLOCKED: online parity and budgeting unverified; KEEP_UNCHANGED frozen replay |
| Cluster and representative | No candidate-v2 cluster/vote selector wired into inspected native path | `experiments/model_probe_v1/consensus_policy.py:cluster_votes`, `select_e5_vote` | ADD_OPT_IN, not replacement for Exact E5 |
| Citation grounding | `wattbot/kohaku_live.py:_serialize_native_result` validates retrieved document IDs; `wattbot/submission_csv.py:prediction_row` validates export | `repro/stage17/submit_pipeline.py:validate_and_ground_citations` | KEEP_UNCHANGED; adapter parity BLOCKED until explicit mapping of evidence/IDs |
| Layer 2 trigger and lock | No corresponding integration found in inspected `wattbot` path | `consensus_policy.py:should_run_layer2_citation_lock`; `layer2_runner.py:run_layer2_citation_lock`; `citation_lock.py:apply_citation_proposal` | BLOCKED: verifier trust, subtractive-policy enforcement and runtime parity unresolved |
| Final serialization | `wattbot/kohaku_live.py:_serialize_native_result` → `wattbot/submission_csv.py:prediction_row` / `write_submission` → `wattbot/submission_run.py:canonical_export` | `repro/stage15/stage15_runner.py:parse_native_answer` and experiment `harness.py:evaluate` | KEEP_UNCHANGED; bridge must prove schema and raw/parsed invariance |
| Budget enforcement | `wattbot/run_budget.py:RunBudget._locked`, `RunBudget.call`; canonical orchestration in `submission_run.py:canonical_run` | `experiments/model_probe_v1/harness.py:run` has its own shared ledger and prior | KEEP_UNCHANGED; BLOCKED until one authoritative accounting path is used |

Smallest **proposed, not implemented** isolated integration is a default-off adapter at the existing per-question orchestration boundary, receiving the same authenticated evidence/request identity and emitting an intact selected response through the existing serializer. It would call a reviewed opt-in v2 prompt transform and vote selector without changing the baseline route; any optional Layer 2 must route through the existing production budget and explicit host trigger, preserve answer fields, and enforce the approved operation policy. Add contract tests for identity, checkpoint/resume, accounting and no-op default. Production wiring remains blocked until native/Frozen-CP parser and citation mappings, authorization/accounting, semantic verification, and matched evaluation are resolved. No REPLACE_AFTER_CONFIRMATION is recommended now.
