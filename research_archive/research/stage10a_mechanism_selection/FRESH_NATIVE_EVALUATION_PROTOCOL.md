# Prospective fresh native evaluation protocol (not authorized or executed)

## Cohort and freeze

Use a newly selected, previously untouched development cohort only. Exclude all 24 questions from `option_c_6e7b8f003a29`, all questions exposed to mechanism development, and any reserved blind holdout. Freeze cohort IDs, independent source requirements, the exact selected mechanism and the matched BD baseline before any provider call. A data-owner check is required to establish the eligible cohort size N; it was not frozen in this audit.

Run paired arms with the same question, planner output and other settings: (1) BD native-only baseline; (2) BD plus the selected evidence-recovery mechanism. Share one planner result per question across the paired arms only if the existing campaign policy permits it. Conservative physical-call count is **3N** (N planner + 2N answer calls), with no cache-deduplication credit. If planners are already validly frozen and reusable, the answer-only increment is **2N**. No proof calls are included; if proof is required by the current campaign protocol, add the exact authorized proof count before freezing.

For a 24-question illustration only, 72 physical calls would be required with fresh planner calls and no answer-request deduplication. This is not the selected cohort and these 24 are exposed, so they must not be reused.

## Metrics and accounting

Primary: Answer Accuracy, Official Score, paired wins/losses/ties, incorrect nonblank regressions. Secondary: Citation F1, independently verified evidence completeness, exact serialized input/output tokens, context overhead, inference latency and cost. Freeze one compatible provider tokenizer/accounting method and model context limit. The local Stage 10A receipt reports token counts as `UNKNOWN_NO_COMPATIBLE_LOCAL_TOKENIZER`; request bytes cannot substitute. Therefore a valid worst-case token exposure or cost ceiling cannot currently be computed. This is a release blocker for paid evaluation.

## Budget and authorization

The completed campaign report records remaining campaign authorization of $1.934672180 and SharedBudget working/hard capacity of $0.683102219/$0.883102219 at campaign completion. Those historical balances are not new authorization for this experiment. The audit made no budget changes or calls. Obtain a new campaign-scoped authorization and reconcile it against the current append-only SharedBudget immediately before any future run.

## Required next gate

First complete the frozen N and K serializer comparisons below. Then freeze the untouched cohort, exact provider tokenizer/accounting, context guard, maximum output tokens, proof policy, and campaign-scoped cap. Execute no native calls until a reviewed preflight proves `3N` worst-case calls and token exposure fit the authorized cap.
