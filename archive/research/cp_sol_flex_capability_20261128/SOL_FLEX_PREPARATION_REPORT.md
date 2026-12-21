# GPT-6.1 Sol Medium on OpenAI Flex: staged preparation

**Sole active challenger:** `openai/gpt-6.1-sol`, requested medium reasoning, pinned to OpenRouter `openai/flex` with fallback disabled. The previously prepared Gemini and Hydrogen candidates are superseded; their historical artifacts remain intact. No paid calls were made, no Stage 19, no CP change, and q057's $0.008842312 reservation remains separate and untouched.

## Endpoint and compatibility

The public OpenRouter endpoint snapshot lists `openai/flex` active with 1,050,000-token context, 128,000 maximum output and support for `reasoning` and `max_tokens`. Public model metadata lists `medium` among its supported reasoning efforts. The request explicitly asks for medium. Listing metadata does not prove account entitlement, actual successful execution, or server-side treatment of settings. OpenAI's own Flex documentation describes slower service and possible resource unavailability. Do not retry uncertain requests without separate authorization.

A material compatibility difference: the endpoint **does not list temperature as supported**. Frozen native M1 includes `temperature: 0`; the Sol request omits that unsupported field and therefore cannot guarantee matching temperature or deterministic behavior. Keeping an unsupported parameter might cause rejection or silent dropping and would not establish equivalence. This is a model/provider/configuration comparison, not a pure model-only experiment.

All 12 frozen request bodies in `SOL_FLEX_REQUESTS.jsonl.gz` retain byte-for-byte identical native system/user messages, original CP evidence and order, source IDs, visual/table descriptions, placement correction, native instructions, answer/citation contract, existing serialization, requested medium reasoning, output cap 8,192, stream and usage settings. The only submitted-body differences are model, provider and omission of temperature. The route pins `openai/flex`, disables fallback, requires supported parameters and sets prompt/completion max prices of $2/$7.50 per million. The max-price filter does not itself cap all account charges or independently enforce the separate cache-write rate; recheck route, tier, price and actual billing before dispatch. All 12 wire and canonical hashes are frozen. Largest wire request is 178,462 bytes, below the 256,000-byte guard. Sol's exact tokenizer and provider-side framing were not measured; actual context fit and output behavior remain to be established without truncating evidence.

## Published prices and cost planning

The endpoint snapshot lists Flex prompt $1/M and completion $5/M, with a >=272,000-prompt-token override of $2/M and $7.50/M. It also lists cache-write $1.25/M at the normal tier and $2.50/M at the long tier. The empirical planning proxy uses per-question M1 actual token usage across all 43 exact-body baseline observations, 1.25× for unknown Sol input tokenization, native billed output including reasoning as an output proxy, and **$1.25/M input** as if all input paid the published normal cache-write rate (no cache-read discount), plus $5/M output. Sol-specific input and output distributions are unknown. This proxy and its 10% buffer are not hard spending guarantees; the unverified prompt-tier assumption can change prices.

| Stage | Questions | Expected | +10% | Conservative next reservation | Projected sequential peak | Sum reservations |
|---|---|---:|---:|---:|---:|---:|
| Batch 1 | q009, q029, q052, q176, q004, q112 | $0.295753 | $0.325328 | $2.686440 | $2.943886 | $16.118640 |
| Batch 2 independently | q183, q190, q061, q150, q264, q252 | $0.321757 | $0.353933 | $2.686440 | $2.962141 | $16.118640 |
| Both | all 12 | $0.617510 | $0.679261 | $2.686440 | $3.257895 | $32.237280 |

Batch 2 requires review of Batch 1 and separate explicit authorization. Its independent peak excludes Batch 1's actual settled spend. Peaks are maximum expected prior settlements plus the next reservation, not guarantees of completion. A future cumulative cap must include actual spent and unresolved reservations.

The separate conservative per-request reservation is full advertised 1,050,000-token context × $2.50/M (the highest listed long-tier cache-write rate) + 8,192 output × $7.50/M = **$2.686440**. This deliberately double-counts shared context/output and is not expected expenditure. OpenAI documents cache writes as rates for the relevant input tokens, not additional surcharges on top of ordinary input; the estimate still requires verification that OpenRouter Flex's translated settings and reported usage follow the assumed accounting and ceilings. This reservation is conditional on output caps and pricing enforcement; no unverified request-specific tokenizer bound is used. Actual committed spend must be checked before every dispatch, settled sequentially and stopped on an uncertain request or insufficient next-reservation headroom.

## Evaluation and limitations

The cohort, staged 6+6 split, 43-response native distributions and existing `MODEL_CAPABILITY_GATES.json` are unchanged. Compare official score, accuracy, citation metrics, positive/negative flips, unique recoveries, baseline preservation, false abstentions, both genuine NA cases, and empirical scorer-oracle headroom. Use equal question weighting, report all failures and scientific source support separately from scorer agreement. q004's historic regression remains unwaived; the four accepted CP displacement exceptions remain. One new output per exposed question versus historical noncontemporaneous native distributions cannot establish a robust model ranking or isolate model capability from serving/configuration differences. No automatic promotion, selector, or new challenger.

Focused verification: `python -m pytest -q tests/test_sol_flex_capability_prep.py tests/test_prompt_placement.py` — 4 passed. Public endpoint and model snapshots and full request SHA-256 identities are retained in this directory. No paid requests are authorized until a later explicit budget authorization.

Primary documentation: https://openrouter.ai/openai/gpt-6.1-sol ; https://developers.openai.com/api/docs/guides/flex-processing ; https://developers.openai.com/api/docs/guides/prompt-caching ; https://developers.openai.com/api/docs/models/gpt-6.1-sol .
