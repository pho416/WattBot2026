"""Prepare Phase C: Cooperative Candidate Evaluation (0 paid calls, gold strictly offline).

Produces:
1. PHASE_C_CANDIDATE_POOL.json (blind common-schema pool + forward/reverse orderings for q009, q029, q004, q086)
2. PHASE_C_EVALUATOR_REQUESTS.jsonl.gz (8 frozen blind evaluator requests: 4 questions x 2 orderings)
3. PHASE_C_MANIFEST.json (protocol, frozen rubric + hash, override threshold, acceptance gates, cost estimates)
4. PHASE_B2_CONTROLS_5Q_REQUESTS.jsonl.gz + manifest section (prepared, NOT run, for q134, q149, q150, q156, q221)
"""
from __future__ import annotations

import gzip
import hashlib
import json
import random
import re
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import Score as sc  # noqa: E402
from repro.m1_scn.audit_phase_b2_offline import verify_general_equation  # noqa: E402
from repro.m1_scn.evaluate_phase_b2 import (  # noqa: E402
    _split_ref_blocks,
    parse_json_response,
    verify_excerpt_in_doc,
)
from repro.m1_scn.prepare_phase_b2 import (  # noqa: E402
    IN_RATE,
    MAX_TOKENS_B2,
    MODEL_ID,
    OUT_RATE,
    PHASE_B2_SYSTEM_PROMPT,
    PHASE_B2_USER_PREFIX,
    RES_B2,
    _extract_cp_chunks,
    _extract_pb_evidence_body,
)
from wattbot.submission.serialization import serialize_answer  # noqa: E402
from wattbot.common import digest  # noqa: E402

P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"
HIST_LEDGER = ROOT / "outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_EXECUTION_LEDGER.json"
STABILITY_PATH = P / "STABILITY_59_F1_RESULTS.json"

PILOT_COHORT = ("q009", "q029", "q004", "q086")
REMAINING_5Q_CONTROLS = ("q134", "q149", "q150", "q156", "q221")
EVAL_MAX_TOKENS = 4096
EVAL_RES_FULL_CTX = (Decimal(1048576) * IN_RATE + Decimal(EVAL_MAX_TOKENS) * OUT_RATE).quantize(Decimal("0.000000001"))

PHASE_C_EVALUATOR_SYSTEM_PROMPT = (
    "You are a blind comparative scientific evaluator. You will receive a question, requested answer_unit, "
    "source-tagged evidence ([ref_id=...]), and an anonymized list of candidate answers normalized to a common schema. "
    "Candidate order is randomized and origin is hidden; NEVER infer or reward popularity or vote frequency. "
    "Evaluate each candidate strictly on: "
    "(1) question alignment (exact metric, entity, time period, geography, and reported-versus-derived intent), "
    "(2) source support (whether cited [ref_id=...] blocks and excerpts actually support the values and claims), "
    "(3) statistical quantity and unit compatibility with the requested answer_unit, "
    "(4) scope, qualifiers, and explicit assumptions, and "
    "(5) arithmetic validity (for quantitative formulations). "
    "If no candidate clearly dominates on question alignment, scope compatibility, and source support, "
    'return decision "insufficient_basis_keep_native" with selected_candidate_id null. '
    "Return strict JSON only with keys: "
    '"decision" ("select_candidate" or "insufficient_basis_keep_native"), '
    '"selected_candidate_id" (string or null), '
    '"confidence" (number between 0.0 and 1.0), '
    '"comparison_rationale" (concise string comparing top candidates on alignment, scope, and source support), and '
    '"rejected_candidate_reasons" (object mapping each non-selected candidate_id to a concise rejection reason).'
)

FORBIDDEN_RUBRIC_TERMS = (
    "q009", "q029", "q004", "q086", "gpt-3", "gpt3", "household", "aws", "wue",
    "llama", "strubell", "patterson", "jegham", "li2025b", "shehabi", "amazon",
    "talukder", "luccioni", "wpf2026", "chen2025", "gao2025", "guidiburden",
)

COMMON_SCHEMA_KEYS = (
    "assumptions",
    "candidate_id",
    "cited_source_ids",
    "claim_or_formulation_summary",
    "deterministic_checks",
    "evidence_excerpts",
    "normalized_answer_unit",
    "normalized_answer_value",
    "reported_vs_derived_intent",
    "scope_and_qualifiers",
)

ORIGIN_LEAK_PATTERNS = (
    re.compile(r"\bnative\b", re.I),
    re.compile(r"\bphase[_\s-]?b2?\b", re.I),
    re.compile(r"\bvote[_\s-]?(?:count|freq)", re.I),
    re.compile(r"\bsample[_\s-]?\d+\b", re.I),
    re.compile(r"\bcalc_", re.I),
    re.compile(r"\bC\d+_", re.I),
    re.compile(r"\bq\d+_", re.I),
)


def assert_generic_rubric(rubric_text: str) -> None:
    low = rubric_text.lower()
    hits = [t for t in FORBIDDEN_RUBRIC_TERMS if t in low]
    assert not hits, f"Rubric contains forbidden question/doc-specific terms: {hits}"


def _parse_ref_list(raw_ref: Any) -> list[str]:
    if isinstance(raw_ref, list):
        return sorted({str(x).strip() for x in raw_ref if str(x).strip()})
    if isinstance(raw_ref, str):
        s = raw_ref.strip()
        if s.startswith("["):
            try:
                parsed = json.loads(s.replace("'", '"'))
                if isinstance(parsed, list):
                    return sorted({str(x).strip() for x in parsed if str(x).strip()})
            except Exception:
                pass
        if s and s != "is_blank":
            return [s]
    return []


def _extract_question_header(cp_user_msg: str) -> tuple[str, str]:
    info_m = re.search(r"Additional info \(JSON\):\s*(\{.*?\})", cp_user_msg)
    assert info_m is not None, "Could not extract Additional info (JSON) from CP user message"
    req_unit = str(json.loads(info_m.group(1)).get("answer_unit") or "is_blank").strip()
    q_m = re.search(r"Question:\s*(.*?)\n+Context:\n", cp_user_msg, re.S)
    assert q_m is not None, "Could not extract Question from CP user message"
    return q_m.group(1).strip(), req_unit


def _extract_b2_evidence_body(b2_user_msg: str) -> str:
    """Extract the evidence body from a frozen Phase B2 user message (between Context: and Phase B2 JSON:)."""
    ctx_m = b2_user_msg.find("\nContext:\n")
    assert ctx_m >= 0, "Missing Context: in Phase B2 user message"
    # Try Phase B2 cue first, then fall back to Candidate JSON: (Phase B cue)
    cue_m = b2_user_msg.rfind("\n\n\n\nPhase B2 JSON:")
    if cue_m < 0:
        cue_m = b2_user_msg.rfind("\n\n\n\nCandidate JSON:")
    assert cue_m >= 0, "Missing Phase B2 JSON: or Candidate JSON: cue in user message"
    return b2_user_msg[ctx_m + len("\nContext:\n"):cue_m]


def _normalize_value_with_serializer(question_text: str, requested_unit: str, raw_val: str, refs: list[str], excerpts: list[dict[str, str]]) -> str:
    q_ns = SimpleNamespace(question=question_text, answer_unit=requested_unit)
    res = serialize_answer(
        q_ns,
        {
            "answer_type": "boolean" if re.match(r"^\s*true\s+or\s+false\b", question_text, re.I) else "numeric",
            "submission": {
                "id": "norm",
                "answer_value": raw_val,
                "answer_unit": requested_unit,
                "ref_id": json.dumps(refs),
            },
            "facts": [{"original_quote": e.get("excerpt") or ""} for e in excerpts],
        },
    )
    return str(res["submission"]["answer_value"]).strip()


def _unit_compatible(cand_unit: str, req_unit: str) -> bool:
    if sc.canon_unit(cand_unit) == sc.canon_unit(req_unit):
        return True
    cu = cand_unit.strip().lower()
    ru = req_unit.strip().lower()
    if cu == "u.s. household-years" and ru == "household-years":
        return True
    if cu in ("times", "multiplier") and ru in ("times", "multiplier"):
        return True
    if cu in ("is_blank", "", "boolean") and ru in ("is_blank", ""):
        return True
    return False


def _build_common_candidate(
    *,
    norm_val: str,
    norm_unit: str,
    cited_refs: list[str],
    summary: str,
    excerpts: list[dict[str, str]],
    scope_and_qualifiers: str,
    assumptions: list[str],
    reported_vs_derived: str,
    arith_status: str,
    req_unit: str,
    by_doc: dict[str, str],
) -> dict[str, Any]:
    all_visible = bool(cited_refs) and all(ref in by_doc for ref in cited_refs)
    ex_checks = [verify_excerpt_in_doc(e.get("source_id"), e.get("excerpt"), by_doc) for e in excerpts]
    ex_grounded = bool(excerpts) and all(chk["pdf_norm_match"] for chk in ex_checks)
    return {
        "candidate_id": "UNASSIGNED",
        "normalized_answer_value": norm_val,
        "normalized_answer_unit": norm_unit,
        "cited_source_ids": sorted(set(cited_refs)),
        "claim_or_formulation_summary": summary,
        "evidence_excerpts": excerpts,
        "scope_and_qualifiers": scope_and_qualifiers,
        "assumptions": assumptions,
        "reported_vs_derived_intent": reported_vs_derived,
        "deterministic_checks": {
            "arithmetic_status": arith_status,
            "unit_compatible": _unit_compatible(norm_unit, req_unit),
            "all_cited_sources_visible": all_visible,
            "excerpts_grounded_in_evidence": ex_grounded,
        },
    }


def verify_origin_blindness(candidates: list[dict[str, Any]]) -> None:
    """Verify uniform schema keys and absence of origin-leaking tokens across all candidates."""
    expected_keys = tuple(sorted(COMMON_SCHEMA_KEYS))
    for c in candidates:
        assert tuple(sorted(c.keys())) == expected_keys, f"Schema mismatch: {sorted(c.keys())}"
        # Check serialized candidate text excluding evidence excerpts (which quote papers)
        scrubbed = dict(c)
        scrubbed.pop("evidence_excerpts", None)
        blob = json.dumps(scrubbed, ensure_ascii=False)
        for pat in ORIGIN_LEAK_PATTERNS:
            assert not pat.search(blob), f"Origin-leaking pattern {pat.pattern} found in {blob[:200]}"


def _candidate_content_hash(c: dict[str, Any]) -> str:
    payload = {k: v for k, v in c.items() if k != "candidate_id"}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def prepare_remaining_5q_b2(
    cp_reqs: dict[str, Any],
    pb_reqs_raw: dict[str, Any],
    pb_manifest: dict[str, Any],
    mean_pt_per_wire: Decimal,
    mean_ct_actual: Decimal,
) -> dict[str, Any]:
    """Prepare (do NOT run) Phase B2 requests for remaining 5 exposed CrossPaper numeric controls."""
    arc_path = P / "PHASE_B2_CONTROLS_5Q_REQUESTS.jsonl.gz"
    rows = []
    with gzip.open(arc_path, "wt", encoding="utf-8") as gz:
        for qid in REMAINING_5Q_CONTROLS:
            cp_entry = cp_reqs[qid]
            cp_req = cp_entry["request"]
            header, _, _ = _extract_cp_chunks(cp_req["messages"][1]["content"])
            pb_ev_body = _extract_pb_evidence_body(pb_reqs_raw[qid]["request"]["messages"][1]["content"])
            cp_tags = re.findall(r"\[ref_id=([A-Za-z0-9_.-]+)\]", cp_req["messages"][1]["content"])
            b2_tags = re.findall(r"\[ref_id=([A-Za-z0-9_.-]+)\]", pb_ev_body)
            cp_set = set(cp_tags)
            assert [t for t in b2_tags if t in cp_set] == cp_tags, f"Ref tag order mismatch on {qid}"

            user_msg = PHASE_B2_USER_PREFIX + header + pb_ev_body + "\n\n\n\nPhase B2 JSON:"
            b2_req = {
                "model": MODEL_ID,
                "max_tokens": MAX_TOKENS_B2,
                "stream": False,
                "usage": {"include": True},
                "temperature": 0.0,
                "reasoning": {"effort": "medium"},
                "provider": cp_req["provider"],
                "messages": [
                    {"role": "system", "content": PHASE_B2_SYSTEM_PROMPT},
                    {"role": "user", "content": user_msg},
                ],
            }
            wire = json.dumps(b2_req, ensure_ascii=False).encode("utf-8")
            assert len(wire) <= 256000, f"Wire limit exceeded on {qid}: {len(wire)}"
            canon_sha = digest(b2_req)
            wire_sha = hashlib.sha256(wire).hexdigest()
            est_pt = (Decimal(len(wire)) * mean_pt_per_wire).quantize(Decimal("0.01"))
            est_cost = (est_pt * IN_RATE + mean_ct_actual * OUT_RATE).quantize(Decimal("0.000000001"))
            est_cost_plus10 = (est_cost * Decimal("1.10")).quantize(Decimal("0.000000001"))

            gz.write(json.dumps({
                "question_id": qid,
                "role": "remaining_numeric_control",
                "base_cp_sha256": cp_entry["canonical_sha256"],
                "canonical_sha256": canon_sha,
                "wire_sha256": wire_sha,
                "wire_bytes": len(wire),
                "source_tag_count": len(b2_tags),
                "request": b2_req,
            }, ensure_ascii=False) + "\n")
            rows.append({
                "question_id": qid,
                "canonical_sha256": canon_sha,
                "wire_sha256": wire_sha,
                "wire_bytes": len(wire),
                "estimated_cost_usd": str(est_cost),
                "estimated_cost_plus_10pct_usd": str(est_cost_plus10),
                "reservation_usd": str(RES_B2),
            })

    arc_sha = hashlib.sha256(arc_path.read_bytes()).hexdigest()
    return {
        "status": "PREPARED_NOT_RUN",
        "questions": list(REMAINING_5Q_CONTROLS),
        "request_archive_path": str(arc_path.relative_to(ROOT)),
        "request_archive_sha256": arc_sha,
        "expected_cost_usd": str(sum(Decimal(r["estimated_cost_usd"]) for r in rows)),
        "expected_cost_plus_10pct_usd": str(sum(Decimal(r["estimated_cost_plus_10pct_usd"]) for r in rows)),
        "per_request_conservative_reservation_usd": str(RES_B2),
        "requests": rows,
    }


def main() -> None:
    assert_generic_rubric(PHASE_C_EVALUATOR_SYSTEM_PROMPT)

    cp_reqs = {r["question_id"]: r for r in (json.loads(l) for l in gzip.open(P / "FROZEN_60_PINNED_REQUESTS.jsonl.gz", "rt", encoding="utf-8"))}
    pb_reqs_raw = {r["question_id"]: r for r in (json.loads(l) for l in gzip.open(P / "PHASE_B_STRUCTURED_M1_REQUESTS.jsonl.gz", "rt", encoding="utf-8"))}
    pb_manifest = {r["question_id"]: r for r in json.loads((P / "PHASE_B_STRUCTURED_M1_MANIFEST.json").read_text(encoding="utf-8"))["requests"]}
    b2_resps = {json.loads(l)["question_id"]: json.loads(l) for l in (P / "PHASE_B2_RESPONSES.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
    b2_reqs = {r["question_id"]: r for r in (json.loads(l) for l in gzip.open(P / "PHASE_B2_REQUESTS.jsonl.gz", "rt", encoding="utf-8"))}
    stab = {q["question_id"]: q for q in json.loads(STABILITY_PATH.read_text(encoding="utf-8"))["questions"]}

    # Empirical token rates from Phase B + Phase B2
    pb_resps = [json.loads(l) for l in (P / "PHASE_B_RESPONSES.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    pt_per_wire_samples = [Decimal(int(r["usage"]["prompt_tokens"])) / Decimal(pb_manifest[r["question_id"]]["wire_bytes"]) for r in pb_resps]
    ct_samples = [int(r["usage"]["completion_tokens"]) for r in pb_resps]
    mean_pt_per_wire = sum(pt_per_wire_samples) / Decimal(len(pt_per_wire_samples))
    mean_ct_actual = Decimal(sum(ct_samples)) / Decimal(len(ct_samples))

    pool_out: dict[str, Any] = {}
    eval_arc_path = P / "PHASE_C_EVALUATOR_REQUESTS.jsonl.gz"
    eval_req_rows = []

    with gzip.open(eval_arc_path, "wt", encoding="utf-8") as gz:
        for qid in PILOT_COHORT:
            cp_u = cp_reqs[qid]["request"]["messages"][1]["content"]
            q_text, req_unit = _extract_question_header(cp_u)
            ev_body = _extract_b2_evidence_body(b2_reqs[qid]["request"]["messages"][1]["content"])
            by_doc = _split_ref_blocks(ev_body)

            # 1) Native ensemble + unique native sample candidates (no vote counts!)
            st = stab[qid]
            ens = st["ensemble"]
            seen_native_sigs: set[tuple[str, tuple[str, ...]]] = set()
            native_fallback_hash: str | None = None
            raw_candidates: list[dict[str, Any]] = []
            hidden_provenance: list[dict[str, Any]] = []

            # Order native candidates: ensemble first (to record fallback hash), then unique samples
            native_items = [{"parsed": {
                "answer_value": ens["answer"],
                "answer_unit": req_unit,
                "ref_id": ens["refs"],
                "explanation": st["samples"][0]["parsed"].get("explanation", ""),
                "supporting_materials": st["samples"][0]["parsed"].get("supporting_materials", ""),
            }, "is_ensemble": True}]
            for s in st["samples"]:
                native_items.append({"parsed": s["parsed"], "is_ensemble": False})

            for item in native_items:
                p = item["parsed"]
                refs = _parse_ref_list(p.get("ref_id"))
                raw_val = str(p.get("answer_value") or "").strip()
                sig = (raw_val, tuple(refs))
                if sig in seen_native_sigs:
                    continue
                seen_native_sigs.add(sig)
                supp_mat = str(p.get("supporting_materials") or "").strip()
                excerpts = [{"source_id": refs[0], "excerpt": supp_mat[:350]}] if (refs and supp_mat) else []
                norm_val = _normalize_value_with_serializer(q_text, req_unit, raw_val, refs, excerpts)
                cand = _build_common_candidate(
                    norm_val=norm_val,
                    norm_unit=str(p.get("answer_unit") or req_unit).strip(),
                    cited_refs=refs,
                    summary=str(p.get("explanation") or "").strip(),
                    excerpts=excerpts,
                    scope_and_qualifiers="Single-pass answer explanation; no separate qualifier breakdown.",
                    assumptions=[],
                    reported_vs_derived="Single-pass formulation from cited sources.",
                    arith_status="not_applicable" if re.match(r"^\s*true\s+or\s+false\b", q_text, re.I) else "not_applicable",
                    req_unit=req_unit,
                    by_doc=by_doc,
                )
                chash = _candidate_content_hash(cand)
                if item["is_ensemble"] and native_fallback_hash is None:
                    native_fallback_hash = chash
                raw_candidates.append(cand)
                hidden_provenance.append({"content_hash": chash, "origin": "native_ensemble" if item["is_ensemble"] else "native_sample"})

            # 2) Phase B2 candidates
            b2_obj, _ = parse_json_response(b2_resps[qid]["raw_content"])
            for c in b2_obj.get("candidate_calculations") or []:
                operands = c.get("input_operands") or []
                refs = sorted({str(op.get("source_id")).strip() for op in operands if op.get("source_id")})
                excerpts = [{"source_id": str(op.get("source_id")).strip(), "excerpt": str(op.get("excerpt") or "").strip()} for op in operands]
                comp_res = c.get("computed_result")
                raw_val = f"[{comp_res[0]},{comp_res[1]}]" if isinstance(comp_res, list) else str(comp_res)
                norm_val = _normalize_value_with_serializer(q_text, req_unit, raw_val, refs, excerpts)
                expr_chk = verify_general_equation(c.get("mathematical_expression"), comp_res)
                der_ok = all(verify_general_equation(d.get("expression"), d.get("value"), allow_known_unit_tokens=True)["arith_ok"] for d in (c.get("derived_operands") or []))
                arith_status = "valid" if (expr_chk["arith_ok"] and der_ok) else expr_chk["status"]
                qual_str = "; ".join(f"{op.get('name')}: {op.get('scope')} ({op.get('qualifier')})" for op in operands)
                cand = _build_common_candidate(
                    norm_val=norm_val,
                    norm_unit=str(c.get("answer_unit") or req_unit).strip(),
                    cited_refs=refs,
                    summary=f"{c.get('interpretation_label')}. Expression: {c.get('mathematical_expression')}",
                    excerpts=excerpts,
                    scope_and_qualifiers=f"{qual_str}. Scope notes: {c.get('scope_compatibility_notes')}",
                    assumptions=[str(a) for a in (c.get("assumptions") or [])],
                    reported_vs_derived=f"Derived from {len(operands)} source operands" + (f" and {len(c.get('derived_operands') or [])} intermediate derivations." if c.get("derived_operands") else "."),
                    arith_status=arith_status,
                    req_unit=req_unit,
                    by_doc=by_doc,
                )
                chash = _candidate_content_hash(cand)
                raw_candidates.append(cand)
                hidden_provenance.append({"content_hash": chash, "origin": "phase_b2_calc", "source_local_id": c.get("id")})

            for qc in b2_obj.get("qualitative_candidates") or []:
                supp = qc.get("supporting_evidence") or []
                refs = sorted({str(s.get("source_id")).strip() for s in supp if s.get("source_id")})
                excerpts = [{"source_id": str(s.get("source_id")).strip(), "excerpt": str(s.get("excerpt") or "").strip()} for s in supp]
                raw_val = str(qc.get("claim_value") or "").strip()
                norm_val = _normalize_value_with_serializer(q_text, req_unit, raw_val, refs, excerpts)
                qual_str = "; ".join(f"{s.get('source_id')}: {s.get('scope')} ({s.get('qualifier')})" for s in supp)
                cand = _build_common_candidate(
                    norm_val=norm_val,
                    norm_unit=req_unit,
                    cited_refs=refs,
                    summary=str(qc.get("reasoning_basis") or "").strip(),
                    excerpts=excerpts,
                    scope_and_qualifiers=qual_str,
                    assumptions=[str(a) for a in (qc.get("assumptions") or [])],
                    reported_vs_derived="Qualitative synthesis of cited evidence.",
                    arith_status="not_applicable",
                    req_unit=req_unit,
                    by_doc=by_doc,
                )
                chash = _candidate_content_hash(cand)
                raw_candidates.append(cand)
                hidden_provenance.append({"content_hash": chash, "origin": "phase_b2_qual", "source_local_id": qc.get("id")})

            verify_origin_blindness(raw_candidates)

            # 3) Randomize order and prepare both forward & reverse orderings
            indices = list(range(len(raw_candidates)))
            rng = random.Random(f"phase_c_20261128_{qid}")
            rng.shuffle(indices)
            forward_indices = indices
            reverse_indices = list(reversed(indices))

            orderings_meta = {}
            for ord_name, idx_seq in (("forward", forward_indices), ("reverse", reverse_indices)):
                blind_list = []
                id_to_hash = {}
                for pos, orig_idx in enumerate(idx_seq, start=1):
                    cid = f"cand_{pos}"
                    c_copy = dict(raw_candidates[orig_idx])
                    c_copy["candidate_id"] = cid
                    blind_list.append(c_copy)
                    id_to_hash[cid] = _candidate_content_hash(c_copy)
                verify_origin_blindness(blind_list)

                user_msg = (
                    f"Question: {q_text}\n"
                    f"Answer_unit: {req_unit}\n\n"
                    f"Candidate Pool (origin hidden, randomized order):\n"
                    f"{json.dumps(blind_list, indent=2, ensure_ascii=False)}\n\n"
                    f"Evidence Context:\n{ev_body}\n\n\n\nEvaluation JSON:"
                )
                eval_req = {
                    "model": MODEL_ID,
                    "max_tokens": EVAL_MAX_TOKENS,
                    "stream": False,
                    "usage": {"include": True},
                    "temperature": 0.0,
                    "reasoning": {"effort": "medium"},
                    "provider": b2_reqs[qid]["request"]["provider"],
                    "messages": [
                        {"role": "system", "content": PHASE_C_EVALUATOR_SYSTEM_PROMPT},
                        {"role": "user", "content": user_msg},
                    ],
                }
                wire = json.dumps(eval_req, ensure_ascii=False).encode("utf-8")
                assert len(wire) <= 256000, f"Evaluator wire limit exceeded on {qid} {ord_name}: {len(wire)}"
                canon_sha = digest(eval_req)
                wire_sha = hashlib.sha256(wire).hexdigest()

                # Estimate evaluator output tokens conservatively (2500 incl. reasoning)
                est_pt = (Decimal(len(wire)) * mean_pt_per_wire).quantize(Decimal("0.01"))
                est_ct = Decimal("2500")
                est_cost = (est_pt * IN_RATE + est_ct * OUT_RATE).quantize(Decimal("0.000000001"))
                est_plus10 = (est_cost * Decimal("1.10")).quantize(Decimal("0.000000001"))

                gz.write(json.dumps({
                    "question_id": qid,
                    "ordering": ord_name,
                    "canonical_sha256": canon_sha,
                    "wire_sha256": wire_sha,
                    "wire_bytes": len(wire),
                    "candidate_id_to_content_hash": id_to_hash,
                    "request": eval_req,
                }, ensure_ascii=False) + "\n")

                eval_req_rows.append({
                    "question_id": qid,
                    "ordering": ord_name,
                    "canonical_sha256": canon_sha,
                    "wire_sha256": wire_sha,
                    "wire_bytes": len(wire),
                    "estimated_prompt_tokens": str(est_pt),
                    "estimated_output_tokens": str(est_ct),
                    "estimated_cost_usd": str(est_cost),
                    "estimated_cost_plus_10pct_usd": str(est_plus10),
                    "conservative_reservation_usd": str(EVAL_RES_FULL_CTX),
                })
                orderings_meta[ord_name] = {"candidate_id_to_content_hash": id_to_hash, "candidates": blind_list}

            pool_out[qid] = {
                "question_text": q_text,
                "requested_answer_unit": req_unit,
                "native_fallback_content_hash": native_fallback_hash,
                "native_fallback_answer": ens["answer"],
                "native_fallback_refs": _parse_ref_list(ens["refs"]),
                "pool_size": len(raw_candidates),
                "hidden_provenance_offline_only": hidden_provenance,
                "orderings": orderings_meta,
            }

    pool_path = P / "PHASE_C_CANDIDATE_POOL.json"
    pool_path.write_text(json.dumps(pool_out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    eval_arc_sha = hashlib.sha256(eval_arc_path.read_bytes()).hexdigest()
    remaining_5q = prepare_remaining_5q_b2(cp_reqs, pb_reqs_raw, pb_manifest, mean_pt_per_wire, mean_ct_actual)

    # Shared budget accounting
    hist_ledger = json.loads(HIST_LEDGER.read_text(encoding="utf-8"))
    q057_liability = Decimal([e for e in hist_ledger["entries"] if e["status"] not in ("completed", "cancelled")][0]["reserved_usd"])
    pb_settled = sum(Decimal(e["actual_cost_usd"]) for e in json.loads((P / "PHASE_B_EXECUTION_LEDGER.json").read_text())["entries"] if e["status"] == "completed")
    b2_settled = sum(Decimal(e["actual_cost_usd"]) for e in json.loads((P / "PHASE_B2_EXECUTION_LEDGER.json").read_text())["entries"] if e["status"] == "completed")
    prior_committed = q057_liability + pb_settled + b2_settled

    eval_exp = sum(Decimal(r["estimated_cost_usd"]) for r in eval_req_rows)
    eval_exp_plus10 = sum(Decimal(r["estimated_cost_plus_10pct_usd"]) for r in eval_req_rows)
    # Plus 1 retry reservation (at conservative full-context reservation or +10% expected)
    eval_plus10_plus_1_retry_res = (eval_exp_plus10 + EVAL_RES_FULL_CTX).quantize(Decimal("0.000000001"))

    manifest = {
        "schema": "wattbot-phase-c-manifest-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PREPARED_NOT_AUTHORIZED",
        "paid_calls": 0,
        "study_classification": "exposed_feasibility_pilot_not_independent_validation",
        "cohort": {"targets": ["q009", "q029"], "controls": ["q004", "q086"]},
        "rubric": {
            "rubric_sha256": hashlib.sha256(PHASE_C_EVALUATOR_SYSTEM_PROMPT.encode("utf-8")).hexdigest(),
            "system_prompt": PHASE_C_EVALUATOR_SYSTEM_PROMPT,
            "disclosure": "Generic rubric designed after observing q009/q029 failures in exposed dev; zero question-specific or document-specific rules permitted.",
            "gold_offline_only": True,
            "vote_frequency_hidden": True,
            "origin_hidden": True,
        },
        "frozen_override_threshold": {
            "require_order_consistency_across_forward_and_reverse": True,
            "min_confidence_both_orderings": 0.75,
            "require_deterministic_all_cited_sources_visible": True,
            "require_deterministic_excerpts_grounded": True,
            "require_deterministic_unit_compatible": True,
            "allowed_deterministic_arithmetic_statuses": ["valid", "not_applicable"],
            "fallback_on_failure": "preserve_native_ensemble_answer",
        },
        "reporting_rules": {
            "selection_reported_as": "k/n_not_percentages",
            "separate_metrics": [
                "candidate_pool_correctness",
                "semantic_support",
                "selection_accuracy",
                "native_answer_preservation",
                "net_official_score_improvement",
            ],
            "precision_rounding_cases_separated_without_canonicalization": ["q004", "q052", "q183"],
        },
        "candidate_pool_path": str(pool_path.relative_to(ROOT)),
        "candidate_pool_sha256": hashlib.sha256(pool_path.read_bytes()).hexdigest(),
        "evaluator_archive_path": str(eval_arc_path.relative_to(ROOT)),
        "evaluator_archive_sha256": eval_arc_sha,
        "evaluator_requests": eval_req_rows,
        "remaining_5q_b2_prepared_not_run": remaining_5q,
        "budget": {
            "prior_committed_usd": str(prior_committed),
            "phase_c_8_eval_expected_usd": str(eval_exp),
            "phase_c_8_eval_plus_10pct_usd": str(eval_exp_plus10),
            "phase_c_per_request_conservative_reservation_usd": str(EVAL_RES_FULL_CTX),
            "phase_c_8_eval_plus_10pct_plus_1_retry_reservation_usd": str(eval_plus10_plus_1_retry_res),
            "projected_shared_total_with_8_eval_plus_1_retry_res_usd": str(prior_committed + eval_plus10_plus_1_retry_res),
        },
    }
    man_path = P / "PHASE_C_MANIFEST.json"
    man_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": manifest["status"],
        "rubric_sha256": manifest["rubric"]["rubric_sha256"],
        "pool_sha256": manifest["candidate_pool_sha256"],
        "evaluator_archive_sha256": eval_arc_sha,
        "pool_sizes": {q: pool_out[q]["pool_size"] for q in PILOT_COHORT},
        "budget": manifest["budget"],
        "remaining_5q_expected_plus10": remaining_5q["expected_cost_plus_10pct_usd"],
    }, indent=2))


if __name__ == "__main__":
    main()
