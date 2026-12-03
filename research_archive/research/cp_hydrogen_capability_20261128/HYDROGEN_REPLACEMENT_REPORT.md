# Gemini 4 Hydrogen High challenger preparation

One active challenger is prepared: **Gemini 4 Hydrogen, requested High**, on the same 12-question cohort and frozen CP evidence. The previous Gemini 3.1 Pro candidate is superseded for this preparation but its historical preparation artifacts are preserved. There is no paid authorization, no inference, no new batch infrastructure, no CP change, no q057 reservation change and no Stage 19.

## Model, effort and compatibility

The public OpenRouter model metadata lists `google/gemini-4-hydrogen` with mandatory reasoning and supported levels low, medium, high and xhigh. Google likewise documents High as a supported, recommended/default Hydrogen thinking level. The prepared request explicitly sets `reasoning.effort=high`; this is a requested setting supported by published metadata, **not runtime attestation of the provider's effective computation**. OpenRouter describes direct effort-to-thinking-level mapping for Gemini 3, while the source inspected does not explicitly attest the Gemini 4 translation on this exact route. No paid test was made. Confirm actual provider/model/usage in any later authorized run and do not claim measured high reasoning merely from a request field.

OpenRouter's live listing shows `google-ai-studio` active with 1,048,576 context and 65,536 maximum output; `reasoning`, `max_tokens` and `temperature` are listed as supported. The native 8,192 output cap and temperature 0 are retained. Model listing does not verify account access or actual server-side behavior. Google notes higher thinking levels may use more output tokens. Hydrogen's tokenizer, hidden framing and high-effort output distribution are unmeasured; M1 token counts are only a planning proxy. The strongest proxy input is about 52,318 tokens; maximum wire body is 178,465 bytes, below the existing 256,000-byte guard. These are not verified Gemini token counts, and no evidence was truncated.

All 12 standard-request bodies in `HYDROGEN_STANDARD_REQUESTS.jsonl.gz` have complete canonical and wire SHA-256s. Exact comparison to each frozen pinned CP base shows unchanged full system/user messages, evidence ordering, source IDs, tables and visual observations, native instructions, answer/citation contract, serializer, temperature, output cap and usage flags. Only model, provider routing, and requested reasoning effort change. Actual provider-level transformations, parameter handling and citation-grounding behavior remain to be assessed during an authorized evaluation.

## Pricing comparison

Public OpenRouter snapshots show these input/output prices per million tokens:

| Candidate | Standard | Batch | Important distinction |
|---|---:|---:|---|
| Hydrogen | $1.50 / $7.50 | $0.75 / $3.75 | Standard uses pinned Google AI Studio; batch listing uses Google Vertex asynchronous Batch API. |
| Gemini 3.1 Pro Preview | $2 / $12 below 200k prompt tokens; $4 / $18 at the listed long-prompt tier | $1 / $6 below 200k; $2 / $9 at long-prompt tier | Previous prepared candidate; endpoint, rates and effort differ. |

Hydrogen has lower nominal token prices, but **total task cost and answer quality are not established**: High may use more reasoning tokens and tokenization may differ. Vendor-reported benchmarks differ in workload and setup and do not prove superiority on this corpus. Batch is a price comparison only: the exposed listing uses asynchronous OpenRouter Batch API and a different provider; no batch requests, infrastructure or automatic batch execution were built. Standard sequential execution remains the prepared route.

## Staged standard-route cost and safety

Frozen order preserves Batch 1 q009/q029/q052/q176/q004/q112 and Batch 2 q183/q190/q061/q150/q264/q252. Batch 2 requires review of Batch 1 and separate authorization.

| Stage | Standard expected | +10% | Batch price comparison expected | Conservative next reservation | Projected sequential peak |
|---|---:|---:|---:|---:|---:|
| Batch 1 | $0.360409 | $0.396450 | $0.180204 | $1.634304 | $1.948337 |
| Batch 2 independently | $0.390708 | $0.429779 | $0.195354 | $1.634304 | $1.968781 |
| All 12 | $0.751117 | $0.826229 | $0.375558 | $1.634304 | $2.329190 |

Expected cost uses the same per-question M1-based input proxy (1.25× 43 historical native token observations) and native billed output including reasoning, at the listed Hydrogen prices with no cache discount. It is an empirical proxy, not a Hydrogen High measurement; the 10% buffer is not a hard cap or guarantee. Under the same token-use assumptions, the earlier 3.1 Pro standard estimate was $1.014962, and its batch pricing would produce $0.507481; these cross-model figures cannot predict actual output lengths. Batch 2's independent peak excludes actual Batch 1 settled costs; cumulative budgeting must include those costs.

The safety reservation is entire advertised context at $1.50/M plus 8,192 output at $7.50/M = **$1.634304**, deliberately overcounting shared context. Sum of six reservations is $9.805824; sum of 12 is $19.611648, not expected spend. This reservation depends on current endpoint pricing, enforced output cap including reasoning and routing; provider-side token framing and account charges have not been verified. For a future run, recheck endpoint and price limits, enforce the separate authorized hard cap, settle actual cost before every request, and stop if the next reservation cannot fit or execution is uncertain. Existing q057 $0.008842312 remains separate and untouched.

The frozen existing `MODEL_CAPABILITY_GATES.json` remains unchanged. Historical M1 medium baseline comprises all 43 exact-body responses; each question is equally weighted. Report score, accuracy, citation metrics, flips, unique recoveries, false abstentions, oracle headroom and limitations; no automatic promotion. q004 historical regression is unwaived. Focused tests: `python -m pytest -q tests/test_hydrogen_capability_prep.py tests/test_prompt_placement.py` — 4 passed. Tests establish request-layer integrity, not semantic support or provider execution.

Primary sources: Google thinking-level documentation https://ai.google.dev/gemini-api/docs/thinking ; Hydrogen model card https://deepmind.google/models/model-cards/gemini-4-hydrogen/ ; standard listing https://openrouter.ai/google/gemini-4-hydrogen ; batch listing https://openrouter.ai/google/gemini-4-hydrogen:batch . Public endpoint snapshots in this directory record the metadata used.
