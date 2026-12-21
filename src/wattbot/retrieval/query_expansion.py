"""Opt-in bounded retrieval hints from exact question and Step 1 requirements.

The native Kohaku planner always runs and its result is retained. Supplementary
queries are derived only from exact question text, exact-mention entities, and
required numerical operand requirements. This is retrieval navigation only; it
does not change semantic coverage or establish source support.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import re
from typing import Any

from wattbot.contracts import Question
from wattbot.evidence.question_requirements import QuestionRequirementContract


MAX_SUPPLEMENTARY_QUERIES = 2
MAX_TOTAL_QUERIES = 5
MAX_QUERY_CHARS = 500


def supplementary_requirement_queries(
    question: Question,
    requirements: QuestionRequirementContract,
    *,
    maximum: int = MAX_SUPPLEMENTARY_QUERIES,
) -> tuple[tuple[str, str], ...]:
    """Return (requirement id, query) pairs grounded in exact question wording."""
    if (not isinstance(question, Question) or
            not isinstance(requirements, QuestionRequirementContract) or
            requirements.question_sha256 != hashlib.sha256(
                (question.question + "\0" + question.answer_unit).encode()).hexdigest() or
            not 0 <= maximum <= MAX_SUPPLEMENTARY_QUERIES):
        return ()
    entities = {item.id: item for item in requirements.entities}
    question_folded = question.question.casefold()
    results: list[tuple[str, str]] = []
    seen: set[str] = set()

    # A comparison can require a source that binds both operands in one table
    # or passage. Per-operand hints alone may retrieve unrelated co-mentions.
    # This is query navigation only: alias-candidate mentions remain verbatim
    # and do not resolve identity or provide evidence support.
    numeric_by_id = {item.id: item for item in requirements.numerical_requirements
                    if item.required and item.role in {"operand", "comparison_member"}}
    linked_operands = []
    for operation in requirements.operations:
        if operation.operator in {"quotient", "ratio", "compare", "difference",
                                  "percentage_change"} and len(operation.operand_ids) >= 2:
            linked_operands.append(tuple(operation.operand_ids))
    numeric_ids = set(numeric_by_id)
    for comparison in requirements.comparisons:
        if comparison.left_requirement_id in numeric_ids and comparison.right_requirement_id in numeric_ids:
            linked_operands.append((comparison.left_requirement_id, comparison.right_requirement_id))
    for operand_ids in linked_operands:
        operands = [numeric_by_id[item] for item in operand_ids if item in numeric_by_id]
        if len(operands) < 2:
            continue
        selected_entities = [entities.get(item.about_entity_id) for item in operands]
        if any(entity is None or entity.identity_status not in {"exact_mention", "alias_candidate"} or
               not entity.mention.strip() or entity.mention.casefold() not in question_folded
               for entity in selected_entities):
            continue
        measures = list(dict.fromkeys(" ".join(item.measure.split()) for item in operands if item.measure.strip()))
        if not measures:
            continue
        parts = [entity.mention for entity in selected_entities]
        parts.extend(measures)
        measure_text = " ".join(measures).casefold()
        if "emission" in measure_text or "carbon" in measure_text or "ghg" in measure_text:
            # Generic terminology expansion only; no numeric values or source
            # identities are introduced.
            parts.extend(("GHG", "CO2e"))
        query = " ".join(parts)
        key = re.sub(r"\s+", " ", query).casefold()
        if query and len(query) <= MAX_QUERY_CHARS and key not in seen:
            requirement_key = "comparison:" + ":".join(item.id for item in operands)
            results.append((requirement_key, query))
            seen.add(key)
            if len(results) >= maximum:
                return tuple(results)

    for requirement in requirements.numerical_requirements:
        if not requirement.required or requirement.role not in {"operand", "comparison_member"}:
            continue
        entity = entities.get(requirement.about_entity_id)
        measure = " ".join(requirement.measure.split())
        if (entity is None or entity.identity_status != "exact_mention" or
                entity.mention.casefold() not in question_folded or not measure or
                measure.casefold() not in question_folded):
            continue
        parts = [entity.mention, measure]
        for scope in requirements.scopes:
            quote = " ".join(scope.question_quote.split())
            if (scope.required and quote and scope.entity_id in {None, entity.id} and
                    quote.casefold() in question_folded and quote.casefold() not in
                    " ".join(parts).casefold()):
                parts.append(quote)
        query = " ".join(dict.fromkeys(" ".join(parts).split()))
        key = re.sub(r"\s+", " ", query).casefold()
        if not query or len(query) > MAX_QUERY_CHARS or key in seen:
            continue
        seen.add(key)
        results.append((requirement.id, query))
        if len(results) >= maximum:
            break
    return tuple(results)


@dataclass
class RequirementAwareQueryPlanner:
    """Wrap the existing planner and add only bounded, exact-identity hints."""

    native_planner: Any
    question: Question
    requirements: QuestionRequirementContract
    max_supplementary: int = MAX_SUPPLEMENTARY_QUERIES

    def __post_init__(self):
        self.last_trace: dict[str, Any] = {}

    async def plan(self, query: str) -> list[str]:
        if query != self.question.question:
            return list(await self.native_planner.plan(query))
        native = list(await self.native_planner.plan(query))
        if any(not isinstance(item, str) or not item.strip() for item in native):
            raise ValueError("Native Kohaku planner returned an invalid query list")
        native = list(dict.fromkeys(item.strip() for item in native))
        original = self.question.question
        base = list(dict.fromkeys([original, *native]))
        supplements = supplementary_requirement_queries(self.question, self.requirements,
                                                         maximum=self.max_supplementary)
        final: list[str] = []
        seen: set[str] = set()
        trace = []
        supplementary_count = 0
        for item in base:
            key = re.sub(r"\s+", " ", item).casefold()
            if key not in seen:
                final.append(item)
                seen.add(key)
                trace.append({"query": item, "origin": "original_question" if item == original else "native_kohaku_planner"})
        for requirement_id, item in supplements:
            key = re.sub(r"\s+", " ", item).casefold()
            if key in seen or len(final) >= MAX_TOTAL_QUERIES:
                continue
            final.append(item)
            seen.add(key)
            supplementary_count += 1
            trace.append({"query": item, "origin": "step01_exact_requirement", "requirement_id": requirement_id})
        self.last_trace = {"enabled": True, "native_query_count": len(native),
            "supplementary_query_count": supplementary_count,
            "queries": trace, "max_total_queries": MAX_TOTAL_QUERIES,
            "provider_calls_added": 0}
        return final[:MAX_TOTAL_QUERIES]
