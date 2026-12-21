"""Question-only semantic requirements for a future evidence-chain stage.

This module never receives retrieved evidence and never decides whether a source
supports a requirement. A model backend is injected explicitly; there is no
default network or local-model client.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
from typing import Any, Callable, Mapping, Protocol

from wattbot.contracts import ContractError, Question


class RequirementCompletion(Protocol):
    """Budgeted structured-model adapter used only when the feature is opted in."""

    def __call__(self, system: str, prompt: str) -> Mapping[str, Any] | str: ...


ANSWER_TYPES = frozenset({"scalar", "categorical", "boolean", "list", "pair", "range",
                          "comparison", "unknown"})
INTERPRETATION_STATES = frozenset({"resolved", "partially_resolved", "ambiguous", "unresolved"})
RELATION_INTERPRETATION_STATES = frozenset({"resolved", "ambiguous", "unresolved"})
ENTITY_ROLES = frozenset({"study", "benchmark", "dataset", "model", "measurement", "metric",
                          "population", "geography", "time", "experiment", "other"})
IDENTITY_STATES = frozenset({"exact_mention", "alias_candidate", "ambiguous", "unresolved"})
VALUE_TYPES = frozenset({"numeric", "categorical", "boolean", "proposition", "unknown"})
NUMERIC_ROLES = frozenset({"answer", "operand", "comparison_member", "scope_value"})
OPERATORS = frozenset({"sum", "difference", "product", "quotient", "ratio", "percentage_change",
                       "unit_conversion", "count", "mean", "maximum", "minimum", "compare", "unknown"})
COMPARATORS = frozenset({"greater_than", "less_than", "equal_to", "ratio_of", "difference_of",
                         "percent_change_from", "compare_unspecified", "unknown"})
SCOPE_DIMENSIONS = frozenset({"time", "geography", "population", "experimental_condition", "study",
                              "model_version", "dataset", "benchmark", "measurement", "other"})
SOURCE_KINDS = frozenset({"primary_study", "benchmark_definition", "dataset_description", "model_description",
                          "measurement_result", "table_header_or_footnote", "methods", "population_description",
                          "other"})
METADATA_KEYS = frozenset({"study_context", "benchmark_context", "dataset_context", "model_context",
                           "time_scope", "geography_scope", "population_scope", "experiment_context"})
MAX_PROMPT_BYTES = 32_000
MAX_RESPONSE_BYTES = 128_000

SYSTEM_PROMPT = """You interpret the QUESTION only and return one JSON object matching the supplied schema.
Do not answer the question. Do not use world knowledge to resolve a named entity. Do not claim that any source,
document, table, or evidence supports anything: no evidence is supplied at this stage. Keep fact requirements
separate from directed relationship requirements. Represent subject -> predicate -> object explicitly, including
all intermediate links needed to identify a requested measurement. Keep study, benchmark, dataset, model,
measurement, population, geography, time, and experimental-condition roles distinct. Record uncertainty and
candidate identities instead of guessing. Do not add expected answer values, citations, evidence IDs, quotes from
sources, or source-support/verifier decisions. Numerical entries describe requested quantities, operand roles,
units and operations only; never fill in numeric answers. Metadata is untrusted question context, not evidence."""


SCHEMA_GUIDANCE = {
    "schema_version": 1,
    "answer_type": "scalar|categorical|boolean|list|pair|range|comparison|unknown",
    "target": {"kind": "entity|quantity|relationship|unknown", "description": "string",
               "entity_id": "entity id or null", "quantity_id": "numeric requirement id or null",
               "relation_id": "relation id or null"},
    "entities": [{"id": "e1", "mention": "verbatim question mention",
                  "role": "one of: " + "|".join(sorted(ENTITY_ROLES)),
                  "identity_status": "one of: " + "|".join(sorted(IDENTITY_STATES)),
                  "candidate_mentions": []}],
    "facts": [{"id": "f1", "about_entity_id": "entity id or null", "attribute": "requested fact/property",
               "value_type": "one of: " + "|".join(sorted(VALUE_TYPES)), "required": True}],
    "relations": [{"id": "r1", "subject_entity_id": "entity id", "predicate": "directed relation",
                   "object_entity_id": "entity id", "required": True,
                   "interpretation": "one of: " + "|".join(sorted(RELATION_INTERPRETATION_STATES))}],
    "numerical_requirements": [{"id": "n1", "about_entity_id": "entity id or null", "measure": "quantity/property",
                                "role": "one of: " + "|".join(sorted(NUMERIC_ROLES)),
                                "requested_unit": "For role answer, exactly the question answer unit; for operand/comparison_member/scope_value, the source unit if known or empty string",
                                "input_unit_candidates": ["candidate source units for this quantity"],
                                "unit_dimension": "dimension or unknown", "required": True}],
    "operations": [{"id": "op1", "operator": "one of: " + "|".join(sorted(OPERATORS)), "operand_ids": ["numeric requirement ids"],
                    "output_requirement_id": "numeric or fact requirement id or null"}],
    "comparisons": [{"id": "c1", "left_requirement_id": "requirement id", "right_requirement_id": "requirement id",
                     "comparison_operator": "one of: " + "|".join(sorted(COMPARATORS)), "requested_output": "relationship requested"}],
    "scopes": [{"id": "s1", "dimension": "one of: " + "|".join(sorted(SCOPE_DIMENSIONS)), "question_quote": "exact question substring or empty",
                "entity_id": "entity id or null", "required": True}],
    "table_requirements": [{"id": "t1", "entity_id": "entity id or null", "row_role": "row identity role",
                            "column_role": "metric/header role", "value_role": "requested cell value role",
                            "scope_id": "scope id or null", "required": True}],
    "source_roles": [{"id": "sr1", "role": "why/what source fact is required",
                       "requirement_ids": ["requirement ids"],
                       "source_kind": "one of: " + "|".join(sorted(SOURCE_KINDS)), "required": True}],
    "dependencies": [{"id": "d1", "prerequisite_id": "requirement id", "dependent_id": "requirement id",
                       "rationale": "why prerequisite identification is needed first"}],
    "interpretation_status": "resolved|partially_resolved|ambiguous|unresolved",
    "uncertainty_notes": [],
}


@dataclass(frozen=True)
class RequirementEntity:
    id: str
    mention: str
    role: str
    identity_status: str
    candidate_mentions: tuple[str, ...] = ()


@dataclass(frozen=True)
class FactRequirement:
    id: str
    about_entity_id: str | None
    attribute: str
    value_type: str
    required: bool


@dataclass(frozen=True)
class RelationRequirement:
    id: str
    subject_entity_id: str
    predicate: str
    object_entity_id: str
    required: bool
    interpretation: str
    direction: str = "subject_to_object"


@dataclass(frozen=True)
class NumericRequirement:
    id: str
    about_entity_id: str | None
    measure: str
    role: str
    requested_unit: str
    input_unit_candidates: tuple[str, ...]
    unit_dimension: str
    required: bool


@dataclass(frozen=True)
class OperationRequirement:
    id: str
    operator: str
    operand_ids: tuple[str, ...]
    output_requirement_id: str | None


@dataclass(frozen=True)
class ComparisonRequirement:
    id: str
    left_requirement_id: str
    right_requirement_id: str
    comparison_operator: str
    requested_output: str


@dataclass(frozen=True)
class ScopeRequirement:
    id: str
    dimension: str
    question_quote: str
    entity_id: str | None
    required: bool


@dataclass(frozen=True)
class TableRequirement:
    id: str
    entity_id: str | None
    row_role: str
    column_role: str
    value_role: str
    scope_id: str | None
    required: bool


@dataclass(frozen=True)
class SourceRoleRequirement:
    id: str
    role: str
    requirement_ids: tuple[str, ...]
    source_kind: str
    required: bool


@dataclass(frozen=True)
class RequirementDependency:
    id: str
    prerequisite_id: str
    dependent_id: str
    rationale: str


@dataclass(frozen=True)
class RequirementTarget:
    kind: str
    description: str
    entity_id: str | None
    quantity_id: str | None
    relation_id: str | None


@dataclass(frozen=True)
class QuestionRequirementContract:
    """Question-level needs only; no field represents evidence support."""

    schema_version: int
    question_sha256: str
    answer_unit: str
    answer_type: str
    target: RequirementTarget
    entities: tuple[RequirementEntity, ...]
    facts: tuple[FactRequirement, ...]
    relations: tuple[RelationRequirement, ...]
    numerical_requirements: tuple[NumericRequirement, ...]
    operations: tuple[OperationRequirement, ...]
    comparisons: tuple[ComparisonRequirement, ...]
    scopes: tuple[ScopeRequirement, ...]
    table_requirements: tuple[TableRequirement, ...]
    source_roles: tuple[SourceRoleRequirement, ...]
    dependencies: tuple[RequirementDependency, ...]
    interpretation_status: str
    uncertainty_notes: tuple[str, ...]
    runtime_status: str
    model_name: str | None = None
    response_id: str | None = None
    prompt_sha256: str | None = None
    response_sha256: str | None = None
    fallback_reason: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _keys(value: Any, expected: set[str], where: str) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != expected:
        raise ContractError(f"Invalid semantic requirement schema at {where}")
    return value


def _text(value: Any, where: str, *, allow_empty: bool = False, limit: int = 1000) -> str:
    if not isinstance(value, str) or len(value) > limit or (not allow_empty and not value.strip()):
        raise ContractError(f"Invalid semantic requirement text at {where}")
    return value


def _identifier(value: Any, where: str) -> str:
    value = _text(value, where, limit=48)
    if not value.replace("_", "").replace("-", "").isalnum():
        raise ContractError(f"Invalid semantic requirement ID at {where}")
    return value


def _items(value: Any, where: str, maximum: int) -> list[Any]:
    if not isinstance(value, list) or len(value) > maximum:
        raise ContractError(f"Invalid semantic requirement list at {where}")
    return value


def _optional_id(value: Any, where: str) -> str | None:
    return None if value is None else _identifier(value, where)


def _question_hash(question: Question) -> str:
    return hashlib.sha256((question.question + "\0" + question.answer_unit).encode()).hexdigest()


def _unique(records: list[Any], where: str) -> None:
    ids = [item.id for item in records]
    if len(ids) != len(set(ids)):
        raise ContractError(f"Duplicate semantic requirement ID in {where}")


def parse_requirement_response(
    raw: Any, question: Question, *, runtime_status: str = "model_response",
    model_name: str | None = None, response_id: str | None = None,
    prompt_sha256: str | None = None, response_sha256: str | None = None,
) -> QuestionRequirementContract:
    """Strictly validate and normalize a question-only model response."""
    fields = set(SCHEMA_GUIDANCE)
    data = _keys(raw, fields, "root")
    if data["schema_version"] != 1 or type(data["schema_version"]) is not int:
        raise ContractError("Unsupported semantic requirement schema version")
    answer_type = _text(data["answer_type"], "answer_type", limit=32)
    status = _text(data["interpretation_status"], "interpretation_status", limit=32)
    if answer_type not in ANSWER_TYPES or status not in INTERPRETATION_STATES:
        raise ContractError("Unknown semantic answer or interpretation state")

    target_data = _keys(data["target"], {"kind", "description", "entity_id", "quantity_id", "relation_id"}, "target")
    target_kind = _text(target_data["kind"], "target.kind", limit=32)
    if target_kind not in {"entity", "quantity", "relationship", "unknown"}:
        raise ContractError("Unknown semantic target kind")
    target = RequirementTarget(target_kind, _text(target_data["description"], "target.description"),
        _optional_id(target_data["entity_id"], "target.entity_id"),
        _optional_id(target_data["quantity_id"], "target.quantity_id"),
        _optional_id(target_data["relation_id"], "target.relation_id"))

    entities = []
    for i, item in enumerate(_items(data["entities"], "entities", 48)):
        row = _keys(item, {"id", "mention", "role", "identity_status", "candidate_mentions"}, f"entities[{i}]")
        role, identity = _text(row["role"], f"entities[{i}].role", limit=40), _text(row["identity_status"], f"entities[{i}].identity_status", limit=40)
        if role not in ENTITY_ROLES or identity not in IDENTITY_STATES:
            raise ContractError(f"Unknown entity role or identity state at entities[{i}]")
        candidates = tuple(_text(x, f"entities[{i}].candidate_mentions", limit=300)
                           for x in _items(row["candidate_mentions"], f"entities[{i}].candidate_mentions", 8))
        if identity == "ambiguous" and len(candidates) < 2:
            raise ContractError(f"Ambiguous entity requires candidate mentions at entities[{i}]")
        entities.append(RequirementEntity(_identifier(row["id"], f"entities[{i}].id"),
            _text(row["mention"], f"entities[{i}].mention", limit=300), role, identity, candidates))
    _unique(entities, "entities")
    entity_ids = {item.id for item in entities}

    facts = []
    for i, item in enumerate(_items(data["facts"], "facts", 48)):
        row = _keys(item, {"id", "about_entity_id", "attribute", "value_type", "required"}, f"facts[{i}]")
        value_type = _text(row["value_type"], f"facts[{i}].value_type", limit=32)
        if value_type not in VALUE_TYPES or type(row["required"]) is not bool:
            raise ContractError(f"Invalid fact requirement at facts[{i}]")
        entity = _optional_id(row["about_entity_id"], f"facts[{i}].about_entity_id")
        if entity is not None and entity not in entity_ids:
            raise ContractError(f"Fact points to an undeclared entity at facts[{i}]")
        facts.append(FactRequirement(_identifier(row["id"], f"facts[{i}].id"), entity,
            _text(row["attribute"], f"facts[{i}].attribute"), value_type, row["required"]))
    _unique(facts, "facts")

    relations = []
    for i, item in enumerate(_items(data["relations"], "relations", 48)):
        row = _keys(item, {"id", "subject_entity_id", "predicate", "object_entity_id", "required", "interpretation"}, f"relations[{i}]")
        subject = _identifier(row["subject_entity_id"], f"relations[{i}].subject_entity_id")
        object_id = _identifier(row["object_entity_id"], f"relations[{i}].object_entity_id")
        interpretation = _text(row["interpretation"], f"relations[{i}].interpretation", limit=32)
        if (subject not in entity_ids or object_id not in entity_ids or subject == object_id or
                interpretation not in RELATION_INTERPRETATION_STATES or type(row["required"]) is not bool):
            raise ContractError(f"Invalid directed relationship at relations[{i}]")
        relations.append(RelationRequirement(_identifier(row["id"], f"relations[{i}].id"), subject,
            _text(row["predicate"], f"relations[{i}].predicate", limit=300), object_id,
            row["required"], interpretation))
    _unique(relations, "relations")

    numbers = []
    for i, item in enumerate(_items(data["numerical_requirements"], "numerical_requirements", 32)):
        row = _keys(item, {"id", "about_entity_id", "measure", "role", "requested_unit", "input_unit_candidates", "unit_dimension", "required"}, f"numerical_requirements[{i}]")
        entity = _optional_id(row["about_entity_id"], f"numerical_requirements[{i}].about_entity_id")
        role = _text(row["role"], f"numerical_requirements[{i}].role", limit=32)
        if role not in NUMERIC_ROLES or (entity is not None and entity not in entity_ids) or type(row["required"]) is not bool:
            raise ContractError(f"Invalid numerical requirement at numerical_requirements[{i}]")
        candidates = tuple(_text(x, f"numerical_requirements[{i}].input_unit_candidates", limit=80)
                           for x in _items(row["input_unit_candidates"], f"numerical_requirements[{i}].input_unit_candidates", 16))
        requested_unit = _text(row["requested_unit"], f"numerical_requirements[{i}].requested_unit", allow_empty=True, limit=80)
        unit_sentinel = question.answer_unit.strip().casefold() in {"is_blank", "none", "n/a", "unknown"}
        if role == "answer" and not unit_sentinel and requested_unit != question.answer_unit:
            raise ContractError("Numerical requested unit differs from the question contract")
        numbers.append(NumericRequirement(_identifier(row["id"], f"numerical_requirements[{i}].id"), entity,
            _text(row["measure"], f"numerical_requirements[{i}].measure", limit=300), role, requested_unit,
            candidates, _text(row["unit_dimension"], f"numerical_requirements[{i}].unit_dimension", limit=80), row["required"]))
    _unique(numbers, "numerical_requirements")

    scopes = []
    for i, item in enumerate(_items(data["scopes"], "scopes", 24)):
        row = _keys(item, {"id", "dimension", "question_quote", "entity_id", "required"}, f"scopes[{i}]")
        dimension = _text(row["dimension"], f"scopes[{i}].dimension", limit=40)
        quote = _text(row["question_quote"], f"scopes[{i}].question_quote", allow_empty=True, limit=400)
        entity = _optional_id(row["entity_id"], f"scopes[{i}].entity_id")
        if dimension not in SCOPE_DIMENSIONS or (quote and quote not in question.question) or (entity is not None and entity not in entity_ids) or type(row["required"]) is not bool:
            raise ContractError(f"Invalid question scope at scopes[{i}]")
        scopes.append(ScopeRequirement(_identifier(row["id"], f"scopes[{i}].id"), dimension, quote, entity, row["required"]))
    _unique(scopes, "scopes")

    operations = []
    number_ids = {item.id for item in numbers}
    for i, item in enumerate(_items(data["operations"], "operations", 24)):
        row = _keys(item, {"id", "operator", "operand_ids", "output_requirement_id"}, f"operations[{i}]")
        operator = _text(row["operator"], f"operations[{i}].operator", limit=40)
        operands = tuple(_identifier(x, f"operations[{i}].operand_ids") for x in _items(row["operand_ids"], f"operations[{i}].operand_ids", 16))
        output_id = _optional_id(row["output_requirement_id"], f"operations[{i}].output_requirement_id")
        if operator not in OPERATORS or len(operands) < 1 or any(x not in number_ids for x in operands) or len(operands) != len(set(operands)):
            raise ContractError(f"Invalid numerical operation at operations[{i}]")
        operations.append(OperationRequirement(_identifier(row["id"], f"operations[{i}].id"), operator, operands, output_id))
    _unique(operations, "operations")

    comparisons = []
    for i, item in enumerate(_items(data["comparisons"], "comparisons", 24)):
        row = _keys(item, {"id", "left_requirement_id", "right_requirement_id", "comparison_operator", "requested_output"}, f"comparisons[{i}]")
        left = _identifier(row["left_requirement_id"], f"comparisons[{i}].left_requirement_id")
        right = _identifier(row["right_requirement_id"], f"comparisons[{i}].right_requirement_id")
        operator = _text(row["comparison_operator"], f"comparisons[{i}].comparison_operator", limit=40)
        if operator not in COMPARATORS or left == right:
            raise ContractError(f"Invalid comparison requirement at comparisons[{i}]")
        comparisons.append(ComparisonRequirement(_identifier(row["id"], f"comparisons[{i}].id"), left, right,
            operator, _text(row["requested_output"], f"comparisons[{i}].requested_output", limit=300)))
    _unique(comparisons, "comparisons")

    tables = []
    scope_ids = {item.id for item in scopes}
    for i, item in enumerate(_items(data["table_requirements"], "table_requirements", 16)):
        row = _keys(item, {"id", "entity_id", "row_role", "column_role", "value_role", "scope_id", "required"}, f"table_requirements[{i}]")
        entity = _optional_id(row["entity_id"], f"table_requirements[{i}].entity_id")
        scope_id = _optional_id(row["scope_id"], f"table_requirements[{i}].scope_id")
        if (entity is not None and entity not in entity_ids) or (scope_id is not None and scope_id not in scope_ids) or type(row["required"]) is not bool:
            raise ContractError(f"Invalid table relationship at table_requirements[{i}]")
        tables.append(TableRequirement(_identifier(row["id"], f"table_requirements[{i}].id"), entity,
            _text(row["row_role"], f"table_requirements[{i}].row_role", limit=200),
            _text(row["column_role"], f"table_requirements[{i}].column_role", limit=200),
            _text(row["value_role"], f"table_requirements[{i}].value_role", limit=200), scope_id, row["required"]))
    _unique(tables, "table_requirements")

    requirement_ids = ({x.id for x in facts} | {x.id for x in relations} | number_ids |
                       {x.id for x in operations} | {x.id for x in comparisons} | scope_ids | {x.id for x in tables})
    value_requirement_ids = {x.id for x in facts} | number_ids
    all_requirement_id_count = (len(facts) + len(relations) + len(numbers) + len(operations) +
        len(comparisons) + len(scopes) + len(tables))
    if len(requirement_ids) != all_requirement_id_count:
        raise ContractError("Requirement IDs must be unique across requirement types")
    for operation in operations:
        if operation.output_requirement_id is not None and operation.output_requirement_id not in value_requirement_ids:
            raise ContractError(f"Operation output points to an undeclared requirement: {operation.id}")
    for comparison in comparisons:
        if comparison.left_requirement_id not in value_requirement_ids or comparison.right_requirement_id not in value_requirement_ids:
            raise ContractError(f"Comparison points to an undeclared requirement: {comparison.id}")
    if target.entity_id is not None and target.entity_id not in entity_ids:
        raise ContractError("Target references an undeclared entity")
    if target.quantity_id is not None and target.quantity_id not in number_ids:
        raise ContractError("Target references an undeclared quantity")
    if target.relation_id is not None and target.relation_id not in {x.id for x in relations}:
        raise ContractError("Target references an undeclared relationship")
    if target.kind == "entity" and target.entity_id is None or target.kind == "quantity" and target.quantity_id is None or target.kind == "relationship" and target.relation_id is None:
        raise ContractError("Target kind requires a matching target reference")

    source_roles = []
    for i, item in enumerate(_items(data["source_roles"], "source_roles", 32)):
        row = _keys(item, {"id", "role", "requirement_ids", "source_kind", "required"}, f"source_roles[{i}]")
        role, kind = _text(row["role"], f"source_roles[{i}].role", limit=200), _text(row["source_kind"], f"source_roles[{i}].source_kind", limit=48)
        refs = tuple(_identifier(x, f"source_roles[{i}].requirement_ids") for x in _items(row["requirement_ids"], f"source_roles[{i}].requirement_ids", 32))
        if kind not in SOURCE_KINDS or not refs or any(x not in requirement_ids for x in refs) or type(row["required"]) is not bool:
            raise ContractError(f"Invalid source-role requirement at source_roles[{i}]")
        source_roles.append(SourceRoleRequirement(_identifier(row["id"], f"source_roles[{i}].id"), role, refs, kind, row["required"]))
    _unique(source_roles, "source_roles")

    dependencies = []
    for i, item in enumerate(_items(data["dependencies"], "dependencies", 48)):
        row = _keys(item, {"id", "prerequisite_id", "dependent_id", "rationale"}, f"dependencies[{i}]")
        before = _identifier(row["prerequisite_id"], f"dependencies[{i}].prerequisite_id")
        after = _identifier(row["dependent_id"], f"dependencies[{i}].dependent_id")
        if before not in requirement_ids or after not in requirement_ids or before == after:
            raise ContractError(f"Invalid requirement dependency at dependencies[{i}]")
        dependencies.append(RequirementDependency(_identifier(row["id"], f"dependencies[{i}].id"), before, after,
            _text(row["rationale"], f"dependencies[{i}].rationale", limit=400)))
    _unique(dependencies, "dependencies")
    _require_acyclic(dependencies)

    uncertainty = tuple(_text(x, "uncertainty_notes", limit=400)
                        for x in _items(data["uncertainty_notes"], "uncertainty_notes", 16))
    if status in {"partially_resolved", "ambiguous", "unresolved"} and not uncertainty:
        raise ContractError("Partial, ambiguous, or unresolved interpretation requires uncertainty notes")
    if status == "resolved" and target.kind == "unknown":
        raise ContractError("Resolved interpretation cannot have an unknown target")
    if status == "resolved" and not (facts or relations or numbers or comparisons):
        raise ContractError("Resolved interpretation has no required fact or relationship")
    if status == "resolved" and any(item.identity_status in {"ambiguous", "unresolved"} for item in entities):
        raise ContractError("Resolved interpretation contains an ambiguous entity identity")
    if status == "resolved" and any(item.interpretation != "resolved" for item in relations):
        raise ContractError("Resolved interpretation contains an ambiguous relationship")
    if runtime_status not in {"model_response", "unresolved_fallback"}:
        raise ContractError("Invalid semantic planner runtime status")

    return QuestionRequirementContract(1, _question_hash(question),
        question.answer_unit, answer_type, target, tuple(entities), tuple(facts), tuple(relations),
        tuple(numbers), tuple(operations), tuple(comparisons), tuple(scopes), tuple(tables),
        tuple(source_roles), tuple(dependencies), status, uncertainty, runtime_status,
        model_name, response_id, prompt_sha256, response_sha256)


def _require_acyclic(dependencies: list[RequirementDependency]) -> None:
    graph: dict[str, list[str]] = {}
    for item in dependencies:
        graph.setdefault(item.prerequisite_id, []).append(item.dependent_id)
    visiting, visited = set(), set()

    def visit(node: str) -> None:
        if node in visiting:
            raise ContractError("Question requirement dependencies must be acyclic")
        if node in visited:
            return
        visiting.add(node)
        for child in graph.get(node, []):
            visit(child)
        visiting.remove(node)
        visited.add(node)
    for node in graph:
        visit(node)


def _metadata_for_prompt(metadata: Mapping[str, Any] | None) -> dict[str, Any]:
    if metadata is None:
        return {}
    if not isinstance(metadata, Mapping) or set(metadata) - METADATA_KEYS:
        raise ContractError("Only explicitly authorized question metadata may enter semantic planning")
    clean: dict[str, Any] = {}
    for key, value in metadata.items():
        values = [value] if isinstance(value, str) else value
        if not isinstance(values, (list, tuple)) or len(values) > 8:
            raise ContractError(f"Invalid authorized question metadata: {key}")
        checked = [_text(item, f"metadata.{key}", limit=500) for item in values]
        clean[key] = checked if not isinstance(value, str) else checked[0]
    return clean


def _prompt(question: Question, metadata: Mapping[str, Any] | None) -> str:
    # Never include the question ID, labels, predictions, or retrieved source data.
    prompt = json.dumps({"question": question.question, "answer_unit": question.answer_unit,
                       "authorized_question_metadata": _metadata_for_prompt(metadata),
                       "required_output_contract": SCHEMA_GUIDANCE}, ensure_ascii=False)
    if len(prompt.encode("utf-8")) > MAX_PROMPT_BYTES:
        raise ContractError("Semantic planning prompt exceeds its bounded input contract")
    return prompt


def _decode_response(response: Any) -> tuple[Any, str | None, str | None]:
    response_id = model_name = None
    if isinstance(response, Mapping):
        response_id = response.get("response_id") or response.get("id")
        model_name = response.get("model")
        content = response.get("content")
        if content is None and "choices" in response:
            try:
                content = response["choices"][0]["message"]["content"]
            except (IndexError, KeyError, TypeError):
                content = None
    else:
        content = response
    if isinstance(content, Mapping):
        if len(json.dumps(content, ensure_ascii=False).encode("utf-8")) > MAX_RESPONSE_BYTES:
            raise ContractError("Semantic planner response exceeds its bounded output contract")
        return dict(content), response_id if isinstance(response_id, str) else None, model_name if isinstance(model_name, str) else None
    if not isinstance(content, str):
        raise ContractError("Semantic planner returned no JSON content")
    if len(content.encode("utf-8")) > MAX_RESPONSE_BYTES:
        raise ContractError("Semantic planner response exceeds its bounded output contract")
    parsed = json.loads(content, parse_constant=lambda value: (_ for _ in ()).throw(ValueError(f"Invalid JSON constant {value}")))
    if not isinstance(parsed, dict):
        raise ContractError("Semantic planner response must be a JSON object")
    return parsed, response_id if isinstance(response_id, str) else None, model_name if isinstance(model_name, str) else None


class QuestionRequirementPlanner:
    """Structured semantic adapter; a caller must provide the actual model backend."""

    def __init__(self, complete: RequirementCompletion | None, *, model_name: str | None = None):
        self.complete = complete
        self.model_name = model_name

    def plan(self, question: Question, metadata: Mapping[str, Any] | None = None) -> QuestionRequirementContract:
        if not isinstance(question, Question):
            raise ContractError("QuestionRequirementPlanner requires the WattBot Question contract")
        try:
            prompt = _prompt(question, metadata)
        except Exception as exc:
            return unresolved_requirements(question, "invalid_question_metadata", detail=type(exc).__name__)
        if self.complete is None:
            return unresolved_requirements(question, "semantic_model_backend_unavailable")
        prompt_hash = hashlib.sha256((SYSTEM_PROMPT + "\0" + prompt).encode()).hexdigest()
        try:
            response = self.complete(SYSTEM_PROMPT, prompt)
            parsed, response_id, response_model = _decode_response(response)
            response_text = json.dumps(parsed, ensure_ascii=False, sort_keys=True)
            return parse_requirement_response(parsed, question, model_name=response_model or self.model_name,
                response_id=response_id, prompt_sha256=prompt_hash,
                response_sha256=hashlib.sha256(response_text.encode()).hexdigest())
        except Exception as exc:
            reason = "invalid_model_response" if isinstance(exc, (ContractError, ValueError, TypeError, json.JSONDecodeError)) else "semantic_model_call_failed"
            return unresolved_requirements(question, reason, model_name=self.model_name,
                prompt_sha256=prompt_hash, detail=type(exc).__name__)


def unresolved_requirements(question: Question, reason: str, *, model_name: str | None = None,
                            prompt_sha256: str | None = None, detail: str | None = None) -> QuestionRequirementContract:
    """Fail-closed empty contract; it never guesses entities, facts, or relations."""
    note = "Question semantics were not resolved; downstream must not treat empty requirements as evidence sufficiency."
    if detail:
        note += f" Runtime detail type: {detail}."
    return QuestionRequirementContract(1, _question_hash(question),
        question.answer_unit, "unknown", RequirementTarget("unknown", "Unresolved question target", None, None, None),
        (), (), (), (), (), (), (), (), (), (), "unresolved", (note,), "unresolved_fallback",
        model_name, None, prompt_sha256, None, reason)

