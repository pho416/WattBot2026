# Prospective paired native evaluation protocol

## Selected comparison

Compare the physical BD baseline with BD + the selected current Stage 10A source-span completion mechanism. Keep the same planner result, model route, output contract, scorer, and query order within each pair. Freeze exact code/config and independently verified evidence requirements before any provider call. Primary metrics: Answer Accuracy, Official Score, paired wins/losses/ties, and incorrect nonblank regressions. Secondary: Citation F1, evidence completeness, baseline retention, exact token/context overhead, and inference cost.

## Untouched cohort gate

The supplied full-development training file has 245 distinct IDs. A read-only scan of its ID column against prior exposure artifacts finds 245 exposed and **0 eligible untouched IDs**. The frozen Stage 8F split has 21 sampled IDs, all within the exposure set. No untouched cohort IDs can therefore be frozen from currently authorized development artifacts. Do not use the campaign’s 24 questions or protected blind holdout. A data owner must supply or explicitly designate an untouched development cohort before this protocol can be frozen for calls.

After a cohort of N unseen questions is designated, independently annotate sufficient source spans and scope relations from authenticated PDFs before model calls, and freeze the IDs plus those annotations. Planned physical calls are **3N** without request-deduplication credit: N shared planners + N BD answers + N BD+C2 answers. Current N=0, therefore currently executable calls=0. Do not substitute the 24 exposed questions.

## Frozen implementation and accounting

- Mechanism: `KEEP_STAGE10A`, current authenticated opt-in span recovery.
- Route assumption from the completed campaign: `deepseek/deepseek-v4.1-flash-1017`, Wafer; max outputs 512 planner / 4096 answer; archived input/output ceilings $0.038/$0.50 per million. Verify route, maximum context, tokenizer, and pricing in a fresh preflight before use.
- Exact code/input hashes for this offline decision are in `BUILDER_REPLAY_RECEIPT.json`. Freeze the new cohort manifest, current C2 code/config, BD prompt, planner cache policy, `Score.py`, and provider route into a new campaign receipt before any call.
- No compatible local tokenizer or valid token accounting is verified: all measured local token counts are `UNKNOWN_NO_COMPATIBLE_LOCAL_TOKENIZER`. Request bytes do not establish tokens. Therefore a worst-case provider-dollar exposure is **not currently calculable** and the next paid evaluation remains blocked until the tokenizer/provider token bound and prices are independently verified. Use 3N calls as the call bound; do not infer a budget from byte counts or historical campaign spend.

## Authorization and rejection criteria

The current SharedBudget read-only snapshot is 0.683102219 working / 0.883102219 hard dollars remaining, with 0.010526346 accepted unreconciled liability and zero pending reservations. These balances do not authorize a new campaign. Existing `CAMPAIGN_AUTHORIZATION.json` is `dispatchable=false` and scoped only to `option_c_6e7b8f003a29`. A new campaign-scoped authorization and a current preflight are required.

Accept C2 as a native challenger only if it improves independently annotated evidence completeness without source-scope errors, preserves all BD evidence, and does not increase incorrect nonblank regressions or materially reduce Official Score/accuracy. Freeze predictions before opening labels. Use no blind holdout labels without explicit authorization.
