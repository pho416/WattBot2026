# Step 1 — Semantic planner implementation record

## Implemented files and interfaces

- [`wattbot/question_requirements.py`](../../../../wattbot/question_requirements.py) defines the typed question-only contract, structured response prompt, bounded parser, strict cross-reference validation, metadata allowlist, directed relation model, and fail-closed unresolved fallback. The `QuestionRequirementPlanner.plan(question, metadata=None)` method calls an injected `RequirementCompletion(system, prompt)` backend. It performs no default I/O and has no provider/model dependency.
- [`wattbot/kohaku_production.py`](../../../../wattbot/kohaku_production.py) reads `question_requirement_planning` as a strict Boolean. `KohakuWattBot.plan_question_requirements()` is the canonical opt-in adapter. `KohakuWattBot.answer()` invokes it before initializing/calling the KohakuRAG pipeline only when the flag is true, records a diagnostic receipt if configured, and attaches the serialized contract to the result for later consumption. The contract is not inserted into current retrieval queries or proof prompts.
- [`wattbot/submission_run.py`](../../../../wattbot/submission_run.py) validates the separate feature policy, freezes it into the run policy, and exposes an optional `requirement_planner` injection through `canonical_run()`.
- [`wattbot/production_run.py`](../../../../wattbot/production_run.py) exposes the same optional planner injection for the development run path.
- [`configs/inference/baseline.json`](../../../../configs/inference/baseline.json), [`control.json`](../../../../configs/inference/control.json), and [`candidate.json`](../../../../configs/inference/candidate.json) all explicitly set `question_requirement_planning: false`. The baseline cannot enable it; control/candidate require the existing controlled-experiment profile condition.
- [`tests/test_question_requirements.py`](../../../../tests/test_question_requirements.py) tests the contract, counterfactual role changes, uncertainty, units, scopes, table roles, operations, dependencies, metadata boundary, fallback, and invocation before KohakuRAG retrieval.

## Current WattBot planning path retained

`wattbot/planning.py::analyze()` still returns the existing small `QuestionPlan` used by `wattbot/retrieval.py`, `wattbot/scope_selection.py`, `wattbot/kohaku_recovery.py`, `wattbot/source_selection.py`, and `wattbot/evidence_selection.py`. It extracts query slots/entities/scope using deterministic string patterns; it is not treated as semantic grounding. In the selected production path, `KohakuWattBot.answer()` calls `kohaku_live.answer()`, which invokes the KohakuRAG pipeline and its native query planner. The evidence-selection and proof stages remain unchanged. Step 1 is a separate optional question-requirement interface and does not replace either current planner.

## Demonstrated behavior versus runtime capability

**Demonstrated offline:** the parser differentiates facts from directed relationships; retains entity roles and ambiguity; validates numeric operand/operation/comparison references and units; records time/population scope; models table row/column/value roles; validates source-role and dependency links; rejects unknown evidence-support fields; and returns an unresolved empty contract on missing backend, invalid metadata, malformed output, or invalid schema. A patched canonical-path test confirms the opt-in planner runs before KohakuRAG pipeline initialization and makes the typed result accessible.

**Not demonstrated:** actual model inference that semantically interprets arbitrary scientific questions. The adapter tests use synthetic structured responses to test normalization and invariants; they are not semantic-accuracy evidence. No authentic permitted recorded semantic-requirement response was found. The environment contains `transformers`, `sentence-transformers`, CPU PyTorch, and the preserved Jina retrieval implementation, but no cached generative instruction model suitable for this task. The inspected Hugging Face/project model caches contain retrieval implementation/configuration assets, not an offline semantic planner model. No paid/provider request or model download was made.

The exact status is therefore **IMPLEMENTED — SEMANTIC RUNTIME PENDING**. To activate later, a caller must inject an approved structured model completion backend and account for that completion in a separately authorized request contract. The new flag remains OFF, so current canonical answer behavior makes no extra model call.

## Research-to-code choice

KohakuRAG’s active planner produces query strings, so it cannot express the target’s entity roles and relation chain. HippoRAG’s OpenIE schema demonstrates directed triples but is built from indexed evidence and would require a graph/index change. S2G-RAG and FAIR-RAG use evidence/gap checks after retrieval, while SURE-RAG is answer-conditioned sufficiency verification; those are later stages. Step 1 therefore adds a question-only structured model adapter and contract, not a keyword heuristic, graph index, evidence grader, or answer prompt rewrite. No third-party implementation code was copied.
