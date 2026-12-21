"""The serialized boundary from question to source-grounded submission."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any
import re


class ContractError(ValueError):
    """Invalid model/input schema. An execution error, never a scientific refusal."""


class EvidenceError(ValueError):
    def __init__(self, reason: str, message: str):
        if reason not in {"missing_evidence", "contradictory_evidence", "unsupported_inference",
                          "insufficient_source_fidelity"}:
            raise ValueError(reason)
        self.reason = reason
        super().__init__(message)


@dataclass(frozen=True)
class Question:
    id: str
    question: str
    answer_unit: str

    @classmethod
    def from_dict(cls, raw: dict) -> Question:
        if set(raw) != {"id", "question", "answer_unit"}:
            raise ContractError("Inference accepts only id, question, answer_unit")
        if any(not isinstance(v, str) or not v.strip() for v in raw.values()):
            raise ContractError("Question fields must be nonempty strings")
        if not re.fullmatch(r"[A-Za-z0-9_-]+", raw["id"]):
            raise ContractError("Unsafe question ID")
        return cls(**raw)


@dataclass(frozen=True)
class Slot:
    id: str
    query: str


@dataclass(frozen=True)
class QuestionPlan:
    question: str
    answer_unit: str
    answer_type: str
    slots: tuple[Slot, ...]
    entities: tuple[str, ...] = ()
    scope: tuple[str, ...] = ()
    relationship: str = "direct"


@dataclass
class RetrievedCandidates:
    rankings: dict[str, list[dict]]
    trace: dict = field(default_factory=dict)


@dataclass(frozen=True)
class SourceSpan:
    start: int
    end: int
    text: str


@dataclass
class EvidencePacket:
    id: str
    doc_id: str
    chunk_id: str
    page: int
    source_sha256: str
    text: str
    spans: list[SourceSpan]
    section_path: list[str] = field(default_factory=list)
    bboxes: list = field(default_factory=list)
    caption: str = ""
    modality: str = "text"
    slots: list[str] = field(default_factory=list)
    source_kind: str = "parsed_chunk"
    table: dict | None = None
    quantities: list[dict] = field(default_factory=list)
    qualifiers: list[str] = field(default_factory=list)
    image_path: str | None = None
    fidelity: list[str] = field(default_factory=list)


@dataclass
class AnswerProof:
    status: str
    reason: str
    facts: list[dict]
    expression: Any
    value: str | None
    claims: list[dict]
    citations: list[str]
    scope_checks: list[dict]
    explanation: str


@dataclass(frozen=True)
class SubmissionAnswer:
    id: str
    answer_value: str
    answer_unit: str
    ref_id: str
    explanation: str

    def __post_init__(self):
        import json
        if not all(isinstance(v, str) and v.strip() for v in asdict(self).values()):
            raise ContractError("Submission requires five nonempty string fields")
        if self.answer_value == "is_blank":
            if self.ref_id != "is_blank":
                raise ContractError("Refusal must blank citations")
        else:
            refs = json.loads(self.ref_id)
            if not isinstance(refs, list) or not refs or any(not isinstance(r,str) for r in refs):
                raise ContractError("Answer requires citation list")


def serialized(value):
    return asdict(value)
