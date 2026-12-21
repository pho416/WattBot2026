"""Stage 18D — ECLL Module 4: Answer Certificate & Demand-Dependent Operand/Scope Binding.

Strictly observational in Stage 18D:
- Reuses ``wattbot.contracts.AnswerProof`` concepts, ``wattbot.grounding.operand_verification`` vocabulary,
  and Stage 18A ``parse_native_answer(..., deterministic_v2=True)``.
- Does NOT introduce new abstention gates, does NOT revive Answer Contract V2, and does NOT mutate
  native M1 answers.
"""
from __future__ import annotations

import re
from typing import Any, Mapping, Sequence

from wattbot.generation.native_answer import parse_native_answer
from repro.stage18d.citation_mapping import parse_ref_ids, validate_claim_citations
from repro.stage18d.numerical_executor import NumericOperand, decimal_precision_digits, execute_deterministic_operation

CERTIFICATE_SCHEMA = "wattbot-stage18d-answer-certificate-v1"
SCOPE_DIMS = ("time", "geography", "dataset", "stage", "condition")
NUM_EXTRACT_RE = re.compile(r"(?<![A-Za-z0-9])[+-]?\d+(?:,\d{3})*(?:\.\d+)?(?:[eE][+-]?\d+)?(?![A-Za-z0-9])")


def classify_answer_type(answer_value: str) -> str:
    s = (answer_value or "").strip()
    if not s or s.lower() in {"is_blank", "na", "n/a"}:
        return "abstention"
    if s.startswith("(") and s.endswith(")"):
        return "numeric_list"
    if s.startswith("[") and s.endswith("]"):
        return "numeric_range"
    if s in {"0", "1"}:
        return "boolean_or_binary"
    try:
        float(s.replace(",", ""))
        return "numeric_scalar"
    except ValueError:
        return "categorical"


def evaluate_demand_dependent_scope(
    manifest: Mapping[str, Any],
    observed_scope: Mapping[str, Any],
) -> dict[str, Any]:
    """Demand-dependent scope validation:
    - required & verified -> eligible_for_certification
    - required & unknown -> not_certified (observational; never forces abstention)
    - not_required / unknown_requirement -> does_not_block
    - conflicting -> conflict_preserved (prevents unsupported merging)
    """
    d0 = (manifest.get("demands") or [{}])[0]
    req_scope = d0.get("required_scope") or {}
    checks: dict[str, dict[str, Any]] = {}
    has_required_unverified = False
    has_conflict = False

    for dim in SCOPE_DIMS:
        req = req_scope.get(dim) or {"state": "unknown", "value": None}
        obs = observed_scope.get(dim) or {"state": "unknown", "value": None}
        req_state = req.get("state", "unknown")
        obs_state = obs.get("state", "unknown")
        if obs_state == "conflicting":
            status = "conflicting"
            has_conflict = True
        elif req_state == "explicit":
            req_vals = set(str(x).casefold() for x in (req["value"] if isinstance(req["value"], list) else [req["value"]]) if x is not None)
            obs_vals = set(str(x).casefold() for x in (obs["value"] if isinstance(obs["value"], list) else [obs["value"]]) if x is not None)
            if obs_state == "verified" and req_vals and (req_vals <= obs_vals):
                status = "required_and_verified"
            elif obs_vals and req_vals and not (req_vals & obs_vals):
                status = "conflicting"
                has_conflict = True
            else:
                status = "required_but_unknown"
                has_required_unverified = True
        elif req_state == "not_required":
            status = "not_required"
        else:
            status = "not_required_or_unspecified"
        checks[dim] = {
            "required_state": req_state,
            "required_value": req.get("value"),
            "observed_state": obs_state,
            "observed_value": obs.get("value"),
            "validation_status": status,
        }
    return {
        "dimensions": checks,
        "has_required_unverified": has_required_unverified,
        "has_conflict": has_conflict,
        "scope_blocks_certification": has_required_unverified or has_conflict,
    }


def build_answer_certificate(
    *,
    qid: str,
    question: str,
    answer_unit: str,
    raw_model_content: str,
    manifest: Mapping[str, Any],
    visible_ref_ids: Sequence[str],
    metadata_doc_ids: set[str] | None = None,
    ledger_entries: Sequence[Mapping[str, Any]] = (),
    observed_scope: Mapping[str, Any] | None = None,
    numeric_operation: tuple[str, Sequence[NumericOperand]] | None = None,
) -> dict[str, Any]:
    """Construct an observational Answer Certificate using Stage 18A deterministic_v2 serialization."""
    parsed = parse_native_answer(raw_model_content, question, answer_unit, deterministic_v2=True)
    ans_type = classify_answer_type(parsed["answer_value"])
    cited = parse_ref_ids(parsed["ref_id"])

    # Observational scope check against manifest
    obs_sc = dict(observed_scope or {})
    if "time" not in obs_sc:
        yrs = sorted(set(re.findall(r"\b(?:19|20)\d{2}\b", (parsed.get("explanation") or "") + " " + (parsed.get("answer") or ""))))
        obs_sc["time"] = {"state": "verified" if yrs else "unknown", "value": yrs or None}
    scope_eval = evaluate_demand_dependent_scope(manifest, obs_sc)

    # Operand bindings & deterministic numerical execution (only for numerical answers; never invented for qualitative)
    operand_bindings: list[dict[str, Any]] = []
    num_exec: dict[str, Any] | None = None
    if ans_type in {"numeric_scalar", "numeric_list", "numeric_range"}:
        if numeric_operation is not None:
            op_name, ops = numeric_operation
            operand_bindings = [o.to_dict() for o in ops]
            num_exec = execute_deterministic_operation(op_name, ops, output_unit=answer_unit)
        else:
            # Observational binding from the serialized scalar/list value itself
            raw_nums = NUM_EXTRACT_RE.findall(parsed["answer_value"])
            for i, rv in enumerate(raw_nums, 1):
                operand_bindings.append({
                    "operand_id": f"op{i}",
                    "raw_value": rv,
                    "normalized_value": rv.replace(",", ""),
                    "unit": answer_unit,
                    "source_ref": cited[0] if len(cited) == 1 else ("|".join(cited) if cited else "unattributed"),
                    "binding_status": "observational_from_prediction_only",
                    "source_precision_digits": decimal_precision_digits(rv),
                })

    citation_map = validate_claim_citations(
        prediction=parsed,
        visible_ref_ids=visible_ref_ids,
        metadata_doc_ids=metadata_doc_ids,
        ledger_entries=ledger_entries,
    )

    # Observational certification status (NEVER mutates answer or forces abstention!)
    if ans_type == "abstention":
        cert_status = "abstention_clean" if not citation_map["na_citation_bluff"] else "abstention_citation_bluff"
    elif scope_eval["has_conflict"]:
        cert_status = "not_certified_scope_conflict"
    elif not citation_map["deterministic_integrity_pass"]:
        cert_status = "not_certified_citation_integrity"
    elif scope_eval["has_required_unverified"]:
        cert_status = "not_certified_required_scope_unknown"
    elif num_exec is not None:
        cert_status = "certified_deterministic_numeric"
    else:
        cert_status = "grounded_observational_unverified_semantics"

    return {
        "schema": CERTIFICATE_SCHEMA,
        "question_id": qid,
        "mode": "observational_non_blocking",
        "answer_type": ans_type,
        "serialized_prediction": parsed,
        "raw_answer_value": parsed.get("raw_answer_value"),
        "serializer": "parse_native_answer(deterministic_v2=True) [Stage 18A]",
        "answer_contract_v2_enabled": False,
        "operand_bindings": operand_bindings,
        "numerical_execution": num_exec,
        "scope_validation": scope_eval,
        "claim_citation_mapping": citation_map,
        "certification_status": cert_status,
        "guarantees": {
            "introduces_abstention_gate": False,
            "mutates_native_answer": False,
            "revives_answer_contract_v2": False,
            "treats_citation_id_as_semantic_proof": False,
        },
    }
