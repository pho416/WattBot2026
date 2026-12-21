# WattBot 0.843 post-submission audit — rounds 1 and 1.5

## Decision

Preserve KohakuRAG + source_bound_scientific. First proposed controlled intervention:
**bounded question-directed native page recovery for incomplete source evidence**,
not backbone replacement, wholesale reindexing, broad mandatory proof schemas or
blind multimodal augmentation. ROUND 2 and ROUND 3 are plans only.

## What was actually executed

- Froze 317 prediction/source/API receipts, submitted CSV, source/index/data hashes
  and explicit user-reported Kaggle .843 baseline. Snapshot is 62MB compressed.
- Read unchanged official scorer and ran permitted-label analytical mutations.
- Audited all 317 test records for observable, explicitly unconfirmed risks.
- Regraded 267 historical prediction versions on 50 distinct permitted development
  IDs. Filtered the 64 locked/49 frozen validation IDs before reading label fields
  or prediction artifacts; no protected inputs opened.
- Read native index in SQLite read-only mode for three exposed development source
  oracles; confirmed correct Dodge/Gao/Griggs passages already exist in the index.
- Reviewed 12 existing local reference repositories, active native Git pins,
  upstream function contracts, source/model/license distinctions; reviewed public
  literature and selected source/README/commit pages. No new repositories cloned.
- No paid inference, Kaggle authentication/upload, dependency install, model weight
  download, index rebuild, production behavior change, Git reset/commit/push.

## Key measurements and limits

The 317 test records have 50 abstentions, 73 unverified native-fallback answer risks,
48 table/header issue risks and 163 no-obvious-risk rows. Flags overlap and may
describe rejected proof attempts. These are **not hidden-test mistakes or gold labels**.

Confirmed historical mechanisms: missing answer-bearing native contexts (q243,
q222), wrong scoped entity despite valid source text (q133), and reference-set
loss (q135/old native confirmation). Boolean/categorical serialization defects
already have preserved fixes; the duplicate-requirement-schema trial regressed and
stays off. Source/selection versus retrieval loss cannot be fully separated because
pre-reranking candidate IDs are not logged. The .843 composite gives no hidden
component breakdown or percent-correct value.

## Read in order

1. [BASELINE_MANIFEST.json](./BASELINE_MANIFEST.json), frozen source/prediction archive
   in [baseline/](./baseline/), and FINAL_VALIDATION.json.
2. [SCORE_ANALYSIS.md](./SCORE_ANALYSIS.md), [DEVELOPMENT_FAILURES.csv](./DEVELOPMENT_FAILURES.csv),
   [DEVELOPMENT_METRICS.json](./DEVELOPMENT_METRICS.json), [TEST_RISK_FLAGS.csv](./TEST_RISK_FLAGS.csv).
3. [EVIDENCE_RECALL_ANALYSIS.md](./EVIDENCE_RECALL_ANALYSIS.md),
   [FAILURE_TAXONOMY.md](./FAILURE_TAXONOMY.md), [ROOT_CAUSE_RANKING.md](./ROOT_CAUSE_RANKING.md).
4. [REFERENCE_REPOSITORY_INVENTORY.csv](./REFERENCE_REPOSITORY_INVENTORY.csv),
   [VERIFIED_IMPLEMENTATIONS.csv](./VERIFIED_IMPLEMENTATIONS.csv),
   [EXTERNAL_RAG_LITERATURE.md](./EXTERNAL_RAG_LITERATURE.md),
   [CLONED_SOURCE_MANIFEST.json](./CLONED_SOURCE_MANIFEST.json). The last manifest
   preserves raw public-source verification receipts; no clones were created.
5. [SOLUTION_COMPARISON_MATRIX.md](./SOLUTION_COMPARISON_MATRIX.md),
   [RECOMMENDED_TECHNICAL_DESIGN.md](./RECOMMENDED_TECHNICAL_DESIGN.md),
   [ROUND_2_PLAN.md](./ROUND_2_PLAN.md), [ROUND_3_PLAN.md](./ROUND_3_PLAN.md).

Additional local-source verification corrects sandbox-only absence observations:
the sibling folders do exist on the real host. TAT-QA, FinQA, PoT and active
workspace Kohaku/PaperQA HEADs are Git-verified; most sibling ref_repos snapshots
lack Git metadata. Do not conflate attributed source snapshots with real HEADs,
or MIT/Apache code licenses with pretrained-model terms.

The >=.960 competitive target remains unproven. The realistic route is sequential
mechanism-specific ablation, precise citations and independent frozen validation,
not guaranteed expected gains or repeated leaderboard-based tuning.
