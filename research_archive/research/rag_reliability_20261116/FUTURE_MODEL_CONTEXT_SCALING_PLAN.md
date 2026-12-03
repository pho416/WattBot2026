# Future model and context scaling plan — proposal only

No model, provider, decoding setting, context/page/request budget, or inference spend changes are made in this implementation. Any experiment below needs a separate explicit budget decision and run-specific authorization before dispatch.

## Experimental sequence

1. **Lock a reproducible control.** Freeze source/PDF/index hashes, question-only inputs, prompt and feature policy; use the current DeepSeek Flash model, temperature 0, reasoning disabled, and existing request/page/attempt caps. Preserve raw request/response, provenance, checkpoint and cost receipts. Unknown charges halt and are reconciled.
2. **Separate exposed diagnostics from evaluation.** Keep q222/q243/q133 and all previously exposed cases in a diagnostic cohort. Use only permitted development questions for tuning. A separately authorized, untouched permitted cohort must be reserved for final comparison; never read the 64 locked development labels, 49 frozen validation labels, or unavailable test gold.
3. **One-factor model comparison.** Compare current DeepSeek Flash to one stronger reasoning model while keeping retrieval, packet selection, prompt, context/request limits and output caps fixed. Verify current model route/pricing from primary provider metadata at experiment time. Do not share or widen the current API allocation.
4. **One-factor context comparison.** With model and prompt fixed, compare the present serialized byte/page limits to a predeclared modest increase and a bounded adaptive-recovery condition. Preserve the existing source packets and test non-truncating request serialization. Change only one cap per arm; calculate worst-case authorization before dispatch.
5. **One-factor proof-budget comparison.** Hold model and context fixed; compare the current output/attempt budget to a predeclared larger proof budget. Track whether extra reasoning improves required-fact coverage or merely increases prose/unsupported claims. Never raise retries automatically for unknown charges.
6. **Only then test combinations.** Combine a stronger model with larger context/recovery only if its isolated arm shows benefit and a new budget covers the maximum. Use paired question-level comparisons and repeated runs where model output varies at temperature 0.

## Metrics and gates

Report answer accuracy on authorized labels, citation correctness/precision/recall, answerable-question false abstention, unsupported-answer rate, required-evidence coverage, entity/model/study/benchmark binding, source-coordinate correctness, table/footnote/unit preservation, prompt packet retention and target position, serialized bytes/token estimates, actual input/output tokens, latency, provider and request counts, and actual dollars. Separate each exposed diagnostic from the independent cohort.

Keep current proof acceptance strict. A higher model/context arm is rejected if answer accuracy rises by accepting unsupported cross-study values, if citation correctness falls, or if it exceeds its request/cost limit. Promote no feature from saved-proof replay or deterministic prompt assembly alone.

## Resource and spend governance

- Re-read provider model availability and prices at the time of any future study; prices/routes are time-sensitive.
- Before each arm, write and review a run protocol, maximum physical calls, maximum request/output bounds, dollar cap, reserve, stop conditions, question cohort, owner/single-writer receipt, and expected latency window.
- Require explicit new user authorization for any paid smoke or full permitted-development run. No automatic retry after an unknown request outcome.
- Do not run the 317-question inference, submit to Kaggle, change the production model, or enlarge the active budget as part of this plan.
