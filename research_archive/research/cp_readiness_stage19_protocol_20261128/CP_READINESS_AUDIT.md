# Frozen CP consolidation and readiness audit

Status: development backbone consolidated by reference; **not ready for Stage 19 execution**. This audit does not inspect reserved question contents. CP and its artifacts remain unchanged. The Model Capability Study is closed; direct Sol replacement was rejected under its frozen gates. Candidate selection, further challengers and ambiguity-handling interventions are on HOLD.

## Established development evidence and limitations

The exposed 60-question matched result is CP 0.9234 versus 0.9184 for the fresh/conditionally reused matched backbone; both answer 56/60 correctly. Citation F1 is 0.8889 versus 0.8611 and false abstentions 0 versus 1. The comparison includes conditional routing-compatible reuse as well as exact-SHA reuse and fresh calls; it is not an independent evaluation. Excluding 15 pairs with reused screening responses, the 45-question sensitivity is 0.9141 versus 0.9474, a -0.0333 difference; this nonrandom sensitivity is not a holdout result. The historical PRV + R_v2_tbl result 0.8934 is a different reference, retained as fallback. See the frozen compatibility report and exception record in the consolidation manifest.

Four baseline recovery evidence displacements, q092/q194/q241/q437 in the 77-case proxy, were explicitly accepted for this CP evaluation. That decision supersedes the older manifest's unapproved-gate status for those four documented cases only. It does not establish a general future eviction waiver. q004's historical regression is unwaived. q052/q183 precision regressions remain open. ECLL stays shadow-only, operand organization and Reader–Reasoner remain closed, and Model Capability Study and prompt-screen outcomes are not promotion evidence.

## Runtime integration — blocker

The tested CP request path is the frozen PRV/R_v2_tbl base, child descent and placement correction, with existing native reasoning, source identities, visual observations and D1 contract. The published `repro/stage17/submit_pipeline.py` invokes the unified Stage 17 path; it does not invoke the post-oracle child-descent function or `relocate_post_cue_evidence`. The evaluated requests were assembled by research replay code, using saved exposed-case retrieval/planner/visual inputs. Their existence does not establish an end-to-end equivalent path on unseen inputs. The future evaluation must demonstrate that the complete deployed entry point assembles the frozen CP path and that child descent and placement are actually active, using exposed fixtures only before authorization. No production or canonical configuration was modified here.

Planner/cache misses and local visual handling must be resolved in a reproducible, non-oracle manner. The replay's saved per-case inputs cannot be assumed available for unseen cases. Fix or wrap the execution entry point only under a separately approved implementation task, then test its effective requests against frozen exposed fixtures and exercise no-cache and visual paths. Preserve all provenance and accepted exceptions; do not silently remove evidence to fit limits.

## Reproducibility and provenance — blocker

The research code and portions of the project are untracked/dirty, and outputs and model/index assets may not be represented by a clean checkout. The reference manifest fingerprints selected code and exposed CP artifacts, but is not a self-contained release bundle. A future custodian must pin code, dependencies, model revision, routing, configuration, corpus/index and visual/planner assets, seeds where applicable, and nonsecret environment information. Confirm independently that source IDs and order, retrieval/recovery, messages, figures and all evidence survive from retrieval through final request. Validate source identifiers against the actual visible evidence; identity alone does not establish claim entailment. Persist lineage without inspecting reserved content during preparation.

Historical development gates cover evidence preservation and 15 visual controls, and the 60 saved CP bodies match their recorded canonical/wire SHA-256 hashes; this does not prove novel inputs behave identically. Original prompt, schema, evidence and source order remain authoritative. Pinned provider routing changes are not model-visible content changes but are distinct full request identities; conditional compatible reuse must never be labeled exact identity.

## Cache and output behavior — blockers

- Stage 17's checkpoint loader validates config and receipt shape, but the execution loop skips completed IDs before rebuilding the effective request; `verify_checkpoint_request_identity` is defined but not invoked in that path. For an independent run, start with an empty isolated response checkpoint and require effective-body identity verification before any resume. Stop on uncertain dispatch; no automatic retry.
- Planner cache is keyed by question ID and can accept legacy entries without a config hash. Use a fresh isolated namespace and validate a content/config-bound key; never assume development receipts are safe holdout cache hits. Freeze cache policy and record hit/miss and model revision. A cache-hit run does not measure a cold run.
- Citation visibility filtering is conditional on a truthy `visible_refs`; an absent or empty set can disable that check. Require an explicit complete visible-source receipt and fail closed if it is missing or empty where evidence exists. Grounding checks source visibility, not semantic support.
- `export_submission_csv` may create a blank row for a missing prediction and overwrite duplicate IDs. Independently verify one and only one completed prediction per expected case, schema, no missing rows, and valid NA versus missing before export; abort instead of treating missing as abstention. Preserve raw answers alongside D1-serialized answers. D1's existing deterministic formatting is not authorization for new numerical canonicalization or rounding.

## Offline verification and debt

On exposed/synthetic fixtures, 12 focused placement, PRV, checkpoint, planner cache, citation and submission-schema tests passed. Those unit checks do not prove a fresh end-to-end CP pipeline, inference reproducibility, or held-out compatibility. A separately documented existing visual prompt test expects `argmax` and fails; it was not silently waived or rerun as part of this audit. Resolve or explicitly assess applicability before Stage 19. Provider/model limits, context accounting and price ceilings must be revalidated before execution; a request too large must stop rather than evict evidence. Independent experimental evaluation must not silently become a production promotion.

## Decision

**HOLD Stage 19** until runtime equivalence, self-contained reproducibility, provenance, cache/serialization controls, visual-path debt and independent evaluator isolation are verified. Future evaluation requires separate execution and budget authorization. No reserved questions were opened or evaluated in this preparation. q057's USD 0.008842312 reservation remains untouched.

## Existing ablations and scope of inference

- The 72-request matched prompt screen compared A/S/C/N on 18 exposed questions: official scores 0.8235/0.7513/0.8207/0.6948. All three interventions failed frozen positive-score and no-control-regression gates; they are rejected, not part of CP. See `outputs/research/m1_scn_prompt_screen_20261128/M1_SCN_SCREENING_RESULTS.md`.
- On the 12-question equal-question-weighted native distribution, extractive Reader and Semantic Reader diagnostic official scores were 0.5611 and 0.6181 versus native 0.6901; both workstreams are closed. Semantic notes could be structurally valid while semantically wrong; citation metrics are not semantic proof. See `outputs/research/cp_semantic_reader_pilot_20261128/SEMANTIC_PILOT_RESULTS_REPORT.md`.
- The six-case Sol capability Batch 1 reported 0.5861 versus native distribution 0.5174 but failed the q004 guard, with no complete 12-case evaluation. Provider settings were not fully equivalent. Direct replacement is rejected; Batch 2 remains on HOLD. See `outputs/research/cp_sol_flex_capability_20261128/SOL_BATCH1_REPORT.md`.
- Existing factorial and stability results are exposed development evidence, not independent holdout proof. See `outputs/research/post_oracle_placement_20261127/FACTORIAL_SCREENING_RESULTS.md` and `outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_EXPERIMENT_REPORT.md`. Do not substitute their observed gains for a verified runtime or a sealed evaluation.
