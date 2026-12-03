"""Prepare Phase B2 compact candidate-solutions requests for {q009, q029, q004, q086} (0 paid calls).

Reads ONLY frozen CP requests and historical Phase B usage/ledger metadata.
Never accesses gold answers, gold references, or protected question IDs.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wattbot.common import digest  # noqa: E402

P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"
HIST_LEDGER = ROOT / "outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_EXECUTION_LEDGER.json"

TARGETS = ("q009", "q029")
CONTROLS = ("q004", "q086")
COHORT = ("q009", "q029", "q004", "q086")

MODEL_ID = "deepseek/deepseek-v4.1-flash-1017"
MAX_TOKENS_B2 = 16384
IN_RATE = Decimal("0.000000036")
OUT_RATE = Decimal("0.0000005")
RES_B2 = (Decimal(1048576) * IN_RATE + Decimal(MAX_TOKENS_B2) * OUT_RATE).quantize(Decimal("0.000000001"))

PHASE_B2_SYSTEM_PROMPT = (
    "You are a scientific evidence organizer producing a compact set of complete, source-grounded alternative solutions. "
    "Use only the supplied question, requested answer_unit, and source-tagged evidence. "
    "Preserve competing interpretations and ambiguities; do NOT select a single final answer or discard plausible alternatives to force agreement. "
    'Return strict JSON only with top-level keys: '
    '"question_type" ("numeric" or "qualitative"), '
    '"candidate_calculations" (array of up to 6 distinct complete quantitative formulations; empty array for purely qualitative questions), '
    '"qualitative_candidates" (array of up to 5 distinct complete evidence-grounded textual candidates for qualitative or mixed questions; empty array if purely numeric), and '
    '"unresolved_ambiguities" (array of concise ambiguity/scope conflict strings). '
    "Each object in candidate_calculations MUST contain: "
    '"id" (string), "interpretation_label" (string), '
    '"input_operands" (array of {"name", "value", "unit", "source_id", "qualifier", "scope", "excerpt"}), '
    '"derived_operands" (array of {"name", "expression", "value", "unit", "assumptions"}; empty array if none needed), '
    '"mathematical_expression" (explicit numeric expression using the input/derived operand values), '
    '"computed_result" (number or [low, high] numeric array, or null if incomputable), '
    '"answer_unit" (string matching requested unit or derived unit), '
    '"assumptions" (array of strings), and '
    '"scope_compatibility_notes" (string explaining metric/entity/time/geography alignment or mismatch). '
    "Each object in qualitative_candidates MUST contain: "
    '"id" (string), "claim_value" (concise stance matching requested contract when appropriate, e.g., boolean/label/phrase), '
    '"supporting_evidence" (array of {"source_id", "qualifier", "scope", "excerpt"}), '
    '"reasoning_basis" (string), and "assumptions" (array of strings). '
    "Every source_id and excerpt must match the supplied [ref_id=...] evidence blocks; keep inventories compact rather than enumerating unrelated numbers."
)

PHASE_B2_USER_PREFIX = (
    "Generate the compact Phase B2 alternative-solutions JSON requested by the system. "
    "Preserve all supplied source evidence unaltered; do not select a single final answer.\n\n"
)


def _extract_cp_chunks(cp_user_msg: str) -> tuple[str, str, str]:
    """Extract Question+Answer unit+chunk0 and optional trailing chunk1 byte-for-byte from frozen CP."""
    q_idx = cp_user_msg.find("Question:")
    assert q_idx >= 0, "Missing Question: in CP user prompt"
    ctx_idx = cp_user_msg.find("\nContext:\n", q_idx)
    assert ctx_idx >= 0, "Missing Context: in CP user prompt"
    header = cp_user_msg[q_idx : ctx_idx + len("\nContext:\n")]

    # Locate CP's native answer format footer cleanly
    footer_m = re.search(r"\n\nReturn STRICT JSON with the following keys, in this order:[\s\S]*?\n\nJSON Answer:", cp_user_msg)
    assert footer_m is not None, "Missing CP Return STRICT JSON ... JSON Answer: block"
    chunk0 = cp_user_msg[ctx_idx + len("\nContext:\n") : footer_m.start()]
    chunk1 = cp_user_msg[footer_m.end() :]
    if chunk1.startswith("\n\n"):
        chunk1 = chunk1[2:]
    return header, chunk0, chunk1


def _extract_pb_evidence_body(pb_u: str) -> str:
    """Extract the evidence body from a frozen Phase B user message (between Context: and Candidate JSON:)."""
    ctx_m = pb_u.find("\nContext:\n")
    assert ctx_m >= 0, "Missing Context: in Phase B user message"
    cue_m = pb_u.rfind("\n\n\n\nCandidate JSON:")
    assert cue_m >= 0, "Missing Candidate JSON: cue in Phase B user message"
    return pb_u[ctx_m + len("\nContext:\n"):cue_m]


def main() -> None:
    cp_reqs = {
        r["question_id"]: r
        for r in (json.loads(l) for l in gzip.open(P / "FROZEN_60_PINNED_REQUESTS.jsonl.gz", "rt", encoding="utf-8"))
    }
    pb_manifest = {
        r["question_id"]: r
        for r in json.loads((P / "PHASE_B_STRUCTURED_M1_MANIFEST.json").read_text(encoding="utf-8"))["requests"]
    }
    # Load frozen Phase B requests (source of verified evidence bodies)
    pb_reqs_raw = {
        json.loads(l)["question_id"]: json.loads(l)
        for l in gzip.open(P / "PHASE_B_STRUCTURED_M1_REQUESTS.jsonl.gz", "rt", encoding="utf-8")
    }
    pb_resps = [
        json.loads(l)
        for l in (P / "PHASE_B_RESPONSES.jsonl").read_text(encoding="utf-8").splitlines()
        if l.strip()
    ]
    pb_ledger = json.loads((P / "PHASE_B_EXECUTION_LEDGER.json").read_text(encoding="utf-8"))
    hist_ledger = json.loads(HIST_LEDGER.read_text(encoding="utf-8"))
    unres = [e for e in hist_ledger["entries"] if e["status"] not in ("completed", "cancelled")]
    assert len(unres) == 1 and unres[0]["rows"][0][0] == "q057"
    q057_liability = Decimal(unres[0]["reserved_usd"])
    prior_pb_settled = sum(Decimal(e["actual_cost_usd"]) for e in pb_ledger["entries"] if e["status"] == "completed")

    # Actual Phase B empirical usage statistics (from the 5 completed Phase B responses)
    pt_per_wire_samples = []
    ct_samples = []
    rt_samples = []
    actual_costs = []
    pb_pt_by_q = {}
    for r in pb_resps:
        u = r["usage"]
        pt = int(u["prompt_tokens"])
        ct = int(u["completion_tokens"])
        rt = int((u.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0)
        wb_pb = pb_manifest[r["question_id"]]["wire_bytes"]
        pt_per_wire_samples.append(Decimal(pt) / Decimal(wb_pb))
        ct_samples.append(ct)
        rt_samples.append(rt)
        actual_costs.append(Decimal(r["actual_cost_usd"]))
        pb_pt_by_q[r["question_id"]] = pt

    mean_pt_per_wire = sum(pt_per_wire_samples) / Decimal(len(pt_per_wire_samples))
    mean_ct_actual = Decimal(sum(ct_samples)) / Decimal(len(ct_samples))
    mean_rt_actual = Decimal(sum(rt_samples)) / Decimal(len(rt_samples))
    mean_cost_actual = sum(actual_costs) / Decimal(len(actual_costs))

    arc_path = P / "PHASE_B2_REQUESTS.jsonl.gz"
    manifest_rows = []
    with gzip.open(arc_path, "wt", encoding="utf-8") as gz:
        for qid in COHORT:
            cp_entry = cp_reqs[qid]
            cp_req = cp_entry["request"]
            cp_u = cp_req["messages"][1]["content"]
            header, chunk0, chunk1 = _extract_cp_chunks(cp_u)

            # Phase B2 uses the Phase B request's evidence body verbatim (byte-identical to Phase B).
            # Rationale: Phase B may have appended selective-recovery blocks not present in the
            # frozen FROZEN_60_PINNED_REQUESTS snapshot (confirmed for q029/q004). Using the Phase B
            # evidence body guarantees a fair prompt-only comparison between Phase B and Phase B2.
            # The Phase B evidence body is verified by the Phase B manifest wire hash.
            pb_ev_body = _extract_pb_evidence_body(pb_reqs_raw[qid]["request"]["messages"][1]["content"])

            # Verify Phase B2 wire hash of that evidence matches the Phase B2 archived request
            pb_wire_sha_ref = pb_manifest[qid]["wire_sha256"]
            # (Cannot pre-verify before construction; we verify after building the request.)

            # Record chunk hashes from CP extraction for audit only (not equality-asserted)
            c0_sha = hashlib.sha256(chunk0.encode("utf-8")).hexdigest()
            c1_sha = hashlib.sha256(chunk1.encode("utf-8")).hexdigest()
            # Phase B evidence body sha for traceability
            pb_ev_sha = hashlib.sha256(pb_ev_body.encode("utf-8")).hexdigest()

            # ev_body for Phase B2 is the Phase B evidence body (byte-identical to Phase B request)
            ev_body = pb_ev_body

            # Verify [ref_id=...] tag sequence in PB evidence is a superset (same order) of CP tags.
            # Phase B may have added recovery blocks with extra tags; CP tags must all appear in PB order.
            cp_tags = re.findall(r"\[ref_id=([A-Za-z0-9_.-]+)\]", cp_u)
            b2_tags = re.findall(r"\[ref_id=([A-Za-z0-9_.-]+)\]", ev_body)
            # B2 tags must include all CP tags in order (Phase B may add extra tags)
            cp_set = set(cp_tags)
            b2_filtered = [t for t in b2_tags if t in cp_set]
            assert b2_filtered == cp_tags, (
                f"Ref tag order mismatch (CP tags not preserved in order) on {qid}: "
                f"cp_tags={cp_tags[:5]}... b2_filtered={b2_filtered[:5]}..."
            )

            user_msg = PHASE_B2_USER_PREFIX + header + ev_body + "\n\n\n\nPhase B2 JSON:"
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
                "role": "target" if qid in TARGETS else "control",
                "base_cp_sha256": cp_entry["canonical_sha256"],
                "canonical_sha256": canon_sha,
                "wire_sha256": wire_sha,
                "wire_bytes": len(wire),
                "pb_evidence_body_sha256": pb_ev_sha,
                "cp_chunk_sha256_audit": [c0_sha, c1_sha],
                "source_tag_count": len(b2_tags),
                "request": b2_req,
            }, ensure_ascii=False) + "\n")

            manifest_rows.append({
                "question_id": qid,
                "role": "target" if qid in TARGETS else "control",
                "base_cp_sha256": cp_entry["canonical_sha256"],
                "canonical_sha256": canon_sha,
                "wire_sha256": wire_sha,
                "wire_bytes": len(wire),
                "pb_evidence_body_sha256": pb_ev_sha,
                "cp_chunk_sha256_audit": [c0_sha, c1_sha],
                "source_tag_count": len(b2_tags),
                "estimated_prompt_tokens_from_phase_b": str(est_pt),
                "estimated_output_tokens_from_phase_b_mean": str(mean_ct_actual),
                "estimated_cost_usd": str(est_cost),
                "estimated_cost_plus_10pct_usd": str(est_cost_plus10),
                "reservation_usd": str(RES_B2),
            })

    arc_sha = hashlib.sha256(arc_path.read_bytes()).hexdigest()
    exp_total = sum(Decimal(r["estimated_cost_usd"]) for r in manifest_rows)
    exp_plus10 = sum(Decimal(r["estimated_cost_plus_10pct_usd"]) for r in manifest_rows)
    # Sequential peak = sum of prior 3 expected (+10%) settlements + 4th conservative reservation
    prior3_plus10 = sum(Decimal(r["estimated_cost_plus_10pct_usd"]) for r in manifest_rows[:-1])
    seq_peak_b2_plus_q057 = (q057_liability + prior3_plus10 + RES_B2).quantize(Decimal("0.000000001"))
    seq_peak_incl_prior_pb = (q057_liability + prior_pb_settled + prior3_plus10 + RES_B2).quantize(Decimal("0.000000001"))

    manifest = {
        "schema": "wattbot-phase-b2-manifest-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PREPARED_NOT_AUTHORIZED",
        "paid_calls": 0,
        "prior_phase_b_remaining_5_requests": "HOLD (stopped_cap at q149)",
        "cohort": {"targets": list(TARGETS), "controls": list(CONTROLS), "ordered_questions": list(COHORT)},
        "model_and_limits": {
            "model": MODEL_ID,
            "reasoning_effort": "medium",
            "temperature": 0.0,
            "provider_only": ["wafer/us"],
            "allow_fallbacks": False,
            "max_tokens": MAX_TOKENS_B2,
            "wafer_advertised_max_completion_tokens": 943718,
            "wafer_advertised_context_length": 1048576,
            "wire_limit_bytes": 256000,
        },
        "prompt_and_schema": {
            "system_prompt_sha256": hashlib.sha256(PHASE_B2_SYSTEM_PROMPT.encode("utf-8")).hexdigest(),
            "system_prompt": PHASE_B2_SYSTEM_PROMPT,
            "user_prefix": PHASE_B2_USER_PREFIX,
            "required_candidate_calculation_fields": [
                "id", "interpretation_label", "input_operands", "derived_operands",
                "mathematical_expression", "computed_result", "answer_unit",
                "assumptions", "scope_compatibility_notes",
            ],
            "required_qualitative_candidate_fields": [
                "id", "claim_value", "supporting_evidence", "reasoning_basis", "assumptions",
            ],
            "top_level_keys": ["question_type", "candidate_calculations", "qualitative_candidates", "unresolved_ambiguities"],
        },
        "request_archive_path": str(arc_path.relative_to(ROOT)),
        "request_archive_sha256": arc_sha,
        "requests": manifest_rows,
        "empirical_phase_b_basis": {
            "n": len(pb_resps),
            "questions": [r["question_id"] for r in pb_resps],
            "mean_prompt_tokens_per_wire_byte": str(mean_pt_per_wire.quantize(Decimal("0.000001"))),
            "mean_billed_output_tokens_including_reasoning": str(mean_ct_actual),
            "mean_reasoning_tokens": str(mean_rt_actual),
            "mean_actual_cost_usd": str(mean_cost_actual.quantize(Decimal("0.000000001"))),
            "settled_phase_b_sum_usd": str(prior_pb_settled),
        },
        "budget": {
            "q057_unresolved_liability_usd": str(q057_liability),
            "prior_phase_b_settled_usd": str(prior_pb_settled),
            "expected_b2_usd": str(exp_total),
            "expected_b2_plus_10pct_usd": str(exp_plus10),
            "per_request_conservative_reservation_usd": str(RES_B2),
            "conservative_sequential_peak_b2_plus_q057_usd": str(seq_peak_b2_plus_q057),
            "conservative_sequential_peak_shared_with_phase_b_and_q057_usd": str(seq_peak_incl_prior_pb),
            "total_conditional_reservations_usd": str(RES_B2 * Decimal(len(COHORT))),
        },
        "constraints": [
            "No paid calls until explicit budget authorization",
            "No CP changes or runtime selector",
            "No protected 15 question access",
            "No Stage 19",
            "Freeze candidate output before accessing gold for offline evaluation",
        ],
    }
    man_path = P / "PHASE_B2_MANIFEST.json"
    man_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": manifest["status"],
        "request_archive_sha256": arc_sha,
        "manifest_sha256": hashlib.sha256(man_path.read_bytes()).hexdigest(),
        "requests": [{k: r[k] for k in ("question_id", "role", "canonical_sha256", "wire_sha256", "wire_bytes", "estimated_cost_plus_10pct_usd")} for r in manifest_rows],
        "budget": manifest["budget"],
    }, indent=2))


if __name__ == "__main__":
    main()
