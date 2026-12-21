# Step 1 — Question requirement contract

## Trust boundary

The contract describes only what the question requires. It is produced before KohakuRAG retrieval and contains no evidence IDs, source text, citations, selected answer values, verified anchors, entailment decisions, or “supported” flags. A required relation is a requested relation, not a claim that retrieved evidence proves it. Step 2 must independently bind each requirement to original WattBot evidence and preserve the existing source-bound verifier.

## Typed contract

`wattbot.question_requirements.QuestionRequirementContract` is the versioned output. The model response is parsed strictly by `parse_requirement_response`; unrecognized keys and invalid references fail closed. The contract contains:

- `answer_type`: scalar, categorical, boolean, list, pair, range, comparison, or unknown.
- `target`: target entity, quantity, or relationship; unresolved targets remain explicitly unknown.
- `entities`: question mentions with distinct roles (study, benchmark, dataset, model, measurement, metric, population, geography, time, experiment, other) and identity state (exact mention, alias candidate, ambiguous, unresolved). Ambiguous identities carry candidate mentions and require uncertainty notes.
- `facts`: individual requested properties, with a value kind and an entity link.
- `relations`: separate directed subject → predicate → object requirements. A multi-hop question can require multiple relation edges plus a separate fact. Direction is retained as `subject_to_object`.
- `numerical_requirements`: measurement, answer/operand/comparison role, requested unit, input-unit candidates, and unit dimension. No numeric answer is present.
- `operations` and `comparisons`: operand IDs, operator, output requirement, and comparison direction.
- `scopes`: time, geography, population, experimental condition, model version, dataset, benchmark, measurement, study, or other scope. Explicit question quotes must be exact substrings of the input question.
- `table_requirements`: row identity role, metric/header role, value role, and optional scope link.
- `source_roles`: source categories a future assembler should seek for particular requirement IDs (for example benchmark-to-model identity versus a measurement result). These are requested source roles, not evidence citations.
- `dependencies`: directed acyclic prerequisite relationships among requirement IDs.
- `interpretation_status` and `uncertainty_notes`: resolved, partially resolved, ambiguous, or unresolved interpretation.

Every record has a stable ID, but IDs are local requirement references, not corpus/source identifiers. The contract carries a hash of question text and answer unit, not the WattBot question ID, to bind an offline result without putting question labels in the model prompt.

## Illustrative output shape

This is a schema illustration, not a prediction or evidence record:

```json
{
  "schema_version": 1,
  "question_sha256": "computed locally",
  "answer_unit": "parameters",
  "answer_type": "scalar",
  "target": {"kind": "quantity", "description": "requested parameter count", "entity_id": null, "quantity_id": "n1", "relation_id": null},
  "entities": [
    {"id": "e1", "mention": "the benchmark", "role": "benchmark", "identity_status": "exact_mention", "candidate_mentions": []},
    {"id": "e2", "mention": "the evaluated model", "role": "model", "identity_status": "exact_mention", "candidate_mentions": []},
    {"id": "e3", "mention": "parameter count", "role": "measurement", "identity_status": "exact_mention", "candidate_mentions": []}
  ],
  "facts": [{"id": "f1", "about_entity_id": "e3", "attribute": "parameter count", "value_type": "numeric", "required": true}],
  "relations": [
    {"id": "r1", "subject_entity_id": "e1", "predicate": "evaluates", "object_entity_id": "e2", "required": true, "interpretation": "resolved"},
    {"id": "r2", "subject_entity_id": "e2", "predicate": "has_measurement", "object_entity_id": "e3", "required": true, "interpretation": "resolved"}
  ],
  "numerical_requirements": [{"id": "n1", "about_entity_id": "e2", "measure": "parameter count", "role": "answer", "requested_unit": "parameters", "input_unit_candidates": [], "unit_dimension": "count", "required": true}],
  "operations": [], "comparisons": [], "scopes": [], "table_requirements": [],
  "source_roles": [], "dependencies": [],
  "interpretation_status": "resolved", "uncertainty_notes": []
}
```

In production, the model response is normalized to typed dataclasses and augmented with runtime hashes/response metadata. If no backend is configured or parsing/validation fails, the adapter returns an empty, explicitly `unresolved` contract. Downstream must not interpret empty requirements as proof that evidence is sufficient.

## Validation invariants

The validator enforces strict keys, bounded lists/strings, unique IDs across requirement types, declared entity endpoints, exact scope quotes, question-unit consistency, operation/comparison references to declared value requirements, source-role references, acyclic dependencies, and uncertainty notes for partial/ambiguous/unresolved states. Resolved contracts cannot contain unresolved entity identities or relation edges. Unknown extra fields are rejected, including evidence-support fields.
