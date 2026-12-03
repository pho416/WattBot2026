"""Prepare Compact P3 (12 requests) using Source Lineage, Evidence Ledger, and B2 bindings.

Zero paid calls. Keeps q009 16K requests frozen/unauthorized and Exact Adaptive E5 frozen.
Targets 1-3k input tokens where feasible without losing qualifiers, competing sources,
or contradictory evidence.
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

from repro.m1_scn.evaluate_phase_b2 import _split_ref_blocks, parse_json_response, verify_excerpt_in_doc  # noqa: E402
from repro.m1_scn.prepare_phase_b2 import IN_RATE, MODEL_ID, OUT_RATE  # noqa: E402
from repro.m1_scn.prepare_phase_c import EVAL_MAX_TOKENS, EVAL_RES_FULL_CTX  # noqa: E402
from repro.m1_scn.prepare_phase_d import PHASE_D_SYSTEM_PROMPT  # noqa: E402
from wattbot.common import digest  # noqa: E402

P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"
PILOT_ARC = P / "P3_EXPANDED_PILOT_12_REQUESTS.jsonl.gz"
PILOT_EVAL = P / "P3_PILOT_12_EVALUATION_RESULTS.json"
B2_RESPS_PATH = P / "PHASE_B2_RESPONSES.jsonl"
PHASE_A_PATH = P / "PHASE_A_CANDIDATES_FROZEN.json"
STABILITY_PATH = P / "STABILITY_59_F1_RESULTS.json"
Q009_16K_MAN = P / "P3_Q009_16K_MANIFEST.json"
E5_BACKBONE = P / "ADAPTIVE_E5_BACKBONE_FROZEN.json"

OUT_ARC = P / "P3_COMPACT_12_REQUESTS.jsonl.gz"
OUT_MAN = P / "P3_COMPACT_MANIFEST.json"

COHORT = ("q009", "q029", "q004", "q555", "q249", "q086")


def _extract_compact_evidence(
    qid: str,
    full_user_msg: str,
    b2_obj: dict[str, Any] | None,
    phase_a_case: dict[str, Any] | None,
    st_row: dict[str, Any],
) -> tuple[str, dict[str, Any]]:
    """Select authenticated relevant source excerpts preserving qualifiers & competing evidence."""
    ev_start = full_user_msg.find("Evidence Context:\n") + len("Evidence Context:\n")
    ev_end = full_user_msg.rfind("\n\n\n\nResolution JSON:")
    ev_body = full_user_msg[ev_start:ev_end]
    by_doc = _split_ref_blocks(ev_body)

    selected_snippets: list[tuple[str, str, str]] = []  # (source_id, origin_tag, text)
    seen_texts: set[tuple[str, str]] = set()

    def _add(sid: str, tag: str, txt: str) -> None:
        key = (sid, txt.strip()[:160])
        if key not in seen_texts and sid in by_doc:
            seen_texts.add(key)
            selected_snippets.append((sid, tag, txt.strip()))

    # 1. B2 source bindings (all competing operands/qualifiers/contradictory evidence)
    b2_excerpts_verified = 0
    b2_excerpts_total = 0
    if b2_obj is not None:
        for c in b2_obj.get("candidate_calculations") or []:
            for op in c.get("input_operands") or []:
                sid = str(op.get("source_id") or "").strip()
                ex = str(op.get("excerpt") or "").strip()
                if sid and ex:
                    b2_excerpts_total += 1
                    chk = verify_excerpt_in_doc(sid, ex, by_doc)
                    if chk["pdf_norm_match"]:
                        b2_excerpts_verified += 1
                    qual = f" [qualifier={op.get('qualifier')}; scope={op.get('scope')}]"
                    _add(sid, "b2_operand", ex + qual)
        for qc in b2_obj.get("qualitative_candidates") or []:
            for s in qc.get("supporting_evidence") or []:
                sid = str(s.get("source_id") or "").strip()
                ex = str(s.get("excerpt") or "").strip()
                if sid and ex:
                    b2_excerpts_total += 1
                    chk = verify_excerpt_in_doc(sid, ex, by_doc)
                    if chk["pdf_norm_match"]:
                        b2_excerpts_verified += 1
                    qual = f" [qualifier={s.get('qualifier')}; scope={s.get('scope')}]"
                    _add(sid, "b2_qual_evidence", ex + qual)

    # 2. Phase A lineage / source-binding reinforcement (unique doc snippets not yet covered)
    # Phase A candidates object is the full response dict; actual operands are under ["candidates"]["operands"]
    if phase_a_case is not None:
        pa_resp = phase_a_case.get("candidates") or {}
        pa_operands = pa_resp.get("operands") or [] if isinstance(pa_resp, dict) else []
        for op in pa_operands[:12]:
            sid = str(op.get("source_ref_id") or "").strip()
            ex = str(op.get("verbatim_quote") or op.get("excerpt") or op.get("text") or "").strip()
            if sid and ex and sid in by_doc:
                _add(sid, "phase_a_lineage", ex[:350])

    # 3. Saved E5 refs & supporting materials + top keyword-matched CP blocks for non-B2 controls
    e5_refs_raw = st_row["ensemble"]["refs"]
    e5_refs = (
        json.loads(e5_refs_raw.replace("'", '"'))
        if isinstance(e5_refs_raw, str) and e5_refs_raw.startswith("[")
        else ([e5_refs_raw] if isinstance(e5_refs_raw, str) else list(e5_refs_raw))
    )
    e5_refs = [str(r).strip() for r in e5_refs if str(r).strip()]

    # For questions without B2 (q555, q249) or any E5 ref not yet represented, pull authenticated relevant blocks from by_doc
    represented_sids = {sid for sid, _, _ in selected_snippets}
    q_line = full_user_msg.splitlines()[0]
    q_words = [w.lower() for w in re.findall(r"[A-Za-z0-9]{4,}", q_line)]

    for sid in e5_refs:
        if sid not in represented_sids and sid in by_doc:
            # Split doc text into --- chunks and pick top-3 keyword-matching chunks (up to ~1800 chars)
            chunks = [ch.strip() for ch in by_doc[sid].split("\n---\n") if ch.strip()]
            scored = sorted(
                chunks,
                key=lambda ch: sum(1 for w in q_words if w in ch.lower()),
                reverse=True,
            )
            for ch in scored[:3]:
                _add(sid, "cp_authenticated_block", ch[:700])

    # Format compact evidence block
    compact_lines = []
    for sid, tag, txt in selected_snippets:
        compact_lines.append(f"[ref_id={sid}] ({tag}) {txt}")
    compact_ev = "\n---\n".join(compact_lines)

    # Verify all E5 refs and all B2 source_ids are present in compact_ev
    compact_sids = set(re.findall(r"\[ref_id=([A-Za-z0-9_.-]+)\]", compact_ev))
    b2_sids = set()
    if b2_obj is not None:
        for c in b2_obj.get("candidate_calculations") or []:
            for op in c.get("input_operands") or []:
                if op.get("source_id"):
                    b2_sids.add(str(op["source_id"]).strip())
        for qc in b2_obj.get("qualitative_candidates") or []:
            for s in qc.get("supporting_evidence") or []:
                if s.get("source_id"):
                    b2_sids.add(str(s["source_id"]).strip())

    audit = {
        "original_evidence_chars": len(ev_body),
        "compact_evidence_chars": len(compact_ev),
        "snippet_count": len(selected_snippets),
        "b2_excerpts_verified": b2_excerpts_verified,
        "b2_excerpts_total": b2_excerpts_total,
        "all_b2_sources_preserved": b2_sids.issubset(compact_sids),
        "all_e5_refs_preserved": set(e5_refs).issubset(compact_sids),
    }
    return compact_ev, audit


def main() -> None:
    # Verify frozen prerequisites untouched
    assert json.loads(Q009_16K_MAN.read_text(encoding="utf-8"))["status"] == "PREPARED_NOT_AUTHORIZED"
    assert json.loads(E5_BACKBONE.read_text(encoding="utf-8"))["frozen_backbone_policy"] == "exact_e5_early_stop_3votes"

    pilot_eval = json.loads(PILOT_EVAL.read_text(encoding="utf-8"))
    prior_committed = Decimal(pilot_eval["total_committed_usd"])
    assert prior_committed == Decimal("0.107383040")

    pilot_rows = [json.loads(l) for l in gzip.open(PILOT_ARC, "rt", encoding="utf-8")]
    b2_raw = {json.loads(l)["question_id"]: json.loads(l) for l in B2_RESPS_PATH.read_text(encoding="utf-8").splitlines() if l.strip()}
    b2_objs = {qid: parse_json_response(rec["raw_content"])[0] for qid, rec in b2_raw.items()}
    phase_a_cases = json.loads(PHASE_A_PATH.read_text(encoding="utf-8"))["cases"]
    stab = {q["question_id"]: q for q in json.loads(STABILITY_PATH.read_text(encoding="utf-8"))["questions"]}

    pb_resps = [json.loads(l) for l in (P / "PHASE_B_RESPONSES.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    pb_man = {r["question_id"]: r for r in json.loads((P / "PHASE_B_STRUCTURED_M1_MANIFEST.json").read_text(encoding="utf-8"))["requests"]}
    mean_pt_per_wire = sum(
        Decimal(int(r["usage"]["prompt_tokens"])) / Decimal(pb_man[r["question_id"]]["wire_bytes"])
        for r in pb_resps
    ) / Decimal(len(pb_resps))
    est_ct = Decimal("1800")

    compact_rows = []
    req_meta = []
    per_q_reduction: dict[str, Any] = {}

    with gzip.open(OUT_ARC, "wt", encoding="utf-8") as gz:
        for base in pilot_rows:
            qid = base["question_id"]
            full_u = base["request"]["messages"][1]["content"]
            prefix = full_u[: full_u.find("Evidence Context:\n") + len("Evidence Context:\n")]
            compact_ev, ev_audit = _extract_compact_evidence(
                qid, full_u, b2_objs.get(qid), phase_a_cases.get(qid), stab[qid]
            )
            compact_u = prefix + compact_ev + "\n\n\n\nResolution JSON:"

            req = {
                **base["request"],
                "messages": [
                    base["request"]["messages"][0],
                    {"role": "user", "content": compact_u},
                ],
            }
            wire = json.dumps(req, ensure_ascii=False).encode("utf-8")
            canon_sha = digest(req)
            wire_sha = hashlib.sha256(wire).hexdigest()

            orig_pt_est = int((Decimal(base["wire_bytes"]) * mean_pt_per_wire).to_integral_value())
            compact_pt_est = int((Decimal(len(wire)) * mean_pt_per_wire).to_integral_value())
            est_cost = (Decimal(compact_pt_est) * IN_RATE + est_ct * OUT_RATE).quantize(Decimal("0.000000001"))
            est_plus10 = (est_cost * Decimal("1.10")).quantize(Decimal("0.000000001"))

            row = {
                "question_id": qid,
                "ordering": base["ordering"],
                "role": base["role"],
                "base_p3_canonical_sha256": base["canonical_sha256"],
                "canonical_sha256": canon_sha,
                "wire_sha256": wire_sha,
                "wire_bytes": len(wire),
                "option_ids": base["option_ids"],
                "request": req,
            }
            compact_rows.append(row)
            gz.write(json.dumps(row, ensure_ascii=False) + "\n")

            req_meta.append({
                "question_id": qid,
                "ordering": base["ordering"],
                "canonical_sha256": canon_sha,
                "wire_sha256": wire_sha,
                "wire_bytes": len(wire),
                "estimated_input_tokens": compact_pt_est,
                "estimated_cost_usd": str(est_cost),
                "estimated_cost_plus_10pct_usd": str(est_plus10),
                "conservative_reservation_usd": str(EVAL_RES_FULL_CTX),
            })

            if qid not in per_q_reduction:
                per_q_reduction[qid] = {
                    "original_est_input_tokens": orig_pt_est,
                    "compact_est_input_tokens": compact_pt_est,
                    "token_reduction_pct": round((1.0 - compact_pt_est / orig_pt_est) * 100.0, 2),
                    "within_1k_to_3k_target": 1000 <= compact_pt_est <= 3000,
                    **ev_audit,
                }

    arc_sha = hashlib.sha256(OUT_ARC.read_bytes()).hexdigest()
    exp_sum = sum(Decimal(r["estimated_cost_usd"]) for r in req_meta)
    plus10_sum = sum(Decimal(r["estimated_cost_plus_10pct_usd"]) for r in req_meta)
    seq_peak = (
        prior_committed + sum(Decimal(r["estimated_cost_plus_10pct_usd"]) for r in req_meta[:-1]) + EVAL_RES_FULL_CTX
    ).quantize(Decimal("0.000000001"))

    man = {
        "schema": "wattbot-p3-compact-12-manifest-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PREPARED_NOT_AUTHORIZED",
        "paid_calls": 0,
        "study_classification": "manual_mechanism_diagnostic_not_deployable_logic",
        "request_archive_path": str(OUT_ARC.relative_to(ROOT)),
        "request_archive_sha256": arc_sha,
        "per_question_token_and_evidence_audit": per_q_reduction,
        "requests": req_meta,
        "budget_usd": {
            "prior_committed_incl_q057_usd": str(prior_committed),
            "expected_12_requests_usd": str(exp_sum),
            "expected_12_requests_plus_10pct_usd": str(plus10_sum),
            "per_request_conservative_reservation_usd": str(EVAL_RES_FULL_CTX),
            "conservative_sequential_peak_incl_prior_usd": str(seq_peak),
        },
    }
    OUT_MAN.write_text(json.dumps(man, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": man["status"],
        "archive_sha256": arc_sha,
        "per_question_audit": per_q_reduction,
        "budget_usd": man["budget_usd"],
    }, indent=2))


if __name__ == "__main__":
    main()
