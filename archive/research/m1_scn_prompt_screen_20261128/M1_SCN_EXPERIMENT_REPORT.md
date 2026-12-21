# M1_S / M1_C / M1_N independent screening preparation

Status: **prepared, not executed; blocked before dispatch on provider and actual-token preflight.** No paid calls were made. CP is the frozen provisional development backbone for this preparation (historical exposed-development score 0.9234); PRV + R_v2_tbl is fallback. Neither CP nor a challenger is promoted to production. ECLL stays shadow-only and operand organization remains closed.

## Independent variants and evidence integrity

A is the exact saved native CP request. M1_S, M1_C, and M1_N independently add the user's exact respective text in the existing reasoning-rule region immediately before `Additional info (JSON):`; they are never combined. `M1_SCN_PROMPT_DIFFS.md` has the complete exact additions. No gold answer, gold reference ID, question-specific example or question-specific rule is included. All unchanged question and context content, source identifiers and ordering, visual/recovery evidence, placement-corrected source blocks, message roles/boundaries, native JSON schema, model, provider **configuration**, temperature, reasoning effort, output-token limit and serializer are preserved. The additions can be removed exactly to reconstruct A; all 60 saved CP bodies passed this invariant for each of the three arms.

The 18 screening questions produce **18 fresh A + 18 M1_S + 18 M1_C + 18 M1_N = 72 fresh requests**, with 72 distinct canonical and wire hashes. A single freshly generated A response per question is shared across the three comparisons; historical responses are not reused, and no fresh planner calls are required. The cohort, exact request bodies and criteria were prepared before inference. Fresh A also measures baseline generation variability rather than assuming the historical CP response will repeat.

## Exposed-development cohort

| Questions | Coverage and reason |
|---|---|
| q009, q029 | semantic ambiguity, source/operand competition; current instruction explicitly includes these previously held cases for this diagnostic |
| q052, q183 | reciprocal precision failures: reported range versus mean |
| q004 | mandatory numerical guard; historical regression unwaived |
| q176, q189, q221, q252, q264, q410, q451 | previously recovered targets covering qualitative, table, numerical, multi-document, and visual behavior |
| q061, q112 | both genuine NA questions in the 60q development cohort |
| q025, q138, q150, q190 | representative imperfect-citation cases, including alternative-source, qualitative, multi-document and categorical controls |

Four target questions (q009/q029/q052/q183) had incorrect historical CP answers; the other 14 were historically correct and form overlapping successful controls. These are exposed, purposefully selected development questions and do not establish independent generalization. q057 is deliberately excluded because its previously interrupted request and $0.008842312 reservation remain unresolved; no q057 retry or reuse is planned. Zero overlap with the 15 strict zero-touch IDs was checked using ID metadata only.

## Acceptance and reporting

`M1_SCN_BUDGET_AND_ACCEPTANCE_GATES.json` freezes independent comparisons and requires positive official weighted-score delta, zero fresh-A-correct to treatment-wrong transitions among historically successful controls, no severe per-question score regression (predeclared delta ≤ −0.5), no increase in false abstentions, both genuine NA answers correct under treatment, no decrease in macro citation recall, and full request/evidence/output integrity. Report any historical-success control that fresh A itself gets wrong; q004 is always reported separately and its historical regression is never waived. Passing one arm does not validate or enable another; full 60q development evaluation requires its own decision after the independent screen. Combined-arm experiments require separate interaction review.

Every arm must report per-question transitions, official score and answer accuracy, citation precision/recall/F1, abstention, provider, token counts, latency and actual cost. M1_S additionally examines interpretation, scope, compatible operands, unsupported assumptions and q009/q029; M1_C separates semantic claim/operand support from reference-list matching; M1_N records quantity kind, reported versus derived source value, numerical precision, q052/q183, q004 and numerical controls. A gold match alone does not establish scientific support. No result or acceptance outcome is claimed in preparation.

## Size, token, routing and budget

All 72 bodies pass byte-level request integrity and the 256,000-byte guard; maximum wire size is 202,069 bytes. The public model tokenizer and chat template measured every message array: maximum 45,265 input tokens, 53,457 including 8,192 output tokens. This is below the published 1,048,576 context under the public template; provider-side formatting/counts are unverified, so actual endpoint token/context compliance remains a **pre-dispatch blocker**. Tokenizer/template URLs, hashes and per-request measurements are in `M1_SCN_TOKEN_AUDIT.json`.

The exact native CP A request does not pin a provider or maximum price. Matching its configuration across arms does not prove the actual provider or price will be the same. Confirm account-level routing, price and fees without changing the exact A request, or explicitly revise the experiment; do not silently add a provider constraint to A. The [OpenRouter model listing](https://openrouter.ai/deepseek/deepseek-v4.1-flash-1017/api) displays distinct provider rates, and may change. Provider-specific prompts and token accounting can differ. A valid comparable endpoint and an enforceable spending policy are required before dispatch.

| Conditional scenario | Estimated actual | Max one-request reservation | Estimated sequential peak | Sum reservations |
|---|---:|---:|---:|---:|
| Wafer `wafer/us` at $0.036/M input, $0.50/M output | $0.094374792 | $0.011444212 | $0.103324132 | $0.634511736 |
| Illustrative wider rate $0.60/M input, $2.40/M output | $1.380673200 | $0.142131000 | $1.483893000 | $7.075573200 |

Actual estimates use the local public-template token count and assume 450 output tokens for each of 72 fresh requests. Reservations assume one input token per wire byte plus 2,048 framing tokens and 8,192 output tokens. Both rates are conditional scenarios, not locked routing or verified maximum rates; fees, provider framing and tokenizer guarantees are not established. Estimated sequential peak is the maximum estimated previous settled spend plus the next reservation in the manifest order, **not** a hard upper bound. Sum reservations is a conditional exposure bound only if the assumptions and price hold. Add the existing q057 reservation separately: $0.008842312, giving conditional sum exposure $0.643354048 (Wafer scenario) or $7.084415512 (wide scenario). Any retry would need a separate policy and authorization; none is included. No spending is authorized by preparation.

## Validation and stop

Focused variants, frozen-CP integration, placement, Stage 17 unified and Stage 18A serializer/lineage tests: **60 passed**. All 72 request integrity checks passed and no body exceeded the byte guard. The frozen CP archive and q057 uncertain reservation were checked unchanged. No new retrieval, extraction, verifier or reasoning module was introduced; no Score.py or canonical configuration was modified. The four accepted CP evidence-displacement exceptions remain q092/q194/q241/q437. No zero-touch exposure and no Stage 19.
