# Step 03 targeted query generation

Query construction is deterministic in `_make_query` in [evidence_gap_recovery.py](../../../../wattbot/evidence_gap_recovery.py). It receives the original question, the typed Step 1 contract, the specific requirement row, exact known identities, requested unit/scope, and Step 2 anchors. It has no model client.

## Strategies

- Directed relation endpoints: exact subject mention + typed predicate + exact object mention, with the requested direction preserved.
- Measurement: exact entity + measure phrase + input-unit candidates and requested unit.
- Fact: exact entity + requested attribute.
- Scope: exact question scope quote and typed scope entity.
- Table: exact row/entity, column/header role, and requested value role.
- Source role: only when it links to a specific requirement with exact identity and no linked source anchor already exists.

Question-scope quotes relevant to the targeted entities are added to query text and retained in `RecoveryTarget.scope_constraints`. Numeric operands and requested units are carried as constraints; numeric answer values from retrieved evidence are not copied into recovery queries. Ambiguous aliases do not become verified identities.

Each `RecoveryTarget` includes the original `question_sha256`, requirement ID/type, missing role/link, origin and channel, exact entity IDs/mentions, relation direction/predicate, requested units, scope constraints, existing evidence IDs, missing-information description, rationale, and permission reason. Each query is capped at 500 characters. Deduplication normalizes case and punctuation; the query ID binds the question hash, requirement ID, and normalized query. Equivalent queries are counted as deduplicated, not dispatched.

Per round, at most two unique index queries are issued, with at most four total. No question-specific q243, Dodge, model, number, or citation is present in production code. The synthetic bridge receipt records the generated query `Benchmark X evaluates Model A`; the source assertion comes only from the injected test retriever response, not from the query text.
