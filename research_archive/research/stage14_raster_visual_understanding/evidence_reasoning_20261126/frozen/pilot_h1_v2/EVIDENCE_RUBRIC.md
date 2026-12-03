# Pilot evidence scoring rubric

Score the evidence record separately from the reasoner's final answer. Reviewers use the authenticated raster and frozen source references; self-reported confidence, schema completeness, and answer correctness are not substitutes for source verification.

For each claim needed by the question, record:

- **Correctness:** 1 only when visible support validates the claim within the frozen question tolerance; otherwise 0. For categorical bindings, the correct panel, entity, series, axis, unit, coordinate/category, and domain must match.
- **Relevance:** 1 if the claim concerns a requested operand, entity, relation, unit, scope, or needed context; otherwise 0.
- **Sufficiency:** 1 per question only if correct and relevant evidence jointly supports the requested answer and its type without unsupported steps.
- **Unsupported claims:** count claims that conflict with the source, lack visible support, conflate axes/panels/entities, or report unjustified precision.
- **Coverage gap:** identify any requested evidence slot absent, ambiguous, or explicitly unreadable. Do not mark a confidently wrong filled slot as merely missing.

For each downstream answer, apply the original frozen expected type, alias, and numeric tolerance from `fusion_20261125/frozen/QUESTIONS_FROZEN.json`. Report per-QID outcomes and aggregates; do not infer statistical significance from eight questions.

Record input/output tokens, EOS, truncation, wall latency, peak allocated VRAM, parse failures, and runtime failures for every generated request. A missing request is not a parse failure.
