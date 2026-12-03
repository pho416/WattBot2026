# Staged Gemini preparation and offline diagnostic analysis

No Gemini execution ledger or response artifact exists from the interrupted prior turn; no paid call was made in this preparation. Frozen CP and the Gemini candidate requests are unchanged. The existing q057 reservation remains separate and untouched. No Stage 19.

## Reservation audit

The refreshed public OpenRouter endpoint metadata identifies `google-ai-studio`, active, 1,048,576-token advertised context and 65,536 maximum output; the request is pinned to it with fallbacks disabled and `max_tokens=8192`. The listing records $2/M input and $12/M completion for the standard tier and a `min_prompt_tokens=200000` override of $4/M input and $18/M output. The frozen provider max-price settings are $4/$18. OpenRouter says `max_price` filters providers by price; this is not a substitute for checking actual metered charges, tier overrides, routing, or account-level spending. Google documents a hard output limit including thought tokens for its API; OpenRouter documents that its output cap covers reasoning and visible tokens on most providers. The precise OpenRouter → Google AI Studio translation and all billed overhead were not independently measured on these exact requests.

A Google `countTokens` call would be a useful non-generation measurement, but no Gemini/Google API credential is present in this workspace, and OpenRouter request serialization and provider framing are separate from directly calling Google. Even a direct count is not documented here as a strict upper bound on final billed OpenRouter input including all framing; arbitrary padding or a 25% tokenizer proxy would be an assumption. Model-visible user/system messages and exact serialized wire bytes are known, but the Gemini tokenizer and all hidden framing are not. No safe request-specific billable-token bound has been established. Therefore **do not tighten the existing reservation** or assume every request stays below the 200k pricing tier. No evidence was truncated and no output cap was changed.

The retained reservation is 1,048,576 × $4/M input + 8,192 × $18/M output = **$4.341760 per request**. This deliberately counts full context as input and then adds maximum output, a conservative envelope rather than a realistic cost estimate. Its safety still depends on provider ceilings, price-tier behavior, enforced output cap and billing; these must be rechecked before any future dispatch. A price filter is not an account hard cap. The original $0.008842312 q057 reservation remains separate.

## Frozen staging and budget

`MODEL_CAPABILITY_STAGED_MANIFEST.json` preserves the 12 C request hashes, bodies and parameters, with the requested order. Batch 2 requires explicit review of Batch 1 and new authorization; it cannot dispatch automatically. Prior empirical proxy uses all 43 saved exact-body M1 input and billed completion counts (including reasoning), Gemini input assumed 1.25× M1 and output equal to native means, with no cache discount. It uses $2/$12 standard pricing for expectation only; Gemini tokenization, output length, prompt-tier eligibility and cache behavior are unmeasured. The 10% is a planning buffer, not a safety bound.

| Stage | Questions | Expected | +10% | Max next reservation | Estimated sequential peak | Sum of reservations |
|---|---|---:|---:|---:|---:|---:|
| Batch 1 | q009, q029, q052, q176, q004, q112 | $0.487885 | $0.536674 | $4.341760 | $4.767266 | $26.050560 |
| Batch 2, independently | q183, q190, q061, q150, q264, q252 | $0.527077 | $0.579785 | $4.341760 | $4.792576 | $26.050560 |
| Both, staged order | all 12 | $1.014962 | $1.116458 | $4.341760 | $5.280461 | $52.101120 |

The independent Batch 2 peak excludes whatever Batch 1 actually settled; any cumulative cap must include those actual costs. Each projected peak is the largest **expected** prior settled spend plus the next reservation, not a guarantee of completing a batch. Per-request actual committed spend and unresolved reservations must be checked before dispatch. No retries for uncertain requests. Neither batch is authorized here.

## Context sufficiency and local verifiability

These are exposed-case observations from the frozen CP prompts and existing passage/precision/visual audits, not claims that other unexamined evidence does not exist. “Sufficient” describes available information for a plausible interpretation, not unique ground truth.

| Case | Evidence in frozen CP and limitation | Local verification limit |
|---|---|---|
| q009 | GPT-3 energy and several U.S. household benchmarks are visible; different household definitions yield different ratios. Patterson is absent though secondary sources support energy. | Arithmetic and citation presence can be checked, but the question does not specify a unique benchmark; gold choice cannot certify the only scientifically valid interpretation. |
| q029 | Li U.S. average, AWS WUE and competing Talukder value are visible; hydro, geography, power denominator and scope differ. | Source/units and arithmetic can be inspected; deciding which scope the underspecified question requires needs judgment. |
| q052 | Luccioni prose reports range endpoint 2.9 and table mean 2.907. | Original table geometry and prose were checked; scorer rejects 2.907, although it is a source-reported mean. |
| q183 | Same 2.9 prose and 2.907 table mean; question asks average without specifying format. | No general rule is established for preferring one report form. |
| q176 | Child descent supplied the Ebert passage on transparency/accountability and downstream oversight. | Source supports the distinction; field granularity changes scorer outcome and does not itself prove factual error. |
| q004 | Source explicitly states over 40x and supplies 11,390 and 284. | Source comparison and derived ratio can be checked, but 40 vs 40.1 is an interpretation/precision choice; historical regression remains unwaived. |
| q190 | Several studies name CodeCarbon or other measurement tools. | Claim support can be checked within a named study; source IDs or topical matches alone do not identify the intended study. |
| q061 | General global and national PUE figures are present, but the audited sources do not establish a global 2023 AI-dedicated average. | Genuine-NA label is a benchmark judgment; a local scan cannot prove absence in every possible source. |
| q112 | AI text contains the metaphor “elephant in the room”; no animal-weight evidence was found in the provided context. | Genuine-NA case; source relevance rather than word overlap is essential. |
| q150 | Projected GPT-4o annual range and GPT-3 training denominator appear in sources. | Calculation is locally reproducible once scope and operands are supplied; source references can be valid alternatives to scorer references. |
| q264 | Map-category information appears in machine-generated visual observations in the CP prompt. | Reproduction can verify source tagging and stated count, but an original image/legend inspection is needed to authenticate the visual interpretation. |
| q252 | GAO expert 4-year GPU estimate, an internal 4-year assumption and other GPU/server lifetimes are present. | Source does not itself establish the exact 2024 population-average phrasing; scorer false abstention and scientific uncertainty are distinct. |

Existing `repro/stage18d/citation_mapping.py` checks visible IDs and lineage, explicitly not semantic entailment. `wattbot/operand_verification.py` can validate a supplied span/hash and local numeric or scope constraints, but depends on correct roles/proofs and explicitly does not prove entailment. Prior shadow probes showed missing operand roles and q150 misbinding risks. Neither component is an established answer selector, semantic verifier or justification to rewrite citations. No new verifier or selection module is implemented.

## Existing response complementarity and empirical oracles

For this section only, labels refer to the completed Reader comparison: **A** = all 43 native CP observations, **B** = the six original completed plus six repair-only Extractive Reader diagnostic responses, and **C** = 12 Semantic Reader responses. **Gemini C in the model-capability manifest has zero responses and is not part of these results.**

| Scorer oracle over observed responses | Correct questions / 12 | Mean per-question best official score |
|---|---:|---:|
| Native A alone | 10 | 0.8206 |
| A + extractive B | 10 | 0.8222 |
| A + semantic C | 10 | 0.8206 |
| A + B + C | 10 | 0.8222 |

Neither Reader supplies a scorer-correct answer where every native answer was wrong (q009/q029). Semantic q052/q183 corrections were already seen in native repeats. The only best-score increment comes from extractive q150 citation scoring; it is 0.02 on that question, or 0.0017 macro, with no new correct answer. This does not establish stronger semantic support: alternative references can be legitimate. The oracle uses scorer labels and cannot be used as a deployable selector. Sampling is unequal, historical, exposed and noncontemporaneous; no causal or population-level conclusion follows.

Historical oracle experiments front-loaded verified evidence without removing all original distractors. They show that earlier single observations can change with supplemental evidence and placement, not that a model capability ceiling is ruled out or that q009/q029 have uniquely specified source choices. The completed CP stability and passage audits provide the more directly relevant context above. No additional architecture or paid experiment follows automatically from this offline review.

References: OpenRouter endpoint https://openrouter.ai/api/v1/models/google/gemini-3.1-pro-preview/endpoints ; OpenRouter routing https://openrouter.ai/docs/guides/routing/provider-selection ; OpenRouter max-token semantics https://openrouter.ai/docs/api/reference/parameters ; Google thinking token limits https://ai.google.dev/gemini-api/docs/thinking ; Google token counting https://ai.google.dev/gemini-api/docs/tokens . Existing audit artifacts remain linked by their paths in the manifest and prior reports.
