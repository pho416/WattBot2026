# WattBot — measured implementation continuation

## Result and selected architecture

- The original 18-question confirmation is COMPLETE: all 54 saved candidate/question predictions authenticate against their original freezes. No original confirmation request was rerun, no configuration was mixed into those results.
- Primary backbone remains **provisional native KohakuRAG**: PaperQA2 and Kohaku tie on confirmation correctness/official score/citation F1; Kohaku had lower measured cost and median latency (5.45 s versus 166.70 s). This is an engineering choice, not a confirmed accuracy winner.
- Working production path: pinned native planner → Jina CPU embeddings → native hierarchical KVault search/frequency ranking/parent expansion → native synthesis → bounded source-coordinate/Decimal/unit proof → conservative source-supported native categorical fallback → lossless Boolean/noun-phrase serialization.
- One codebase, existing 122-PDF corpus and native index. PaperQA2 and repaired WattBot remain controls. No generic retriever substitution, no automatic hybrid, no GPU allocation, no index rebuild.

## Frozen confirmation — original results, not new Linux predictions

| Candidate | Correct | Official score | Citation F1 | Historical actual cost |
|---|---:|---:|---:|---:|
| Repaired WattBot | 4/18 | 0.283333 | 0.333333 | $0.013404436 |
| Native PaperQA2 | 10/18 | 0.594074 | 0.637037 | $0.080511758 |
| Native KohakuRAG | 10/18 | 0.594074 | 0.637037 | $0.027129334 |

Per-question outcomes: [confirmation CSV](confirmation_18_per_question.csv). Control had 12 false abstentions; PaperQA2 2; Kohaku 3. Source-document overlap is not exact operand/passage recall. Original eight-question results remain separate historical development evidence.

## Sequential mechanism results

| Condition | Correct | Official score | Citation F1 |
|---|---:|---:|---:|
| Saved native 26-case control | 14/26 | 0.580513 | 0.633333 |
| New paid complete-original-prompt scientific head | 17/26 | 0.682436 | 0.710256 |
| Deterministic categorical scope guard replay | 18/26 | 0.708718 | 0.697436 |
| Paid original-PDF table augmentation | 18/26 | 0.703590 | 0.671795 |

- Paid head: 39 physical requests, $0.073314348. Four improvements, one categorical regression (q154); **raw head rejected for unguarded deployment**. Corrected mechanisms include source operand/scale calculations, scalar/pair serialization, source-supported Boolean reasoning and exact categorical entity pairs.
- Scope guard preserves an already source-supported minimal native term when a categorical rewrite strictly broadens it. It restores q154 without question-ID rules. The 18/26 result is deterministic saved-response replay, **not independent accuracy**. Original-source operands and changed cases were reviewed before production use.
- Lossless serialization converts an existing explicit True/False verdict to 1/0. It selects an exact expanded source term instead of a redundant matching acronym/level descriptor under a declared noun-phrase length limit. First-production replay improves 5/8 to 7/8, zero paid calls. These gains do not imply new scientific conclusions.
- Native original-PDF cells/headers/bboxes and repeated-header label grouping were implemented/tested. Blind augmentation of all native-retrieved pages produced 131 table packets, 38 new physical requests ($0.075657690), unchanged correctness and worse Citation F1. **Retention fails: keep PDF tables experimental/off in production.** No chart-pixel numerical reading is credited.
- [26-case paired outcomes](scientific_26_per_question.csv). Large table context raises cost/latency and citation distractors; narrower evidence selection needs a separate controlled experiment rather than automatic promotion.

## Actual end-to-end development measurements

Both cohorts were selected by ID hash without labels/reference hints, excluding protected partitions, saved input exposures and canonical paid-journal IDs. They are disjoint. Every cohort froze all predictions before official scoring. They are small permitted development samples, not the 64 locked or 49 frozen evaluation questions. Undocumented prior exposure cannot be certified.

| Cohort / candidate | Correct | Official score | Citation F1 |
|---|---:|---:|---:|
| First fresh 8 — native control | 4/8 | 0.575000 | 0.750000 |
| First fresh 8 — source-bound production head | 5/8 | 0.693750 | 0.875000 |
| Disjoint fresh 8 — native control | 2/8 | 0.295833 | 0.291667 |
| Disjoint fresh 8 — serialized production head | 5/8 | 0.668750 | 0.750000 |

Both production comparisons have zero regressions on previously correct native cases. Costs: $0.031425486 and $0.026116420. Configurations differ by serialization, so no silently pooled accuracy claim. [Fresh paired outcomes](production_fresh_per_question.csv), [pipeline latency](production_latency.json).

Current valid measured production correctness is **5/8 (62.5%) in each fresh cohort**, not 90%+. First cohort failures: Gemma2/BLOOM source-unit/table proof binding, Boolean serialization, overlong equipment phrase. Serializer repairs the latter two in exposed replay. Second cohort: one missing supporting passage, two source-supported categorical predicates include unnecessary surrounding words (`scaled back` and `reducing the scale`); one correct value has incomplete citations. No question-specific lexical hack is installed.

## Readiness, fidelity and regressions

- Linux host verified: gpu154-4029GPTRT2. Source/tests/research/native stores were inspected on the real filesystem; protected scorer SHA remains unchanged. Original native vault hash after both production runs equals its pre-run hash.
- Python 3.11 project venv, CPU-only Torch; original Jina dynamic-code caches must be selected before Transformers import. The first production startup exposed a missing cache environment and made **zero paid calls**; the narrow runtime fix uses the already verified cache, not a download/rebuild.
- 217 offline tests pass. These tests/replays are not independent accuracy. Existing tokenizer/deprecation warnings are disclosed rather than silently changing native tokenization or Score.py.
- Single writer is explicit **USER-confirmed Windows inactivity**, not a fabricated Windows process observation. No reset/clean/checkout/commit/push; old modifications and all historical predictions/receipts remain preserved.
- Source-bound provider receipt uses the official zero per-request fee cap, original token price ceilings, no fallback and required parameters. Actual paid provider/model is recorded per response; historical serving-provider/quantization variability limits architecture-only causal attribution.
- Figures/charts: answer-bearing text/captions only. Full symbolic equation extraction and pixel-derived numerical evidence remain absent. No claim that the original four full multimodal fidelity gates all passed.

## Accounting — one global authorization

- Known authenticated cumulative actual cost: **$0.518379522** = canonical completed $0.488450090 + known legacy actual $0.029929432.
- Carried uncertain legacy reservation excess: **$0.162631000**, still held; no blind q565/uncertain-work retry.
- Conservative global liability: **$0.681010522**. Remaining operational allowance: **$1.118989478**. Safety reserve **$0.20** remains untouched; global authorization remains **$2.00**, not reset.
- Newly spent this continuation: **$0.237883148**, including the $0.031369204 interrupted prompt-reader error below. [Exact ledger reconciliation](SCIENTIFIC_CONTINUATION_ACCOUNTING.json).

## Preserved operational correction

An AST reader initially omitted the frozen `SYSTEM +=` schema-example suffix. The partial Linux variant made 18 completed requests, produced 11 checkpoints and cost $0.031369204 before source revocation stopped further dispatch. It is preserved under `answer_contract/linux_live`, excluded from all accuracy comparisons, and never relabeled as the original protocol. A tested literal-suffix reader restored the entire original prompt in the separate complete 26-case run. A failed intermediate path probe also created an empty scratch vault under `answer_contract/kohaku_index`; it is not the genuine index, is not used, and was not a 122-PDF rebuild.

## Reproduce / resume

From the workspace, securely source the already ignored mode-600 key file with shell tracing off. No key is placed in source or command arguments:

```bash
set +x
. ./.env.openrouter
.venv/bin/python -m wattbot production-run \
  --output outputs/research/linux_migration_20261115/production_serialized_development \
  --authorization outputs/research/linux_migration_20261115/production_serialized_development/live_authorization.json \
  --ownership outputs/research/linux_migration_20261115/windows_single_writer_confirmation.json
.venv/bin/python -m wattbot production-evaluate \
  --output outputs/research/linux_migration_20261115/production_serialized_development
```

Completed checkpoints are skipped. Exact completed orphan responses replay only for unchanged candidate/question/request hashes; uncertain charges halt. Atomic checkpoints and exclusive run locks remain in place. The active policy is [serialized selection](production_selection_serialized.json); control rollback uses a native-only selection or the preserved source-native control path. [Source receipt](SCIENTIFIC_CONTINUATION_RECEIPT.json).

## Remaining work toward 90%+

This is **not the entire mission finished**. The requested frozen comparison, backbone decision, implemented mechanisms and real production measurements are delivered; the 90%+ objective is unmet. Highest-value next controlled mechanisms are native exact-passage/query recovery and minimal categorical predicate selection, followed by selective—not blind—table evidence. Quantitative figures and equation structure require source-grounded adapters and their own measurement before deployment. Preserve the locked/frozen questions and existing single budget; do not spend merely to repeat completed evaluations.
