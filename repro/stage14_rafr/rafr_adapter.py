"""RAFR Relevance & Evidence Admission Gate and Bounded Recovery Adapter.

Preserves frozen V6 perception (native_integration_v6.py), A1-E0, and BD_C2_V
unchanged. Separates:
  1. Source authentication (PDF & render hash, receipt completeness/provenance)
  2. Question relevance (entity, metric, unit, condition, scope contradiction rejection)
  3. Structural binding & numerical provenance classification
  4. Evidence sufficiency (admits useful partial/full evidence; fails closed otherwise)
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping

from repro.stage14_gave.native_integration import enrich, figure_bytes
from repro.stage14_gave.native_integration_v6 import FORBIDDEN, SOURCE_KEYS, _valid_evidence
from repro.stage14_rafr.rafr_ranker import (
    DenseFigureScorer,
    QuestionRequirements,
    _MEASURE_FAMILIES,
    _INCOMPATIBLE_MEASURES,
    _YEAR_RE,
    _detect_measures,
    _entity_in_text,
    _norm_ws,
    _tokenize,
    extract_question_requirements,
    rank_rafr_candidates,
)
from wattbot.figure_evidence import canonical_unit
from wattbot.native_c2_challenger import request_bytes

NON_CHART_TYPES = frozenset({
    "photograph", "photo", "image", "logo", "illustration", "none", "unknown",
    "not a chart", "no chart", "unsupported", "n/a", "blank",
})

# Generic non-domain words that cannot alone establish visual relevance in Layer 2
_GENERIC_OVERLAP_TERMS = frozenset({
    "times", "true", "false", "claim", "popular", "puts", "pair", "short", "long",
    "supports", "rests", "ten", "one", "two", "three", "four", "five", "six", "seven",
    "eight", "nine", "high", "low", "higher", "lower", "more", "less", "same",
    "different", "other", "based", "using", "used", "value", "values", "number",
    "numbers", "figure", "figures", "estimate", "estimates", "result", "results",
    "data", "show", "shown", "shows", "compare", "compared", "comparison", "change",
    "changes", "per", "total", "average", "mean", "median", "model", "models",
})

# Generic acronyms/units that are too broad to count as a specific named entity for disjointness
_BROAD_ENTITY_TOKENS = frozenset({
    "ai", "ml", "llm", "llms", "gpu", "gpus", "cpu", "cpus", "tpu", "tpus",
    "wh", "kwh", "mwh", "gwh", "twh", "kw", "mw", "gw", "co2", "co2e", "co2eq",
    "wue", "pue", "us", "uk", "eu", "ai-generated", "data", "energy", "water",
})

# Numeric provenance classes required by Section 6
PROVENANCE_CLASSES = (
    "printed_value",
    "exact_textual",
    "calibrated_vector",
    "raster_measurement",
    "approximate_vlm_estimate",
)


def _sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _source_identity(candidate: Mapping[str, Any]) -> dict[str, Any]:
    return {k: candidate[k] for k in SOURCE_KEYS}


def verify_source_authentication(
    candidate: Mapping[str, Any],
    receipt: Mapping[str, Any],
    image_path: Path | str,
    *,
    root: Path,
    expected_config: Mapping[str, Any],
    dpi: int = 144,
    allow_region_tolerance: bool = False,
) -> dict[str, Any]:
    """Layer 1: Strict provenance & completeness verification (V6 fail-closed parity)."""
    checks: dict[str, Any] = {"passed": False, "reason": None}
    img_path = Path(image_path)
    if not img_path.is_file():
        checks["reason"] = f"missing_image:{img_path}"
        return checks
    raster = img_path.read_bytes()
    digest = _sha256(raster)

    # Verify image matches authenticated PDF region (either exact candidate region or receipt's authenticated source region on same doc/page/figure)
    render_target = dict(candidate)
    if allow_region_tolerance and isinstance(receipt.get("source"), Mapping):
        rsrc = receipt["source"]
        if (
            rsrc.get("document_id") == candidate.get("document_id")
            and int(rsrc.get("page", -1)) == int(candidate.get("page", -2))
            and rsrc.get("source_sha256") == candidate.get("source_sha256")
            and isinstance(rsrc.get("region"), list)
            and len(rsrc["region"]) == 4
        ):
            render_target["region"] = rsrc["region"]
            render_target["figure"] = rsrc.get("figure", candidate.get("figure"))

    try:
        expected_digest = _sha256(figure_bytes(render_target, root, dpi))
    except Exception as exc:
        checks["reason"] = f"pdf_render_auth_error:{exc}"
        return checks

    if digest != expected_digest:
        checks["reason"] = "image_does_not_match_authenticated_pdf_region"
        return checks
    if not isinstance(receipt, Mapping) or receipt.get("status") != "ok" or receipt.get("eos") is not True:
        checks["reason"] = "extraction_incomplete"
        return checks
    if receipt.get("image_sha256") != digest:
        checks["reason"] = "receipt_image_hash_mismatch"
        return checks
    expected_identity = _source_identity(render_target)
    if receipt.get("source") != expected_identity:
        checks["reason"] = "receipt_source_identity_mismatch"
        return checks
    if not isinstance(expected_config, Mapping) or not expected_config or receipt.get("extraction_config") != expected_config:
        checks["reason"] = "extraction_config_mismatch"
        return checks
    if receipt.get("model_revision") != expected_config.get("model_revision"):
        checks["reason"] = "model_revision_mismatch"
        return checks
    psha = receipt.get("prompt_sha256")
    if psha != expected_config.get("prompt_sha256") or not isinstance(psha, str) or len(psha) != 64:
        checks["reason"] = "prompt_digest_mismatch"
        return checks

    raw = receipt.get("output_text")
    if not isinstance(raw, str):
        checks["reason"] = "missing_generated_output"
        return checks
    raw_clean = raw.strip()
    if raw_clean.startswith("```"):
        lines = raw_clean.splitlines()
        if len(lines) < 3 or lines[-1].strip() != "```":
            checks["reason"] = "incomplete_fenced_output"
            return checks
        raw_clean = "\n".join(lines[1:-1]).strip()
    try:
        decoded = json.loads(raw_clean)
    except (ValueError, TypeError):
        checks["reason"] = "invalid_json_output"
        return checks
    if decoded != receipt.get("evidence_json"):
        checks["reason"] = "parsed_evidence_mismatch"
        return checks
    if not _valid_evidence(receipt.get("evidence_json")):
        checks["reason"] = "invalid_raw_evidence_schema"
        return checks
    evidence = receipt.get("reconciled_evidence")
    if evidence is None:
        evidence = receipt["evidence_json"]
    if not _valid_evidence(evidence):
        checks["reason"] = "invalid_reconciled_evidence_schema"
        return checks

    return {
        "passed": True,
        "reason": "authenticated",
        "image_sha256": digest,
        "authenticated_selected": render_target,
        "evidence": evidence,
    }


def classify_numeric_provenance(evidence: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Classify each observation's numeric provenance without gold-dependent rounding."""
    classified = []
    for obs in evidence.get("observations") or []:
        if not isinstance(obs, Mapping):
            continue
        src = str(obs.get("source") or "").casefold()
        method = str(obs.get("method") or obs.get("measurement_source") or "").casefold()
        has_uncertainty = obs.get("uncertainty") is not None or obs.get("error") is not None
        if "vector" in src or "vector" in method:
            pclass = "calibrated_vector"
        elif "ocr" in src or "printed" in src or "printed" in method or "label" in src:
            pclass = "printed_value"
        elif "text" in src or "caption" in src:
            pclass = "exact_textual"
        elif "geometry" in src or "axis" in src or "measured" in method or "line_measurement" in method:
            pclass = "raster_measurement"
        else:
            pclass = "approximate_vlm_estimate"
        classified.append({
            "series": obs.get("series"),
            "x": obs.get("x"),
            "value": obs.get("value"),
            "unit": obs.get("unit"),
            "provenance_class": pclass,
            "precision_preserved": True,
            "uncertainty_reported": has_uncertainty,
        })
    return classified


def _evidence_text(evidence: Mapping[str, Any]) -> str:
    parts = [str(evidence.get("chart_type") or "")]
    for obs in evidence.get("observations") or []:
        if isinstance(obs, Mapping):
            parts.extend(str(obs.get(k) or "") for k in ("series", "x", "value", "unit", "label", "panel"))
        else:
            parts.append(str(obs))
    for rel in evidence.get("relations") or []:
        parts.append(str(rel))
    return _norm_ws(" ".join(p for p in parts if p))


def _units_compatible(req_unit: str | None, obs_units: Iterable[str]) -> tuple[bool, list[str]]:
    """Check whether observed units explicitly contradict the requested answer unit."""
    if not req_unit:
        return True, []
    obs_canon = [canonical_unit(u) for u in obs_units if u and str(u).strip()]
    obs_canon = [u for u in obs_canon if u]
    if not obs_canon:
        # Missing unit metadata is NOT proof of irrelevance
        return True, []

    # Compatible unit equivalence groups (conservative: only flag clear dimensional contradictions)
    dim_groups = {
        "percent": {"percent", "%", "percentage", "percentage points", "pp"},
        "multiplier": {"multiplier", "x", "×", "times", "fold", "ratio", "percent"},
        "time": {"seconds", "milliseconds", "microseconds", "minutes", "hours", "days", "years"},
        "carbon": {"g co2eq", "g co2e", "grams of co2eq per 1,000 inferences", "kg co2eq", "t co2eq", "co2eq", "co2"},
        "wue": {"wue", "l/kwh", "liters/kwh", "litres/kwh", "l per kwh"},
        "water_vol": {"mgd", "mld", "gallons", "million gallons", "billion gallons", "liters", "litres"},
        "energy": {"wh", "kwh", "mwh", "gwh", "twh", "j", "kj", "mj"},
        "power": {"w", "kw", "mw", "gw", "watts", "watt"},
    }

    def _dim(u: str) -> str | None:
        ul = u.casefold()
        for dim, members in dim_groups.items():
            if ul in members or any(m in ul for m in members if len(m) >= 3):
                return dim
        return None

    req_dim = _dim(req_unit)
    if req_dim is None:
        return True, []
    obs_dims = {d for u in obs_canon if (d := _dim(u)) is not None}
    if not obs_dims:
        return True, []
    if req_dim in obs_dims:
        return True, []
    # Allow percent/multiplier/ratio to derive from raw quantities (e.g., throughput ratio from absolute bars)
    if req_dim == "multiplier":
        return True, []
    return False, [f"unit_dimension_contradiction:requested={req_unit}({req_dim}),observed={sorted(set(obs_canon))}({sorted(obs_dims)})"]


def evaluate_evidence_admission(
    candidate: Mapping[str, Any],
    evidence: Mapping[str, Any],
    requirements: QuestionRequirements,
) -> dict[str, Any]:
    """Layers 2, 3, 4: Question relevance, structural binding, and evidence sufficiency.

    Never relies on reranker score, Qwen confidence, or provenance hash as proof of
    correctness. Rejects explicit entity/metric/unit/condition/scope contradictions.
    Allows partial visual evidence when it contributes to a real unresolved requirement.
    """
    chart_type = _norm_ws(str(evidence.get("chart_type") or "")).casefold()
    ev_text = _evidence_text(evidence)
    ev_low = ev_text.casefold()
    cand_context = _norm_ws(f"{candidate.get('caption', '')} {candidate.get('section_title', '')}")
    combined_low = f"{cand_context} {ev_text}".casefold()

    # --- Layer 2: Question Relevance ---
    relevance_contradictions: list[str] = []
    if chart_type in NON_CHART_TYPES or any(bad in chart_type for bad in ("photograph", "no chart", "not a chart", "unsupported")):
        relevance_contradictions.append(f"non_chart_visual:{chart_type}")

    # Pure attribution/company-name question cannot be answered by a chart without matching entity cue
    if requirements.nonvisual_attribution:
        relevance_contradictions.append("nonvisual_attribution_question")

    # Candidate-level compatibility contradictions already detected
    cand_compat = candidate.get("compatibility") or {}
    for c in cand_compat.get("contradictions") or []:
        relevance_contradictions.append(f"candidate:{c}")

    # Receipt-level temporal scope check
    ev_years = set(_YEAR_RE.findall(ev_text))
    if requirements.years and ev_years and not (set(requirements.years) & ev_years):
        q_ints = [int(y) for y in requirements.years]
        e_ints = [int(y) for y in ev_years]
        in_span = len(e_ints) >= 2 and any(min(e_ints) <= qy <= max(e_ints) for qy in q_ints)
        if not in_span:
            relevance_contradictions.append(
                f"evidence_temporal_contradiction:question={list(requirements.years)},evidence={sorted(ev_years)}"
            )

    # Receipt-level unit dimension compatibility
    obs_units = [
        str(o.get("unit")) for o in (evidence.get("observations") or [])
        if isinstance(o, Mapping) and o.get("unit")
    ]
    unit_ok, unit_reasons = _units_compatible(requirements.canonical_unit, obs_units)
    if not unit_ok:
        relevance_contradictions.extend(unit_reasons)

    # Receipt-level measure contradiction
    ev_measures = _detect_measures(ev_text)
    if requirements.measures and ev_measures:
        if not (set(requirements.measures) & set(ev_measures)):
            for rm in requirements.measures:
                if _INCOMPATIBLE_MEASURES.get(rm, frozenset()) & set(ev_measures):
                    relevance_contradictions.append(
                        f"evidence_measure_contradiction:question={rm},evidence={ev_measures}"
                    )
                    break

    # Check if receipt itself reports explicit irrelevance / absence
    if re.search(r"(?i)\b(?:does not (?:show|contain|depict|include|mention)|no relevant chart|not shown in the chart)\b", ev_low):
        relevance_contradictions.append("evidence_self_reports_absence")

    # Grounding check: evidence OR figure caption must relate to question requirements
    q_dist = set(requirements.distinctive_terms) - _GENERIC_OVERLAP_TERMS
    ev_toks = set(_tokenize(combined_low))
    overlap = sorted(q_dist & ev_toks)
    ent_matched = [e for e in requirements.entities if _entity_in_text(e, combined_low)]
    meas_matched = [m for m in requirements.measures if any(p in combined_low for p in _MEASURE_FAMILIES[m])]
    year_matched = sorted(set(requirements.years) & ev_years) if (requirements.years and ev_years) else []
    # Also recognize physical units matching a requested measure family (e.g., kW/W -> power_draw, Wh -> energy_use)
    unit_measure_matched = False
    if requirements.measures and obs_units:
        units_str = " ".join(obs_units).casefold()
        if "power_draw" in requirements.measures and re.search(r"\b(?:w|kw|mw|gw|watts?)\b", units_str):
            unit_measure_matched = True
        elif "energy_use" in requirements.measures and re.search(r"\b(?:wh|kwh|mwh|gwh|j|kj|mj)\b", units_str):
            unit_measure_matched = True
        elif "wue" in requirements.measures and re.search(r"l/kwh|wue", units_str):
            unit_measure_matched = True

    # Entity-scope disjointness check: when the question names specific entities (e.g., GPT-4o)
    # and the chart observations explicitly enumerate named series/x-entities with ZERO entity match
    # and insufficient substantive term overlap, reject rather than admitting via bare unit overlap.
    specific_q_entities = [
        e for e in requirements.entities
        if e.casefold() not in _BROAD_ENTITY_TOKENS and len(e.strip()) >= 3
    ]
    obs_named_labels = [
        str(o.get("x") or o.get("series") or "").strip()
        for o in (evidence.get("observations") or [])
        if isinstance(o, Mapping)
        and re.search(r"[A-Za-z]{3,}", str(o.get("x") or o.get("series") or ""))
        and not re.fullmatch(r"(?i)(?:mean|median|total|average|all|other|value|series\s*\d*)", str(o.get("x") or o.get("series") or "").strip())
    ]
    if specific_q_entities and not ent_matched and obs_named_labels and len(overlap) < 2:
        relevance_contradictions.append(
            f"entity_scope_disjoint:question_entities={specific_q_entities[:4]},matched_entities=[]"
        )

    question_relevant = (
        not relevance_contradictions
        and (
            len(overlap) >= 1
            or len(ent_matched) >= 1
            or len(meas_matched) >= 1
            or len(year_matched) >= 1
            or (unit_measure_matched and (not specific_q_entities or len(overlap) >= 1))
        )
    )

    # --- Layer 3: Structural Binding & Numeric Provenance ---
    provenance_items = classify_numeric_provenance(evidence)
    conflicts = evidence.get("conflicts") or []
    structural_issues: list[str] = []
    # Check for obvious dual-unit inconsistency or unresolved binding conflicts reported by extractor
    for conf in conflicts:
        c_str = str(conf).casefold()
        if any(k in c_str for k in ("unit", "axis", "mismatch", "contradict", "ambiguous", "unreadable")):
            structural_issues.append(str(conf))

    # Flag observations with low confidence AND zero entity/x-label corroboration in caption/evidence
    obs_list = [o for o in (evidence.get("observations") or []) if isinstance(o, Mapping)]
    all_low_conf = bool(obs_list) and all(str(o.get("confidence", "")).casefold() == "low" for o in obs_list)
    if all_low_conf and not (ent_matched and cand_compat.get("entity_hits")):
        structural_issues.append("all_observations_low_confidence_without_entity_binding")

    structural_status = "conflict" if structural_issues else "bound_or_partial"

    # --- Layer 4: Evidence Sufficiency (allows partial contribution to a real requirement) ---
    has_obs = bool(obs_list)
    has_rels = bool(evidence.get("relations"))
    contributes_to_requirement = bool(
        question_relevant
        and structural_status != "conflict"
        and (has_obs or has_rels)
    )
    # Distinguish partial vs full support without claiming final-answer correctness
    if not contributes_to_requirement:
        sufficiency = "insufficient"
    elif requirements.answer_type == "numeric_scalar" and not has_obs:
        sufficiency = "partial_qualitative"
    elif len(requirements.sub_requirements) > 1:
        sufficiency = "partial_or_operand_contribution"
    else:
        sufficiency = "sufficient_for_requirement"

    admitted = bool(question_relevant and structural_status != "conflict" and contributes_to_requirement)
    return {
        "admitted": admitted,
        "question_relevance": {
            "passed": question_relevant,
            "contradictions": relevance_contradictions,
            "matched_entities": ent_matched,
            "matched_measures": meas_matched,
            "matched_terms": overlap[:12],
        },
        "structural_binding": {
            "status": structural_status,
            "issues": structural_issues,
            "chart_type": chart_type,
            "numeric_provenance": provenance_items,
            "precision_and_uncertainty_preserved": True,
        },
        "evidence_sufficiency": {
            "status": sufficiency,
            "observation_count": len(obs_list),
            "relation_count": len(evidence.get("relations") or []),
            "allows_partial_contribution": True,
        },
    }


def rafr_enrich_or_fallback(
    body: Mapping[str, Any],
    node_ids: Iterable[str],
    root: Path,
    inventory: Mapping[str, Any],
    receipt_provider: Callable[[Mapping[str, Any]], tuple[Mapping[str, Any], Path | str, Mapping[str, Any]] | None],
    *,
    answer_unit: str = "",
    max_candidates: int = 5,
    max_process: int = 3,
    dpi: int = 144,
    max_request_bytes: int = 256000,
    fts_db_path: Path | None = None,
    dense_scorer: DenseFigureScorer | None = None,
    allow_region_tolerance: bool = True,
    candidate_reranker: Callable[[Mapping[str, Any], list[dict[str, Any]]], tuple[list[dict[str, Any]], dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """Bounded RAFR retrieval, relevance/evidence admission, and fail-closed fallback.

    * Retrieves at most ``max_candidates`` (~5) requirement-compatible figures.
    * Processes at most ``max_process`` (2-3) promising figures via ``receipt_provider``.
    * Stops early on the first figure passing source auth + relevance + binding + sufficiency.
    * Falls back to an exact independent copy of ``body`` when no useful visual evidence is admitted.
    * Never calls a paid provider.
    """
    root = Path(root)
    retrieval = rank_rafr_candidates(
        body, node_ids, root, inventory,
        answer_unit=answer_unit, limit=max_candidates,
        fts_db_path=fts_db_path, dense_scorer=dense_scorer,
    )
    if not retrieval["triggered"]:
        return {
            "status": "fallback",
            "reason": f"visual_retrieval_not_triggered:{retrieval['visual_need']['need_level']}",
            "body": copy.deepcopy(dict(body)),
            "selected": None,
            "retrieval": retrieval,
            "attempts": [],
            "request_bytes": request_bytes(dict(body)),
            "dispatch_performed": False,
        }

    candidates = retrieval["candidates"]
    if not candidates:
        return {
            "status": "fallback",
            "reason": "no_requirement_compatible_figure_candidate",
            "body": copy.deepcopy(dict(body)),
            "selected": None,
            "retrieval": retrieval,
            "attempts": [],
            "request_bytes": request_bytes(dict(body)),
            "dispatch_performed": False,
        }

    if candidate_reranker is not None:
        candidates, rerank_meta = candidate_reranker(retrieval, list(candidates))
        retrieval = dict(retrieval)
        retrieval["candidates"] = candidates
        retrieval["vl_reranker_meta"] = rerank_meta

    req_dict = retrieval["requirements"]
    requirements = extract_question_requirements(req_dict["question"], req_dict["answer_unit"])
    attempts: list[dict[str, Any]] = []

    for cand in candidates[:max_process]:
        provided = receipt_provider(cand)
        if provided is None:
            attempts.append({
                "figure_id": cand["figure_id"],
                "decision": "skipped_no_receipt",
            })
            continue
        receipt, image_path, expected_config = provided

        # Layer 1: Source authentication
        auth = verify_source_authentication(
            cand, receipt, image_path,
            root=root, expected_config=expected_config,
            dpi=dpi, allow_region_tolerance=allow_region_tolerance,
        )
        if not auth["passed"]:
            attempts.append({
                "figure_id": cand["figure_id"],
                "decision": "rejected_source_authentication",
                "reason": auth["reason"],
            })
            continue

        # Layers 2, 3, 4: Relevance, structural binding, evidence sufficiency
        admission = evaluate_evidence_admission(cand, auth["evidence"], requirements)
        if not admission["admitted"]:
            attempts.append({
                "figure_id": cand["figure_id"],
                "decision": "rejected_admission",
                "admission": admission,
            })
            continue

        # Attach authenticated + admitted visual evidence using frozen native_integration.enrich
        selected = auth["authenticated_selected"]
        validation = {
            "status": "admitted_unverified_answer",
            "method": "rafr-v1-plus-structural-first-v6",
            "rafr_version": "rafr-v1",
            "candidate_count": len(candidates),
            "candidate_score": cand["score"],
            "receipt_prompt_sha256": receipt["prompt_sha256"],
            "model_revision": receipt["model_revision"],
            "image_sha256": auth["image_sha256"],
            "extraction_config": expected_config,
            "source_authentication": "passed",
            "question_relevance": admission["question_relevance"],
            "structural_binding": admission["structural_binding"],
            "evidence_sufficiency": admission["evidence_sufficiency"],
        }
        try:
            enriched_body = enrich(
                dict(body),
                selected,
                auth["evidence"],
                validation,
                image_path,
                "RAFR-v1 requirement-aware retrieval + Qwen V6 visual observations plus structural checks",
                root=root,
                dpi=dpi,
                max_request_bytes=max_request_bytes,
            )
        except (ValueError, KeyError, OSError) as exc:
            attempts.append({
                "figure_id": cand["figure_id"],
                "decision": "rejected_attachment",
                "reason": str(exc),
            })
            continue

        attempts.append({
            "figure_id": cand["figure_id"],
            "decision": "admitted",
            "admission": admission,
        })
        return {
            "status": "enriched",
            "reason": None,
            "body": enriched_body,
            "selected": selected,
            "candidate": cand,
            "retrieval": retrieval,
            "admission": admission,
            "attempts": attempts,
            "request_bytes": request_bytes(enriched_body),
            "dispatch_performed": False,
        }

    return {
        "status": "fallback",
        "reason": "no_candidate_passed_admission",
        "body": copy.deepcopy(dict(body)),
        "selected": None,
        "retrieval": retrieval,
        "attempts": attempts,
        "request_bytes": request_bytes(dict(body)),
        "dispatch_performed": False,
    }
