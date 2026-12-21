"""Bounded source-gap recovery over canonical KohakuRAG retrieval and Step 2.

This module never answers a question, calls a model, or weakens proof checking.
Its retriever and local-context adapters are injected so offline tests can prove
the controller contract while the canonical runtime supplies the pinned store.
"""
from __future__ import annotations

import asyncio
from dataclasses import asdict, dataclass, field, replace
from enum import Enum
import hashlib
import json
import re
import time
from typing import Any, Awaitable, Callable, Mapping, Sequence

from wattbot.contracts import ContractError, EvidencePacket, Question
from wattbot.evidence.chains import EvidenceAssessment, EvidenceChainAssembler, EvidenceCoverageDiagnostics, EvidenceExtractionError, KohakuEvidence, ProcessingOutcome, SourceAnchorInvalidError, SourceContextState, SourceHierarchy, Step3Route, SupportState
from wattbot.evidence.question_requirements import QuestionRequirementContract


class GapOrigin(str, Enum):
    NOT_IN_RETAINED_PACKETS = "NOT_IN_RETAINED_PACKETS"
    DROPPED_AFTER_RETRIEVAL = "DROPPED_AFTER_RETRIEVAL"
    LOCAL_HIERARCHY_CONTEXT_MISSING = "LOCAL_HIERARCHY_CONTEXT_MISSING"
    LOCAL_TABLE_CONTEXT_MISSING = "LOCAL_TABLE_CONTEXT_MISSING"
    PRESENT_BUT_SEMANTICALLY_UNRESOLVED = "PRESENT_BUT_SEMANTICALLY_UNRESOLVED"
    SOURCE_AVAILABILITY_UNKNOWN = "SOURCE_AVAILABILITY_UNKNOWN"
    TECHNICAL_FAILURE = "TECHNICAL_FAILURE"
    CONTRADICTORY = "CONTRADICTORY"
    NO_GAP = "NO_GAP"


class RecoveryChannel(str, Enum):
    INDEX = "INDEX"
    HIERARCHY = "HIERARCHY"
    PAGE_TABLE = "PAGE_TABLE"
    NONE = "NONE"


class RecoveryExecutionStatus(str, Enum):
    """Step 3 technical health, independent of Step 2 evidence assessment."""
    SUCCESS = "SUCCESS"
    RETRIEVAL_ADAPTER_UNAVAILABLE = "RETRIEVAL_ADAPTER_UNAVAILABLE"
    RETRIEVAL_TIMEOUT = "RETRIEVAL_TIMEOUT"
    RETRIEVAL_FAILED = "RETRIEVAL_FAILED"
    SOURCE_DOCUMENT_UNAVAILABLE = "SOURCE_DOCUMENT_UNAVAILABLE"
    SOURCE_HASH_MISMATCH = "SOURCE_HASH_MISMATCH"
    SOURCE_PAGE_INVALID = "SOURCE_PAGE_INVALID"
    SOURCE_ANCHOR_INVALID = "SOURCE_ANCHOR_INVALID"
    INVALID_REQUIREMENTS = "INVALID_REQUIREMENTS"
    RETRIEVAL_CONFIG_INVALID = "RETRIEVAL_CONFIG_INVALID"
    EVIDENCE_EXTRACTION_FAILED = "EVIDENCE_EXTRACTION_FAILED"
    EVIDENCE_MERGE_FAILED = "EVIDENCE_MERGE_FAILED"
    CONTEXT_BUDGET_EXHAUSTED = "CONTEXT_BUDGET_EXHAUSTED"
    BUDGET_EXHAUSTED = "BUDGET_EXHAUSTED"
    QUERY_CYCLE = "QUERY_CYCLE"
    NO_PROGRESS = "NO_PROGRESS"
    SERIALIZATION_FAILED = "SERIALIZATION_FAILED"


@dataclass(frozen=True)
class RecoveryLimits:
    max_rounds: int = 2
    max_queries_per_round: int = 2
    max_total_queries: int = 4
    max_retrieval_operations: int = 4
    max_new_nodes: int = 24
    max_new_characters: int = 48_000
    max_total_packets: int = 256
    max_total_characters: int = 240_000
    max_page_lookups: int = 2
    max_hierarchy_node_lookups: int = 24
    max_retrieval_seconds: float = 60.0
    max_report_bytes: int = 512_000

    def validate(self) -> None:
        expected_maxima = {
            "max_rounds": 2, "max_queries_per_round": 2, "max_total_queries": 4,
            "max_retrieval_operations": 4, "max_new_nodes": 24,
            "max_new_characters": 48_000, "max_total_packets": 256,
            "max_total_characters": 240_000,
        }
        for name, maximum in expected_maxima.items():
            value = getattr(self, name)
            if type(value) is not int or not 1 <= value <= maximum:
                raise ContractError(f"Recovery limit {name} must be in [1, {maximum}].")
        if type(self.max_page_lookups) is not int or not 0 <= self.max_page_lookups <= 2:
            raise ContractError("Recovery page lookup limit must be in [0, 2].")
        if type(self.max_hierarchy_node_lookups) is not int or not 0 <= self.max_hierarchy_node_lookups <= 24:
            raise ContractError("Recovery hierarchy lookup limit must be in [0, 24].")
        if (isinstance(self.max_retrieval_seconds, bool) or
                not isinstance(self.max_retrieval_seconds, (int, float)) or
                not 0 < self.max_retrieval_seconds <= 60):
            raise ContractError("Recovery retrieval deadline must be in (0, 60] seconds.")
        if type(self.max_report_bytes) is not int or not 4096 <= self.max_report_bytes <= 512_000:
            raise ContractError("Recovery report limit must be in [4096, 512000] bytes.")


@dataclass(frozen=True)
class RecoveryTarget:
    requirement_id: str
    question_sha256: str
    requirement_type: str
    missing_role: str
    origin: GapOrigin
    channel: RecoveryChannel
    entity_ids: tuple[str, ...]
    exact_mentions: tuple[str, ...]
    entity_roles: tuple[str, ...]
    entity_identity_statuses: tuple[str, ...]
    relation_direction: str | None
    predicate: str | None
    requested_units: tuple[str, ...]
    scope_constraints: tuple[str, ...]
    supporting_evidence_ids: tuple[str, ...]
    missing_information: str
    retrieval_rationale: str
    permitted_reason: str


@dataclass(frozen=True)
class RecoveryQuery:
    query_id: str
    requirement_ids: tuple[str, ...]
    query_text: str
    strategy: str
    relation_direction: str | None
    source_requirement_ids: tuple[str, ...]
    expected_answer_included: bool = False
    target: RecoveryTarget | None = None


@dataclass(frozen=True)
class RequirementRecoveryDecision:
    requirement_id: str
    requirement_type: str
    route: Step3Route
    origin: GapOrigin
    channel: RecoveryChannel
    assessment: EvidenceAssessment
    processing_outcome: ProcessingOutcome
    supporting_evidence_ids: tuple[str, ...]
    candidate_evidence_ids: tuple[str, ...]
    contradictory_evidence_ids: tuple[str, ...]
    missing_links: tuple[str, ...]
    query: RecoveryQuery | None
    reason: str


@dataclass(frozen=True)
class RecoveryDecision:
    primary_route: Step3Route
    routes_present: tuple[Step3Route, ...]
    eligible_requirement_ids: tuple[str, ...]
    disallowed_requirement_ids: tuple[str, ...]
    requirements: tuple[RequirementRecoveryDecision, ...]
    reason: str


@dataclass(frozen=True)
class RecoveryBatch:
    evidence: tuple[KohakuEvidence, ...] = ()
    processing_outcome: ProcessingOutcome = ProcessingOutcome.SUCCESS
    execution_status: RecoveryExecutionStatus = RecoveryExecutionStatus.SUCCESS
    retrieval_operations: int = 0
    physical_requests: int = 0
    page_lookups: int = 0
    hierarchy_node_lookups: int = 0
    receipt: Mapping[str, Any] = field(default_factory=dict)
    error_class: str | None = None
    error_reason: str | None = None
    operation_count_complete: bool = True
    physical_request_count_complete: bool = True


@dataclass(frozen=True)
class CoverageProgress:
    source_coverage_improved: tuple[str, ...]
    semantic_resolution_improved: tuple[str, ...]
    newly_supported_bridges: tuple[str, ...]
    source_coverage_count: int
    semantic_resolution_count: int
    candidate_context_added: tuple[str, ...] = ()
    candidate_context_count: int = 0


@dataclass(frozen=True)
class RecoveryRoundTrace:
    round_index: int
    decision_before: RecoveryDecision
    local_queries: tuple[str, ...]
    index_queries: tuple[RecoveryQuery, ...]
    retrieval_operations: int
    physical_requests: int
    page_lookups: int
    hierarchy_node_lookups: int
    nodes_returned: int
    nodes_new: int
    nodes_rejected: tuple[Mapping[str, Any], ...]
    node_provenance: tuple[Mapping[str, Any], ...]
    characters_added: int
    progress: CoverageProgress
    coverage_after: EvidenceCoverageDiagnostics
    receipt: Mapping[str, Any]
    elapsed_seconds: float
    execution_status: RecoveryExecutionStatus = RecoveryExecutionStatus.SUCCESS
    stop_reason: str | None = None


@dataclass(frozen=True)
class EvidenceGapRecoveryReport:
    schema_version: int
    question_sha256: str
    requirements_status: str
    initial_coverage: EvidenceCoverageDiagnostics
    final_coverage: EvidenceCoverageDiagnostics
    initial_evidence_ids: tuple[str, ...]
    recovered_evidence_ids: tuple[str, ...]
    recovered_evidence: tuple[KohakuEvidence, ...]
    recovery_query_count: int
    deduplicated_query_count: int
    retrieval_operations: int
    physical_requests: int
    operation_count_complete: bool
    physical_request_count_complete: bool
    page_lookups: int
    hierarchy_node_lookups: int
    nodes_returned: int
    nodes_new: int
    nodes_rejected: tuple[Mapping[str, Any], ...]
    initial_characters: int
    recovered_characters: int
    final_characters: int
    rounds: tuple[RecoveryRoundTrace, ...]
    final_decision: RecoveryDecision
    stop_reason: str
    execution_status: RecoveryExecutionStatus = RecoveryExecutionStatus.SUCCESS
    semantic_runtime: str = "PENDING"

    def as_dict(self, *, max_bytes: int = 512_000) -> dict[str, Any]:
        """Serialize a bounded receipt with each exact source anchor stored once.

        Coverage snapshots and recovery rounds often reuse the same anchored
        sentence for several typed requirements. The previous full nested
        serialization repeated those quotes and provenance fields until a
        valid recovery could exceed the fixed receipt bound. This encoding
        keeps every anchor field (including table/cell context) in one
        content-addressed catalog and preserves each typed row's references.
        """
        anchor_catalog: dict[str, dict[str, Any]] = {}

        def anchor_ref(anchor: Mapping[str, Any]) -> str:
            encoded = json.dumps(anchor, ensure_ascii=False, sort_keys=True,
                                 separators=(",", ":")).encode("utf-8")
            identifier = hashlib.sha256(encoded).hexdigest()
            anchor_catalog.setdefault(identifier, dict(anchor))
            return identifier

        def compact_coverage(snapshot: EvidenceCoverageDiagnostics) -> dict[str, Any]:
            coverage = _jsonable(asdict(snapshot))
            for row in coverage.get("requirements", []):
                for field_name in ("support_anchors", "candidate_anchors", "contradictory_anchors"):
                    row[field_name[:-1] + "_refs"] = [anchor_ref(anchor) for anchor in row.pop(field_name, [])]
            for chain in coverage.get("chains", []):
                chain["anchor_refs"] = [anchor_ref(anchor) for anchor in chain.pop("anchors", [])]
            return coverage

        receipt = _jsonable(asdict(self))
        receipt["receipt_encoding"] = "deduplicated_source_anchor_catalog_v1"
        receipt["initial_coverage"] = compact_coverage(self.initial_coverage)
        receipt["final_coverage"] = compact_coverage(self.final_coverage)
        for index, trace in enumerate(self.rounds):
            reference = next((pointer for snapshot, pointer in (
                (self.initial_coverage, "#/initial_coverage"),
                (self.final_coverage, "#/final_coverage"))
                if trace.coverage_after == snapshot), None)
            if reference is not None:
                receipt["rounds"][index]["coverage_after"] = {"$ref": reference}
            else:
                receipt["rounds"][index]["coverage_after"] = compact_coverage(trace.coverage_after)
            decision = trace.decision_before
            receipt["rounds"][index]["decision_before"] = {
                "$summary": True,
                "primary_route": decision.primary_route.value,
                "routes_present": [item.value for item in decision.routes_present],
                "eligible_requirement_ids": list(decision.eligible_requirement_ids),
                "disallowed_requirement_ids": list(decision.disallowed_requirement_ids),
                "reason": decision.reason,
                "requirements": [{"requirement_id": row.requirement_id,
                    "requirement_type": row.requirement_type,
                    "route": row.route.value, "origin": row.origin.value,
                    "channel": row.channel.value, "assessment": row.assessment.value,
                    "processing_outcome": row.processing_outcome.value,
                    "support_ids": list(row.supporting_evidence_ids),
                    "candidate_ids": list(row.candidate_evidence_ids),
                    "contradictory_ids": list(row.contradictory_evidence_ids),
                    "missing_links": list(row.missing_links),
                    "query_id": row.query.query_id if row.query else None,
                    "query_text": row.query.query_text if row.query else None,
                    "reason": row.reason} for row in decision.requirements],
            }
        receipt["source_anchor_catalog"] = anchor_catalog
        encoded_receipt = json.dumps(receipt, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode("utf-8")
        if len(encoded_receipt) <= max_bytes:
            return receipt

        # Explicit bounded degradation: retain decisions and all source
        # coordinates, but replace quote text with its digest. Never present a
        # support decision as complete when the complete receipt cannot fit.
        provenance = {}
        for identifier, anchor in anchor_catalog.items():
            quote = anchor.get("quote", "")
            provenance[identifier] = {key: value for key, value in anchor.items()
                                      if key not in {"quote", "hierarchy"}}
            provenance[identifier]["quote_sha256"] = hashlib.sha256(
                str(quote).encode("utf-8")).hexdigest()
            provenance[identifier]["quote_characters"] = len(quote)
            if "hierarchy" in anchor:
                provenance[identifier]["hierarchy"] = anchor["hierarchy"]
        summary = {
            "schema_version": self.schema_version,
            "receipt_encoding": "bounded_provenance_fallback_v1",
            "receipt_status": "SERIALIZATION_FAILED",
            "receipt_size_bytes": len(encoded_receipt),
            "max_report_bytes": max_bytes,
            "receipt_sha256": hashlib.sha256(encoded_receipt).hexdigest(),
            "question_sha256": self.question_sha256,
            "requirements_status": self.requirements_status,
            "execution_status": "SERIALIZATION_FAILED",
            "stop_reason": "RECOVERY_REPORT_RECEIPT_BOUND_EXCEEDED",
            "initial_evidence_ids": list(self.initial_evidence_ids),
            "recovered_evidence_ids": list(self.recovered_evidence_ids),
            "recovery_query_count": self.recovery_query_count,
            "retrieval_operations": self.retrieval_operations,
            "physical_requests": self.physical_requests,
            "nodes_returned": self.nodes_returned,
            "nodes_new": self.nodes_new,
            "initial_characters": self.initial_characters,
            "recovered_characters": self.recovered_characters,
            "final_characters": self.final_characters,
            "final_decision": {
                "primary_route": Step3Route.TECHNICAL_FAILURE.value,
                "eligible_requirement_ids": [],
                "disallowed_requirement_ids": [row.requirement_id for row in self.final_coverage.requirements],
                "reason": "Recovery receipt exceeded its bound; no source coverage is authorized for proof readiness.",
            },
            "source_anchor_catalog": provenance,
            "requirements": [{
                "requirement_id": row.requirement_id,
                "requirement_type": row.requirement_type,
                "assessment": EvidenceAssessment.UNASSESSED.value,
                "processing_outcome": ProcessingOutcome.CONTEXT_TRUNCATED.value,
                "support_state": SupportState.UNRESOLVED.value,
                "source_context_state": SourceContextState.INVALID_OR_UNAVAILABLE.value,
                "support_anchor_refs": [anchor_ref(_jsonable(asdict(anchor))) for anchor in row.support_anchors],
                "candidate_anchor_refs": [anchor_ref(_jsonable(asdict(anchor))) for anchor in row.candidate_anchors],
                "contradictory_anchor_refs": [anchor_ref(_jsonable(asdict(anchor))) for anchor in row.contradictory_anchors],
                "missing_links": list(row.missing_links),
                "reason": "Recovery receipt exceeded its fixed bound; evidence assessment invalidated.",
            } for row in self.final_coverage.requirements],
        }
        # The fallback deliberately contains only bounded scalar/provenance
        # fields. The configured fixed bound is at least 4096 bytes.
        compact = json.dumps(summary, ensure_ascii=False, sort_keys=True,
                             separators=(",", ":")).encode("utf-8")
        if len(compact) > max_bytes:
            # No source result is emitted if even the provenance summary cannot
            # fit. This path is deterministic and remains explicitly failed.
            summary = {"schema_version": self.schema_version,
                "receipt_encoding": "minimal_failure_v1",
                "receipt_status": "SERIALIZATION_FAILED",
                "receipt_size_bytes": len(encoded_receipt), "max_report_bytes": max_bytes,
                "receipt_sha256": hashlib.sha256(encoded_receipt).hexdigest(),
                "question_sha256": self.question_sha256,
                "requirements_status": self.requirements_status,
                "execution_status": "SERIALIZATION_FAILED",
                "stop_reason": "RECOVERY_REPORT_RECEIPT_BOUND_EXCEEDED",
                "recovered_evidence_ids": list(self.recovered_evidence_ids),
                "final_decision_route": self.final_decision.primary_route.value}
        return summary


Retriever = Callable[[Question, Sequence[RecoveryQuery]], Awaitable[RecoveryBatch]]
LocalRecoverer = Callable[[Question, Sequence[RequirementRecoveryDecision], Sequence[KohakuEvidence]], Awaitable[RecoveryBatch]]

_WORD = re.compile(r"[a-z0-9]+(?:[-'][a-z0-9]+)*", re.I)


def _jsonable(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Mapping):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_jsonable(item) for item in value]
    if hasattr(value, "__dataclass_fields__"):
        return _jsonable(asdict(value))
    return value


def _normalized_query(value: str) -> str:
    return " ".join(_WORD.findall(value.casefold()))


def _contains_exact(text: str, mention: str) -> bool:
    if not mention:
        return False
    return re.search(r"(?<![\w])" + re.escape(mention.strip()) + r"(?![\w])", text, re.I) is not None


def _row_anchors(row) -> tuple[Any, ...]:
    return tuple((*row.support_anchors, *row.candidate_anchors, *row.contradictory_anchors))


def _requirement_maps(requirements: QuestionRequirementContract):
    entity_map = {entity.id: entity for entity in requirements.entities}
    objects: dict[str, tuple[str, Any]] = {}
    sequences = (
        ("relation", requirements.relations), ("fact", requirements.facts),
        ("numeric", requirements.numerical_requirements), ("scope", requirements.scopes),
        ("table", requirements.table_requirements), ("source_role", requirements.source_roles),
        ("comparison", requirements.comparisons), ("operation", requirements.operations),
    )
    for kind, rows in sequences:
        for row in rows:
            objects[row.id] = (kind, row)
    return entity_map, objects


def _linked_source_roles(requirements: QuestionRequirementContract, requirement_id: str) -> tuple[Any, ...]:
    return tuple(role for role in requirements.source_roles if requirement_id in role.requirement_ids)


def _make_query(question: Question, requirements: QuestionRequirementContract,
                entities: Mapping[str, Any], row_record: tuple[str, Any],
                evidence_row) -> RecoveryQuery | None:
    kind, requirement = row_record
    query_parts: list[str] = []
    strategy = ""
    direction = None
    if kind == "relation":
        subject = entities.get(requirement.subject_entity_id)
        object_ = entities.get(requirement.object_entity_id)
        if (subject is None or object_ is None or subject.identity_status != "exact_mention" or
                object_.identity_status != "exact_mention" or requirement.interpretation != "resolved"):
            return None
        query_parts = [subject.mention, requirement.predicate, object_.mention]
        strategy = "directed_relation_endpoints"
        direction = requirement.direction
        relevant_entity_ids = {subject.id, object_.id}
    elif kind == "numeric":
        entity = entities.get(requirement.about_entity_id) if requirement.about_entity_id else None
        if entity is None or entity.identity_status != "exact_mention":
            return None
        query_parts = [entity.mention, requirement.measure,
                       *requirement.input_unit_candidates, requirement.requested_unit]
        strategy = "entity_measurement_unit"
        relevant_entity_ids = {entity.id}
    elif kind == "fact":
        entity = entities.get(requirement.about_entity_id) if requirement.about_entity_id else None
        if entity is None or entity.identity_status != "exact_mention":
            return None
        query_parts = [entity.mention, requirement.attribute]
        strategy = "entity_fact_attribute"
        relevant_entity_ids = {entity.id}
    elif kind == "scope":
        entity = entities.get(requirement.entity_id) if requirement.entity_id else None
        if entity is not None and entity.identity_status != "exact_mention":
            return None
        query_parts = [entity.mention if entity else "", requirement.question_quote]
        strategy = "exact_question_scope"
        relevant_entity_ids = {entity.id} if entity else set()
    elif kind == "table":
        entity = entities.get(requirement.entity_id) if requirement.entity_id else None
        if entity is not None and entity.identity_status != "exact_mention":
            return None
        query_parts = [entity.mention if entity else "", requirement.row_role,
                       requirement.column_role, requirement.value_role]
        strategy = "table_identity_header_cell"
        relevant_entity_ids = {entity.id} if entity else set()
    elif kind == "source_role":
        # Source roles are useful as a retrieval hint only when their linked
        # requirement itself provides exact question entities.
        linked_ids = requirement.requirement_ids
        linked_rows = [item for item in requirements.relations if item.id in linked_ids]
        if linked_rows:
            first = linked_rows[0]
            subject, object_ = entities.get(first.subject_entity_id), entities.get(first.object_entity_id)
            if not subject or not object_ or subject.identity_status != "exact_mention" or object_.identity_status != "exact_mention":
                return None
            query_parts = [subject.mention, first.predicate, object_.mention, requirement.role]
            direction = first.direction
            strategy = "source_role_directed_relation"
            relevant_entity_ids = {subject.id, object_.id}
        else:
            linked_numbers = [item for item in requirements.numerical_requirements if item.id in linked_ids]
            if not linked_numbers:
                return None
            number = linked_numbers[0]
            entity = entities.get(number.about_entity_id) if number.about_entity_id else None
            if not entity or entity.identity_status != "exact_mention":
                return None
            query_parts = [entity.mention, number.measure, number.requested_unit, requirement.role]
            strategy = "source_role_measurement"
            relevant_entity_ids = {entity.id}
    else:
        return None

    scope_constraints = tuple(dict.fromkeys(scope.question_quote for scope in requirements.scopes
        if scope.required and scope.question_quote and
        (scope.entity_id is None or scope.entity_id in relevant_entity_ids)))
    query_parts.extend(scope_constraints)

    query_text = " ".join(part.strip() for part in query_parts if isinstance(part, str) and part.strip())
    query_text = " ".join(query_text.split())
    if not query_text or len(query_text) > 500:
        return None
    origin = strategy
    query_hash = hashlib.sha256((requirements.question_sha256 + "\0" + evidence_row.requirement_id + "\0" +
                                 _normalized_query(query_text)).encode()).hexdigest()[:16]
    source_ids = tuple(dict.fromkeys(anchor.evidence_id for anchor in _row_anchors(evidence_row)))
    entity_ids: tuple[str, ...] = ()
    units: tuple[str, ...] = ()
    scopes: tuple[str, ...] = scope_constraints
    if kind == "relation":
        entity_ids = (requirement.subject_entity_id, requirement.object_entity_id)
    elif kind in {"numeric", "fact"}:
        entity_id = getattr(requirement, "about_entity_id", None)
        entity_ids = (entity_id,) if entity_id else ()
        units = (tuple(dict.fromkeys((*requirement.input_unit_candidates, requirement.requested_unit)))
                 if kind == "numeric" else ())
    elif kind in {"scope", "table"}:
        entity_id = getattr(requirement, "entity_id", None)
        entity_ids = (entity_id,) if entity_id else ()
        if kind == "scope" and requirement.question_quote:
            scopes = tuple(dict.fromkeys((*scopes, requirement.question_quote)))
        elif kind == "table":
            scopes = tuple(dict.fromkeys((*scopes, *(value for value in (requirement.row_role,
                requirement.column_role, requirement.value_role) if value))))
    elif kind == "source_role":
        for linked_id in requirement.requirement_ids:
            linked_relation = next((item for item in requirements.relations if item.id == linked_id), None)
            if linked_relation is not None:
                entity_ids = (linked_relation.subject_entity_id, linked_relation.object_entity_id)
                direction = linked_relation.direction
                break
            linked_number = next((item for item in requirements.numerical_requirements if item.id == linked_id), None)
            if linked_number is not None:
                entity_ids = ((linked_number.about_entity_id,) if linked_number.about_entity_id else ())
                units = ((linked_number.requested_unit,) if linked_number.requested_unit else ())
                break
    target = RecoveryTarget(evidence_row.requirement_id, requirements.question_sha256, kind, strategy,
        GapOrigin.NOT_IN_RETAINED_PACKETS, RecoveryChannel.INDEX, entity_ids,
        tuple(entities[item].mention for item in entity_ids if item in entities),
        tuple(entities[item].role for item in entity_ids if item in entities),
        tuple(entities[item].identity_status for item in entity_ids if item in entities), direction,
        getattr(requirement, "predicate", None), units, scopes, source_ids,
        f"Find source context for the typed {kind} requirement {evidence_row.requirement_id}.",
        "An exact identity and a specific missing source role were established from per-requirement diagnostics.",
        "Question requirements are resolved; candidate relations and technical failures are excluded.")
    return RecoveryQuery(f"rq_{query_hash}", (evidence_row.requirement_id,), query_text,
                         origin, direction, (evidence_row.requirement_id,), False, target)


class EvidenceGapRecoveryController:
    """Requirement-level recovery eligibility, bounded iteration, and reassessment."""

    _TECHNICAL = {
        ProcessingOutcome.EXTRACTION_FAILED, ProcessingOutcome.SOURCE_ANCHOR_INVALID,
        ProcessingOutcome.ASSESSMENT_TIMEOUT, ProcessingOutcome.SERIALIZATION_FAILED,
        ProcessingOutcome.CONTEXT_TRUNCATED, ProcessingOutcome.INVALID_REQUIREMENTS,
        ProcessingOutcome.REQUIREMENTS_UNAVAILABLE, ProcessingOutcome.ASSESSMENT_FAILED,
    }

    def __init__(self, *, limits: RecoveryLimits | None = None,
                 assembler: EvidenceChainAssembler | None = None):
        self.limits = limits or RecoveryLimits()
        self.limits.validate()
        self.assembler = assembler or EvidenceChainAssembler()

    def decide(self, question: Question, requirements: QuestionRequirementContract | None,
               evidence: Sequence[KohakuEvidence], coverage: EvidenceCoverageDiagnostics,
               *, retrieval_observation: Mapping[str, Any] | None = None) -> RecoveryDecision:
        from wattbot.evidence.chains import _valid_contract
        if requirements is None:
            if coverage.processing_outcome in self._TECHNICAL:
                return self._uniform_decision(coverage, Step3Route.TECHNICAL_FAILURE,
                    GapOrigin.TECHNICAL_FAILURE,
                    f"Step 2 processing failed with {coverage.processing_outcome.value}; recovery is blocked.")
            return self._uniform_decision(coverage, Step3Route.SEMANTIC_INTERPRETATION_PENDING,
                GapOrigin.SOURCE_AVAILABILITY_UNKNOWN,
                "Step 1 requirement contract is unavailable; retrieval is not authorized.")
        valid, contract_reason = _valid_contract(question, requirements)
        if not valid:
            return self._uniform_decision(coverage, Step3Route.TECHNICAL_FAILURE,
                GapOrigin.TECHNICAL_FAILURE, f"Invalid question requirement contract: {contract_reason}")
        if coverage.processing_outcome in self._TECHNICAL:
            return self._uniform_decision(coverage, Step3Route.TECHNICAL_FAILURE,
                GapOrigin.TECHNICAL_FAILURE,
                f"Step 2 processing failed with {coverage.processing_outcome.value}; recovery is blocked.")
        if requirements.runtime_status == "unresolved_fallback":
            return self._uniform_decision(coverage, Step3Route.SEMANTIC_INTERPRETATION_PENDING,
                GapOrigin.PRESENT_BUT_SEMANTICALLY_UNRESOLVED,
                "Step 1 produced no usable requirement contract; do not search for a guessed interpretation.")
        if coverage.processing_outcome == ProcessingOutcome.REQUIREMENTS_UNAVAILABLE:
            return self._uniform_decision(coverage, Step3Route.SEMANTIC_INTERPRETATION_PENDING,
                GapOrigin.SOURCE_AVAILABILITY_UNKNOWN, "Step 1 requirements are unavailable.")

        entities, objects = _requirement_maps(requirements)
        rows = {item.requirement_id: item for item in coverage.requirements}
        prerequisites: dict[str, set[str]] = {}
        for dependency in requirements.dependencies:
            prerequisites.setdefault(dependency.dependent_id, set()).add(dependency.prerequisite_id)
        decisions: list[RequirementRecoveryDecision] = []
        eligible: list[str] = []
        disallowed: list[str] = []
        any_contradiction = any(item.assessment == EvidenceAssessment.CONTRADICTED or
                                item.contradictory_anchors for item in coverage.requirements)
        if any_contradiction:
            # Preserve the whole contradictory context; do not search for a
            # preferred answer that could bury one side of the conflict.
            return self._uniform_decision(coverage, Step3Route.CONTRADICTORY_EVIDENCE,
                GapOrigin.CONTRADICTORY,
                "At least one required relation has contradictory source anchors; no automatic retrieval is allowed.")

        for identifier, row in rows.items():
            target_record = objects.get(identifier)
            if target_record is None:
                decisions.append(self._row_decision(row, Step3Route.TECHNICAL_FAILURE,
                    GapOrigin.TECHNICAL_FAILURE, RecoveryChannel.NONE, None,
                    "Coverage references an ID absent from the typed Step 1 contract."))
                disallowed.append(identifier)
                continue
            kind, requirement = target_record
            if not getattr(requirement, "required", True):
                decisions.append(self._row_decision(row, Step3Route.NO_RECOVERY_NEEDED,
                    GapOrigin.NO_GAP, RecoveryChannel.NONE, None, "Requirement is optional."))
                continue
            if row.processing_outcome in self._TECHNICAL:
                decisions.append(self._row_decision(row, Step3Route.TECHNICAL_FAILURE,
                    GapOrigin.TECHNICAL_FAILURE, RecoveryChannel.NONE, None,
                    row.reason or f"Requirement processing failed with {row.processing_outcome.value}."))
                disallowed.append(identifier)
                continue
            if row.processing_outcome == ProcessingOutcome.REQUIREMENTS_UNAVAILABLE:
                decisions.append(self._row_decision(row, Step3Route.SEMANTIC_INTERPRETATION_PENDING,
                    GapOrigin.PRESENT_BUT_SEMANTICALLY_UNRESOLVED, RecoveryChannel.NONE, None,
                    row.reason or "Question requirements are unavailable; retrieval is not authorized."))
                disallowed.append(identifier)
                continue
            if row.assessment == EvidenceAssessment.SUPPORTED:
                decisions.append(self._row_decision(row, Step3Route.NO_RECOVERY_NEEDED,
                    GapOrigin.NO_GAP, RecoveryChannel.NONE, None, "Requirement already has source support."))
                continue

            pending_prerequisite = self._pending_prerequisite(identifier, prerequisites, rows)
            if pending_prerequisite is not None:
                decisions.append(self._row_decision(row, Step3Route.SEMANTIC_INTERPRETATION_PENDING,
                    GapOrigin.PRESENT_BUT_SEMANTICALLY_UNRESOLVED, RecoveryChannel.NONE, None,
                    f"Prerequisite requirement {pending_prerequisite} must be resolved before this dependent requirement can be targeted."))
                disallowed.append(identifier)
                continue

            identity_pending, _, _ = self._identity_state(kind, requirement, entities, evidence)
            if identity_pending:
                decisions.append(self._row_decision(row, Step3Route.SEMANTIC_INTERPRETATION_PENDING,
                    GapOrigin.PRESENT_BUT_SEMANTICALLY_UNRESOLVED, RecoveryChannel.NONE, None,
                    "Requirement endpoint identity or direction is unresolved."))
                disallowed.append(identifier)
                continue

            if kind == "relation":
                query, reason, origin, channel = self._relation_gap(
                    question, requirements, entities, requirement, row, evidence, retrieval_observation)
                if query is None:
                    decisions.append(self._row_decision(row, Step3Route.SEMANTIC_INTERPRETATION_PENDING,
                        origin, RecoveryChannel.NONE, None, reason))
                    disallowed.append(identifier)
                else:
                    decisions.append(self._row_decision(row, Step3Route.RECOVERABLE_EVIDENCE_GAP,
                        origin, channel, query, reason))
                    eligible.append(identifier)
                continue

            if kind == "source_role":
                linked = [rows[item] for item in requirement.requirement_ids if item in rows]
                if linked and all(item.assessment == EvidenceAssessment.SUPPORTED for item in linked):
                    decisions.append(self._row_decision(row, Step3Route.NO_RECOVERY_NEEDED,
                        GapOrigin.NO_GAP, RecoveryChannel.NONE, None,
                        "Every linked fact/relation requirement already has source support."))
                    continue
                if linked:
                    decisions.append(self._row_decision(row, Step3Route.SEMANTIC_INTERPRETATION_PENDING,
                        GapOrigin.PRESENT_BUT_SEMANTICALLY_UNRESOLVED, RecoveryChannel.NONE, None,
                        "A linked requirement is unsupported, semantically pending, or independently recoverable; do not duplicate its query as an abstract source role."))
                    disallowed.append(identifier)
                    continue
                query = self._source_role_query(question, requirements, entities, requirement, row, objects)
                if query is None:
                    decisions.append(self._row_decision(row, Step3Route.SEMANTIC_INTERPRETATION_PENDING,
                        GapOrigin.SOURCE_AVAILABILITY_UNKNOWN, RecoveryChannel.NONE, None,
                        "No exact linked entity/measurement supports a safe source-role query."))
                    disallowed.append(identifier)
                    continue
                decisions.append(self._row_decision(row, Step3Route.RECOVERABLE_EVIDENCE_GAP,
                    GapOrigin.NOT_IN_RETAINED_PACKETS, RecoveryChannel.INDEX, query,
                    "No linked source anchor is retained for this required source role."))
                eligible.append(identifier)
                continue

            if kind in {"comparison", "operation"}:
                decisions.append(self._row_decision(row, Step3Route.SEMANTIC_INTERPRETATION_PENDING,
                    GapOrigin.PRESENT_BUT_SEMANTICALLY_UNRESOLVED, RecoveryChannel.NONE, None,
                    "Derived requirement depends on separately represented operands; it cannot generate duplicate retrieval."))
                disallowed.append(identifier)
                continue

            if kind == "table" and (row.candidate_anchors or
                                     self._known_page_for_requirement(requirement, evidence, entities)):
                query = _make_query(question, requirements, entities, target_record, row)
                if query is not None:
                    origin = (GapOrigin.LOCAL_TABLE_CONTEXT_MISSING if row.candidate_anchors else
                              GapOrigin.LOCAL_TABLE_CONTEXT_MISSING)
                    decisions.append(self._row_decision(row, Step3Route.RECOVERABLE_EVIDENCE_GAP,
                        origin, RecoveryChannel.PAGE_TABLE, query,
                        "A known source page exists, but faithful table header/row/cell context is absent."))
                    eligible.append(identifier)
                    continue

            if row.candidate_anchors:
                missing = self._concrete_missing_piece(kind, requirement, row)
                if missing is None:
                    decisions.append(self._row_decision(row, Step3Route.SEMANTIC_INTERPRETATION_PENDING,
                        GapOrigin.PRESENT_BUT_SEMANTICALLY_UNRESOLVED, RecoveryChannel.NONE, None,
                        "Relevant source text is retained; its role, unit, scope, or relation interpretation remains unresolved."))
                    disallowed.append(identifier)
                    continue
                query = _make_query(question, requirements, entities, target_record, row)
                if query is None:
                    decisions.append(self._row_decision(row, Step3Route.SEMANTIC_INTERPRETATION_PENDING,
                        GapOrigin.SOURCE_AVAILABILITY_UNKNOWN, RecoveryChannel.NONE, None,
                        "A source element is missing, but no safe exact-identity query can be formed."))
                    disallowed.append(identifier)
                    continue
                channel = self._local_channel(kind, row, evidence)
                origin = (GapOrigin.LOCAL_HIERARCHY_CONTEXT_MISSING if channel == RecoveryChannel.HIERARCHY else
                          GapOrigin.LOCAL_TABLE_CONTEXT_MISSING if channel == RecoveryChannel.PAGE_TABLE else
                          GapOrigin.NOT_IN_RETAINED_PACKETS)
                decisions.append(self._row_decision(row, Step3Route.RECOVERABLE_EVIDENCE_GAP,
                    origin, channel, query, missing))
                eligible.append(identifier)
                continue

            if row.assessment in {EvidenceAssessment.CANDIDATE, EvidenceAssessment.UNASSESSED}:
                decisions.append(self._row_decision(row, Step3Route.SEMANTIC_INTERPRETATION_PENDING,
                    GapOrigin.PRESENT_BUT_SEMANTICALLY_UNRESOLVED, RecoveryChannel.NONE, None,
                    row.reason or "A candidate/ambiguous judgment cannot be turned into a search request."))
                disallowed.append(identifier)
                continue

            if row.assessment == EvidenceAssessment.UNRESOLVED and row.source_context_state == SourceContextState.NOT_IN_SUPPLIED_PACKETS:
                query = _make_query(question, requirements, entities, target_record, row)
                if query is None:
                    decisions.append(self._row_decision(row, Step3Route.SEMANTIC_INTERPRETATION_PENDING,
                        GapOrigin.SOURCE_AVAILABILITY_UNKNOWN, RecoveryChannel.NONE, None,
                        "No retained source anchor and no safe query target are available."))
                    disallowed.append(identifier)
                    continue
                origin = self._gap_origin(identifier, requirement, retrieval_observation)
                decisions.append(self._row_decision(row, Step3Route.RECOVERABLE_EVIDENCE_GAP,
                    origin, self._local_channel(kind, row, evidence), query,
                    "No source anchor for this required role is present in the canonical packets."))
                eligible.append(identifier)
                continue

            decisions.append(self._row_decision(row, Step3Route.SEMANTIC_INTERPRETATION_PENDING,
                GapOrigin.PRESENT_BUT_SEMANTICALLY_UNRESOLVED, RecoveryChannel.NONE, None,
                "Available diagnostics do not prove a source passage is absent."))
            disallowed.append(identifier)

        routes = tuple(dict.fromkeys(item.route for item in decisions))
        if eligible:
            primary = Step3Route.RECOVERABLE_EVIDENCE_GAP
        elif Step3Route.TECHNICAL_FAILURE in routes:
            primary = Step3Route.TECHNICAL_FAILURE
        elif Step3Route.CONTRADICTORY_EVIDENCE in routes:
            primary = Step3Route.CONTRADICTORY_EVIDENCE
        elif Step3Route.SEMANTIC_INTERPRETATION_PENDING in routes:
            primary = Step3Route.SEMANTIC_INTERPRETATION_PENDING
        else:
            primary = Step3Route.NO_RECOVERY_NEEDED
        return RecoveryDecision(primary, routes, tuple(eligible), tuple(dict.fromkeys(disallowed)),
            tuple(decisions), "Per-requirement routing; semantic pending may coexist with independently proven source gaps.")

    @staticmethod
    def _pending_prerequisite(requirement_id, prerequisites, rows):
        visited = set()
        pending = []
        stack = list(prerequisites.get(requirement_id, ()))
        while stack:
            identifier = stack.pop()
            if identifier in visited:
                continue
            visited.add(identifier)
            stack.extend(prerequisites.get(identifier, ()))
            row = rows.get(identifier)
            if row is None:
                return identifier
            if row.processing_outcome != ProcessingOutcome.SUCCESS or row.assessment != EvidenceAssessment.SUPPORTED:
                pending.append(identifier)
        return sorted(pending)[0] if pending else None

    def _relation_gap(self, question, requirements, entities, relation, row, evidence, observation):
        subject = entities[relation.subject_entity_id]
        object_ = entities[relation.object_entity_id]
        complete_source = any(_contains_exact(anchor.quote, subject.mention) and
                              _contains_exact(anchor.quote, object_.mention)
                              for anchor in row.candidate_anchors)
        if complete_source:
            return None, "Both relation endpoints already appear in a retained source passage; retrieval cannot resolve semantics.", GapOrigin.PRESENT_BUT_SEMANTICALLY_UNRESOLVED, RecoveryChannel.NONE
        query = _make_query(question, requirements, entities, ("relation", relation), row)
        if query is None:
            return None, "Exact directed endpoints do not support a bounded query.", GapOrigin.SOURCE_AVAILABILITY_UNKNOWN, RecoveryChannel.NONE
        subject_present = self._mention_in_evidence(subject.mention, evidence)
        object_present = self._mention_in_evidence(object_.mention, evidence)
        if subject_present and object_present:
            reason = "Both endpoint mentions occur only in separate/unlinked packets; a source passage bridging the directed relation is absent."
        else:
            missing = object_.mention if subject_present else subject.mention if object_present else "both exact endpoints"
            reason = f"The source role needs an exact endpoint/link for {missing}; no supported or complete relation passage is retained."
        return query, reason, self._gap_origin(relation.id, relation, observation), RecoveryChannel.INDEX

    def _source_role_query(self, question, requirements, entities, source_role, source_row, objects):
        for req_id in source_role.requirement_ids:
            record = objects.get(req_id)
            if record is None:
                continue
            query = _make_query(question, requirements, entities, record, source_row)
            if query is not None:
                target = replace(query.target, requirement_id=source_role.id,
                    requirement_type="source_role", origin=GapOrigin.NOT_IN_RETAINED_PACKETS,
                    supporting_evidence_ids=tuple(dict.fromkeys((*query.target.supporting_evidence_ids,
                        *(anchor.evidence_id for anchor in _row_anchors(source_row))))))
                return replace(query, requirement_ids=(source_role.id, req_id),
                               source_requirement_ids=(req_id,), target=target)
        return None

    @staticmethod
    def _gap_origin(requirement_id, requirement, observation):
        if not isinstance(observation, Mapping):
            return GapOrigin.NOT_IN_RETAINED_PACKETS
        explicit = observation.get("dropped_requirement_ids", ())
        if requirement_id in explicit:
            return GapOrigin.DROPPED_AFTER_RETRIEVAL
        dropped = observation.get("dropped_nodes", ())
        for item in dropped if isinstance(dropped, (tuple, list)) else ():
            if isinstance(item, Mapping) and item.get("requirement_id") == requirement_id and item.get("provenance_valid") is True:
                return GapOrigin.DROPPED_AFTER_RETRIEVAL
        return GapOrigin.NOT_IN_RETAINED_PACKETS

    @staticmethod
    def _known_page_for_requirement(requirement, evidence, entities):
        entity = entities.get(requirement.entity_id) if requirement.entity_id else None
        if entity is None or entity.identity_status != "exact_mention":
            return False
        # Page identity is eligible only when the exact question entity is
        # present; page co-location is never table support.
        return any(item.packet.page > 0 and _contains_exact(item.packet.text, entity.mention)
                   for item in evidence)

    @staticmethod
    def _entity_state(kind, requirement, entities):
        ids = []
        if kind == "relation":
            ids = [requirement.subject_entity_id, requirement.object_entity_id]
            if requirement.interpretation != "resolved" or requirement.direction != "subject_to_object":
                return True
        elif kind in {"numeric", "fact"}:
            identifier = getattr(requirement, "about_entity_id", None)
            ids = [identifier] if identifier else []
        elif kind in {"scope", "table"}:
            identifier = getattr(requirement, "entity_id", None)
            ids = [identifier] if identifier else []
        return any(identifier not in entities or entities[identifier].identity_status != "exact_mention" for identifier in ids)

    def _identity_state(self, kind, requirement, entities, evidence):
        pending = self._entity_state(kind, requirement, entities)
        present, missing = [], []
        ids = ([requirement.subject_entity_id, requirement.object_entity_id] if kind == "relation" else
               [getattr(requirement, "about_entity_id", None)] if kind in {"numeric", "fact"} else
               [getattr(requirement, "entity_id", None)] if kind in {"scope", "table"} else [])
        for identifier in ids:
            if identifier is None:
                continue
            mention = entities[identifier].mention
            (present if self._mention_in_evidence(mention, evidence) else missing).append(identifier)
        return pending, tuple(present), tuple(missing)

    @staticmethod
    def _mention_in_evidence(mention: str, evidence: Sequence[KohakuEvidence]) -> bool:
        return any(_contains_exact(item.packet.text, mention) for item in evidence)

    def _concrete_missing_piece(self, kind, requirement, row):
        quotes = [anchor.quote for anchor in row.candidate_anchors]
        if kind == "numeric":
            measure_present = any(_contains_exact(quote, requirement.measure) for quote in quotes)
            number_present = any(re.search(r"(?<![\w.])[+-]?(?:\d[\d,]*(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?", quote) for quote in quotes)
            if not measure_present:
                return f"Missing source measurement phrase: {requirement.measure}."
            if not number_present:
                return "The entity/measure candidate contains no numerical operand."
            units = requirement.input_unit_candidates or ((requirement.requested_unit,) if requirement.requested_unit else ())
            if units and not any(_contains_exact(quote, unit) for quote in quotes for unit in units):
                return f"The source number lacks a compatible adjacent unit among: {', '.join(units)}."
            return None
        if kind == "scope":
            if requirement.question_quote and not any(_contains_exact(quote, requirement.question_quote) for quote in quotes):
                return f"Missing scoped source phrase: {requirement.question_quote}."
            return None
        if kind == "table":
            return "Faithful table row/header/cell context is missing from the retained packet."
        if kind == "fact":
            if not any(_contains_exact(quote, requirement.attribute) for quote in quotes):
                return f"Missing source fact attribute: {requirement.attribute}."
        return None

    @staticmethod
    def _local_channel(kind, row, evidence):
        if kind == "table" and any(anchor.page > 0 for anchor in row.candidate_anchors):
            return RecoveryChannel.PAGE_TABLE
        packet_ids = {item.packet.id for item in evidence}
        if any(anchor.hierarchy.parent_id and anchor.hierarchy.parent_id not in packet_ids
               for anchor in row.candidate_anchors):
            return RecoveryChannel.HIERARCHY
        return RecoveryChannel.INDEX

    def _row_decision(self, row, route, origin, channel, query, reason):
        if query is not None and query.target is not None:
            query = replace(query, target=replace(query.target, origin=origin, channel=channel))
        return RequirementRecoveryDecision(row.requirement_id, row.requirement_type, route, origin, channel,
            row.assessment, row.processing_outcome,
            tuple(anchor.evidence_id for anchor in row.support_anchors),
            tuple(anchor.evidence_id for anchor in row.candidate_anchors),
            tuple(anchor.evidence_id for anchor in row.contradictory_anchors), row.missing_links,
            query, reason)

    def _uniform_decision(self, coverage, route, origin, reason):
        decisions = tuple(RequirementRecoveryDecision(row.requirement_id, row.requirement_type,
            route, origin, RecoveryChannel.NONE, row.assessment, row.processing_outcome,
            tuple(anchor.evidence_id for anchor in row.support_anchors), tuple(anchor.evidence_id for anchor in row.candidate_anchors),
            tuple(anchor.evidence_id for anchor in row.contradictory_anchors), row.missing_links, None, reason)
            for row in coverage.requirements)
        return RecoveryDecision(route, (route,), (), tuple(row.requirement_id for row in decisions),
                                decisions, reason)

    async def run(self, question, requirements, initial_evidence, *, retriever,
                  local_recoverer=None, retrieval_observation=None, initial_coverage=None):
        self.limits.validate()
        initial_evidence = tuple(initial_evidence)
        if initial_coverage is None:
            initial_coverage = self.assembler.assemble(question, requirements, initial_evidence)
        elif (not isinstance(initial_coverage, EvidenceCoverageDiagnostics) or
              (requirements is not None and initial_coverage.question_sha256 != requirements.question_sha256)):
            initial_coverage = self.assembler.assemble(question, None, initial_evidence)
        current_evidence = list(initial_evidence)
        current_coverage = initial_coverage
        initial_ids = {item.packet.id for item in initial_evidence}
        provenance: dict[str, Mapping[str, Any]] = {}
        rounds: list[RecoveryRoundTrace] = []
        rejected_all: list[Mapping[str, Any]] = []
        seen_queries: set[str] = set()
        seen_local_targets: set[tuple[Any, ...]] = set()
        failed_local_requirement_ids: set[str] = set()
        total_queries = total_ops = total_physical = total_pages = total_hierarchy = 0
        total_returned = total_new = total_recovered_chars = total_deduped = 0
        operation_count_complete = physical_request_count_complete = True
        stop = "ROUND_BUDGET_EXHAUSTED"
        execution_status = RecoveryExecutionStatus.SUCCESS

        while len(rounds) < self.limits.max_rounds:
            before = current_coverage
            decision = self.decide(question, requirements, current_evidence, before,
                                   retrieval_observation=retrieval_observation)
            if not decision.eligible_requirement_ids:
                stop = self._stop_for_decision(decision)
                break
            if set(decision.eligible_requirement_ids) <= failed_local_requirement_ids:
                stop = "LOCAL_CONTEXT_FAILURE_RECORDED"
                break
            round_start = time.monotonic()
            local_queries: list[str] = []
            index_queries: list[RecoveryQuery] = []
            round_rejected: list[Mapping[str, Any]] = []
            round_returned = 0
            round_ops = round_physical = round_pages = round_hierarchy = 0
            new_round_ids: set[str] = set()
            round_chars = 0
            local_receipt: Mapping[str, Any] = {}
            index_receipt: Mapping[str, Any] = {}
            terminal_failure: str | None = None
            round_execution_status = RecoveryExecutionStatus.SUCCESS
            local_extraction_failed = False
            generated = 0

            local_rows = []
            for row in decision.requirements:
                if (row.requirement_id not in decision.eligible_requirement_ids or
                        row.channel not in {RecoveryChannel.PAGE_TABLE, RecoveryChannel.HIERARCHY} or
                        row.query is None or row.query.target is None):
                    continue
                target = row.query.target
                key = (row.requirement_id, row.channel.value, target.supporting_evidence_ids,
                       target.entity_ids, target.scope_constraints)
                if key in seen_local_targets:
                    continue
                seen_local_targets.add(key)
                local_rows.append(row)
            if local_rows:
                local_queries.extend(f"{row.requirement_id}:{row.query.target.missing_role}"
                                     for row in local_rows if row.query and row.query.target)
                if local_recoverer is None:
                    terminal_failure = "LOCAL_CONTEXT_ADAPTER_UNAVAILABLE"
                    round_execution_status = RecoveryExecutionStatus.RETRIEVAL_ADAPTER_UNAVAILABLE
                else:
                    targets = tuple(row.query.target for row in local_rows if row.query and row.query.target)
                    try:
                        batch = await asyncio.wait_for(local_recoverer(question, targets, tuple(current_evidence)),
                            timeout=self.limits.max_retrieval_seconds)
                    except asyncio.TimeoutError:
                        batch = RecoveryBatch(execution_status=RecoveryExecutionStatus.RETRIEVAL_TIMEOUT,
                            error_class="TimeoutError", error_reason="Local context recovery timed out.",
                            operation_count_complete=False, physical_request_count_complete=False)
                    except Exception as exc:
                        batch = RecoveryBatch(execution_status=RecoveryExecutionStatus.RETRIEVAL_FAILED,
                            error_class=type(exc).__name__, error_reason=str(exc)[:500],
                            operation_count_complete=False, physical_request_count_complete=False)
                    if not isinstance(batch, RecoveryBatch) or not self._valid_batch(batch):
                        batch = RecoveryBatch(execution_status=RecoveryExecutionStatus.RETRIEVAL_FAILED,
                            error_class="InvalidRecoveryBatch", error_reason="Local adapter returned an invalid typed batch.",
                            operation_count_complete=False, physical_request_count_complete=False)
                    operation_count_complete &= batch.operation_count_complete
                    physical_request_count_complete &= batch.physical_request_count_complete
                    local_receipt = _jsonable(batch.receipt)
                    round_pages += batch.page_lookups
                    round_hierarchy += batch.hierarchy_node_lookups
                    round_physical += batch.physical_requests
                    round_returned += len(batch.evidence)
                    if batch.execution_status != RecoveryExecutionStatus.SUCCESS:
                        round_execution_status = batch.execution_status
                        terminal_failure = self._technical_stop(batch)
                        # A local PAGE_TABLE/HIERARCHY extraction failure must
                        # remain visible, but it must not suppress independent
                        # bounded INDEX queries for other eligible requirements.
                        # The failed local target itself is never promoted or
                        # retried in this branch.
                        if batch.execution_status == RecoveryExecutionStatus.EVIDENCE_EXTRACTION_FAILED:
                            local_extraction_failed = True
                            failed_local_requirement_ids.update(row.requirement_id for row in local_rows)
                            terminal_failure = None
                    elif batch.processing_outcome != ProcessingOutcome.SUCCESS:
                        round_execution_status = RecoveryExecutionStatus.EVIDENCE_EXTRACTION_FAILED
                        terminal_failure = self._technical_stop(batch)
                        if batch.processing_outcome == ProcessingOutcome.EXTRACTION_FAILED:
                            local_extraction_failed = True
                            failed_local_requirement_ids.update(row.requirement_id for row in local_rows)
                            terminal_failure = None
                    elif batch.physical_requests != 0:
                        round_execution_status = RecoveryExecutionStatus.RETRIEVAL_FAILED
                        terminal_failure = "UNEXPECTED_PHYSICAL_REQUEST"
                    elif (total_pages + round_pages > self.limits.max_page_lookups or
                          total_hierarchy + round_hierarchy > self.limits.max_hierarchy_node_lookups):
                        round_execution_status = RecoveryExecutionStatus.BUDGET_EXHAUSTED
                        terminal_failure = "LOCAL_CONTEXT_LOOKUP_BUDGET_EXHAUSTED"
                    else:
                        additions, merge_rejected, merge_error = self._validated_merge(
                            current_evidence, batch.evidence,
                            remaining_new_nodes=self.limits.max_new_nodes-total_new,
                            remaining_new_characters=self.limits.max_new_characters-total_recovered_chars)
                        round_rejected.extend(merge_rejected)
                        if merge_error:
                            round_execution_status = self._merge_error_status(merge_error)
                            terminal_failure = merge_error
                        else:
                            for item in additions:
                                provenance[item.packet.id] = {"channel": "local", "round": len(rounds) + 1,
                                    "query_ids": [row.query.query_id for row in local_rows if row.query],
                                    "requirement_ids": [identifier for row in local_rows for identifier in row.query.requirement_ids]}
                                current_evidence.append(item)
                                new_round_ids.add(item.packet.id)
                                round_chars += len(item.packet.text)
                            current_coverage = self.assembler.assemble(question, requirements, current_evidence)

            if terminal_failure is None:
                after_local = self.decide(question, requirements, current_evidence, current_coverage,
                                          retrieval_observation=retrieval_observation)
                index_queries, generated, deduped = self._queries_for_decision(
                    question, requirements, after_local, self.limits.max_queries_per_round,
                    self.limits.max_total_queries - total_queries,
                    self.limits.max_retrieval_operations - total_ops, seen_queries)
                total_deduped += deduped
                if local_extraction_failed and not index_queries:
                    terminal_failure = "LOCAL_EVIDENCE_EXTRACTION_FAILED_NO_INDEPENDENT_INDEX_TARGET"
                if after_local.eligible_requirement_ids and not index_queries and not local_rows:
                    terminal_failure = "NO_NEW_BOUNDED_QUERY"
                    round_execution_status = (RecoveryExecutionStatus.BUDGET_EXHAUSTED
                        if total_queries >= self.limits.max_total_queries or
                           total_ops >= self.limits.max_retrieval_operations
                        else RecoveryExecutionStatus.QUERY_CYCLE)
                if index_queries:
                    if retriever is None:
                        terminal_failure = "RETRIEVAL_ADAPTER_UNAVAILABLE"
                        round_execution_status = RecoveryExecutionStatus.RETRIEVAL_ADAPTER_UNAVAILABLE
                    else:
                        try:
                            batch = await asyncio.wait_for(retriever(question, index_queries),
                                timeout=self.limits.max_retrieval_seconds)
                        except asyncio.TimeoutError:
                            batch = RecoveryBatch(execution_status=RecoveryExecutionStatus.RETRIEVAL_TIMEOUT,
                                error_class="TimeoutError", error_reason="Kohaku retrieval timed out.",
                                operation_count_complete=False, physical_request_count_complete=False)
                        except Exception as exc:
                            batch = RecoveryBatch(execution_status=RecoveryExecutionStatus.RETRIEVAL_FAILED,
                                error_class=type(exc).__name__, error_reason=str(exc)[:500],
                                operation_count_complete=False, physical_request_count_complete=False)
                        if not isinstance(batch, RecoveryBatch) or not self._valid_batch(batch):
                            batch = RecoveryBatch(execution_status=RecoveryExecutionStatus.RETRIEVAL_FAILED,
                                error_class="InvalidRecoveryBatch", error_reason="Kohaku adapter returned an invalid typed batch.",
                                operation_count_complete=False, physical_request_count_complete=False)
                        operation_count_complete &= batch.operation_count_complete
                        physical_request_count_complete &= batch.physical_request_count_complete
                        index_receipt = _jsonable(batch.receipt)
                        if batch.error_class or batch.error_reason:
                            index_receipt = {**dict(index_receipt), "recovery_error": {
                                "class": batch.error_class, "reason": batch.error_reason}}
                        total_queries += len(index_queries)
                        round_physical += batch.physical_requests
                        round_returned += len(batch.evidence)
                        round_ops += batch.retrieval_operations
                        # Index retrieval also expands native hierarchy context.
                        # Count completed work even when the batch later fails.
                        round_hierarchy += batch.hierarchy_node_lookups
                        if batch.execution_status != RecoveryExecutionStatus.SUCCESS:
                            round_execution_status = batch.execution_status
                            terminal_failure = self._technical_stop(batch)
                        elif batch.processing_outcome != ProcessingOutcome.SUCCESS:
                            round_execution_status = RecoveryExecutionStatus.SOURCE_ANCHOR_INVALID if batch.processing_outcome == ProcessingOutcome.SOURCE_ANCHOR_INVALID else RecoveryExecutionStatus.EVIDENCE_EXTRACTION_FAILED
                            terminal_failure = self._technical_stop(batch)
                        elif batch.physical_requests != 0:
                            round_execution_status = RecoveryExecutionStatus.RETRIEVAL_FAILED
                            terminal_failure = "UNEXPECTED_PHYSICAL_REQUEST"
                        elif batch.retrieval_operations != len(index_queries):
                            round_execution_status = RecoveryExecutionStatus.RETRIEVAL_FAILED
                            terminal_failure = "RETRIEVAL_FANOUT_UNENFORCED"
                        elif total_ops + batch.retrieval_operations > self.limits.max_retrieval_operations:
                            round_execution_status = RecoveryExecutionStatus.BUDGET_EXHAUSTED
                            terminal_failure = "RETRIEVAL_OPERATION_BUDGET_EXHAUSTED"
                        elif total_hierarchy + round_hierarchy > self.limits.max_hierarchy_node_lookups:
                            round_execution_status = RecoveryExecutionStatus.BUDGET_EXHAUSTED
                            terminal_failure = "HIERARCHY_NODE_LOOKUP_BUDGET_EXHAUSTED"
                        else:
                            additions, merge_rejected, merge_error = self._validated_merge(
                                current_evidence, batch.evidence,
                                remaining_new_nodes=self.limits.max_new_nodes-total_new-len(new_round_ids),
                                remaining_new_characters=self.limits.max_new_characters-total_recovered_chars-round_chars)
                            round_rejected.extend(merge_rejected)
                            if merge_error:
                                round_execution_status = self._merge_error_status(merge_error)
                                terminal_failure = merge_error
                            else:
                                query_to_nodes = batch.receipt.get("query_to_nodes", {}) if isinstance(batch.receipt, Mapping) else {}
                                for item in additions:
                                    node_queries = [query.query_id for query in index_queries
                                        if item.packet.id in query_to_nodes.get(query.query_id, ()) or
                                           item.packet.chunk_id in query_to_nodes.get(query.query_id, ())]
                                    provenance[item.packet.id] = {"channel": "index", "round": len(rounds) + 1,
                                        "query_ids": node_queries,
                                        "requirement_ids": list(dict.fromkeys(req for query in index_queries
                                            if query.query_id in node_queries for req in query.requirement_ids)),
                                        "query_attribution_verified": bool(node_queries)}
                                    current_evidence.append(item)
                                    new_round_ids.add(item.packet.id)
                                    round_chars += len(item.packet.text)
                                current_coverage = self.assembler.assemble(question, requirements, current_evidence)

            total_pages += round_pages
            total_hierarchy += round_hierarchy
            total_physical += round_physical
            total_returned += round_returned
            total_ops += round_ops
            total_new += len(new_round_ids)
            total_recovered_chars += round_chars
            progress = self._progress(before, current_coverage)
            if terminal_failure is not None:
                stop = terminal_failure
                execution_status = round_execution_status
            elif not new_round_ids:
                stop = "NO_NEW_SOURCE_NODES" if (index_queries or local_rows) else "NO_RECOVERABLE_TARGETS"
            elif not (progress.source_coverage_count or progress.semantic_resolution_count):
                stop = "NO_COVERAGE_PROGRESS"
            else:
                next_decision = self.decide(question, requirements, current_evidence, current_coverage,
                                            retrieval_observation=retrieval_observation)
                if not next_decision.eligible_requirement_ids:
                    stop = self._stop_for_decision(next_decision)
                elif total_queries >= self.limits.max_total_queries:
                    stop = "QUERY_BUDGET_EXHAUSTED"
                elif total_ops >= self.limits.max_retrieval_operations:
                    stop = "RETRIEVAL_OPERATION_BUDGET_EXHAUSTED"
                elif len(rounds) + 1 >= self.limits.max_rounds:
                    stop = "ROUND_BUDGET_EXHAUSTED"
                else:
                    stop = "SOURCE_COVERAGE_PROGRESS_MORE_GAPS_REMAIN"

            for query in index_queries:
                seen_queries.add(_normalized_query(query.query_text))
            node_provenance = tuple({"evidence_id": identifier, **dict(provenance[identifier])}
                                    for identifier in sorted(new_round_ids))
            trace = RecoveryRoundTrace(len(rounds) + 1, decision, tuple(local_queries), tuple(index_queries),
                round_ops, round_physical, round_pages, round_hierarchy, round_returned,
                len(new_round_ids), tuple(round_rejected), node_provenance, round_chars, progress,
                current_coverage, {"local": local_receipt, "index": index_receipt,
                    "queries_generated": generated if 'generated' in locals() else 0,
                    "queries_issued": len(index_queries)}, time.monotonic() - round_start,
                execution_status=round_execution_status,
                stop_reason=stop if stop not in {"SOURCE_COVERAGE_PROGRESS_MORE_GAPS_REMAIN", "NO_RECOVERY_NEEDED"} else None)
            rounds.append(trace)
            rejected_all.extend(round_rejected)
            if stop != "SOURCE_COVERAGE_PROGRESS_MORE_GAPS_REMAIN":
                break

        final_decision = self.decide(question, requirements, current_evidence, current_coverage,
                                     retrieval_observation=retrieval_observation)
        if execution_status != RecoveryExecutionStatus.SUCCESS:
            final_decision = self._uniform_decision(current_coverage, Step3Route.TECHNICAL_FAILURE,
                GapOrigin.TECHNICAL_FAILURE,
                f"Recovery processing ended with {execution_status.value}; no further retrieval is permitted.")
        elif final_decision.eligible_requirement_ids and stop not in {
                "NO_RECOVERY_NEEDED", "SEMANTIC_INTERPRETATION_PENDING",
                "CONTRADICTORY_EVIDENCE_PRESERVED", "TECHNICAL_FAILURE_NO_RECOVERY"}:
            closed = tuple(replace(row, query=None,
                reason=f"{row.reason} Recovery stopped: {stop}.") if row.route == Step3Route.RECOVERABLE_EVIDENCE_GAP else row
                for row in final_decision.requirements)
            final_decision = RecoveryDecision(final_decision.primary_route, final_decision.routes_present,
                (), tuple(dict.fromkeys((*final_decision.disallowed_requirement_ids,
                    *final_decision.eligible_requirement_ids))), closed,
                f"Recovery stopped at its configured boundary ({stop}); unresolved source requirements remain diagnostic-only.")
        report = EvidenceGapRecoveryReport(1, requirements.question_sha256 if requirements else "",
            requirements.interpretation_status if requirements else "unavailable", initial_coverage,
            current_coverage, tuple(item.packet.id for item in initial_evidence),
            tuple(item.packet.id for item in current_evidence if item.packet.id not in initial_ids),
            tuple(item for item in current_evidence if item.packet.id not in initial_ids),
            total_queries, total_deduped, total_ops, total_physical, operation_count_complete,
            physical_request_count_complete, total_pages, total_hierarchy,
            total_returned, total_new, tuple(rejected_all), sum(len(item.packet.text) for item in initial_evidence),
            total_recovered_chars, sum(len(item.packet.text) for item in current_evidence), tuple(rounds),
            final_decision, stop, execution_status)
        receipt = report.as_dict(max_bytes=self.limits.max_report_bytes)
        encoded = json.dumps(receipt, ensure_ascii=False, sort_keys=True,
                             separators=(",", ":")).encode("utf-8")
        if len(encoded) > self.limits.max_report_bytes:
            raise ContractError("Bounded recovery receipt encoder violated its fixed byte limit.")
        if receipt.get("receipt_status") == "SERIALIZATION_FAILED":
            reason = "Recovery receipt exceeded its fixed byte bound; source coverage is invalidated and proof readiness is blocked."
            failed_rows = tuple(replace(row,
                assessment=EvidenceAssessment.UNASSESSED,
                processing_outcome=ProcessingOutcome.CONTEXT_TRUNCATED,
                support_state=SupportState.UNRESOLVED,
                source_context_state=SourceContextState.INVALID_OR_UNAVAILABLE,
                support_anchors=(), candidate_anchors=(), contradictory_anchors=(),
                missing_links=tuple(dict.fromkeys((*row.missing_links, row.requirement_id))),
                reason=reason) for row in report.final_coverage.requirements)
            failed_coverage = replace(report.final_coverage,
                assessment=EvidenceAssessment.UNASSESSED,
                processing_outcome=ProcessingOutcome.CONTEXT_TRUNCATED,
                route_for_step3=Step3Route.TECHNICAL_FAILURE,
                requirements=failed_rows, chains=(), diagnostic_reasons=(reason,))
            failed_decision = self._uniform_decision(failed_coverage,
                Step3Route.TECHNICAL_FAILURE, GapOrigin.TECHNICAL_FAILURE, reason)
            report = replace(report, final_coverage=failed_coverage,
                final_decision=failed_decision, stop_reason="RECOVERY_REPORT_RECEIPT_BOUND_EXCEEDED",
                execution_status=RecoveryExecutionStatus.SERIALIZATION_FAILED)
        return report

    @staticmethod
    def _valid_batch(batch: RecoveryBatch) -> bool:
        if not isinstance(batch.processing_outcome, ProcessingOutcome) or not isinstance(batch.execution_status, RecoveryExecutionStatus):
            return False
        for name in ("retrieval_operations", "physical_requests", "page_lookups", "hierarchy_node_lookups"):
            value = getattr(batch, name)
            if type(value) is not int or value < 0:
                return False
        if not isinstance(batch.evidence, (tuple, list)) or not isinstance(batch.receipt, Mapping):
            return False
        return (type(batch.operation_count_complete) is bool and
                type(batch.physical_request_count_complete) is bool)

    def _queries_for_decision(self, question, requirements, decision, max_per_round, remaining_queries,
                              remaining_operations, seen_queries):
        if max_per_round <= 0 or remaining_queries <= 0 or remaining_operations <= 0:
            return (), 0, 0
        entities, objects = _requirement_maps(requirements)
        rows = {item.requirement_id: item for item in decision.requirements}
        generated = []
        for identifier in decision.eligible_requirement_ids:
            row = rows[identifier]
            if row.channel != RecoveryChannel.INDEX or not row.query:
                continue
            generated.append(row.query)
        deduped = []
        local_seen = set()
        duplicate_count = 0
        for query in generated:
            key = _normalized_query(query.query_text)
            if not key or key in local_seen or key in seen_queries:
                duplicate_count += 1
                continue
            local_seen.add(key)
            deduped.append(query)
        cap = min(max_per_round, remaining_queries, remaining_operations)
        return tuple(deduped[:cap]), len(generated), duplicate_count + max(0, len(deduped) - cap)

    def _validated_merge(self, current, additions, *, remaining_new_nodes, remaining_new_characters):
        from wattbot.evidence.chains import _validate_evidence
        if len(current) > min(self.limits.max_total_packets, self.assembler.max_packets):
            return (), [], "INITIAL_EVIDENCE_EXCEEDS_PACKET_BUDGET"
        existing = {item.packet.id: item for item in current}
        accepted, rejected = [], []
        new_chars = 0
        new_nodes = 0
        for item in additions:
            if not isinstance(item, KohakuEvidence) or item.source_identity_verified is not True:
                rejected.append({"evidence_id": getattr(getattr(item, "packet", None), "id", None),
                                 "reason": "invalid_canonical_evidence_wrapper"})
                return (), rejected, "SOURCE_ANCHOR_INVALID_UNVERIFIED_RECOVERY_NODE"
            packet = item.packet
            prior = existing.get(packet.id)
            if prior:
                if (prior.packet.doc_id, prior.packet.page, prior.packet.source_sha256, prior.packet.text) != (
                        packet.doc_id, packet.page, packet.source_sha256, packet.text):
                    return (), rejected, "SOURCE_ANCHOR_INVALID_DUPLICATE_NODE"
                rejected.append({"evidence_id": packet.id, "reason": "duplicate_node_identity"})
                continue
            if new_nodes + 1 > remaining_new_nodes:
                rejected.append({"evidence_id": packet.id, "reason": "recovered_node_cap"})
                return (), rejected, "RECOVERY_NODE_BUDGET_EXHAUSTED"
            if new_chars + len(packet.text) > remaining_new_characters:
                rejected.append({"evidence_id": packet.id, "reason": "recovered_character_cap"})
                return (), rejected, "RECOVERY_CHARACTER_BUDGET_EXHAUSTED"
            if len(current) + len(accepted) + 1 > min(self.limits.max_total_packets, self.assembler.max_packets):
                rejected.append({"evidence_id": packet.id, "reason": "total_packet_cap"})
                return (), rejected, "TOTAL_PACKET_BUDGET_EXHAUSTED"
            accepted.append(item)
            existing[packet.id] = item
            new_nodes += 1
            new_chars += len(packet.text)
        if sum(len(item.packet.text) for item in current) + new_chars > min(self.limits.max_total_characters, self.assembler.max_chars):
            return (), rejected, "CONTEXT_BUDGET_EXHAUSTED"
        outcome, reason = _validate_evidence(tuple(accepted))
        if outcome != ProcessingOutcome.SUCCESS:
            return (), rejected, f"RECOVERED_SOURCE_VALIDATION_FAILED:{outcome.value}:{reason}"
        return tuple(accepted), rejected, None

    @staticmethod
    def _merge_error_status(error: str) -> RecoveryExecutionStatus:
        if "BUDGET_EXHAUSTED" in error or error == "CONTEXT_BUDGET_EXHAUSTED":
            return RecoveryExecutionStatus.BUDGET_EXHAUSTED
        if "SOURCE_ANCHOR_INVALID" in error:
            return RecoveryExecutionStatus.SOURCE_ANCHOR_INVALID
        if "EXTRACTION_FAILED" in error:
            return RecoveryExecutionStatus.EVIDENCE_EXTRACTION_FAILED
        return RecoveryExecutionStatus.EVIDENCE_MERGE_FAILED

    @staticmethod
    def _progress(before, after):
        old = {item.requirement_id: item for item in before.requirements}
        new = {item.requirement_id: item for item in after.requirements}
        source, candidate_context, semantic, bridges = [], [], [], []
        for identifier, item in new.items():
            prior = old.get(identifier)
            if prior is None:
                continue
            prior_support = {a.evidence_id for a in prior.support_anchors}
            new_support = {a.evidence_id for a in item.support_anchors}
            prior_contradictions = {a.evidence_id for a in prior.contradictory_anchors}
            new_contradictions = {a.evidence_id for a in item.contradictory_anchors}
            prior_candidates = {a.evidence_id for a in prior.candidate_anchors}
            new_candidates = {a.evidence_id for a in item.candidate_anchors}
            # Candidate text is separately reported as context availability,
            # but cannot alone establish that a required source role was
            # recovered. This prevents distractors and partial endpoint
            # mentions from authorizing another recovery round.
            candidate_added = new_candidates - prior_candidates - new_support - new_contradictions
            if candidate_added:
                candidate_context.append(identifier)
            supported_or_contradicted = item.assessment in {
                EvidenceAssessment.SUPPORTED, EvidenceAssessment.CONTRADICTED}
            missing_link_closed = bool(set(prior.missing_links) - set(item.missing_links)) and supported_or_contradicted
            if ((new_support - prior_support) or
                    (new_contradictions - prior_contradictions) or missing_link_closed):
                source.append(identifier)
            if supported_or_contradicted and prior.assessment not in {
                    EvidenceAssessment.SUPPORTED, EvidenceAssessment.CONTRADICTED}:
                semantic.append(identifier)
                if item.assessment == EvidenceAssessment.SUPPORTED and item.requirement_type == "relation":
                    bridges.append(identifier)
        return CoverageProgress(tuple(source), tuple(semantic), tuple(bridges), len(source), len(semantic),
                                tuple(candidate_context), len(candidate_context))

    @staticmethod
    def _technical_stop(batch):
        if batch.execution_status != RecoveryExecutionStatus.SUCCESS:
            return f"{batch.execution_status.value}:{batch.error_class or 'unknown'}"
        if batch.processing_outcome == ProcessingOutcome.ASSESSMENT_TIMEOUT:
            return "RETRIEVAL_TIMEOUT"
        if batch.processing_outcome == ProcessingOutcome.SOURCE_ANCHOR_INVALID:
            return "SOURCE_ANCHOR_INVALID"
        if batch.processing_outcome == ProcessingOutcome.CONTEXT_TRUNCATED:
            return "CONTEXT_BUDGET_EXHAUSTED"
        return f"RETRIEVAL_TECHNICAL_FAILURE:{batch.processing_outcome.value}:{batch.error_class or 'unknown'}"

    @staticmethod
    def _stop_for_decision(decision):
        if decision.primary_route == Step3Route.NO_RECOVERY_NEEDED:
            return "NO_RECOVERY_NEEDED"
        if decision.primary_route == Step3Route.SEMANTIC_INTERPRETATION_PENDING:
            return "SEMANTIC_INTERPRETATION_PENDING"
        if decision.primary_route == Step3Route.CONTRADICTORY_EVIDENCE:
            return "CONTRADICTORY_EVIDENCE_PRESERVED"
        if decision.primary_route == Step3Route.TECHNICAL_FAILURE:
            return "TECHNICAL_FAILURE_NO_RECOVERY"
        return "RECOVERABLE_GAP_REMAINS"
