# Promotion registry

Machine-readable source of truth: `configs/authoritative_pipeline.json` (source head `673693d653`, created 2026-12-01). Evidence paths and SHA-256 hashes are listed there. This table is generated from it.

**Rule.** Implemented, tested, committed or experimentally positive does NOT mean promoted. `FROZEN_BASELINE` means: executed in the accepted lineage that produced the baseline below. `UNVERIFIED` means no execution evidence was recovered; no promotion decision documents were found for most research stages, so statuses rest on executed artifacts, not on recorded decisions.

Baseline: **Frozen CP + Original M1 + Exact Adaptive E5** = 0.942897498 (offline replay of 295 saved responses on 59 pinned requests) (offline replay on pinned requests; not a unified live run).
Challenger measurement: candidate_v2 live evaluation = 0.917684 on 59 exposed dev questions (fresh P0 plans, one run) (delta -0.025214).

| component | status | profiles | configuration | experiment / measured | rationale |
|---|---|---|---|---|---|
| `planner_p0` | **FROZEN_BASELINE** | frozen_cp, candidate_v2 | {"model": "deepseek/deepseek-v4.1-flash-1017", "temperature": 0.0, "max_tokens": 256, "reasoning": "omitted (provider default)", "coerce_nonstring_items": true, | Stage 17 Gate 3 live planner (2026-11-26), 60 calls, all max_tokens=256; request sha256 reproduced 60/60 by current build_planner_request / 13-14/60 historical calls used exactly 256 completion tokens (truncation); fresh Wafer-pinned rate 16/59 (two-sided Fisher p=0.68) | executed configuration of all 59 saved plans; NOT changed. Truncation is an inherent property of this configuration, not drift. |
| `planner_routing_historical` | **UNVERIFIED** | none (not active) | {"historical": "no provider field in the planner request: serving provider not recorded in Gate 3 artifacts", "observed_unpinned_serving_providers_18b1": "14 di |  | payload parity verified, routing parity cannot be verified for Gate 3 |
| `planner_routing_canonical` | **ACTIVE_CHALLENGER** | frozen_cp, candidate_v2 | {"provider": {"allow_fallbacks": false, "only": ["wafer/us"], "max_price": {"prompt": 0.036, "completion": 0.5, "request": 0}}, "applied_to": "every dispatched  |  | safety/budget pin added by canonical runtime; deviates from the unpinned historical planner; effect on truncation not significant (p=0.68) but unmeasured on plan quality |
| `planner_guarded_repair` | **FROZEN_BASELINE** | frozen_cp, candidate_v2 | {"trigger": "verbatim_fallback / invalid P0", "p1_candidates": "saved STAGE18B1-style P1 receipts when eligible, else deterministic clause fallback", "eligible_ | post_oracle guarded planner (P-arm), 20 P-rebuilt bases | activated on exactly the 4 eligible questions in the fresh run; replay reproduces 49/59 requests |
| `planner_p1_live_preset` | **EXPERIMENTAL** | none (not active) | {"reasoning_param": {"enabled": false}, "max_tokens": 256, "temperature": 0.0} | Stage 18B1 planner diagnostic (10 questions, P1 and P2) / P1: 10/10 finish=stop, 0 reasoning tokens, max 43 completion tokens; includes 3 questions P0-truncated in Gate 3 | never promoted as a P0 replacement; available only as an explicit opt-in reliability challenger (--planner-preset P1); its plan quality on retrieval/answers is unmeasured |
| `planner_p2_preset` | **HOLD** | none (not active) | {"reasoning_param": {"enabled": false}, "max_tokens": 512} |  | diagnostic only; no evidence it is needed (P1 max 43 tokens); not selectable |
| `retrieval_b5` | **FROZEN_BASELINE** | frozen_cp, candidate_v2 | {"fusion_list_depth": 192, "r1_c_unit_regex": "BASELINE/PUE_WUE", "packer": "V2 fusion-preserving", "protected_expansion_bytes": 4000, "dense_dedup": true} | Stage 18F B5 / Stage 17 unified builder / fresh offline replay: 49/59 CP requests byte-identical (10 mismatches = recovery-input metadata only) | exact request parity with saved planner outputs |
| `c2_bd_c2` | **FROZEN_BASELINE** | frozen_cp, candidate_v2 | {"render": "BD_C2", "dedup_validation": "C2 receipt validated against deduped body when pre-dedup >250000 B (commit 3193e62)"} |  | integration fix for oversized bodies is a canonical runtime change, not a research promotion |
| `recovery_rv2` | **FROZEN_BASELINE** | frozen_cp, candidate_v2 | {"table_header_v2": true, "child_descent_v2": true, "byte_budget": 4500, "max_spans": 3, "placement_correction": true} | selector reproduces historical selections 59/59 given the historical saved inputs | the 10 replay mismatches come from historical recovery inputs (visible node IDs) not recorded, not selector drift |
| `visual_rafr_a1e0` | **FROZEN_BASELINE** | frozen_cp, candidate_v2 | {"trigger": "conditional RAFR-v1", "reranker": "Qwen3-VL-Reranker-2B 4bd860ac4f15ad1897a214615cccc700f8f71818", "perception": "A1-E0 Qwen3.5-9B c202236235762e1c |  | q334/q149 enrichment reproduced; fresh A1-E0 receipts identical |
| `visual_v1` | **FROZEN_BASELINE** | frozen_cp, candidate_v2 | {"prompt": "A1_E0_PROMPT_V1", "model": "Qwen3.5-9B c202236235762e1c871ad0ccb60c8ee5ba337b9a", "questions": ["q219", "q264", "q410", "q515"]} | fresh V1 evidence JSON byte-identical to historical for 4/4 | conditional visual evidence |
| `m1_original` | **FROZEN_BASELINE** | frozen_cp, candidate_v2 | {"model": "deepseek/deepseek-v4.1-flash-1017", "max_tokens": 8192, "temperature": 0.0, "reasoning": {"effort": "medium"}, "stream": false, "usage": {"include":  | frozen_cp M1 request sha equals historical pinned canonical sha where CP context matches (49/59) | verified identical non-message fields |
| `e5_exact_adaptive` | **FROZEN_BASELINE** | frozen_cp, candidate_v2 | {"quorum": 3, "max_samples": 5, "match": "exact answer_value string", "fallback": "first sample", "representative": "earliest matching intact response"} | 0.942897498 (offline replay of 295 saved responses on 59 pinned requests) | accepted historical selector |
| `serialization_grounding` | **FROZEN_BASELINE** | frozen_cp, candidate_v2 | {"parser": "parse_native_answer(deterministic_v2=True)", "grounding": "validate_and_ground_citations against visible refs"} |  | unchanged |
| `scope_v2` | **ACTIVE_CHALLENGER** | candidate_v2 | {"instructions_sha256": "c70c81099a06bde7e69a79641212c53004a24568bf907232380c29866460f5ca", "placement": "appended to system message"} | experiments/m1_scope_and_citation_v1/scope_prompt_v2.py (text identical) / candidate_v2 59q 0.917684 vs baseline 0.942897; effect not separable from sampling noise | not promoted |
| `e5_tolerance` | **ACTIVE_CHALLENGER** | candidate_v2 | {"tol": 0.002, "clustering": "complete-link", "scalar_only": true} | 0 changed selections vs exact E5 on fresh pools (1 censored case q023) | not promoted; no measured benefit in the fresh run |
| `layer2_citation_lock` | **ACTIVE_CHALLENGER** | candidate_v2 | {"calls_per_question": "<=1", "skip": "abstention or <=1 distinct grounded citation", "answer_locked": true} | +0.1467 points (q009, q171), 9 calls, 0 violations/errors | decision KEEP as challenger component; not production-promoted |
| `evidence_aware_representative` | **REJECTED** | none (not active) | {} | R1 ceiling +0.0011 mean (1 question) | opportunity too small |
| `answer_adjudication` | **HOLD** | none (not active) | {} | R3 ceiling +0.0265 but 5 majority-correct pools at risk | no gold-blind discriminator |
| `planner_repair_live_p1` | **ACTIVE_CHALLENGER** | candidate_v2 | {"trigger": "existing detect_planner_failure on fresh P0 queries (truncation alone is not a trigger)", "candidate_sources": ["historical_p1_receipt (authenticat | new challenger (this registry entry); the historical guarded repair never generated P1 candidates live / 6-question pilot (2026-12-01): evidence pilot 6/6 valid P1, 0 guard rejections, q221 recovers both operand rows; paired candidate_v2 answer evaluation Arm A 0.8306 -> Arm B 0.9833 (q221 0.05 -> 1 | integrated as the default repair mode of candidate_v2 only; n=6, not a broad validation; frozen_cp keeps the historical repair |
| `native_default_candidate` | **PROMOTED** | none (not active) | {"cli": "wattbot inference --profile candidate (default)"} |  | current production default; not the Frozen CP contract |

## Planner presets

| preset | status | configuration |
|---|---|---|
| P0 | **FROZEN_BASELINE** | {"reasoning": "omitted", "max_tokens": 256, "temperature": 0.0} |
| P1 | **EXPERIMENTAL** | {"reasoning": {"enabled": false}, "max_tokens": 256, "temperature": 0.0} |

## Planner repair modes (`--planner-repair`; default per profile)

| mode | status | meaning |
|---|---|---|
| historical | **FROZEN_BASELINE** | {"p1_candidates": "saved receipts if supplied else deterministic fallback; no live P1"} |
| live_p1 | **ACTIVE_CHALLENGER** | {"live_p1": "one budgeted P1 call per repair-eligible question"} |

## Profiles

- **frozen_cp**: Frozen CP + Original M1 + Exact Adaptive E5; default repair mode **historical**; planner presets ['P0', 'P1']; allowed repair modes ['historical', 'live_p1']; components 11
- **candidate_v2**: frozen_cp upstream + Scope v2 + tolerance E5 + Layer 2 + conditional live P1 planner repair (only these four differ); default repair mode **live_p1**; planner presets ['P0', 'P1']; allowed repair modes ['historical', 'live_p1']; components 15

## Evidence artifacts

| key | path | sha256 |
|---|---|---|
| gate3_planner_ledger | `outputs/research/stage17_finalization/stage17_20261126/gate3_ind_val_60q/ledger_validate.json` | `6466dff69d328815...` |
| gate3_planner_cache | `outputs/research/stage17_finalization/stage17_20261126/gate3_ind_val_60q/planner_cache_validate.jsonl` | `dfbb00642c8e6ffd...` |
| lineage_59q | `outputs/research/authoritative_pipeline_lineage_20261201/REQUEST_LINEAGE_59Q.json` | `5a751c0f903a4656...` |
| pinned_frozen_requests | `outputs/research/cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz` | `f4bea97d37088d2d...` |
| planner_receipts_18b1 | `outputs/research/stage18b1_20261127/STAGE18B1_PLANNER_RECEIPTS.jsonl` | `4823a38d5bb5a425...` |
| recovery_parity_59 | `outputs/research/canonical_cp_integration_20261201/CP_CANONICAL_RECOVERY_PARITY.json` | `e13a2de01521e84d...` |
| replay_59 | `outputs/research/canonical_candidate_v2_post_eval_diagnosis_20261201/REPLAY_59_RESULTS.json` | `ca93b0a9e45fc400...` |
| truncation_overlap | `outputs/research/canonical_candidate_v2_post_eval_diagnosis_20261201/TRUNCATION_OVERLAP.json` | `d51e74ed7a13756b...` |
| representative_oracles | `outputs/research/canonical_candidate_v2_post_eval_diagnosis_20261201/REPRESENTATIVE_ORACLE_RESULTS.json` | `90fc854f7ce041f3...` |
| component_isolation | `outputs/research/canonical_candidate_v2_post_eval_diagnosis_20261201/COMPONENT_ISOLATION_RESULTS.json` | `c37cae2acf81e57d...` |
| dev59_results | `outputs/research/canonical_candidate_v2_59q_dev_20261201/DEV_59Q_RESULTS.json` | `a8e83a7fce67fb09...` |
| dev59_ledger | `outputs/research/canonical_candidate_v2_59q_dev_20261201/EXECUTION_LEDGER.json` | `8832d48aba46b164...` |
| freeze_manifest | `outputs/research/canonical_candidate_v2_post_eval_diagnosis_20261201/FREEZE_MANIFEST.json` | `2ed2c1af886ed61f...` |

## Deterministic verifier (added 2026-12-01)
| Component | Status | Profile | Evidence |
|---|---|---|---|
| `deterministic_verifier` | **ACTIVE_CHALLENGER** (default ON in candidate_v2 only; frozen_cp: off only) | candidate_v2 | offline replay on 57/59 authenticated production contexts, 0 LLM calls: q029, q052 corrected, 0 regressions; no fresh live evaluation yet |

Placement: after E5 selection, before Layer 2 (Layer 2 runs on the corrected response). Verifier modes: `off` (FROZEN_BASELINE; fingerprint 33cff655 = candidate_v2 before this change), `on` (candidate_v2 default, fingerprint f3f26fd1). Source: `configs/authoritative_pipeline.json` (`verifier_modes`, `components.deterministic_verifier`).
| `packer_query_top1` | **ACTIVE_CHALLENGER** (default ON in candidate_v2 only; frozen_cp: off only) | candidate_v2 | live planner-controlled A/B, 6 changed-context questions: q281 +0.95, 5 ties, 0 losses; rule inactive (byte-identical request) on 33 of 40 offline builds |

Mechanism: `repro/stage16/fusion_packer_v2.py` (`query_top1_admission`, `query_top1_hits`). The normal utility selection runs untouched; each planner query's actual rank-1 lexical hit (deepest rank-1 node) that is still missing is inserted at the end of the supplemental block, displacing the last-picked unprotected span only when the 16-span cap is full; duplicate / containment / byte-budget checks are re-applied. Defect addressed: same-document damping (`dense_doc_alpha`) treated source representation as evidence coverage, dropping q281's decisive sentence (fused rank 5, utility 0.127 vs 0.141 cutoff). Modes: `off` (FROZEN_BASELINE, fingerprint f3f26fd1), `on` (candidate_v2 default, fingerprint 3d8eeab7). Source: `configs/authoritative_pipeline.json` (`packer_modes`).
