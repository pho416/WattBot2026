# WattBot 2026 runtime status

15 November 2026. **Step 6 is complete. Steps 7-8 are continuing through controlled implementation and measured evaluation.** No confirmed accuracy winner was established.

## Completed real backbone comparison

The frozen 18-question confirmation produced 54 genuine predictions and passed the source-preservation audit. The unchanged official scorer measured:

- PaperQA2: score 0.594074; correct 10/18; citation F1 0.637037.
- KohakuRAG: score 0.594074; correct 10/18; citation F1 0.637037.
- Repaired WattBot: score 0.283333; correct 4/18; citation F1 0.333333.

PaperQA minus Kohaku: paired score difference 0; 95% bootstrap interval [-0.130556, 0.149074]. The predeclared PaperQA confirmation rule fails. Kohaku is the **working provisional backbone** for improvement because it ties confirmation accuracy with lower cost ($0.027129334 versus $0.080511758) and median question latency (5.45 versus 166.70 seconds). This is an operational working choice, not a confirmed accuracy superiority claim.

See the [complete Step 6 report](backbone_duel_20261114/STEP6_BACKBONE_RECOMMENDATION.md), [official results](backbone_duel_20261114/confirmation/paired_evaluation.json), [per-question evidence and classifications](backbone_duel_20261114/confirmation/mechanism_evidence.json), and [source audit](backbone_duel_20261114/confirmation/source_fidelity.json). The original eight cases remain separate historical development evidence.

PaperQA q083 and q482 hit recorded 500-second wall-clock limits. Original q516 instead hit its 12-step cap at 226.473 seconds under a 300-second timeout. Preserved q342 operational failures were caused by a secondary request-count bound and a sandbox socket denial. All 37 predictions complete before recovery stayed byte-for-byte unchanged.

## Active controlled improvement

A source-coordinate answer stage is implemented in [scientific.py](../../wattbot/scientific.py), with explicit model-assessed operand/scope/header judgments and deterministic number, dimension and arithmetic checks. It is experimental and has **not been promoted on test counts**. The first ablation uses the existing 26 exposed development cases and immutable saved native retrievals, isolating the answer stage. All new predictions must freeze before grading. Native fallback is preserved when proof verification is unavailable, avoiding blanket false abstention.

The first worker completed two paid proof attempts for q562, then failed while saving because its checkpoint directory was absent. Both authenticated responses and charges were preserved. The [operational recovery](backbone_duel_20261114/answer_head/operational_recovery.json) permits only exact request-hash-bound response replay for q562, with zero new calls for that recovery. The corrected runner then continues genuinely incomplete cases with unchanged scientific settings.

- [Answer-stage protocol](backbone_duel_20261114/answer_head/protocol.json)
- [Active progress](backbone_duel_20261114/answer_head/progress.json)
- [Worker PID](backbone_duel_20261114/answer_head/resumed_worker.pid)
- [Worker stdout](backbone_duel_20261114/answer_head/resumed_worker.stdout.log)
- [Worker stderr](backbone_duel_20261114/answer_head/resumed_worker.stderr.log)
- [Resumable runner](backbone_duel_20261114/scientific_comparison.py)

Do not start a duplicate worker or change authorized source while it is active. Failed/unknown paid requests require reconciliation. Successfully saved predictions are skipped. The original source snapshot and previous authorization remain preserved.

## Budget and integrity

Settled liability after Step 6 was $0.349181600. After the first two answer-stage requests it was $0.352170858; the [canonical shared ledger](backbone_api_budget/global_budget.json) is authoritative while the experiment runs. The global hard cap remains $2.00, working ceiling $1.80 and reserve $0.20. The secondary count allowance is 4,096 aggregate requests. Every physical inference attempt uses pre-dispatch reservation and authenticated provider cost accounting; legacy conservative liabilities remain included.

The full 122-PDF Kohaku index and Jina configuration remain unchanged. The 64 locked development questions, 49 frozen validation questions, official scorer and historical predictions remain preserved. No new phase/version project, commit or push. No claimed 90% accuracy, independent improvement or full validation result exists yet.
