# Frozen CP offline review and feasibility

## Exposure reconciliation

Training file has 245 distinct ID row prefixes. The old Stage 18 accounting classified 230 exposed and 15 strict zero-touch. An ID-only scan of 110 non-holdout exposure/cohort/manifest JSON/JSONL files found that the old claimed 15 overlap with earlier selections. Further metadata-only checks established that eight of these IDs occur with nonempty question text in `LOCKED_DEV_EVAL_INPUTS.json` and two other, disjoint IDs occur with nonempty question text in a Stage 9 `FRESH_COHORT_MANIFEST.json`. The audit did not print or inspect those question contents. This invalidates the claim that all 15 have no pre-existing question-text artifact: **at least 240/245 have documented exposure; at most 5 lack a discovered exposure under the checked evidence**. The five are not certified unexposed; other artifacts may exist. Cohort inclusion or question text does not itself prove prior paid inference, gold access or model exposure. Eligible/excluded-list membership was not treated as exposure. No ID of the original protected 15 is exported; all remain protected pending independent reconciliation, with no Stage 19 use. See `EXPOSURE_RECONCILIATION.json` for source and scope.

## Compact review package

`CP_REVIEW_PACKAGE.zip` includes the exact `Score.py`, the frozen M1 system/template and schema, exact `submit_pipeline.py` implementation of citation grounding/export, exact D1/native parser file and observational citation mapper, all 120 selected matched predictions with raw responses and identities, 43 pinned exact-body stability responses, exposed-60 gold, the nine CrossPaper questions and gold-support/explanation with gold-assisted exact request excerpts, and original q052/q183 gold support/explanation. Excerpts are review candidates, not proof of semantic support and not inputs to candidate generation. `MANIFEST.json` hashes every included file. The package includes only exposed questions, no reserved question contents, credentials, weights or full document corpus. The frozen matched score correction remains: Jaccard 0.9234 vs true Score.py F1 0.9278.

## Existing replay reused

The previous citation mapper replay covered 58 CP cases with q009/q029 intentionally excluded, and six synthetic cases. It verified source-ID integrity but not semantic claim support; it was not rerun. The 12-question native/Reader empirical-oracle and candidate complementarity analyses also remain historical diagnostics; oracle access to labels cannot implement an ensemble or selector.

## New saved-response replays

`OFFLINE_REPLAY_MANIFEST.json` and the script hash were recorded before replay. No new model calls. Scores below are computed using actual `Score.py` F1 semantics and gold only after deterministic choice; all results are exploratory on exposed, previously analyzed examples.

- **Citation only:** for 60 paired questions keep CP answer and answer_value fixed; union refs M1 actually cited in B and CP, only if the extra IDs are visible in CP; preserve NA. Before/after accuracy 56/60; F1 **0.8889 → 0.8833**, mean official score **0.9278 → 0.9267**; **0 wins, 1 loss, 59 ties**. Only q176 changed: adding B's `iea2025` to CP's correct `ebert2024` reduces citation F1. Matching IDs or gold alone does not determine actual semantic source support.
- **Three-response ensemble:** on the 12 stability cases use the deterministically first historical exact pinned response plus both new exact-body replicates; majority parsed answer_value, three-way tie uses the first, and preserve the selected response's citations. Relative to that first historical response: accuracy **9/12 → 8/12**, mean official score **0.7264 → 0.6639**, **0 wins, 1 loss, 11 ties**; two three-way answer ties. The only loss q052 changes from 2.9 to 2.907 (−0.75). This is a 12-case post-hoc descriptive comparison against one fixed response, not an equal-weighted comparison with the full 43-response distribution or a deployable selector. No causal inference or promotion.

The new replays do not implement or validate any live ensemble, citation rewrite, verifier or policy. See `OFFLINE_REPLAY_RESULTS.json` for every transition.

## Operand feasibility preparation

`OPERAND_CANDIDATE_EXPERIMENT_PLAN.md` freezes an offline diagnostic design using existing ECLL demand/ledger and the existing shadow extractor, complete evidence and ambiguity-preserving annotations. It covers the nine exposed CrossPaper questions (including seven numerical cases), 51 controls, existing unbounded shadow reference and separate synthetic fixtures. Candidate generation is gold-free; gold-assisted review excerpts are never used as model input or candidate-generation input. It specifies occurrence/role-set recall, source offsets, qualifiers, competing facts, ambiguity, controls and size metrics. No new retriever, verifier, automatic operand selection, Top-K tuning, runtime wiring or paid screening is authorized by this plan.

No paid calls, CP changes, reserved-question content access or Stage 19. q004 remains unwaived; q057's unresolved reservation remains intact; accepted displacement exceptions remain scoped.
