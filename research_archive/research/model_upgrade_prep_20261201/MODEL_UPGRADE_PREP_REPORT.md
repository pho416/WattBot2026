# Model-upgrade and cross-model probe preparation

No paid provider calls and no local inference were run. Cumulative committed spend remains **$0.571698360**, including q057 once. All model prices below are historical local snapshot values, not current quotes or proof of endpoint availability. Reconfirm model availability, route, capabilities, current prices and any model-specific pricing tiers before a future run.

## Existing M1 wiring

The frozen requests use model `deepseek/deepseek-v4.1-flash-1017` via OpenRouter `https://openrouter.ai/api/v1/chat/completions`, pinned to `wafer/us` with fallback disabled. The recent sequential experiment runner imports a hardcoded model from `repro/m1_scn/auto_p3_safe_dispatch.py`; its endpoint checker rejects other models and validates the Wafer route against prompt $0.036/million, completion $0.50/million, request $0, context ≥1,048,576 and output ≥16,384. It does not provide a safe generic model CLI override. The separate Stage 15 builder accepts a target model and reasoning configuration, but uses its own pricing and budget logic.

Frozen body fields: `temperature=0`, `reasoning={"effort":"medium"}`, `max_tokens=8192`, `stream=false`, `usage.include=true`, and provider `max_price` in USD/million. There is no `response_format` field; the system/user prompt requests JSON and `parse_native_answer` enforces the frozen output contract. The recent runner requires `finish_reason=stop`, one choice, exact model and provider, and immediate actual-cost settlement from `usage.cost`; errors stop without retry. Other providers may differ in reasoning controls, JSON support, temperature, output limit, context, route identity and pricing. Do not assume the frozen Wafer routing or M1 price ceiling is valid for another model.

The recent reservation is **$0.041844736** = 1,048,576 × $0.036/million + 8,192 × $0.50/million. A durable entry reserves before transport, settled cost releases the remainder, and unresolved transport retains uncertainty; guard requires committed + reservation ≤ cap. This number is M1-specific and cannot safely be reused for a more expensive model. Some older Stage 15 runs instead use wire-size input estimates plus framing.

Provider usage records expose `prompt_tokens_details.cached_tokens`. Two repeated q009 calls each recorded 26,240 cached prompt tokens and distinct generation IDs; this is input-prefix caching, not response reuse and not a guarantee of independent generation. The local snapshot lists M1 cached input at $0.010/million; the recorded provider may apply other prices or cache-write charges, so costs must use actual usage/cost.

## Isolated harness

`experiments/model_probe_v1/harness.py` defaults to offline-only. It accepts `--model` and `--prompt-variant {baseline,m1_scope_v2}`, loads only caller-specified exposed cohort IDs, verifies the frozen archive hash, preserves user messages, reuses the frozen parser, grounder and official scorer, and records sequential reservation, raw response, usage, actual cost, finish reason and evaluation. A future explicit `--live` invocation additionally requires a new ledger, a named route, model-specific prices, a context ceiling, cap and reservation; it checks the provider endpoint and stops on a guard, transport or parsing failure. The baseline request is unchanged except for the necessarily replaced model and explicitly supplied provider/rate fields; v2 also appends its opt-in system addendum. This is a probe tool, not a model compatibility certification.

The live code is prepared, not executed. The conservative per-call bound uses the explicitly supplied maximum input context and full 8,192 output at supplied prices. The hard-coded starting spend is a snapshot and must be reconciled against all subsequent commitments before any future run; do not run against stale accounting. Models must support the frozen reasoning/temperature and JSON instructions, or the harness must be separately adapted and reviewed. No cache discount is relied on for the reservation.

Offline verification: `PYTHONDONTWRITEBYTECODE=1 ... -m pytest -q -p no:cacheprovider experiments/model_probe_v1/test_harness.py` → **2 passed**. A saved response was returned by an injected mock, parsed, grounded and scored; a separate budget test verified that no transport is called if the reservation exceeds the cap.

## Recorded model prices

Historical snapshot: `outputs/research/stage15_native_reasoning/stage15_20261126/openrouter_models_snapshot.json`. Rates are $/million tokens; cache writes, tiered pricing, per-request charges and model-specific reasoning billing may add costs. These are candidates from the snapshot, not current verified recommendations.

| Model ID | Input | Cached input | Output |
|---|---:|---:|---:|
| `deepseek/deepseek-v4.1-flash-1017` | 0.036000000 | 0.01000000 | 0.5000000 |
| `deepseek/deepseek-v4-pro-0813` | 0.111000000 | 0.097000000 | 4.44000000 |
| `openai/gpt-5.2` | 1.75000000 | 0.175000000 | 14.000000 |
| `anthropic/claude-sonnet-4.6` | 3.000000 | 0.3000000 | 15.000000 |
| `google/gemini-2.5-pro` | 1.25000000 | 0.125000000 | 10.00000 |

## Token sizing and scenario costs

The following are **local M1-tokenizer message-content counts**, not provider-reported tokens for alternative tokenizers; framing overhead is excluded. Baseline frozen system prompt is used. v2 adds tokens, so its cost differs. Counts and calculations are exact for these inputs and stated assumptions, not exact expected future bills. Output assumes **1,024 tokens/call**, including reasoning; no caching or cache writes are assumed. Output limits, output length, pricing, provider tokenization, routing and tier rates can change the result.

| Probe QID | Local input tokens |
|---|---:|
| q029 | 41824 |
| q052 | 32356 |
| q009 | 26154 |
| q252 | 27388 |
| q183 | 26005 |
| q061 | 37751 |
| q176 | 24349 |

Seven-question total: **215,827** input tokens. All 59: **1,850,585** input tokens per full pass; mean **31365.85** per question, median **29,413**. The 59-question set is the existing exposed cohort.

### Seven-call single sample and full replacement

Full-replacement scenarios uniformly apply 3.2 or 3.5 calls per question: 188.8 or 206.5 expected calls, respectively. These are expectation scenarios, not integer execution manifests or an observed tolerance-E5 stopping rate. The 59-question total and 1,024 outputs are scaled by the same factors.

| Model | 7 calls | 59 × 3.2 | 59 × 3.5 |
|---|---:|---:|---:|
| `deepseek/deepseek-v4.1-flash-1017` | $0.011353772 | $0.309852992 | $0.338901710 |
| `deepseek/deepseek-v4-pro-0813` | $0.055782717 | $1.515718320 | $1.657816912 |
| `openai/gpt-5.2` | $0.478049250 | $13.069912800 | $14.295217125 |
| `anthropic/claude-sonnet-4.6` | $0.755001000 | $20.665584000 | $22.602982500 |
| `google/gemini-2.5-pro` | $0.341463750 | $9.335652000 | $10.210869375 |

### Cross-model scenarios

No cross-model policy or trigger rate has been measured, and mixing models requires a separately specified voting, stopping and tie-breaking rule. For illustration only: 3 M1 calls on each of 59 questions, then one stronger-model call on 10%, 25% or 50% of questions. Triggered cases are assumed to have average input length; no cached input is assumed. Fractional calls are expected values.

| Stronger-model candidate | 10% triggered | 25% triggered | 50% triggered |
|---|---:|---:|---:|
| `deepseek/deepseek-v4-pro-0813` | $0.337853378 | $0.408902674 | $0.527318168 |
| `openai/gpt-5.2` | $0.698921955 | $1.311574118 | $2.332661055 |
| `anthropic/claude-sonnet-4.6` | $0.936286680 | $1.904985930 | $3.519484680 |
| `google/gemini-2.5-pro` | $0.582226305 | $1.019834992 | $1.749182805 |

The common 177-call M1 component is **$0.290487180**; stronger-model calls are incremental. A split-triggered policy may instead need more M1 samples or multiple stronger calls, so these scenarios are not an Exact E5 cost forecast. The existing $0.615 cap leaves **$0.043301640** in total headroom, before any reservation; these estimates do not authorize dispatch.

The manifest records new files and baseline hashes; prior frozen files were checked against the earlier saved manifest.
