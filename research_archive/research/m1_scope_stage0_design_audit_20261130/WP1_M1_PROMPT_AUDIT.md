# Frozen CP A: exact M1 prompt and parser contract

The [inventory](WP1_M1_PROMPT_INVENTORY.json) authenticates canonical hashes for 19 expressly scoped exposed questions; their system prompt, generic user rules and four-field footer are identical. The frozen complete request, rather than a reconstructed current template, is the authoritative historical input. The original source is `outputs/research/cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz`; `wattbot/kohaku_live.py:413` appends the serialization contract to the upstream system prompt. Generation: `deepseek/deepseek-v4.1-flash-1017`, temperature 0, `reasoning.effort=medium`, max_tokens 8192, no streaming, pinned `wafer/us`, no provider fallback, same price ceiling as archived. No new request is constructed or dispatched here.

The exact system instructs context-only answers and says to output `is_blank` for both `answer_value` and `ref_id` if context does not clearly support the answer. It explains that `answer_unit` specifies the final unit and requires explicit explanation, and the appended task contract clarifies that `answer_unit="is_blank"` means **unitless**, not abstention. The user preamble repeats context-only and unit instructions, plus `[lower,upper]` for numeric ranges. The exact full texts and hashes are in the JSON. The exact footer is:

```text
Return STRICT JSON with the following keys, in this order:
- explanation          (1–3 sentences explaining how the context supports the answer AND how you use the answer_unit; or "is_blank")
- answer               (short sentence in natural language)
- answer_value         (string with ONLY the numeric or categorical value in the requested unit, or "is_blank")
- ref_id               (list of document ids from the context used as evidence; or "is_blank")
```

The request contains source-tagged main evidence, and some sources in a protected post-instruction supplemental region before `JSON Answer:`; evidence visibility and actual generator use are not the same thing. No instruction explicitly requires exhaustive evidence scanning, cross-block synthesis, resolving incompatible scope, matching entity/timeframe/metric roles, a specific precision or rounding convention, minimal citations, citation-level entailment, excluding topical sources, or secondary/primary co-reference handling. The generic phrase "used as evidence" is the existing citation rule; it does not explicitly define direct support or citation exclusions. There is no explicit "stop early" instruction; early anchoring is a hypothesis consistent with some outputs, not an established prompt command. There is no explicit `NA` word requirement beyond the literal `is_blank` abstention convention.

## Parser and grounding invariants

The safe intended output is exactly one valid JSON object, with the four existing keys, proper JSON escapes, the answer value as a string in the provided unit and no unit name, a bracketed range when required, and an array of visible source IDs for an answer. Preserve `is_blank` as a literal for unsupported answer value and citation; `answer_unit` equal to `is_blank` alone must never trigger abstention. No new output fields or altered aggregation serialization are assumed. These are model-facing protocol invariants, even where the parser tolerates deviations.

`repro/stage15/stage15_runner.py:205` and `:245` show tolerant recovery of malformed JSON, but `answer_value` still must be recoverable; `:300` converts missing/null/empty values and NA-like outputs to `is_blank`, and `:362` clears citations on a blank. Thus this parser can conflate malformed/missing values with intended abstention, and a prompt cannot guarantee elimination of that ambiguity. At `:272` and `:340`, deterministic normalization handles some unitless boolean and unambiguous numeric forms but deliberately does not universally round, equate precision variants or discard numeric scope. `repro/stage17/submit_pipeline.py:246` retains only known source IDs visible in the request; a named bibliography co-reference that has no visible own tag cannot automatically pass this check. `Score.py:175` uses document-reference precision/recall/F1, not source entailment. Frozen Exact Adaptive E5 votes on parsed `answer_value` strings; winning representative retains its original response and citations.

## Gap versus saved outcomes

- q029: the prompt does not explicitly require comparing exclusions or searching later blocks after a plausible early figure. A outputs use hydro-excluded 1.8; C's successful outputs use the US-average 3.1. Ordering and prompts differ observationally; no causal proof of early stopping.
- q252: it says abstain when support is unclear but provides no rule for distinguishing different populations or theoretical estimates from a real contradiction. C abstentions are explicit and well-formed. Direct evidence's 2024 representativeness is not established, so a valid abstention cannot be excluded.
- q025: `ref_id` asks for used sources but does not specify claim or metric compatibility. Wu covers a related capacity statistic and Luccioni directly supports PPA share; matching 30 alone is insufficient.
- q004 and q293: no explicit rule aligns requested prose role, reported precision, or exact answer format; differing candidate values/strings can fragment E5. Preserve the unwaived q004 regression and do not infer a universal rounding rule.
- `is_blank`: contradictory-looking unitless handling is clarified by the system suffix, but the generic user clause still asks the model to interpret a unit. Parser-level missing-versus-abstention ambiguity remains and cannot be resolved solely by instruction.
