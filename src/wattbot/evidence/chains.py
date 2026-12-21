"""Source-grounded evidence-chain assembly for Step 2.

The module consumes the Step 1 question-only contract and canonical WattBot
EvidencePacket objects. It never answers, retrieves, verifies, or abstains. Its
typed coverage may be consumed by Step 3 recovery and Step 4 proof navigation;
neither consumer may replace authoritative source/operand verification. Only
auditable textual assertions are deterministic; semantic assessment is an
explicit injected, budgeted runtime adapter.
"""
from __future__ import annotations

from concurrent.futures import TimeoutError as FutureTimeout
from dataclasses import asdict, dataclass, field
from enum import Enum
import hashlib
import json
import re
from typing import Any, Callable, Mapping, Protocol, Sequence

from wattbot.contracts import ContractError, EvidencePacket, Question, SourceSpan
from wattbot.evidence.question_requirements import QuestionRequirementContract


class EvidenceAssessment(str, Enum):
    UNASSESSED = "UNASSESSED"
    CANDIDATE = "CANDIDATE"
    SUPPORTED = "SUPPORTED"
    CONTRADICTED = "CONTRADICTED"
    UNRESOLVED = "UNRESOLVED"


class ProcessingOutcome(str, Enum):
    SUCCESS = "SUCCESS"
    MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE"
    EXTRACTION_FAILED = "EXTRACTION_FAILED"
    SOURCE_ANCHOR_INVALID = "SOURCE_ANCHOR_INVALID"
    ASSESSMENT_TIMEOUT = "ASSESSMENT_TIMEOUT"
    SERIALIZATION_FAILED = "SERIALIZATION_FAILED"
    CONTEXT_TRUNCATED = "CONTEXT_TRUNCATED"
    INVALID_REQUIREMENTS = "INVALID_REQUIREMENTS"
    REQUIREMENTS_UNAVAILABLE = "REQUIREMENTS_UNAVAILABLE"
    ASSESSMENT_FAILED = "ASSESSMENT_FAILED"


class SupportState(str, Enum):
    CANDIDATE = "candidate"
    EXPLICIT_TEXTUAL_SUPPORT = "explicit_textual_support"
    VERIFIED_GROUNDED_DERIVATION = "verified_grounded_derivation"
    UNRESOLVED = "unresolved"
    CONTRADICTED = "contradicted"


class Step3Route(str, Enum):
    RECOVERABLE_EVIDENCE_GAP = "RECOVERABLE_EVIDENCE_GAP"
    SEMANTIC_INTERPRETATION_PENDING = "SEMANTIC_INTERPRETATION_PENDING"
    CONTRADICTORY_EVIDENCE = "CONTRADICTORY_EVIDENCE"
    TECHNICAL_FAILURE = "TECHNICAL_FAILURE"
    NO_RECOVERY_NEEDED = "NO_RECOVERY_NEEDED"


class SourceContextState(str, Enum):
    NOT_IN_SUPPLIED_PACKETS = "NOT_IN_SUPPLIED_PACKETS"
    PRESENT_BUT_RELATION_UNRESOLVED = "PRESENT_BUT_RELATION_UNRESOLVED"
    EXPLICIT_RELATION_PRESENT = "EXPLICIT_RELATION_PRESENT"
    INVALID_OR_UNAVAILABLE = "INVALID_OR_UNAVAILABLE"
    NOT_APPLICABLE = "NOT_APPLICABLE"


@dataclass(frozen=True)
class SourceHierarchy:
    """Only hierarchy fields explicitly carried by the native node metadata."""

    document_id: str | None = None
    section_id: str | None = None
    paragraph_id: str | None = None
    sentence_index: int | None = None
    parent_id: str | None = None
    child_ids: tuple[str, ...] = ()
    paragraph_char_start: int | None = None
    paragraph_char_end: int | None = None
    available_fields: tuple[str, ...] = ()

    @classmethod
    def from_metadata(cls, metadata: Mapping[str, Any]) -> "SourceHierarchy":
        allowed_text = ("document_id", "section_id", "paragraph_id", "parent_id")
        text_values: dict[str, str | None] = {}
        for key in allowed_text:
            value = metadata.get(key)
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ContractError(f"Invalid native hierarchy metadata: {key}")
            text_values[key] = value
        sentence_index = metadata.get("sentence_index")
        if sentence_index is not None and (type(sentence_index) is not int or sentence_index < 0):
            raise ContractError("Invalid native hierarchy metadata: sentence_index")
        child_ids_raw = metadata.get("child_ids", ())
        if not isinstance(child_ids_raw, (list, tuple)) or any(not isinstance(x, str) or not x for x in child_ids_raw):
            raise ContractError("Invalid native hierarchy metadata: child_ids")
        start, end = metadata.get("paragraph_char_start"), metadata.get("paragraph_char_end")
        if (start is None) != (end is None) or (start is not None and
                (type(start) is not int or type(end) is not int or start < 0 or end < start)):
            raise ContractError("Invalid native paragraph character offsets")
        fields = tuple(key for key in (*allowed_text, "sentence_index", "child_ids", "paragraph_char_start", "paragraph_char_end")
                       if metadata.get(key) is not None)
        return cls(text_values["document_id"], text_values["section_id"], text_values["paragraph_id"],
                   sentence_index, text_values["parent_id"], tuple(child_ids_raw), start, end, fields)


@dataclass(frozen=True)
class KohakuEvidence:
    """A canonical WattBot EvidencePacket plus verified available hierarchy."""

    packet: EvidencePacket
    hierarchy: SourceHierarchy = field(default_factory=SourceHierarchy)
    retrieval_rank: int | None = None
    source_identity_verified: bool = False
    context_role: str = "native_kohaku_context"


@dataclass(frozen=True)
class SourceAnchor:
    evidence_id: str
    doc_id: str
    source_sha256: str
    page: int
    node_id: str
    source_kind: str
    quote: str
    start: int
    end: int
    coordinate_space: str
    section_path: tuple[str, ...] = ()
    bboxes: tuple[Any, ...] = ()
    hierarchy: SourceHierarchy = field(default_factory=SourceHierarchy)
    role: str = "assertion"
    table_context: Mapping[str, Any] | None = None


@dataclass(frozen=True)
class SourceGroundedEntityBinding:
    """Evidence-cited interpretation of one question entity; never edits STEP 01."""

    entity_id: str
    original_mention: str
    status: str
    candidate_mention: str
    anchor: SourceAnchor


@dataclass(frozen=True)
class RequirementEvidence:
    requirement_id: str
    requirement_type: str
    assessment: EvidenceAssessment
    processing_outcome: ProcessingOutcome
    support_state: SupportState
    source_context_state: SourceContextState
    support_anchors: tuple[SourceAnchor, ...] = ()
    candidate_anchors: tuple[SourceAnchor, ...] = ()
    contradictory_anchors: tuple[SourceAnchor, ...] = ()
    missing_links: tuple[str, ...] = ()
    alternative_evidence_ids: tuple[str, ...] = ()
    reason: str = ""
    source_grounded_bindings: tuple[SourceGroundedEntityBinding, ...] = ()
    derived_relation_interpretation: str | None = None


@dataclass(frozen=True)
class EvidenceChain:
    chain_id: str
    terminal_requirement_id: str
    requirement_ids: tuple[str, ...]
    directed_edges: tuple[tuple[str, str, str], ...]
    bridge_entity_ids: tuple[str, ...]
    assessment: EvidenceAssessment
    processing_outcome: ProcessingOutcome
    support_state: SupportState
    anchors: tuple[SourceAnchor, ...] = ()
    reason: str = ""


@dataclass(frozen=True)
class EvidenceCoverageDiagnostics:
    schema_version: int
    question_sha256: str | None
    requirements_status: str
    assessment: EvidenceAssessment
    processing_outcome: ProcessingOutcome
    route_for_step3: Step3Route
    requirement_count: int
    evidence_packet_count: int
    unique_evidence_packet_count: int
    retained_hierarchy_fields: tuple[str, ...]
    hierarchy_unavailable_packet_ids: tuple[str, ...]
    deduplicated_packet_ids: tuple[str, ...]
    context_characters: int
    requirements: tuple[RequirementEvidence, ...] = ()
    chains: tuple[EvidenceChain, ...] = ()
    diagnostic_reasons: tuple[str, ...] = ()
    semantic_runtime: str = "PENDING"

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


class SemanticRelationAssessor(Protocol):
    """Injected, budget-owned verifier; never instantiated by this module."""

    def assess(self, request: Mapping[str, Any]) -> Mapping[str, Any]: ...


class EvidenceExtractionError(ContractError):
    """Canonical native evidence could not be converted into packets."""


class SourceAnchorInvalidError(ContractError):
    """A claimed source identity/coordinate/quote failed validation."""


class SemanticResponseInvalidError(ContractError):
    """Injected assessor did not meet the constrained semantic response schema."""


MAX_EVIDENCE_PACKETS = 256
MAX_EVIDENCE_CHARS = 240_000
MAX_ASSESSOR_REQUEST_BYTES = 96_000
MAX_DIAGNOSTIC_BYTES = 256_000
MAX_ANCHORS_PER_REQUIREMENT = 48

_SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+|\n+")
_NEGATION = re.compile(r"\b(?:not|never|no|without|failed to|didn't|doesn't|wasn't|weren't)\b", re.I)
_WORD = re.compile(r"[a-z0-9]+(?:[-'][a-z0-9]+)*", re.I)

# Only relation predicates with reviewed, directional textual frames can be
# deterministically supported. Unknown/paraphrased predicates remain candidates.
_ACTIVE_FRAMES: dict[str, tuple[str, ...]] = {
    "evaluates": ("evaluate", "evaluates", "evaluated", "evaluating", "tests", "tested"),
    "uses": ("use", "uses", "used", "using", "employs", "employed"),
    "includes": ("include", "includes", "included", "contains", "contained"),
    "reports": ("report", "reports", "reported", "describes", "described"),
    "conducted_on": ("conducted on", "conducted in", "performed on", "performed in"),
    "measured_in": ("measured in", "measured on", "measures", "measured"),
    "has_measurement": ("has", "have", "had", "contains", "comprises", "comprised", "reported"),
    "uses_dataset": ("uses", "used", "trained on", "evaluated on"),
    "requires": ("require", "requires", "required", "requiring"),
}
_PASSIVE_FRAMES: dict[str, tuple[str, ...]] = {
    "evaluates": ("was evaluated on", "was evaluated in", "were evaluated on", "were evaluated in",
                  "was tested on", "was tested in", "underwent evaluation in"),
    "uses": ("was used by", "were used by"),
    "includes": ("was included in", "were included in"),
    "conducted_on": ("was conducted by", "were conducted by"),
    "measured_in": ("was measured by", "were measured by"),
    "uses_dataset": ("was evaluated on", "was trained on"),
}
_MEASURE_PHRASES: dict[str, tuple[str, ...]] = {
    "parameter count": ("parameter count", "number of parameters", "parameters"),
    "parameters": ("parameter count", "number of parameters", "parameters"),
    "training emissions": ("training emissions", "emissions during training", "training carbon emissions"),
    "energy": ("energy", "energy use", "energy consumption"),
    "power": ("power", "power consumption", "power draw"),
    "carbon emissions": ("carbon emissions", "emissions", "carbon footprint"),
    "population": ("participants", "subjects", "population", "patients", "cohort"),
}
_MEASUREMENT_ENTITY_ALIASES = {
    "parameter count": ("parameter count", "number of parameters", "parameters"),
    "energy use": ("energy use", "energy consumption", "energy"),
    "power": ("power", "power consumption", "power draw"),
    "training emissions": ("training emissions", "emissions during training"),
}
_UNIT_ALIASES = {
    "parameter": "parameter", "parameters": "parameter", "params": "parameter",
    "request/s": "request/s", "requests/s": "request/s", "req/s": "request/s", "rps": "request/s",
    "kwh": "kwh", "mwh": "mwh", "gwh": "gwh", "twh": "twh",
    "kw": "kw", "mw": "mw", "gw": "gw", "w": "w",
    "%": "percent", "percent": "percent", "ratio": "ratio", "multiplier": "ratio",
    "tco2e": "tco2e", "tonne co2e": "tco2e", "tonnes co2e": "tco2e",
}
_UNIT_DIMENSION = {"parameter": "count", "parameters": "count", "request/s": "rate", "kwh": "energy", "mwh": "energy",
                   "gwh": "energy", "twh": "energy", "kw": "power", "mw": "power", "gw": "power",
                   "w": "power", "percent": "dimensionless", "ratio": "dimensionless", "tco2e": "co2e"}
_SCALE = {"thousand": 1e3, "million": 1e6, "billion": 1e9, "trillion": 1e12}


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _fold(value: str) -> str:
    return " ".join(_WORD.findall(value.casefold()))


def _phrase_occurrences(text: str, phrase: str) -> list[tuple[int, int]]:
    """Case-insensitive exact phrase occurrences with alphanumeric boundaries."""
    if not phrase.strip():
        return []
    pattern = re.compile(r"(?<![\w])" + re.escape(phrase.strip()) + r"(?![\w])", re.I)
    return [(match.start(), match.end()) for match in pattern.finditer(text)]


def _entity_phrases(entity: Any) -> tuple[str, ...]:
    """Exact mention plus reviewed aliases for measurement nouns only."""
    if entity.role == "measurement":
        aliases = _MEASUREMENT_ENTITY_ALIASES.get(_fold(entity.mention), ())
        return tuple(dict.fromkeys((entity.mention, *aliases)))
    return (entity.mention,)


def _entity_occurrences(text: str, entity: Any) -> list[tuple[int, int, str]]:
    return [(start, end, phrase) for phrase in _entity_phrases(entity)
            for start, end in _phrase_occurrences(text, phrase)]


def _sentence_windows(text: str) -> list[tuple[int, int]]:
    windows: list[tuple[int, int]] = []
    start = 0
    for match in _SENTENCE_BREAK.finditer(text):
        end = match.start()
        while start < end and text[start].isspace():
            start += 1
        while end > start and text[end - 1].isspace():
            end -= 1
        if end > start:
            windows.append((start, end))
        start = match.end()
    end = len(text)
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    if end > start:
        windows.append((start, end))
    return windows


def _canonical_predicate(predicate: str) -> str | None:
    key = _fold(predicate).replace(" ", "_")
    aliases = {"evaluate": "evaluates", "evaluates": "evaluates", "evaluated": "evaluates", "testing": "evaluates",
               "tests": "evaluates", "tested": "evaluates",
               "use": "uses", "uses": "uses", "used": "uses", "include": "includes", "includes": "includes", "included": "includes",
               "report": "reports", "reports": "reports", "reported": "reports",
               "conducted_in": "conducted_on", "conducted_on": "conducted_on",
               "measured_in": "measured_in", "has": "has_measurement",
               "has_measurement": "has_measurement", "parameter_count": "has_measurement",
               "uses_dataset": "uses_dataset", "require": "requires", "requires": "requires",
               "requiring": "requires", "required": "requires"}
    return aliases.get(key)


def _valid_contract(question: Question, requirements: QuestionRequirementContract | None) -> tuple[bool, str]:
    if requirements is None:
        return False, "Step 1 question-requirement contract is unavailable; assembly is unassessed."
    if not isinstance(requirements, QuestionRequirementContract):
        return False, "Requirements are not a typed Step 1 QuestionRequirementContract."
    if (requirements.schema_version != 1 or requirements.runtime_status not in {"model_response", "unresolved_fallback"} or
            requirements.answer_type not in {"scalar", "categorical", "boolean", "list", "pair", "range", "comparison", "unknown"}):
        return False, "Step 1 contract schema/runtime status is invalid."
    expected = _digest(question.question + "\0" + question.answer_unit)
    if requirements.schema_version != 1 or requirements.question_sha256 != expected:
        return False, "Step 1 contract version or question hash does not match this canonical question."
    if requirements.answer_unit != question.answer_unit:
        return False, "Step 1 contract answer unit differs from the canonical question."
    try:
        entity_ids = {entity.id for entity in requirements.entities}
        lists = (requirements.facts, requirements.relations, requirements.numerical_requirements,
                 requirements.operations, requirements.comparisons, requirements.scopes,
                 requirements.table_requirements, requirements.source_roles, requirements.dependencies)
        identifiers = [item.id for records in lists for item in records]
        all_ids = set(identifiers)
        if len(all_ids) != len(identifiers) or len(entity_ids) != len(requirements.entities):
            return False, "Step 1 contract contains duplicate IDs."
        if len(requirements.entities) > 48 or len(identifiers) > 256:
            return False, "Step 1 contract exceeds the bounded requirement count."
        numeric_ids = {item.id for item in requirements.numerical_requirements}
        value_ids = numeric_ids | {item.id for item in requirements.facts}
        for operation in requirements.operations:
            if (not operation.operand_ids or any(identifier not in numeric_ids for identifier in operation.operand_ids) or
                    (operation.output_requirement_id is not None and operation.output_requirement_id not in value_ids)):
                return False, f"Step 1 operation {operation.id} has invalid numeric operands or output."
        for comparison in requirements.comparisons:
            if (comparison.left_requirement_id not in value_ids or comparison.right_requirement_id not in value_ids or
                    comparison.left_requirement_id == comparison.right_requirement_id):
                return False, f"Step 1 comparison {comparison.id} has invalid operands."
        for relation in requirements.relations:
            if (relation.subject_entity_id not in entity_ids or relation.object_entity_id not in entity_ids or
                    relation.subject_entity_id == relation.object_entity_id or
                    relation.direction != "subject_to_object" or relation.interpretation not in {"resolved", "ambiguous", "unresolved"}):
                return False, f"Step 1 relationship {relation.id} has invalid direction or entity references."
        for scope in requirements.scopes:
            if scope.question_quote and scope.question_quote not in question.question:
                return False, f"Step 1 scope {scope.id} is not bound to an exact question substring."
        for numeric in requirements.numerical_requirements:
            if numeric.about_entity_id is not None and numeric.about_entity_id not in entity_ids:
                return False, f"Step 1 numeric requirement {numeric.id} points to an unknown entity."
        for fact in requirements.facts:
            if fact.about_entity_id is not None and fact.about_entity_id not in entity_ids:
                return False, f"Step 1 fact {fact.id} points to an unknown entity."
        for role in requirements.source_roles:
            if any(identifier not in all_ids for identifier in role.requirement_ids):
                return False, f"Step 1 source role {role.id} points to an unknown requirement."
    except (AttributeError, TypeError):
        return False, "Step 1 contract is malformed despite its outer type."
    return True, ""


def _anchor(kohaku_evidence: KohakuEvidence, start: int, end: int, role: str,
            table_context: Mapping[str, Any] | None = None) -> SourceAnchor:
    packet = kohaku_evidence.packet
    if type(start) is not int or type(end) is not int or not (0 <= start < end <= len(packet.text)):
        raise ContractError("Source anchor offsets are outside the original EvidencePacket text.")
    quote = packet.text[start:end]
    if not quote or packet.text[start:end] != quote:
        raise ContractError("Source anchor quote is not an exact EvidencePacket substring.")
    return SourceAnchor(packet.id, packet.doc_id, packet.source_sha256, packet.page,
                        packet.chunk_id, packet.source_kind, quote, start, end,
                        "evidence_packet_unicode_codepoint_offsets", tuple(packet.section_path),
                        tuple(packet.bboxes), kohaku_evidence.hierarchy, role, table_context)


def _validate_evidence(evidence: Sequence[KohakuEvidence]) -> tuple[ProcessingOutcome, str]:
    if len(evidence) > MAX_EVIDENCE_PACKETS:
        return ProcessingOutcome.CONTEXT_TRUNCATED, "Supplied evidence exceeds the fixed packet bound; no packet was truncated or assessed."
    total = 0
    seen: dict[str, tuple[str, str, str]] = {}
    for item in evidence:
        if not isinstance(item, KohakuEvidence) or not isinstance(item.packet, EvidencePacket):
            return ProcessingOutcome.EXTRACTION_FAILED, "Evidence input contains a non-KohakuEvidence item."
        packet = item.packet
        if (not isinstance(packet.id, str) or not packet.id or not isinstance(packet.doc_id, str) or not packet.doc_id or
                not isinstance(packet.chunk_id, str) or not packet.chunk_id or not isinstance(packet.text, str) or
                not packet.text or not re.fullmatch(r"[0-9a-f]{64}", packet.source_sha256 or "") or
                type(packet.page) is not int or packet.page < 1):
            return ProcessingOutcome.SOURCE_ANCHOR_INVALID, f"Packet {getattr(packet, 'id', '<unknown>')} lacks a valid source identity, page, text, or SHA-256."
        if item.source_identity_verified is not True:
            return ProcessingOutcome.SOURCE_ANCHOR_INVALID, f"Packet {packet.id} is not bound to the loaded canonical source manifest."
        previous = seen.get(packet.id)
        identity = (packet.doc_id, packet.source_sha256, packet.text)
        if previous is not None and previous != identity:
            return ProcessingOutcome.SOURCE_ANCHOR_INVALID, f"Evidence ID {packet.id} was reused with conflicting source content."
        seen[packet.id] = identity
        for span in packet.spans:
            if (type(span.start) is not int or type(span.end) is not int or span.start < 0 or
                    span.end < span.start or span.end > len(packet.text) or
                    packet.text[span.start:span.end] != span.text):
                return ProcessingOutcome.SOURCE_ANCHOR_INVALID, f"Packet {packet.id} has an invalid original SourceSpan."
        total += len(packet.text)
    if total > MAX_EVIDENCE_CHARS:
        return ProcessingOutcome.CONTEXT_TRUNCATED, "Supplied evidence exceeds the fixed text budget; no text was truncated or assessed."
    return ProcessingOutcome.SUCCESS, ""


def _candidate_entity_anchors(entity_id: str, mention: str, evidence: Sequence[KohakuEvidence], role: str) -> list[SourceAnchor]:
    anchors = []
    for item in evidence:
        for sent_start, sent_end in _sentence_windows(item.packet.text):
            sentence = item.packet.text[sent_start:sent_end]
            if _phrase_occurrences(sentence, mention):
                anchors.append(_anchor(item, sent_start, sent_end, f"candidate_{role}:{entity_id}"))
                if len(anchors) >= MAX_ANCHORS_PER_REQUIREMENT:
                    return anchors
    return anchors


_IDENTITY_CONTEXT_STOP = frozenset((
    "a an the is are was were be been being of in on at to for from with by and or which what how who "
    "as it this that one two question requirement description entity relation source evidence value total number"
).split())


def _identity_resolution_anchors(relation: Any, entities: Mapping[str, Any],
                                 evidence: Sequence[KohakuEvidence]) -> list[SourceAnchor]:
    """Select bounded source sentences for unresolved endpoint disambiguation.

    Lexical overlap only selects context; it never creates a binding or verdict.
    The later structured response must cite an exact candidate span.
    """
    subject, object_ = entities.get(relation.subject_entity_id), entities.get(relation.object_entity_id)
    if subject is None or object_ is None:
        return []
    predicate_terms = {word for word in _WORD.findall(_fold(relation.predicate))
                       if word not in _IDENTITY_CONTEXT_STOP and len(word) > 2}
    endpoint_terms = {word for entity in (subject, object_)
                      for word in _WORD.findall(_fold(entity.mention))
                      if word not in _IDENTITY_CONTEXT_STOP and len(word) > 2}
    scored = []
    for item in evidence:
        for start, end in _sentence_windows(item.packet.text):
            sentence = item.packet.text[start:end]
            terms = set(_WORD.findall(_fold(sentence)))
            predicate_overlap = len(predicate_terms & terms)
            endpoint_overlap = len(endpoint_terms & terms)
            exact_endpoints = sum(bool(_entity_occurrences(sentence, entity)) for entity in (subject, object_))
            score = (exact_endpoints, predicate_overlap, endpoint_overlap)
            # Need at least two predicate/endpoint cues. This is context
            # selection only; model output and exact provenance are still required.
            if predicate_overlap + endpoint_overlap < 2:
                continue
            scored.append((score, item, start, end))
    scored.sort(key=lambda row: (tuple(-value for value in row[0]),
                                 row[1].packet.doc_id, row[1].packet.page,
                                 row[1].packet.chunk_id, row[2]))
    selected = []
    seen = set()
    for score, item, start, end in scored:
        key = (item.packet.id, start, end)
        if key in seen:
            continue
        seen.add(key)
        selected.append(_anchor(item, start, end, f"identity_resolution_candidate:{relation.id}"))
        if len(selected) == 12:
            break
    return selected


def _asserted_context(sentence: str, first_entity_start: int) -> bool:
    """Keep questions and qualified/embedded claims outside explicit support."""
    prefix = sentence[:first_entity_start]
    return ("?" not in sentence and not _NEGATION.search(prefix) and
        not re.search(r"\b(?:if|unless|whether|false|without evidence|possibly|perhaps|hypothetically)\b",
                      prefix, re.I))


def _predicate_frame(between: str, verb: str, *, quantity: bool) -> bool:
    number = r"[+-]?(?:\d[\d,]*(?:\.\d+)?|\.\d+)(?:e[+-]?\d+)?"
    amount = (rf"(?:\s+(?:a|an|the))?(?:\s+{number}"
              r"(?:\s+(?:thousand|million|billion|trillion))?"
              r"(?:\s+(?:kwh|mwh|gwh|twh|kw|mw|gw|w|tco2e|parameters?))?)?(?:\s+of)?")
    suffix = amount if quantity else r"(?:\s+the)?"
    return bool(re.fullmatch(r"(?:(?:do|does|did|is|are|was|were|would)\s+)?"
        r"(?:(?:directly|explicitly)\s+)?" + re.escape(verb) + suffix,
        " ".join(between.casefold().split()), re.I))


def _predicate_assertions(relation: Any, entities: Mapping[str, Any], evidence: Sequence[KohakuEvidence]):
    subject, object_ = entities.get(relation.subject_entity_id), entities.get(relation.object_entity_id)
    if subject is None or object_ is None:
        return [], [], [], "Relationship references an unavailable question entity."
    if (subject.identity_status != "exact_mention" or object_.identity_status != "exact_mention" or
            relation.interpretation != "resolved"):
        candidates = _candidate_entity_anchors(subject.id, subject.mention, evidence, "subject")
        candidates += _candidate_entity_anchors(object_.id, object_.mention, evidence, "object")
        return [], [], candidates[:MAX_ANCHORS_PER_REQUIREMENT], "Question contract identity or relation interpretation is ambiguous; no relation support inferred."
    predicate = _canonical_predicate(relation.predicate)
    if predicate not in _ACTIVE_FRAMES:
        candidates = _candidate_entity_anchors(subject.id, subject.mention, evidence, "subject")
        candidates += _candidate_entity_anchors(object_.id, object_.mention, evidence, "object")
        return [], [], candidates[:MAX_ANCHORS_PER_REQUIREMENT], "Predicate has no reviewed deterministic source-frame rule."
    positive, negative, candidates = [], [], []
    subject_seen = any(_entity_occurrences(item.packet.text, subject) for item in evidence)
    object_seen = any(_entity_occurrences(item.packet.text, object_) for item in evidence)
    both_endpoints_seen = subject_seen and object_seen
    for item in evidence:
        for start, end in _sentence_windows(item.packet.text):
            sentence = item.packet.text[start:end]
            sub = _entity_occurrences(sentence, subject)
            obj = _entity_occurrences(sentence, object_)
            if sub or obj:
                candidates.append(_anchor(item, start, end, "entity_relation_candidate"))
            if (not sub or not obj or
                    not _asserted_context(sentence, min(sub[0][0], obj[0][0]))):
                continue
            ordered_texts = []
            for ss, se, _subject_alias in sub:
                for os_, oe, _object_alias in obj:
                    if se <= os_:
                        ordered_texts.append((sentence[se:os_], True))
                    elif oe <= ss:
                        ordered_texts.append((sentence[oe:ss], False))
            active_hit = False
            contradiction_hit = False
            for between, subject_before_object in ordered_texts:
                # Deterministic support is limited to a short, single-clause
                # frame. Broad co-occurrence inside a sentence is only a candidate.
                if len(_WORD.findall(between)) > 8 or any(mark in between for mark in (",", ";", ":")):
                    continue
                if re.search(r"\b(?:may|might|could|possibly|perhaps|hypothetically)\b", between, re.I):
                    continue
                de_negated = " ".join(_NEGATION.sub(" ", between).casefold().split())
                frames = ((_ACTIVE_FRAMES[predicate], subject_before_object) if subject_before_object
                          else (_PASSIVE_FRAMES.get(predicate, ()), True))
                verbs, direction_matches = frames
                if not direction_matches:
                    continue
                for verb in verbs:
                    if _predicate_frame(de_negated, verb,
                            quantity=predicate in {"has_measurement", "requires", "uses"}):
                        if _NEGATION.search(between):
                            contradiction_hit = True
                        else:
                            active_hit = True
            if active_hit:
                positive.append(_anchor(item, start, end, f"explicit:{relation.id}"))
            if contradiction_hit:
                negative.append(_anchor(item, start, end, f"contradiction:{relation.id}"))
    reason = "" if both_endpoints_seen else "One or both exact endpoint mentions are absent from supplied packets; this is an evidence-coverage gap."
    return positive[:MAX_ANCHORS_PER_REQUIREMENT], negative[:MAX_ANCHORS_PER_REQUIREMENT], candidates[:MAX_ANCHORS_PER_REQUIREMENT], reason


def _normalize_unit(value: str) -> str:
    key = _fold(value)
    if key in _UNIT_ALIASES:
        return _UNIT_ALIASES[key]
    pieces = key.split()
    if len(pieces) == 2 and pieces[0] in _SCALE and pieces[1] in _UNIT_ALIASES:
        return f"{pieces[0]} {_UNIT_ALIASES[pieces[1]]}"
    return key


def _numeric_unit_after(packet: EvidencePacket, number_end: int) -> tuple[str, str, int]:
    tail = packet.text[number_end:number_end + 90]
    match = re.match(r"\s*(?:(thousand|million|billion|trillion)\s+)?([A-Za-z%][A-Za-z0-9%/ -]{0,48})", tail, re.I)
    if not match:
        return "", "", number_end
    phrase = match.group(2).strip().rstrip(".,;:)")
    # Retain at most the first short unit phrase, never infer a unit from another column/line.
    phrase = re.split(r"\s+(?:for|of|in|at|with|and|from|per|during|under|over)\s+", phrase, maxsplit=1, flags=re.I)[0]
    scale = (match.group(1) or "").casefold()
    canonical = _normalize_unit(phrase)
    if canonical in {"parameters", "parameter", "params"}:
        canonical = "parameter"
    return (f"{scale} {canonical}".strip(), canonical, number_end + match.end())


def _unit_compatible(source_unit: str, requested_unit: str, declared_dimension: str) -> tuple[bool, str]:
    source = _normalize_unit(source_unit)
    requested = _normalize_unit(requested_unit)
    if not source or not requested:
        return False, "A numeric source unit or requested unit is absent."
    source_parts = source.split(" ", 1)
    if source_parts[0] in _SCALE and len(source_parts) == 1:
        # A scale word alone (for example, ``billion``) is not a unit. Keep it
        # as candidate evidence rather than crashing or inferring a dimension.
        return False, "A numeric scale is present without a source unit."
    source_base = source_parts[1] if source_parts[0] in _SCALE else source
    declared_key = _fold(declared_dimension).replace("_", " ")
    declared_aliases = {
        "mass of co2 equivalent": "co2e",
        "co2 equivalent mass": "co2e",
    }
    declared_dimension = declared_aliases.get(declared_key, declared_dimension)
    expected_dim = _UNIT_DIMENSION.get(requested, declared_dimension if requested == source_base else None)
    source_dim = _UNIT_DIMENSION.get(source_base)
    if expected_dim is None or source_dim is None:
        return source_base == requested, "Exact opaque-unit match required." if source_base == requested else "Opaque or unrecognized units cannot be converted."
    if source_dim != expected_dim:
        return False, f"Source unit dimension {source_dim} differs from requested {expected_dim}."
    if declared_dimension not in {"unknown", ""} and declared_dimension not in {source_dim, "count" if source_dim == "count" else source_dim}:
        return False, f"Declared question unit dimension {declared_dimension} conflicts with source dimension {source_dim}."
    return True, "Source and requested unit dimensions agree; no value conversion is performed in Step 2."


def _numeric_source_units(requirement: Any) -> tuple[str, ...]:
    if requirement.role in {"operand", "comparison_member"} and requirement.input_unit_candidates:
        return tuple(requirement.input_unit_candidates)
    return (requirement.requested_unit,) if requirement.requested_unit else ()


def _measure_phrases(measure: str) -> tuple[str, ...]:
    key = _fold(measure)
    return _MEASURE_PHRASES.get(key, (measure,))


def _measure_dimension(measure: str) -> str | None:
    key = _fold(measure)
    if key in {"parameter count", "parameters", "number of parameters", "count"}:
        return "count"
    if key in {"energy", "energy use", "energy consumption"}:
        return "energy"
    if key in {"power", "power consumption", "power draw"}:
        return "power"
    if key in {"carbon emissions", "training emissions", "carbon footprint", "emissions"}:
        return "co2e"
    return None


def _cell_unit_and_dimension(cell: str) -> tuple[str, str | None]:
    match = re.search(r"(?<![\w.])[+-]?(?:\d[\d,]*(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?\s*(?:(thousand|million|billion|trillion)\s+)?([^\d|;,]+)?$", cell.strip(), re.I)
    if not match or not match.group(2):
        return "", None
    unit_text = match.group(2).strip().strip("()[] .")
    unit_key = _normalize_unit(unit_text)
    if unit_key.split(" ", 1)[0] in _SCALE and " " in unit_key:
        unit_key = unit_key.split(" ", 1)[1]
    return unit_text, _UNIT_DIMENSION.get(unit_key)


def _numeric_assertions(requirement: Any, contract: QuestionRequirementContract,
                        entities: Mapping[str, Any], evidence: Sequence[KohakuEvidence]):
    entity = entities.get(requirement.about_entity_id) if requirement.about_entity_id else None
    if entity is None:
        return [], [], [], "Numeric requirement does not resolve to a question entity."
    if entity.identity_status != "exact_mention":
        return [], [], _candidate_entity_anchors(entity.id, entity.mention, evidence, "numeric_subject"), "Numeric subject identity is ambiguous."
    positive, candidates = [], []
    from wattbot.grounding.scientific import numbers
    phrases = _measure_phrases(requirement.measure)
    for item in evidence:
        for start, end in _sentence_windows(item.packet.text):
            sentence = item.packet.text[start:end]
            entity_occurrences = _entity_occurrences(sentence, entity)
            if not entity_occurrences:
                continue
            measure_matches = [(phrase, occurrence) for phrase in phrases
                               for occurrence in _phrase_occurrences(sentence, phrase)]
            if not measure_matches:
                candidates.append(_anchor(item, start, end, f"numeric_candidate:{requirement.id}"))
                continue
            for number_match, _number_value in numbers(sentence):
                number_start, number_end = start + number_match.start(), start + number_match.end()
                after, base_unit, unit_end = _numeric_unit_after(item.packet, number_end)
                # numeric_unit_after uses packet offsets; ensure number token is within this exact sentence.
                if unit_end > end:
                    after, base_unit, unit_end = "", "", number_end
                measure_near = any(_phrase_occurrences(sentence, phrase) for phrase in phrases)
                measure_pattern = "|".join(re.escape(phrase) for phrase in phrases)
                connector = (r"(?:(?:would)\s+)?(?:has|have|had|contains|contained|comprises|comprised|"
                    r"reports|reported|measured|measures|reached|totaled|totals|require|requires|required|"
                    r"requiring|was|were|is|are|with)"
                    rf"(?:\s+(?:a|an|the))?(?:\s+(?:{measure_pattern})\s+(?:of|as|is|was|at))?")
                predicated = any(ee <= number_match.start() and _asserted_context(sentence, es) and
                    re.fullmatch(connector, _fold(sentence[ee:number_match.start()]), re.I)
                    for es, ee, _alias in entity_occurrences)
                unit_text = after
                compatible = any(_unit_compatible(unit_text, requested,
                    requirement.unit_dimension)[0] for requested in _numeric_source_units(requirement))
                if measure_near and predicated and compatible:
                    positive.append(_anchor(item, start, end, f"explicit_numeric:{requirement.id}"))
                else:
                    candidates.append(_anchor(item, start, end, f"numeric_candidate:{requirement.id}"))
                    if unit_text and not compatible:
                        # Preserve wrong-unit evidence as candidate context, never support.
                        continue
    return positive[:MAX_ANCHORS_PER_REQUIREMENT], [], candidates[:MAX_ANCHORS_PER_REQUIREMENT], ""


def _scope_assertions(scope: Any, entities: Mapping[str, Any], evidence: Sequence[KohakuEvidence]):
    entity = entities.get(scope.entity_id) if scope.entity_id else None
    positive, candidates = [], []
    if not scope.question_quote:
        return [], [], "Scope has no exact question quote; interpretation requires a semantic assessor."
    quote_terms = [scope.question_quote]
    stripped = re.sub(r"^(?:in|on|at|during|from|among|for)\s+", "", scope.question_quote, flags=re.I)
    if stripped and stripped != scope.question_quote:
        quote_terms.append(stripped)
    for item in evidence:
        for start, end in _sentence_windows(item.packet.text):
            sentence = item.packet.text[start:end]
            if not (entity and _phrase_occurrences(sentence, entity.mention)) and not any(
                    _phrase_occurrences(sentence, phrase) for phrase in quote_terms):
                continue
            anchor = _anchor(item, start, end, f"scope_candidate:{scope.id}")
            candidates.append(anchor)
            # Comparison/conjunction clauses can attach a scope to a different
            # entity in the same sentence. Co-occurrence across them is candidate.
            clauses = re.split(r"\b(?:whereas|while|but|and|versus|compared\s+(?:with|to))\b", sentence, flags=re.I)
            if entity and entity.identity_status == "exact_mention" and any(
                    _phrase_occurrences(clause, entity.mention) and
                    any(_phrase_occurrences(clause, phrase) for phrase in quote_terms) and
                    _asserted_context(clause, _phrase_occurrences(clause, entity.mention)[0][0])
                    for clause in clauses):
                positive.append(_anchor(item, start, end, f"explicit_scope:{scope.id}"))
    return positive[:MAX_ANCHORS_PER_REQUIREMENT], candidates[:MAX_ANCHORS_PER_REQUIREMENT], "Scope support requires the exact scoped phrase and its declared entity in one source sentence."


def _table_context(packet: EvidencePacket, requirement: Any, entities: Mapping[str, Any]) -> tuple[dict[str, Any] | None, str]:
    table = packet.table
    trusted_kind = packet.source_kind in {"original_pdf_native_table", "original_pdf_geometry_table",
                                          "same_pdf_page_original_structured_table"}
    if not trusted_kind or not isinstance(table, dict) or table.get("faithful_cell_grid") is not True:
        return None, "Faithful table header/cell structure is unavailable in this packet."
    header = table.get("header")
    rows = table.get("rows")
    if not isinstance(header, dict) or not isinstance(header.get("cells"), list) or not isinstance(rows, list):
        return None, "Table packet has no valid header/row schema."
    entity = entities.get(requirement.entity_id) if requirement.entity_id else None
    if entity is None or entity.identity_status != "exact_mention":
        return None, "Table row identity requirement is unavailable or ambiguous."
    headers = header["cells"]
    measure_phrases = _measure_phrases(requirement.column_role)
    role_key = _fold(requirement.column_role)
    caption_key = _fold(packet.caption)
    training_emissions_scope = ("training" in role_key and "emission" in role_key and
        "training" in caption_key and ("emission" in caption_key or "carbon" in caption_key))
    identity_columns = table.get("identity_columns")
    if (not isinstance(identity_columns, list) or not identity_columns or
            any(type(i) is not int or i < 0 or i >= len(headers) for i in identity_columns)):
        return None, "Table packet has no verified identity columns."
    matches = []
    for row_index, row in enumerate(rows):
        cells = row.get("cells") if isinstance(row, dict) else None
        if not isinstance(cells, list) or len(cells) != len(headers):
            continue
        row_identity = " ".join(str(cells[i]) for i in identity_columns if 0 <= i < len(cells))
        if not _phrase_occurrences(row_identity, entity.mention):
            continue
        for column, header_text in enumerate(headers):
            header_key = _fold(str(header_text))
            direct_measure_match = any(_phrase_occurrences(header_key, phrase) for phrase in measure_phrases)
            # A table may express measurement scope in its source caption and
            # the physical dimension in a unit-bearing column header. Accept
            # that split only for training-emissions roles, and only when the
            # faithful header itself names CO2e.
            caption_header_match = (training_emissions_scope and
                ("carbon dioxide equivalent" in header_key or "co2e" in header_key))
            if not direct_measure_match and not caption_header_match:
                continue
            expected_dimension = _measure_dimension(requirement.column_role)
            _source_cell_unit, source_dimension = _cell_unit_and_dimension(str(cells[column]))
            footnote_marker = re.search(r"(?<=\d)([a-z])\s*$", str(cells[column]), re.I)
            footnote_is_anchored = bool(footnote_marker and any(
                isinstance(note, Mapping) and note.get("marker") == footnote_marker.group(1).casefold()
                for note in table.get("footnotes", [])))
            if _source_cell_unit and source_dimension is None and not footnote_is_anchored:
                continue
            if source_dimension is not None and expected_dimension is not None and source_dimension != expected_dimension:
                continue
            coordinates = row.get("cell_spans")
            header_coordinates = header.get("cell_spans")
            if not (isinstance(coordinates, list) and len(coordinates) == len(cells) and
                    isinstance(header_coordinates, list) and len(header_coordinates) == len(headers)):
                continue
            row_start, row_end = row.get("start"), row.get("end")
            if type(row_start) is not int or type(row_end) is not int or not 0 <= row_start < row_end <= len(packet.text):
                continue
            row_quote = packet.text[row_start:row_end]
            if not row_quote or row_quote != row.get("text"):
                continue
            cell_span = coordinates[column]
            header_span = header_coordinates[column]
            try:
                if packet.text[cell_span["start"]:cell_span["end"]] != cells[column]:
                    continue
                if packet.text[header_span["start"]:header_span["end"]] != str(header_text):
                    continue
                identity_source_valid = True
                for identity_column in identity_columns:
                    row_identity_span = coordinates[identity_column]
                    header_identity_span = header_coordinates[identity_column]
                    if (packet.text[row_identity_span["start"]:row_identity_span["end"]] != cells[identity_column] or
                            packet.text[header_identity_span["start"]:header_identity_span["end"]] != str(headers[identity_column])):
                        identity_source_valid = False
                        break
                if not identity_source_valid:
                    continue
            except (TypeError, KeyError):
                continue
            scope_compatible, scope_reason = _table_cell_scope_compatibility(
                requirement.column_role, str(cells[column]), table)
            matches.append({"row": row_index, "column": column, "entity_id": entity.id,
                            "row_header_cells": [cells[i] for i in identity_columns],
                            "row_cells": list(cells), "column_header": header_text,
                            "all_column_headers": list(headers), "value_cell": cells[column],
                            "caption": packet.caption,
                            "footnotes": table.get("footnotes", []),
                            "scope_compatible": scope_compatible,
                            "scope_reason": scope_reason,
                            "row_start": row_start, "row_end": row_end,
                            "cell_span": dict(cell_span), "header_span": dict(header_span),
                            "faithful_cell_grid": True})
    if len(matches) == 1:
        return matches[0], matches[0]["scope_reason"]
    if len(matches) > 1:
        return None, "More than one row/column cell matches the table requirement; keep alternatives unresolved."
    return None, "No exact row-identity and column-header cell binding was found."


def _table_cell_scope_compatibility(column_role: str, value_cell: str,
                                    table: Mapping[str, Any]) -> tuple[bool, str]:
    """Reject an exact cell when its attached note explicitly broadens training scope."""
    role = _fold(column_role)
    marker = re.search(r"(?<=\d)([a-z])\s*$", value_cell, re.I)
    if not marker or "training" not in role or "emission" not in role:
        return True, ""
    for note in table.get("footnotes", []):
        if not isinstance(note, Mapping) or note.get("marker") != marker.group(1).casefold():
            continue
        text = note.get("original_quote", "")
        if not text and isinstance(note.get("lines"), list):
            text = " ".join(str(line.get("text", "")) for line in note["lines"] if isinstance(line, Mapping))
        folded = _fold(str(text))
        explicit_broader_boundary = (
            ("all processes" in folded or "full lifecycle" in folded or "full life cycle" in folded) and
            any(term in folded for term in ("manufacturing", "manufacture", "embodied")) and
            any(term in folded for term in ("operational", "operation", "use phase", "inference")))
        if explicit_broader_boundary:
            return False, ("Authenticated cell footnote explicitly includes manufacturing and operational/lifecycle "
                           "processes; it is not comparable as a training-only emissions operand.")
    return True, ""


def _table_assertions(requirement: Any, entities: Mapping[str, Any], evidence: Sequence[KohakuEvidence]):
    anchors, candidates, reasons = [], [], []
    for item in evidence:
        table_context, reason = _table_context(item.packet, requirement, entities)
        if table_context is not None:
            row = item.packet.table["rows"][table_context["row"]]
            role = (f"table_cell:{requirement.id}" if table_context.get("scope_compatible") is not False
                    else f"table_scope_candidate:{requirement.id}")
            anchor = _anchor(item, row["start"], row["end"], role, table_context)
            if table_context.get("scope_compatible") is False:
                candidates.append(anchor)
                reasons.append(reason)
            else:
                anchors.append(anchor)
        elif item.packet.table is not None:
            reasons.append(reason)
            # A present but non-faithful table is a candidate, never a support anchor.
            for start, end in _sentence_windows(item.packet.text):
                candidates.append(_anchor(item, start, end, f"table_candidate:{requirement.id}"))
    return anchors[:MAX_ANCHORS_PER_REQUIREMENT], candidates[:MAX_ANCHORS_PER_REQUIREMENT], "; ".join(dict.fromkeys(reasons))


def _numeric_table_assertions(requirement: Any, table_requirements: Sequence[Any],
                              table_results: Mapping[str, RequirementEvidence],
                              evidence: Sequence[KohakuEvidence], entities: Mapping[str, Any]):
    """Bind a number through an exact faithful row+column cell, never table proximity."""
    positive, candidates = [], []
    measure_phrases = {_fold(requirement.measure), *_fold_aliases(requirement.measure)}
    related = [item for item in table_requirements
               if item.entity_id == requirement.about_entity_id and
               any(_phrase_occurrences(_fold(item.column_role), phrase) for phrase in measure_phrases)]
    for table_req in related:
        table_result = table_results.get(table_req.id)
        if table_result is None:
            continue
        for anchor in table_result.support_anchors:
            if not anchor.table_context:
                continue
            context = anchor.table_context
            value = context.get("value_cell")
            header = context.get("column_header")
            if not isinstance(value, str) or not isinstance(header, str):
                continue
            # A footnote marker attached directly to a table number is not a
            # unit or part of the numeric token; retain the original cell in
            # the anchor and ignore only a marker authenticated by this table.
            number_text = value
            attached_marker = re.search(r"(?<=\d)([a-z])(?=\s*$)", value, re.I)
            if attached_marker and any(isinstance(note, Mapping) and
                    note.get("marker") == attached_marker.group(1).casefold()
                    for note in context.get("footnotes", [])):
                number_text = value[:attached_marker.start()] + value[attached_marker.end():]
            value_numbers = list(re.finditer(r"(?<![\w.])[+-]?(?:\d[\d,]*(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?(?![\w.])", number_text))
            if len(value_numbers) != 1:
                candidates.append(anchor)
                continue
            # Unit can come only from this exact cell/header, not an adjacent
            # row, caption, page, or other table column.
            cell_unit = value[value_numbers[0].end():].strip(" .,:;()[]")
            footnote_marker = re.fullmatch(r"([a-z])", cell_unit, re.I)
            if footnote_marker and any(isinstance(note, Mapping) and
                    note.get("marker") == footnote_marker.group(1).casefold()
                    for note in context.get("footnotes", [])):
                cell_unit = ""
            header_unit_match = re.search(r"\(([^()]+)\)|\b(parameters?|kWh|MWh|GWh|TWh|kW|MW|GW|W|tCO2e|percent|%)\b", header, re.I)
            unit_text = cell_unit or (header_unit_match.group(1) if header_unit_match and header_unit_match.lastindex else header_unit_match.group(0) if header_unit_match else "")
            compatible = any(_unit_compatible(unit_text, requested, requirement.unit_dimension)[0]
                             for requested in _numeric_source_units(requirement))
            if compatible:
                positive.append(anchor)
            else:
                candidates.append(anchor)
    return _dedupe_anchors(positive), _dedupe_anchors(candidates)


def _fold_aliases(measure: str) -> set[str]:
    return {_fold(phrase) for phrase in _MEASURE_PHRASES.get(_fold(measure), ())}


def _semantic_request(question: Question, relation: Any, entities: Mapping[str, Any], candidates: Sequence[KohakuEvidence]) -> dict[str, Any]:
    sources = []
    for item in candidates:
        packet = item.packet
        sources.append({"evidence_id": packet.id, "doc_id": packet.doc_id, "source_sha256": packet.source_sha256,
                        "page": packet.page, "section_path": list(packet.section_path),
                        "text": packet.text,
                        "table": packet.table if packet.source_kind in {"original_pdf_native_table", "original_pdf_geometry_table"} else None})
    unresolved_endpoints = []
    for entity_id in (relation.subject_entity_id, relation.object_entity_id):
        entity = entities[entity_id]
        source_exact = any(_entity_occurrences(item.packet.text, entity) for item in candidates)
        if entity.identity_status != "exact_mention" or not source_exact:
            unresolved_endpoints.append({"id": entity.id, "question_mention": entity.mention,
                "role": entity.role, "identity_status": entity.identity_status,
                "candidate_mentions_from_step01": list(entity.candidate_mentions)})
    return {"schema_version": 1, "question": question.question,
            "relationship_requirement": {"id": relation.id,
                "subject": {"id": relation.subject_entity_id, "mention": entities[relation.subject_entity_id].mention},
                "predicate": relation.predicate,
                "object": {"id": relation.object_entity_id, "mention": entities[relation.object_entity_id].mention},
                "direction": relation.direction},
            "endpoint_binding_requirements": unresolved_endpoints,
            "evidence": sources,
            "required_response": {"requirement_id": relation.id,
                "verdict": "supported|contradicted|unresolved",
                "direction": relation.direction,
                "relation_interpretation": "resolved|ambiguous|unresolved",
                "entity_bindings": [{"entity_id": "question endpoint ID", "status": "resolved|ambiguous|unresolved",
                    "candidates": [{"mention": "exact source phrase", "evidence_id": "exact supplied ID",
                        "start": "integer offset", "end": "integer offset", "quote": "exact substring"}]}],
                "source_anchors": [{"evidence_id": "exact supplied ID", "start": "integer offset",
                    "end": "integer offset", "quote": "exact substring"}],
                "explanation": "string",
                "rules": ["Bindings are interpretations, not STEP 01 edits.",
                    "Resolve only a unique source-supported endpoint; preserve multiple or weak candidates as ambiguous/unresolved.",
                    "A relation verdict requires exact source anchors that contain both effective endpoint phrases and the relation."]}}


def _validate_semantic_response(raw: Any, relation: Any, entities: Mapping[str, Any],
                                evidence_by_id: Mapping[str, KohakuEvidence]):
    expected = {"schema_version", "requirement_id", "verdict", "direction", "relation_interpretation", "entity_bindings",
                "source_anchors", "explanation"}
    if not isinstance(raw, Mapping) or set(raw) != expected or raw.get("schema_version") != 1:
        raise SemanticResponseInvalidError("Semantic assessor response schema is invalid.")
    if raw["requirement_id"] != relation.id or raw["direction"] != relation.direction:
        raise SemanticResponseInvalidError("Semantic assessor changed requirement identity or relation direction.")
    verdict = raw["verdict"]
    if verdict not in {"supported", "contradicted", "unresolved"}:
        raise SemanticResponseInvalidError("Semantic assessor verdict is invalid.")
    relation_interpretation = raw["relation_interpretation"]
    if relation_interpretation not in {"resolved", "ambiguous", "unresolved"}:
        raise SemanticResponseInvalidError("Semantic relation interpretation is invalid.")
    if not isinstance(raw["explanation"], str) or len(raw["explanation"]) > 1200:
        raise SemanticResponseInvalidError("Semantic assessor explanation exceeds its contract.")
    if not isinstance(raw["entity_bindings"], list) or len(raw["entity_bindings"]) > 2:
        raise SemanticResponseInvalidError("Semantic entity bindings are invalid or unbounded.")
    bindings = []
    seen_binding_ids = set()
    for row in raw["entity_bindings"]:
        if (not isinstance(row, Mapping) or set(row) != {"entity_id", "status", "candidates"} or
                row["status"] not in {"resolved", "ambiguous", "unresolved"} or
                not isinstance(row["candidates"], list) or len(row["candidates"]) > 4):
            raise SemanticResponseInvalidError("Semantic entity binding schema is invalid.")
        entity = entities.get(row["entity_id"])
        if entity is None or row["entity_id"] in seen_binding_ids or row["entity_id"] not in {
                relation.subject_entity_id, relation.object_entity_id}:
            raise SemanticResponseInvalidError("Semantic entity binding changed or duplicated an endpoint.")
        seen_binding_ids.add(row["entity_id"])
        if ((row["status"] == "resolved" and len(row["candidates"]) != 1) or
                (row["status"] == "ambiguous" and len(row["candidates"]) < 2) or
                (row["status"] == "unresolved" and row["candidates"])):
            raise SemanticResponseInvalidError("Semantic entity binding status disagrees with its candidates.")
        for candidate in row["candidates"]:
            if not isinstance(candidate, Mapping) or set(candidate) != {"mention", "evidence_id", "start", "end", "quote"}:
                raise SemanticResponseInvalidError("Semantic entity candidate schema is invalid.")
            item = evidence_by_id.get(candidate["evidence_id"])
            if item is None:
                raise SourceAnchorInvalidError("Semantic entity binding cites an evidence ID outside its supplied context.")
            try:
                anchor = _anchor(item, candidate["start"], candidate["end"],
                    f"identity_binding:{relation.id}:{entity.id}")
            except ContractError as exc:
                raise SourceAnchorInvalidError(str(exc)) from exc
            mention = candidate["mention"]
            if (not isinstance(mention, str) or not mention.strip() or len(mention) > 300 or
                    anchor.quote != candidate["quote"] or not _phrase_occurrences(anchor.quote, mention)):
                raise SourceAnchorInvalidError("Semantic entity binding is not an exact source-quoted phrase.")
            bindings.append(SourceGroundedEntityBinding(entity.id, entity.mention, row["status"], mention, anchor))
    if not isinstance(raw["source_anchors"], list) or len(raw["source_anchors"]) > MAX_ANCHORS_PER_REQUIREMENT:
        raise SemanticResponseInvalidError("Semantic assessor source anchors are invalid or unbounded.")
    anchors = []
    for source in raw["source_anchors"]:
        if not isinstance(source, Mapping) or set(source) != {"evidence_id", "start", "end", "quote"}:
            raise SemanticResponseInvalidError("Semantic assessor anchor schema is invalid.")
        item = evidence_by_id.get(source["evidence_id"])
        if item is None:
            raise SourceAnchorInvalidError("Semantic assessor cited an evidence ID outside its supplied context.")
        try:
            anchor = _anchor(item, source["start"], source["end"], f"semantic:{relation.id}")
        except ContractError as exc:
            raise SourceAnchorInvalidError(str(exc)) from exc
        if anchor.quote != source["quote"]:
            raise SourceAnchorInvalidError("Semantic assessor quote differs from the exact source offsets.")
        anchors.append(anchor)
    if verdict in {"supported", "contradicted"} and not anchors:
        raise SemanticResponseInvalidError("A semantic support/refutation judgment requires exact source anchors.")
    if verdict in {"supported", "contradicted"}:
        if relation_interpretation != "resolved":
            raise SemanticResponseInvalidError("A relation cannot be assessed while its interpretation remains unresolved.")
        subject = entities.get(relation.subject_entity_id)
        object_ = entities.get(relation.object_entity_id)
        anchored_text = "\n".join(anchor.quote for anchor in anchors)
        binding_mentions = {binding.entity_id: binding.candidate_mention for binding in bindings
                            if binding.status == "resolved"}
        subject_mentions = ((binding_mentions[subject.id],) if subject and subject.id in binding_mentions
                            else _entity_phrases(subject) if subject else ())
        object_mentions = ((binding_mentions[object_.id],) if object_ and object_.id in binding_mentions
                           else _entity_phrases(object_) if object_ else ())
        if (subject is None or object_ is None or not any(_phrase_occurrences(anchored_text, phrase)
                for phrase in subject_mentions) or not any(_phrase_occurrences(anchored_text, phrase)
                for phrase in object_mentions)):
            raise SourceAnchorInvalidError("Semantic relation judgment lacks exact source anchors for both directed endpoints.")
        if any(entities[identifier].identity_status != "exact_mention" and identifier not in binding_mentions
               for identifier in (subject.id, object_.id)):
            raise SemanticResponseInvalidError("A relation cannot be supported while a required endpoint identity is unresolved.")
    return verdict, tuple(anchors), raw["explanation"], tuple(bindings), relation_interpretation


def _make_req_evidence(requirement_id: str, requirement_type: str, assessment: EvidenceAssessment,
                       processing: ProcessingOutcome, support_state: SupportState,
                       context_state: SourceContextState, *, supports=(), candidates=(), contradictions=(),
                       missing=(), alternatives=(), reason="", source_grounded_bindings=(),
                       derived_relation_interpretation=None) -> RequirementEvidence:
    return RequirementEvidence(requirement_id, requirement_type, assessment, processing, support_state,
        context_state, tuple(supports), tuple(candidates), tuple(contradictions), tuple(missing),
        tuple(dict.fromkeys(alternatives)), reason, tuple(source_grounded_bindings),
        derived_relation_interpretation)


def _dedupe_anchors(anchors: Sequence[SourceAnchor]) -> tuple[SourceAnchor, ...]:
    seen, out = set(), []
    for item in anchors:
        key = (item.evidence_id, item.start, item.end, item.role)
        if key not in seen:
            seen.add(key)
            out.append(item)
    return tuple(out)


def _route(outcome: ProcessingOutcome, requirement_results: Sequence[RequirementEvidence]) -> Step3Route:
    if outcome not in {ProcessingOutcome.SUCCESS, ProcessingOutcome.REQUIREMENTS_UNAVAILABLE,
                        ProcessingOutcome.MODEL_UNAVAILABLE}:
        return Step3Route.TECHNICAL_FAILURE
    if any(item.assessment == EvidenceAssessment.CONTRADICTED or item.contradictory_anchors for item in requirement_results):
        return Step3Route.CONTRADICTORY_EVIDENCE
    if outcome in {ProcessingOutcome.REQUIREMENTS_UNAVAILABLE, ProcessingOutcome.MODEL_UNAVAILABLE}:
        return Step3Route.SEMANTIC_INTERPRETATION_PENDING
    if any(item.processing_outcome == ProcessingOutcome.MODEL_UNAVAILABLE or
           (item.requirement_type != "source_role" and
            item.assessment in {EvidenceAssessment.CANDIDATE, EvidenceAssessment.UNASSESSED})
           for item in requirement_results):
        return Step3Route.SEMANTIC_INTERPRETATION_PENDING
    if any(item.requirement_type == "source_role" and item.assessment in
           {EvidenceAssessment.CANDIDATE, EvidenceAssessment.UNRESOLVED} for item in requirement_results):
        return Step3Route.RECOVERABLE_EVIDENCE_GAP
    if any(item.assessment == EvidenceAssessment.UNRESOLVED for item in requirement_results):
        return Step3Route.RECOVERABLE_EVIDENCE_GAP
    return Step3Route.NO_RECOVERY_NEEDED


def _unassessed(question: Question, requirements: QuestionRequirementContract | None,
                outcome: ProcessingOutcome, reason: str, *, evidence_count: int = 0,
                packet_count: int = 0, characters: int = 0,
                route_override: Step3Route | None = None) -> EvidenceCoverageDiagnostics:
    reqs = []
    if isinstance(requirements, QuestionRequirementContract):
        for item in (*requirements.relations, *requirements.facts, *requirements.numerical_requirements,
                     *requirements.scopes, *requirements.table_requirements, *requirements.source_roles,
                     *requirements.comparisons, *requirements.operations):
            kind = ("relation" if item in requirements.relations else "fact" if item in requirements.facts else
                    "numeric" if item in requirements.numerical_requirements else
                    "scope" if item in requirements.scopes else "table" if item in requirements.table_requirements else
                    "source_role" if item in requirements.source_roles else "comparison" if item in requirements.comparisons else "operation")
            reqs.append(_make_req_evidence(item.id, kind, EvidenceAssessment.UNASSESSED, outcome,
                SupportState.UNRESOLVED, SourceContextState.INVALID_OR_UNAVAILABLE,
                missing=("source evidence was not assessed",), reason=reason))
    route = route_override or (Step3Route.SEMANTIC_INTERPRETATION_PENDING
             if outcome in {ProcessingOutcome.REQUIREMENTS_UNAVAILABLE, ProcessingOutcome.MODEL_UNAVAILABLE}
             else Step3Route.TECHNICAL_FAILURE)
    question_hash = requirements.question_sha256 if isinstance(requirements, QuestionRequirementContract) else None
    return EvidenceCoverageDiagnostics(1, question_hash,
        "unavailable" if requirements is None else requirements.interpretation_status,
        EvidenceAssessment.UNASSESSED, outcome, route, len(reqs), evidence_count,
        packet_count, (), (), (), characters, tuple(reqs), (), (reason,), "PENDING")


def unassessed_coverage(question: Question, requirements: QuestionRequirementContract | None,
                        outcome: ProcessingOutcome, reason: str, *, evidence_count: int = 0,
                        packet_count: int = 0, characters: int = 0) -> EvidenceCoverageDiagnostics:
    """Public fail-closed receipt helper for canonical extraction boundaries."""
    return _unassessed(question, requirements, outcome, reason, evidence_count=evidence_count,
                       packet_count=packet_count, characters=characters)


class EvidenceChainAssembler:
    """Assemble exact source-anchored requirements; never answers or abstains."""

    def __init__(self, *, semantic_assessor: SemanticRelationAssessor | None = None,
                 max_packets: int = MAX_EVIDENCE_PACKETS,
                 max_chars: int = MAX_EVIDENCE_CHARS,
                 max_assessor_request_bytes: int = MAX_ASSESSOR_REQUEST_BYTES):
        self.semantic_assessor = semantic_assessor
        self.max_packets = max_packets
        self.max_chars = max_chars
        self.max_assessor_request_bytes = max_assessor_request_bytes

    def assemble(self, question: Question, requirements: QuestionRequirementContract | None,
                 evidence: Sequence[KohakuEvidence]) -> EvidenceCoverageDiagnostics:
        valid, reason = _valid_contract(question, requirements)
        if not valid:
            missing_contract = requirements is None
            return _unassessed(question, requirements,
                               ProcessingOutcome.REQUIREMENTS_UNAVAILABLE if missing_contract else ProcessingOutcome.INVALID_REQUIREMENTS, reason,
                               evidence_count=len(evidence), packet_count=len(evidence),
                               characters=sum(len(x.packet.text) for x in evidence if isinstance(x, KohakuEvidence)))
        assert requirements is not None
        if requirements.runtime_status == "unresolved_fallback":
            return _unassessed(question, requirements, ProcessingOutcome.MODEL_UNAVAILABLE,
                               "Step 1 semantic runtime did not produce a valid requirement contract.",
                               evidence_count=len(evidence), packet_count=len(evidence),
                               characters=sum(len(x.packet.text) for x in evidence if isinstance(x, KohakuEvidence)))
        evidence = tuple(evidence)
        if len(evidence) > self.max_packets:
            return _unassessed(question, requirements, ProcessingOutcome.CONTEXT_TRUNCATED,
                "Supplied evidence exceeds the assembler packet bound; no packet was truncated or assessed.",
                evidence_count=len(evidence), packet_count=len(evidence),
                characters=sum(len(x.packet.text) for x in evidence if isinstance(x, KohakuEvidence)))
        validation, validation_reason = _validate_evidence(evidence)
        if validation == ProcessingOutcome.SUCCESS and sum(len(item.packet.text) for item in evidence) > self.max_chars:
            validation, validation_reason = ProcessingOutcome.CONTEXT_TRUNCATED, "Supplied evidence exceeds the assembler text bound; no packet text was truncated or assessed."
        if validation != ProcessingOutcome.SUCCESS:
            return _unassessed(question, requirements, validation, validation_reason,
                               evidence_count=len(evidence), packet_count=len(evidence),
                               characters=sum(len(x.packet.text) for x in evidence if isinstance(x, KohakuEvidence)))
        packet_by_id = {item.packet.id: item for item in evidence}
        duplicate_ids = tuple(item.packet.id for i, item in enumerate(evidence)
                              if any(prior.packet.id == item.packet.id for prior in evidence[:i]))
        hierarchy_fields = tuple(dict.fromkeys(key for item in evidence for key in item.hierarchy.available_fields))
        hierarchy_missing = tuple(item.packet.id for item in evidence
            if not item.hierarchy.available_fields or
            (item.hierarchy.parent_id is None and not item.hierarchy.child_ids))
        entities = {item.id: item for item in requirements.entities}
        results: dict[str, RequirementEvidence] = {}

        # Directed relationships are assessed independently. Shared document/page
        # metadata and number coincidence never promote a relation.
        for relation in requirements.relations:
            positive, negative, candidates, relation_reason = _predicate_assertions(relation, entities, evidence)
            subject = entities.get(relation.subject_entity_id)
            object_ = entities.get(relation.object_entity_id)
            relation_identity_pending = (relation.interpretation != "resolved" or subject is None or object_ is None or
                subject.identity_status != "exact_mention" or object_.identity_status != "exact_mention")
            endpoint_identity_open = (subject is None or object_ is None or
                subject.identity_status != "exact_mention" or object_.identity_status != "exact_mention")
            identity_context = ()
            if relation_identity_pending or not candidates:
                identity_context = tuple(_identity_resolution_anchors(relation, entities, evidence))
                candidates = _dedupe_anchors((*candidates, *identity_context))
            processing = ProcessingOutcome.SUCCESS
            semantic_verdict = None
            semantic_anchors: tuple[SourceAnchor, ...] = ()
            semantic_reason = ""
            semantic_bindings: tuple[SourceGroundedEntityBinding, ...] = ()
            derived_relation_interpretation = None
            semantic_candidates_present = bool(candidates)
            if (not positive and not negative and semantic_candidates_present and
                    (not relation_identity_pending or endpoint_identity_open) and
                    self.semantic_assessor is not None):
                candidate_ids = {anchor.evidence_id for anchor in candidates}
                candidate_evidence = tuple(item for item in evidence if item.packet.id in candidate_ids)
                try:
                    request = _semantic_request(question, relation, entities, candidate_evidence)
                    encoded = json.dumps(request, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
                except (TypeError, ValueError, UnicodeError) as exc:
                    processing = ProcessingOutcome.SERIALIZATION_FAILED
                    relation_reason = f"Grounded semantic request serialization failed: {type(exc).__name__}."
                else:
                    if len(encoded) > self.max_assessor_request_bytes:
                        processing = ProcessingOutcome.CONTEXT_TRUNCATED
                        relation_reason = "Complete grounded assessment context exceeds the bound; no evidence was truncated."
                    else:
                        try:
                            raw = self.semantic_assessor.assess(request)
                            semantic_verdict, semantic_anchors, semantic_reason, semantic_bindings, derived_relation_interpretation = _validate_semantic_response(
                                raw, relation, entities, {item.packet.id: item for item in candidate_evidence})
                        except (TimeoutError, FutureTimeout):
                            processing = ProcessingOutcome.ASSESSMENT_TIMEOUT
                            relation_reason = "Injected semantic assessor timed out; this is not an evidence gap."
                        except SourceAnchorInvalidError as exc:
                            processing = ProcessingOutcome.SOURCE_ANCHOR_INVALID
                            relation_reason = str(exc)
                        except SemanticResponseInvalidError as exc:
                            processing = ProcessingOutcome.SERIALIZATION_FAILED
                            relation_reason = str(exc)
                        except Exception as exc:
                            processing = ProcessingOutcome.ASSESSMENT_FAILED
                            relation_reason = f"Injected semantic assessor failed: {type(exc).__name__}."
            elif (not positive and not negative and semantic_candidates_present and
                    (not relation_identity_pending or endpoint_identity_open) and
                    self.semantic_assessor is None):
                processing = ProcessingOutcome.MODEL_UNAVAILABLE
                relation_reason = relation_reason or "Source candidates need semantic relation assessment; no model runtime is available."
            resolved_binding_ids = {binding.entity_id for binding in semantic_bindings
                                    if binding.status == "resolved"}
            endpoints = (subject, object_)
            endpoint_identity_resolved = all(
                endpoint is not None and (
                    endpoint.identity_status == "exact_mention" or endpoint.id in resolved_binding_ids)
                for endpoint in endpoints)
            relation_interpretation_resolved = (
                not relation_identity_pending or derived_relation_interpretation == "resolved")
            relation_identity_pending_after_assessment = not (
                endpoint_identity_resolved and relation_interpretation_resolved)
            if processing not in {ProcessingOutcome.SUCCESS, ProcessingOutcome.MODEL_UNAVAILABLE}:
                assessment, state = EvidenceAssessment.UNASSESSED, SupportState.UNRESOLVED
            elif relation_identity_pending_after_assessment:
                candidates = _dedupe_anchors((*candidates, *positive, *negative))
                positive, negative = [], []
                assessment, state = EvidenceAssessment.UNASSESSED, SupportState.UNRESOLVED
                if semantic_bindings:
                    relation_reason = "Source-grounded endpoint candidates were recorded, but identity or relation interpretation remains unresolved."
                else:
                    relation_reason = "Question requirement identity or direction is unresolved; source-grounded semantic assessment is required."
            elif positive and negative:
                assessment, state = EvidenceAssessment.UNRESOLVED, SupportState.UNRESOLVED
                relation_reason = "Conflicting explicit supporting and contradictory source assertions are preserved."
            elif negative:
                assessment, state = EvidenceAssessment.CONTRADICTED, SupportState.CONTRADICTED
            elif positive:
                assessment, state = EvidenceAssessment.SUPPORTED, SupportState.EXPLICIT_TEXTUAL_SUPPORT
            elif semantic_verdict == "supported":
                positive.extend(semantic_anchors)
                assessment, state = EvidenceAssessment.SUPPORTED, SupportState.EXPLICIT_TEXTUAL_SUPPORT
            elif semantic_verdict == "contradicted":
                negative.extend(semantic_anchors)
                assessment, state = EvidenceAssessment.CONTRADICTED, SupportState.CONTRADICTED
            elif semantic_verdict == "unresolved":
                assessment, state = EvidenceAssessment.UNRESOLVED, SupportState.UNRESOLVED
            elif candidates and not semantic_candidates_present:
                assessment, state = EvidenceAssessment.UNRESOLVED, SupportState.UNRESOLVED
                relation_reason = relation_reason or "A required endpoint is missing from supplied source context."
            elif candidates:
                assessment, state = EvidenceAssessment.CANDIDATE, SupportState.CANDIDATE
            else:
                assessment, state = EvidenceAssessment.UNRESOLVED, SupportState.UNRESOLVED
                relation_reason = relation_reason or "Required entity-relation assertion is not present in supplied packets."
            context_state = (SourceContextState.EXPLICIT_RELATION_PRESENT if positive or negative else
                SourceContextState.PRESENT_BUT_RELATION_UNRESOLVED if candidates else
                SourceContextState.NOT_IN_SUPPLIED_PACKETS)
            results[relation.id] = _make_req_evidence(relation.id, "relation", assessment, processing, state,
                context_state, supports=_dedupe_anchors(positive), candidates=_dedupe_anchors(candidates),
                contradictions=_dedupe_anchors(negative), missing=() if positive else (relation.id,),
                alternatives=tuple(a.evidence_id for a in (*positive, *negative, *candidates)),
                reason=relation_reason or semantic_reason,
                source_grounded_bindings=semantic_bindings,
                derived_relation_interpretation=derived_relation_interpretation)

        table_results: dict[str, RequirementEvidence] = {}
        for table_req in requirements.table_requirements:
            positive, candidates, reason = _table_assertions(table_req, entities, evidence)
            assessment = EvidenceAssessment.SUPPORTED if positive else EvidenceAssessment.CANDIDATE if candidates else EvidenceAssessment.UNRESOLVED
            state = SupportState.EXPLICIT_TEXTUAL_SUPPORT if positive else SupportState.CANDIDATE if candidates else SupportState.UNRESOLVED
            table_results[table_req.id] = _make_req_evidence(table_req.id, "table", assessment, ProcessingOutcome.SUCCESS,
                state, SourceContextState.EXPLICIT_RELATION_PRESENT if positive else SourceContextState.PRESENT_BUT_RELATION_UNRESOLVED if candidates else SourceContextState.NOT_IN_SUPPLIED_PACKETS,
                supports=positive, candidates=candidates, missing=() if positive else (table_req.id,),
                alternatives=tuple(a.evidence_id for a in (*positive, *candidates)), reason=reason or "Table support requires exact row identity, faithful column header, cell, and source offsets.")

        derived_output_ids = {item.output_requirement_id for item in requirements.operations
                              if item.output_requirement_id is not None}
        for numeric in requirements.numerical_requirements:
            if numeric.id in derived_output_ids:
                continue
            positive, negative, candidates, reason = _numeric_assertions(numeric, requirements, entities, evidence)
            table_positive, table_candidates = _numeric_table_assertions(numeric, requirements.table_requirements,
                table_results, evidence, entities)
            compatible_positive = list(_dedupe_anchors((*positive, *table_positive)))
            candidates.extend(table_candidates)
            if compatible_positive:
                assessment, state = EvidenceAssessment.SUPPORTED, SupportState.EXPLICIT_TEXTUAL_SUPPORT
                context_state = SourceContextState.EXPLICIT_RELATION_PRESENT
            elif candidates:
                assessment, state = EvidenceAssessment.CANDIDATE, SupportState.CANDIDATE
                context_state = SourceContextState.PRESENT_BUT_RELATION_UNRESOLVED
            else:
                assessment, state = EvidenceAssessment.UNRESOLVED, SupportState.UNRESOLVED
                context_state = SourceContextState.NOT_IN_SUPPLIED_PACKETS
                reason = reason or "No entity-linked, measure-linked numeric source assertion was found in supplied packets."
            results[numeric.id] = _make_req_evidence(numeric.id, "numeric", assessment,
                ProcessingOutcome.SUCCESS, state, context_state, supports=_dedupe_anchors(compatible_positive),
                candidates=_dedupe_anchors(candidates), missing=() if compatible_positive else (numeric.id,),
                alternatives=tuple(a.evidence_id for a in (*positive, *candidates)), reason=reason)

        for fact in requirements.facts:
            linked = [n for n in requirements.numerical_requirements
                      if n.measure.casefold() == fact.attribute.casefold() and
                      (fact.about_entity_id is None or n.about_entity_id == fact.about_entity_id or
                       any(relation.subject_entity_id == n.about_entity_id and
                           relation.object_entity_id == fact.about_entity_id
                           for relation in requirements.relations))]
            if linked:
                linked_results = [results[n.id] for n in linked]
                positives = tuple(a for item in linked_results for a in item.support_anchors)
                candidates = tuple(a for item in linked_results for a in item.candidate_anchors)
                contradictions = tuple(a for item in linked_results for a in item.contradictory_anchors)
                assessment = (EvidenceAssessment.CONTRADICTED if contradictions and not positives else
                    EvidenceAssessment.UNRESOLVED if contradictions and positives else
                    EvidenceAssessment.SUPPORTED if positives else
                    EvidenceAssessment.CANDIDATE if candidates else EvidenceAssessment.UNRESOLVED)
                state = {EvidenceAssessment.CONTRADICTED: SupportState.CONTRADICTED,
                         EvidenceAssessment.UNRESOLVED: SupportState.UNRESOLVED,
                         EvidenceAssessment.SUPPORTED: SupportState.EXPLICIT_TEXTUAL_SUPPORT,
                         EvidenceAssessment.CANDIDATE: SupportState.CANDIDATE}[assessment]
                context = SourceContextState.EXPLICIT_RELATION_PRESENT if positives else SourceContextState.PRESENT_BUT_RELATION_UNRESOLVED if candidates else SourceContextState.NOT_IN_SUPPLIED_PACKETS
                results[fact.id] = _make_req_evidence(fact.id, "fact", assessment, ProcessingOutcome.SUCCESS,
                    state, context, supports=_dedupe_anchors(positives), candidates=_dedupe_anchors(candidates),
                    contradictions=_dedupe_anchors(contradictions), missing=() if positives else (fact.id,),
                    alternatives=tuple(a.evidence_id for a in (*positives, *candidates, *contradictions)),
                    reason="Fact coverage is linked to its separately assessed numeric requirement.")
            else:
                candidates, positive = [], []
                entity = entities.get(fact.about_entity_id) if fact.about_entity_id else None
                if entity and entity.identity_status == "exact_mention":
                    for item in evidence:
                        for start, end in _sentence_windows(item.packet.text):
                            sentence = item.packet.text[start:end]
                            e_hits = _entity_occurrences(sentence, entity)
                            a_hits = _phrase_occurrences(sentence, fact.attribute)
                            if not e_hits:
                                continue
                            if a_hits:
                                candidates.append(_anchor(item, start, end, f"fact_candidate:{fact.id}"))
                                for es, ee, _alias in e_hits:
                                    for ast, aend in a_hits:
                                        if ee <= ast:
                                            connector = sentence[ee:ast]
                                        elif aend <= es:
                                            connector = sentence[aend:es]
                                        else:
                                            continue
                                        if (len(_WORD.findall(connector)) <= 5 and
                                                re.search(r"\b(?:is|are|was|were|has|have|had|shows?|exhibits?|reported|remains|became)\b", connector, re.I) and
                                                not _NEGATION.search(connector)):
                                            positive.append(_anchor(item, start, end, f"explicit_fact:{fact.id}"))
                if positive:
                    assessment, state = EvidenceAssessment.SUPPORTED, SupportState.EXPLICIT_TEXTUAL_SUPPORT
                elif candidates:
                    assessment, state = EvidenceAssessment.CANDIDATE, SupportState.CANDIDATE
                else:
                    assessment, state = EvidenceAssessment.UNRESOLVED, SupportState.UNRESOLVED
                results[fact.id] = _make_req_evidence(fact.id, "fact", assessment, ProcessingOutcome.SUCCESS,
                    state, SourceContextState.PRESENT_BUT_RELATION_UNRESOLVED if candidates else SourceContextState.NOT_IN_SUPPLIED_PACKETS,
                    supports=positive, candidates=_dedupe_anchors(candidates), missing=() if positive else (fact.id,),
                    alternatives=tuple(a.evidence_id for a in candidates),
                    reason="Non-numeric fact needs semantic or predicate binding; co-occurrence remains a candidate.")

        for scope in requirements.scopes:
            positive, candidates, reason = _scope_assertions(scope, entities, evidence)
            assessment = EvidenceAssessment.SUPPORTED if positive else EvidenceAssessment.CANDIDATE if candidates else EvidenceAssessment.UNRESOLVED
            state = SupportState.EXPLICIT_TEXTUAL_SUPPORT if positive else SupportState.CANDIDATE if candidates else SupportState.UNRESOLVED
            results[scope.id] = _make_req_evidence(scope.id, "scope", assessment, ProcessingOutcome.SUCCESS,
                state, SourceContextState.EXPLICIT_RELATION_PRESENT if positive else SourceContextState.PRESENT_BUT_RELATION_UNRESOLVED if candidates else SourceContextState.NOT_IN_SUPPLIED_PACKETS,
                supports=positive, candidates=candidates, missing=() if positive else (scope.id,),
                alternatives=tuple(a.evidence_id for a in (*positive, *candidates)), reason=reason)

        results.update(table_results)

        for source_role in requirements.source_roles:
            linked = [results[item] for item in source_role.requirement_ids if item in results]
            anchors = _dedupe_anchors(tuple(anchor for item in linked
                for anchor in (*item.support_anchors, *item.candidate_anchors, *item.contradictory_anchors)))
            verified_role_anchors = []
            if source_role.source_kind == "measurement_result":
                verified_role_anchors = [anchor for anchor in anchors if anchor.role.startswith("explicit_numeric:") or
                                         (anchor.table_context is not None and anchor.table_context.get("faithful_cell_grid") is True)]
            elif source_role.source_kind == "table_header_or_footnote":
                verified_role_anchors = [anchor for anchor in anchors if anchor.table_context is not None and
                                         anchor.table_context.get("faithful_cell_grid") is True]
            elif source_role.source_kind == "population_description":
                verified_role_anchors = [anchor for anchor in anchors if any(
                    scope.id in source_role.requirement_ids and scope.dimension == "population" and
                    results[scope.id].assessment == EvidenceAssessment.SUPPORTED
                    for scope in requirements.scopes if scope.id in results)]
            # Other abstract source roles are not encoded in the native node
            # contract. Document/page coexistence is not enough to verify one.
            if verified_role_anchors:
                assessment, state = EvidenceAssessment.SUPPORTED, SupportState.EXPLICIT_TEXTUAL_SUPPORT
                context_state, missing = SourceContextState.EXPLICIT_RELATION_PRESENT, ()
                role_reason = "Source role is anchored by an exact numeric/table/scope assertion."
            elif anchors:
                assessment, state = EvidenceAssessment.CANDIDATE, SupportState.CANDIDATE
                context_state, missing = SourceContextState.PRESENT_BUT_RELATION_UNRESOLVED, (source_role.id,)
                role_reason = "Source packets exist for linked requirements, but this abstract source role is not encoded or semantically assessed."
            else:
                assessment, state = EvidenceAssessment.UNRESOLVED, SupportState.UNRESOLVED
                context_state, missing = SourceContextState.NOT_IN_SUPPLIED_PACKETS, (source_role.id,)
                role_reason = "No linked evidence packet was found for this requested source role."
            results[source_role.id] = _make_req_evidence(source_role.id, "source_role", assessment,
                ProcessingOutcome.SUCCESS, state, context_state,
                supports=verified_role_anchors, candidates=anchors if not verified_role_anchors else (),
                missing=missing, alternatives=tuple(anchor.evidence_id for anchor in anchors), reason=role_reason)

        for comparison in requirements.comparisons:
            operands = [results.get(comparison.left_requirement_id), results.get(comparison.right_requirement_id)]
            numeric_dimensions = {item.id: item.unit_dimension for item in requirements.numerical_requirements}
            compatible = (comparison.left_requirement_id in numeric_dimensions and
                          comparison.right_requirement_id in numeric_dimensions and
                          numeric_dimensions[comparison.left_requirement_id] == numeric_dimensions[comparison.right_requirement_id] and
                          numeric_dimensions[comparison.left_requirement_id] not in {"", "unknown"})
            comparison_result = _derived_requirement(comparison.id, "comparison", operands,
                "Both comparison operands must independently bind to compatible source dimensions; Step 2 does not calculate.")
            if comparison_result.assessment == EvidenceAssessment.SUPPORTED and not compatible:
                comparison_result = _make_req_evidence(comparison.id, "comparison", EvidenceAssessment.UNRESOLVED,
                    ProcessingOutcome.SUCCESS, SupportState.UNRESOLVED, SourceContextState.PRESENT_BUT_RELATION_UNRESOLVED,
                    candidates=comparison_result.support_anchors, missing=(comparison.id,),
                    reason="Comparison operands have missing or incompatible declared dimensions.")
            results[comparison.id] = comparison_result
        for operation in requirements.operations:
            operands = [results.get(identifier) for identifier in operation.operand_ids]
            numeric_dimensions = {item.id: item.unit_dimension for item in requirements.numerical_requirements}
            dimension_values = [numeric_dimensions.get(identifier) for identifier in operation.operand_ids]
            same_dimension_ops = {"sum", "difference", "mean", "maximum", "minimum", "compare"}
            dimensions_ok = all(value not in {None, "", "unknown"} for value in dimension_values)
            if operation.operator in same_dimension_ops:
                dimensions_ok = dimensions_ok and len(set(dimension_values)) == 1
            elif operation.operator in {"ratio", "quotient", "percentage_change"}:
                dimensions_ok = dimensions_ok and len(set(dimension_values)) == 1
            operation_result = _derived_requirement(operation.id, "operation", operands,
                "All declared numeric operands must independently bind to compatible source dimensions; Step 2 does not calculate.")
            if operation_result.assessment == EvidenceAssessment.SUPPORTED and not dimensions_ok:
                operation_result = _make_req_evidence(operation.id, "operation", EvidenceAssessment.UNRESOLVED,
                    ProcessingOutcome.SUCCESS, SupportState.UNRESOLVED, SourceContextState.PRESENT_BUT_RELATION_UNRESOLVED,
                    candidates=operation_result.support_anchors, missing=(operation.id,),
                    reason="Operation operands have missing or incompatible declared unit dimensions.")
            results[operation.id] = operation_result
            if operation.output_requirement_id is not None:
                results[operation.output_requirement_id] = _make_req_evidence(
                    operation.output_requirement_id, "numeric_output", operation_result.assessment,
                    operation_result.processing_outcome, operation_result.support_state,
                    operation_result.source_context_state,
                    supports=operation_result.support_anchors,
                    candidates=operation_result.candidate_anchors,
                    contradictions=operation_result.contradictory_anchors,
                    missing=operation_result.missing_links,
                    alternatives=operation_result.alternative_evidence_ids,
                    reason="Output quantity is a grounded derivation over source-anchored operands; no arithmetic is performed in Step 2.")

        chains = _build_chains(requirements, results)
        ordered_results = tuple(results[item] for item in _ordered_requirement_ids(requirements) if item in results)
        per_outcomes = {item.processing_outcome for item in ordered_results}
        overall = next((x for x in (ProcessingOutcome.SOURCE_ANCHOR_INVALID, ProcessingOutcome.CONTEXT_TRUNCATED,
                      ProcessingOutcome.ASSESSMENT_TIMEOUT, ProcessingOutcome.SERIALIZATION_FAILED,
                      ProcessingOutcome.ASSESSMENT_FAILED, ProcessingOutcome.MODEL_UNAVAILABLE,
                      ProcessingOutcome.EXTRACTION_FAILED, ProcessingOutcome.INVALID_REQUIREMENTS)
                      if x in per_outcomes), ProcessingOutcome.SUCCESS)
        overall_assessment = _aggregate_assessment(ordered_results)
        reasons = tuple(dict.fromkeys(item.reason for item in ordered_results if item.reason))
        return EvidenceCoverageDiagnostics(1, requirements.question_sha256, requirements.interpretation_status,
            overall_assessment, overall, _route(overall, ordered_results), len(ordered_results), len(evidence),
            len(packet_by_id), hierarchy_fields, hierarchy_missing, duplicate_ids,
            sum(len(item.packet.text) for item in evidence), ordered_results, tuple(chains), reasons,
            "INJECTED_ASSESSOR" if self.semantic_assessor is not None else "PENDING")


def _derived_requirement(identifier: str, kind: str, operands: Sequence[RequirementEvidence | None], reason: str) -> RequirementEvidence:
    valid = [item for item in operands if item is not None]
    processing = next((item.processing_outcome for item in valid if item.processing_outcome != ProcessingOutcome.SUCCESS),
                      ProcessingOutcome.SUCCESS)
    positive = [item for item in valid if item.assessment == EvidenceAssessment.SUPPORTED]
    negative = [item for item in valid if item.assessment == EvidenceAssessment.CONTRADICTED]
    candidate = [item for item in valid if item.assessment == EvidenceAssessment.CANDIDATE]
    if processing != ProcessingOutcome.SUCCESS:
        assessment, state = EvidenceAssessment.UNASSESSED, SupportState.UNRESOLVED
    elif negative:
        assessment, state = EvidenceAssessment.CONTRADICTED, SupportState.CONTRADICTED
    elif operands and len(positive) == len(operands) and len(valid) == len(operands):
        assessment, state = EvidenceAssessment.SUPPORTED, SupportState.VERIFIED_GROUNDED_DERIVATION
    elif candidate:
        assessment, state = EvidenceAssessment.CANDIDATE, SupportState.CANDIDATE
    else:
        assessment, state = EvidenceAssessment.UNRESOLVED, SupportState.UNRESOLVED
    return _make_req_evidence(identifier, kind, assessment, processing, state,
        SourceContextState.EXPLICIT_RELATION_PRESENT if positive else SourceContextState.PRESENT_BUT_RELATION_UNRESOLVED if candidate else SourceContextState.NOT_IN_SUPPLIED_PACKETS,
        supports=_dedupe_anchors(tuple(a for item in positive for a in item.support_anchors)),
        candidates=_dedupe_anchors(tuple(a for item in candidate for a in item.candidate_anchors)),
        contradictions=_dedupe_anchors(tuple(a for item in negative for a in item.contradictory_anchors)),
        missing=() if state == SupportState.VERIFIED_GROUNDED_DERIVATION else (identifier,),
        alternatives=tuple(a.evidence_id for item in valid for a in (*item.support_anchors, *item.candidate_anchors, *item.contradictory_anchors)),
        reason=reason)


def _ordered_requirement_ids(requirements: QuestionRequirementContract) -> list[str]:
    return [x.id for seq in (requirements.relations, requirements.facts, requirements.numerical_requirements,
                              requirements.scopes, requirements.table_requirements, requirements.source_roles,
                              requirements.comparisons, requirements.operations) for x in seq]


def _aggregate_assessment(results: Sequence[RequirementEvidence]) -> EvidenceAssessment:
    if not results or all(item.assessment == EvidenceAssessment.UNASSESSED for item in results):
        return EvidenceAssessment.UNASSESSED
    if any(item.assessment == EvidenceAssessment.CONTRADICTED for item in results):
        return EvidenceAssessment.CONTRADICTED
    if any(item.assessment in {EvidenceAssessment.CANDIDATE, EvidenceAssessment.UNRESOLVED,
                               EvidenceAssessment.UNASSESSED} for item in results):
        return EvidenceAssessment.UNRESOLVED
    return EvidenceAssessment.SUPPORTED


def _build_chains(requirements: QuestionRequirementContract,
                  results: Mapping[str, RequirementEvidence]) -> list[EvidenceChain]:
    all_requirements = set(results)
    incoming: dict[str, set[str]] = {identifier: set() for identifier in all_requirements}
    for dep in requirements.dependencies:
        if dep.prerequisite_id in all_requirements and dep.dependent_id in all_requirements:
            incoming[dep.dependent_id].add(dep.prerequisite_id)
    for comparison in requirements.comparisons:
        if comparison.id in all_requirements:
            for operand in (comparison.left_requirement_id, comparison.right_requirement_id):
                if operand in all_requirements:
                    incoming[comparison.id].add(operand)
    for operation in requirements.operations:
        if operation.id in all_requirements:
            for operand in operation.operand_ids:
                if operand in all_requirements:
                    incoming[operation.id].add(operand)
            if operation.output_requirement_id in all_requirements:
                incoming[operation.output_requirement_id].add(operation.id)
    relation_by_id = {item.id: item for item in requirements.relations}
    entity_status = {item.id: item.identity_status for item in requirements.entities}
    terminals = []
    referenced = {dep.prerequisite_id for dep in requirements.dependencies}
    for item in (*requirements.facts, *requirements.numerical_requirements, *requirements.comparisons, *requirements.operations):
        if item.id in results:
            terminals.append(item.id)
    terminals += [identifier for identifier in relation_by_id if identifier not in referenced]
    if not terminals:
        terminals = list(relation_by_id)
    chains = []
    for terminal in dict.fromkeys(terminals):
        closure, stack = set(), list(incoming.get(terminal, ()))
        while stack:
            current = stack.pop()
            if current in closure:
                continue
            closure.add(current)
            stack.extend(incoming.get(current, ()))
        closure.add(terminal)
        members = [results[x] for x in _ordered_requirement_ids(requirements) if x in closure and x in results]
        if not members:
            continue
        derived = _derived_requirement(f"chain:{terminal}", "chain", members,
            "A chain is grounded only when each required source assertion/operand is independently supported and bridge identities are exact.")
        bridge_ids = []
        edges = []
        for relation in requirements.relations:
            if relation.id in closure:
                edges.append((relation.subject_entity_id, relation.predicate, relation.object_entity_id))
                bridge_ids.extend((relation.subject_entity_id, relation.object_entity_id))
        for comparison in requirements.comparisons:
            if comparison.id in closure:
                edges.append((comparison.left_requirement_id, comparison.comparison_operator,
                              comparison.right_requirement_id))
        for operation in requirements.operations:
            if operation.id in closure:
                if len(operation.operand_ids) >= 2:
                    edges.extend((left, operation.operator, right)
                                 for left, right in zip(operation.operand_ids, operation.operand_ids[1:]))
        bridge_ids = list(dict.fromkeys(bridge_ids))
        exact_bridges = all(entity_status.get(identifier) == "exact_mention" for identifier in bridge_ids)
        support_state = derived.support_state
        assessment = derived.assessment
        reason = derived.reason
        if support_state == SupportState.VERIFIED_GROUNDED_DERIVATION and not exact_bridges:
            support_state, assessment = SupportState.UNRESOLVED, EvidenceAssessment.UNRESOLVED
            reason = "Grounded derivation withheld because at least one bridge entity is alias-candidate or ambiguous."
        anchors = _dedupe_anchors(tuple(a for item in members for a in item.support_anchors))
        chains.append(EvidenceChain(f"chain:{terminal}", terminal,
            tuple(identifier for identifier in _ordered_requirement_ids(requirements) if identifier in closure),
            tuple(edges), tuple(bridge_ids), assessment, derived.processing_outcome, support_state, anchors, reason))
    return chains


def serialize_coverage_diagnostics(diagnostics: EvidenceCoverageDiagnostics,
                                   max_bytes: int = MAX_DIAGNOSTIC_BYTES) -> dict[str, Any]:
    """Deterministic bounded serialization; never truncate an evidence quote."""
    payload = diagnostics.as_dict()
    try:
        encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as exc:
        reqs = tuple(_make_req_evidence(item.requirement_id, item.requirement_type,
            EvidenceAssessment.UNASSESSED, ProcessingOutcome.SERIALIZATION_FAILED, SupportState.UNRESOLVED,
            SourceContextState.INVALID_OR_UNAVAILABLE, missing=(item.requirement_id,),
            reason="Coverage diagnostic contained a non-serializable source field; its support assessment was invalidated.")
            for item in diagnostics.requirements)
        failed = EvidenceCoverageDiagnostics(1, diagnostics.question_sha256, diagnostics.requirements_status,
            EvidenceAssessment.UNASSESSED, ProcessingOutcome.SERIALIZATION_FAILED, Step3Route.TECHNICAL_FAILURE,
            diagnostics.requirement_count, diagnostics.evidence_packet_count,
            diagnostics.unique_evidence_packet_count, diagnostics.retained_hierarchy_fields,
            diagnostics.hierarchy_unavailable_packet_ids, diagnostics.deduplicated_packet_ids,
            diagnostics.context_characters, reqs, (),
            (f"Coverage diagnostic serialization failed: {type(exc).__name__}; all source assessments invalidated.",),
            "PENDING")
        return failed.as_dict()
    if len(encoded) <= max_bytes:
        return payload
    reqs = tuple(_make_req_evidence(item.requirement_id, item.requirement_type,
        EvidenceAssessment.UNASSESSED, ProcessingOutcome.CONTEXT_TRUNCATED, SupportState.UNRESOLVED,
        SourceContextState.INVALID_OR_UNAVAILABLE, missing=(item.requirement_id,),
        reason="Coverage serialization exceeded its fixed bound; no partial support result is retained.")
        for item in diagnostics.requirements)
    minimal = EvidenceCoverageDiagnostics(1, diagnostics.question_sha256, diagnostics.requirements_status,
        EvidenceAssessment.UNASSESSED, ProcessingOutcome.CONTEXT_TRUNCATED, Step3Route.TECHNICAL_FAILURE,
        diagnostics.requirement_count, diagnostics.evidence_packet_count,
        diagnostics.unique_evidence_packet_count, diagnostics.retained_hierarchy_fields,
        diagnostics.hierarchy_unavailable_packet_ids, diagnostics.deduplicated_packet_ids,
        diagnostics.context_characters, reqs, (),
        ("Coverage serialization exceeded max_bytes; all assessments invalidated instead of truncated.",), "PENDING")
    result = minimal.as_dict()
    if len(json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()) > max_bytes:
        # Fixed keys and bounded IDs make this unlikely; retain an actionable minimal technical record.
        return {"schema_version": 1, "question_sha256": diagnostics.question_sha256,
                "assessment": EvidenceAssessment.UNASSESSED.value,
                "processing_outcome": ProcessingOutcome.SERIALIZATION_FAILED.value,
                "route_for_step3": Step3Route.TECHNICAL_FAILURE.value,
                "diagnostic_reasons": ["Even minimal diagnostics exceed max_bytes; no assessment is emitted."]}
    return result


def canonical_kohaku_evidence(record: Mapping[str, Any], corpus: Any) -> tuple[KohakuEvidence, ...]:
    """Convert actual canonical Kohaku snippets to source-hash-bound packets.

    The caller supplies the native record after Kohaku hierarchy expansion. This
    conversion preserves unique node IDs even where two nodes have identical
    text, unlike the legacy proof-packet deduplicator. It does not add retrieval.
    """
    raw_evidence = record.get("evidence")
    if not isinstance(raw_evidence, list):
        raise EvidenceExtractionError("Canonical Kohaku record has no evidence list.")
    by_node: dict[str, KohakuEvidence] = {}
    for rank, item in enumerate(raw_evidence, 1):
        if not isinstance(item, Mapping):
            raise EvidenceExtractionError("Canonical Kohaku evidence contains a malformed snippet.")
        doc_id, node_id, text = item.get("doc_id"), item.get("node_id"), item.get("text")
        metadata = item.get("metadata")
        page = item.get("page")
        if not isinstance(metadata, Mapping) or not isinstance(doc_id, str) or not isinstance(node_id, str) or not isinstance(text, str):
            raise EvidenceExtractionError("Canonical Kohaku evidence lacks document/node/text metadata.")
        if metadata.get("document_id") != doc_id:
            raise SourceAnchorInvalidError("Kohaku document ID differs between snippet and node metadata.")
        document = corpus.documents.get(doc_id)
        if not isinstance(document, Mapping) or not isinstance(document.get("source_sha256"), str):
            raise SourceAnchorInvalidError(f"Canonical source document {doc_id} has no verified corpus SHA-256.")
        source_hash = document["source_sha256"]
        if metadata.get("source_sha256") not in (None, source_hash):
            raise SourceAnchorInvalidError(f"Kohaku source SHA-256 differs for {doc_id}.")
        if type(page) is not int or (metadata.get("page") is not None and metadata.get("page") != page):
            raise SourceAnchorInvalidError(f"Kohaku page identity is invalid for node {node_id}.")
        try:
            hierarchy = SourceHierarchy.from_metadata(metadata)
        except ContractError as exc:
            raise SourceAnchorInvalidError(str(exc)) from exc
        if hierarchy.document_id not in (None, doc_id):
            raise SourceAnchorInvalidError(f"Kohaku hierarchy document differs for node {node_id}.")
        source_kind = metadata.get("source_kind", "native_kohaku_context")
        if not isinstance(source_kind, str) or not source_kind:
            raise SourceAnchorInvalidError(f"Kohaku source kind is invalid for node {node_id}.")
        caption = metadata.get("caption", "")
        if not isinstance(caption, str):
            raise SourceAnchorInvalidError(f"Kohaku caption metadata is invalid for node {node_id}.")
        raw_table = metadata.get("table")
        if raw_table is not None and not isinstance(raw_table, dict):
            raise SourceAnchorInvalidError(f"Kohaku table metadata is invalid for node {node_id}.")
        packet = EvidencePacket("kohaku:" + node_id, doc_id, node_id, page, source_hash,
            text, [SourceSpan(0, len(text), text)],
            [value for value in (hierarchy.section_id, hierarchy.paragraph_id) if value],
            caption=caption, source_kind=source_kind, table=raw_table, slots=[],
            fidelity=["native_kohaku_text", "source_sha256_bound_to_loaded_corpus", "exact_packet_text_offsets"])
        wrapper = KohakuEvidence(packet, hierarchy, rank, True,
                                 str(metadata.get("attachment_type", "native_kohaku_context")))
        previous = by_node.get(packet.id)
        if previous is not None:
            old = previous.packet
            if (old.doc_id, old.source_sha256, old.text, old.page) != (packet.doc_id, packet.source_sha256, packet.text, packet.page):
                raise SourceAnchorInvalidError(f"Repeated Kohaku node ID {node_id} has conflicting content.")
            if previous.hierarchy != wrapper.hierarchy:
                raise SourceAnchorInvalidError(f"Repeated Kohaku node ID {node_id} has conflicting hierarchy metadata.")
            # Same node/context repeated by expansion is a duplicate. Preserve the
            # first rank/metadata; distinct node IDs are never deduplicated by text.
            continue
        by_node[packet.id] = wrapper
    return tuple(by_node.values())

