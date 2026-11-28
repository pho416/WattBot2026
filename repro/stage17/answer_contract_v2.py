"""Stage 17: Independently Configurable Answer-Contract V2 & Evidence-Binding Refinements.

Applies lightweight, generalizable, source-grounded prompt clauses strictly on top of the frozen
native request messages without altering the retrieved context, canonical candidate config, or
historical prompts. Every clause is independently toggleable so paired ablations isolate exact
effects. Zero question-specific rules, zero hard-coded ref_ids, zero universal integer rounding.
"""
from __future__ import annotations

import copy
from dataclasses import asdict, dataclass
from typing import Any

CONTRACT_V2_VERSION = "stage17_answer_contract_v2"
CONTRACT_MARKER = "Return STRICT JSON with the following keys, in this order:"


@dataclass(frozen=True)
class AnswerContractV2Config:
    enable_categorical_conciseness: bool = True
    enable_minimal_sufficient_citations: bool = True
    enable_source_operand_binding: bool = True
    enable_precision_cues: bool = True

    def is_active(self) -> bool:
        return any((
            self.enable_categorical_conciseness,
            self.enable_minimal_sufficient_citations,
            self.enable_source_operand_binding,
            self.enable_precision_cues,
        ))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def build_contract_v2_clauses(cfg: AnswerContractV2Config) -> list[str]:
    """Return ordered, generalizable answer-contract guidance lines for active toggles."""
    clauses: list[str] = []
    if cfg.enable_categorical_conciseness:
        clauses.append(
            "- Categorical conciseness: When answer_unit is \"is_blank\" and the answer is a non-boolean "
            "categorical phrase, emit ONLY the shortest canonical source-grounded noun phrase that directly "
            "answers the question; omit trailing explanatory clauses (e.g., \"required for ...\") and "
            "redundant head nouns (e.g., \"measurement\") when the core phrase alone answers the scope."
        )
    if cfg.enable_minimal_sufficient_citations:
        clauses.append(
            "- Minimal sufficient citations: In ref_id, list ONLY the minimal sufficient set of document IDs "
            "directly needed to supply the required operands or claim. If a single primary source fully "
            "supports the answer, cite ONLY that source rather than adding secondary papers that merely "
            "repeat or corroborate the same fact. When a question genuinely combines distinct operands or "
            "claims from multiple sources, cite every source that supplies a required operand or claim."
        )
    if cfg.enable_source_operand_binding:
        clauses.append(
            "- Source & operand binding: Match each operand to the exact study scope, measurement stage "
            "(e.g., on-site cooling vs off-site electricity generation; total execution vs layer breakdown), "
            "and figure/table caption requested by the question; when multiple papers report related figures, "
            "prefer the source whose scope and stage definitions align directly with the question."
        )
    if cfg.enable_precision_cues:
        clauses.append(
            "- Numerical precision: Preserve the precision justified by the source numbers and arithmetic; "
            "do not round exact ratios unless the question explicitly asks to round or estimate a coarse "
            "whole-unit count and the source itself gives an approximate figure."
        )
    return clauses


def apply_answer_contract_v2(
    body: dict[str, Any],
    cfg: AnswerContractV2Config = AnswerContractV2Config(),
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Inject active Answer Contract V2 clauses right before the JSON schema block.

    If no toggles are enabled, returns a byte-identical copy of ``body``.
    """
    out = copy.deepcopy(body)
    clauses = build_contract_v2_clauses(cfg)
    if not clauses:
        return out, {"version": CONTRACT_V2_VERSION, "applied": False, "active_clauses": 0, "config": cfg.to_dict()}

    block = "Additional Answer & Citation Reliability Rules:\n" + "\n".join(clauses) + "\n\n"
    user_msg = out["messages"][1]["content"]
    if CONTRACT_MARKER in user_msg:
        head, tail = user_msg.split(CONTRACT_MARKER, 1)
        out["messages"][1]["content"] = head + block + CONTRACT_MARKER + tail
    else:
        out["messages"][1]["content"] = user_msg.rstrip() + "\n\n" + block

    return out, {
        "version": CONTRACT_V2_VERSION,
        "applied": True,
        "active_clauses": len(clauses),
        "added_bytes": len(block.encode("utf-8")),
        "config": cfg.to_dict(),
    }
