# Step 1 → Step 2 interface and readiness

## Stable interface

Step 2 should accept `QuestionRequirementContract` from [`wattbot/question_requirements.py`](../../../../wattbot/question_requirements.py):

```python
contract = planner.plan(question, metadata=authorized_question_metadata)
```

The canonical `KohakuWattBot.plan_question_requirements(question, metadata=...)` method returns the typed contract before the canonical KohakuRAG retrieval call when the opt-in profile is enabled. `KohakuWattBot.last_question_requirements` and the `question_requirements` result field expose the same versioned serialization. The existing profiles set the flag OFF. Step 2 can add an evidence-chain assembler at this boundary and consume `facts`, `relations`, `numerical_requirements`, `scopes`, `table_requirements`, `source_roles`, `dependencies`, and uncertainty without changing the Kohaku index or retrieval backbone.

## Step 2 responsibilities not implemented here

Step 1 does not inspect evidence, assign evidence IDs, attach source coordinates, join passages, decide relation support, select table cells, estimate sufficiency, create recovery queries, filter distractors, or change proof prompts. Step 2 must:

1. Link each fact/relation/quantity requirement independently to one or more retrieved original source packets.
2. Preserve document identity, original PDF/page/line/table-cell coordinates, units, table headers, footnotes, and source hashes.
3. Mark each link as supported, contradicted, missing, ambiguous, or unassessed based on source content; never inherit a support value from the question planner.
4. Preserve directed multi-hop chains and entity identity across studies/models/benchmarks; reject joins with no verified common entity.
5. Keep the current source-bound proof verifier authoritative. An unresolved Step 1 contract or missing evidence is not a verifier pass.

## Readiness decision

**Contract and canonical hook: ready for Step 2 implementation. Semantic runtime: pending.** Offline fixtures demonstrate only schema/contract behavior. There is no local generative semantic model and no real model output proving question decomposition. Do not enable `question_requirement_planning` in a canonical run until a model runtime is explicitly authorized, budgeted, and evaluated on unseen synthetic/counterfactual question pairs. No extra default paid call is present.

Step 2 can be developed against typed fixtures and deterministic source-entailment cases while keeping the current runtime OFF. That work must state where fixture validation ends and fresh model behavior begins. The `KohakuRAG` hierarchy/index, pinned retrieval source, production model/provider/decoding, and budget remain unchanged in this step.
