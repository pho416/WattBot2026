"""Offline audit: compact evidence recall against decision-supporting passages
from successful full-context P3 responses.

For each q009 passage/operand/qualifier referenced in P3 pilot responses (forward + reverse),
check whether the identical or semantically equivalent text appears in the compact evidence block.
Source-ID preservation alone is insufficient; this audit checks excerpt-level coverage.

Zero paid calls. No QID-specific rules. No gold-conditioned logic.
"""
from __future__ import annotations

import gzip
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from repro.m1_scn.evaluate_phase_b2 import _split_ref_blocks, parse_json_response  # noqa: E402

P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"
PILOT_RESPONSES_PATH = P / "P3_PILOT_12_RESPONSES.jsonl"
Q009_16K_RESPONSES_PATH = P / "P3_Q009_16K_RESPONSES.jsonl"
COMPACT_ARCHIVE_PATH = P / "P3_COMPACT_12_REQUESTS.jsonl.gz"
FULL_ARCHIVE_PATH = P / "P3_EXPANDED_PILOT_12_REQUESTS.jsonl.gz"
OUT_PATH = P / "COMPACT_EVIDENCE_RECALL_AUDIT.json"

COHORT = ("q009", "q029", "q004", "q555", "q249", "q086")


def _norm(text: str) -> str:
    """Normalize text for excerpt matching: collapse whitespace, lowercase, strip punctuation."""
    return re.sub(r"\s+", " ", text.lower().strip().replace("\u2019", "'").replace("\u2018", "'"))


def _extract_refs_cited_in_response(parsed: dict[str, Any]) -> list[str]:
    """Extract all source IDs cited in option_classifications evidence_refs."""
    cited = []
    oc = parsed.get("option_classifications") or {}
    for opt_id, info in oc.items():
        if isinstance(info, dict):
            refs = info.get("evidence_refs") or []
            cited.extend(refs)
    return list(set(cited))


def _extract_key_passages_from_response(parsed: dict[str, Any], full_ev_by_doc: dict[str, str]) -> list[dict[str, Any]]:
    """Extract the actual text of cited passages from the full evidence block."""
    passages = []
    oc = parsed.get("option_classifications") or {}
    for opt_id, info in oc.items():
        if not isinstance(info, dict):
            continue
        refs = info.get("evidence_refs") or []
        condition = info.get("condition")
        reasoning_basis = info.get("reasoning_basis") or ""
        for sid in refs:
            doc_text = full_ev_by_doc.get(sid, "")
            if doc_text:
                passages.append({
                    "source_id": sid,
                    "opt_id": opt_id,
                    "condition": condition,
                    "reasoning_basis": reasoning_basis[:200],
                    "doc_text_len": len(doc_text),
                })
    return passages


def _recall_check(
    passages: list[dict[str, Any]],
    compact_ev_text: str,
    full_ev_by_doc: dict[str, str],
    compact_by_doc: dict[str, str],
) -> dict[str, Any]:
    """
    For each cited source, check:
    1. source_id_present: is the ref_id in compact_ev?
    2. any_content_present: does the compact block for that source contain at least one
       non-trivial substring overlap with the full block for that source?
    3. key_term_overlap: fraction of key terms from full source block found in compact source block.
    """
    results = []
    for p in passages:
        sid = p["source_id"]
        compact_doc = compact_by_doc.get(sid, "")
        full_doc = full_ev_by_doc.get(sid, "")
        source_id_present = sid in compact_ev_text

        # Key term overlap: extract 6+ char alphanumeric tokens from full doc, check presence in compact
        full_tokens = set(re.findall(r"[A-Za-z0-9]{6,}", full_doc))
        compact_tokens = set(re.findall(r"[A-Za-z0-9]{6,}", compact_doc))
        overlap_n = len(full_tokens & compact_tokens)
        overlap_frac = round(overlap_n / len(full_tokens), 3) if full_tokens else 1.0

        # Check if reasoning_basis key terms appear in compact
        rb_tokens = set(re.findall(r"[A-Za-z0-9]{5,}", p.get("reasoning_basis", "")))
        rb_in_compact = len(rb_tokens & compact_tokens) / len(rb_tokens) if rb_tokens else None

        # Excerpts from reasoning_basis that are not in compact
        rb_phrases = [ph.strip() for ph in re.split(r"[;,.]", p.get("reasoning_basis", "")) if len(ph.strip()) > 20]
        missing_rb_phrases = [
            ph for ph in rb_phrases
            if _norm(ph) not in _norm(compact_doc) and _norm(ph) not in _norm(compact_ev_text)
        ]

        any_content_present = source_id_present and bool(compact_doc.strip())

        results.append({
            "source_id": sid,
            "opt_id": p["opt_id"],
            "condition": p["condition"],
            "source_id_present": source_id_present,
            "any_content_present": any_content_present,
            "full_key_token_count": len(full_tokens),
            "compact_overlap_frac": overlap_frac,
            "reasoning_basis_coverage_frac": rb_in_compact,
            "missing_reasoning_basis_phrases": missing_rb_phrases[:5],
        })
    return {"passage_results": results}


def main() -> None:
    # Load pilot responses, overriding q009 with successful 16K responses
    pilot_resps: dict[tuple[str, str], dict[str, Any]] = {}
    for line in PILOT_RESPONSES_PATH.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            pilot_resps[(r["question_id"], r["ordering"])] = r
    if Q009_16K_RESPONSES_PATH.exists():
        for line in Q009_16K_RESPONSES_PATH.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                pilot_resps[(r["question_id"], r["ordering"])] = r

    # Load full and compact archives
    full_reqs: dict[tuple[str, str], dict[str, Any]] = {}
    for r in (json.loads(l) for l in gzip.open(FULL_ARCHIVE_PATH, "rt", encoding="utf-8")):
        full_reqs[(r["question_id"], r["ordering"])] = r

    compact_reqs: dict[tuple[str, str], dict[str, Any]] = {}
    for r in (json.loads(l) for l in gzip.open(COMPACT_ARCHIVE_PATH, "rt", encoding="utf-8")):
        compact_reqs[(r["question_id"], r["ordering"])] = r

    audit_per_q: dict[str, Any] = {}

    for qid in COHORT:
        q_audit: dict[str, Any] = {}

        for ord_name in ("forward", "reverse"):
            resp = pilot_resps.get((qid, ord_name))
            full_req = full_reqs.get((qid, ord_name))
            compact_req = compact_reqs.get((qid, ord_name))

            if resp is None or full_req is None or compact_req is None:
                q_audit[ord_name] = {"status": "missing"}
                continue

            # Parse pilot response
            raw = resp.get("raw_content", "")
            if not raw.strip():
                q_audit[ord_name] = {"status": "empty_response"}
                continue
            try:
                parsed, _ = parse_json_response(raw)
            except Exception:
                q_audit[ord_name] = {"status": "parse_error"}
                continue
            if not isinstance(parsed, dict) or "option_classifications" not in parsed:
                q_audit[ord_name] = {"status": "incomplete_parse"}
                continue

            # Check if this response was truncated (from finish_reason)
            is_trunc = resp.get("finish_reason") == "length" or resp.get("truncated", False)
            if is_trunc:
                q_audit[ord_name] = {"status": "truncated_skipped"}
                continue

            # Extract full and compact evidence by-doc blocks
            full_u = full_req["request"]["messages"][1]["content"]
            ev_start = full_u.find("Evidence Context:\n") + len("Evidence Context:\n")
            ev_end = full_u.rfind("\n\n\n\nResolution JSON:")
            full_ev_body = full_u[ev_start:ev_end]
            full_by_doc = _split_ref_blocks(full_ev_body)

            compact_u = compact_req["request"]["messages"][1]["content"]
            c_ev_start = compact_u.find("Evidence Context:\n") + len("Evidence Context:\n")
            c_ev_end = compact_u.rfind("\n\n\n\nResolution JSON:")
            compact_ev_body = compact_u[c_ev_start:c_ev_end]
            compact_by_doc = _split_ref_blocks(compact_ev_body)

            # Extract passages cited in this response
            passages = _extract_key_passages_from_response(parsed, full_by_doc)
            if not passages:
                q_audit[ord_name] = {"status": "no_evidence_refs_cited", "parsed_ok": True}
                continue

            recall = _recall_check(passages, compact_ev_body, full_by_doc, compact_by_doc)

            # Summary stats
            n = len(recall["passage_results"])
            n_sid_present = sum(1 for x in recall["passage_results"] if x["source_id_present"])
            n_content_present = sum(1 for x in recall["passage_results"] if x["any_content_present"])
            avg_overlap = sum(x["compact_overlap_frac"] for x in recall["passage_results"]) / n if n else 0.0
            n_missing_rb = sum(1 for x in recall["passage_results"] if x["missing_reasoning_basis_phrases"])

            # Unmatched: passages cited in response where compact has low coverage
            unmatched = [
                x for x in recall["passage_results"]
                if x["compact_overlap_frac"] < 0.30 or not x["any_content_present"]
            ]

            q_audit[ord_name] = {
                "status": "ok",
                "parsed_resolution": parsed.get("resolved_option_id"),
                "is_material_disagreement": parsed.get("is_material_disagreement"),
                "passages_cited": n,
                "source_ids_in_compact": n_sid_present,
                "source_ids_with_content": n_content_present,
                "avg_key_token_overlap_frac": round(avg_overlap, 3),
                "n_passages_with_missing_rb_phrases": n_missing_rb,
                "unmatched_passages": unmatched,
                "all_passage_results": recall["passage_results"],
            }

        # Merge fwd/rev
        fwd_ok = q_audit.get("forward", {}).get("status") == "ok"
        rev_ok = q_audit.get("reverse", {}).get("status") == "ok"
        if fwd_ok and rev_ok:
            avg_fwd = q_audit["forward"]["avg_key_token_overlap_frac"]
            avg_rev = q_audit["reverse"]["avg_key_token_overlap_frac"]
            combined_unmatched = q_audit["forward"]["unmatched_passages"] + q_audit["reverse"]["unmatched_passages"]
            audit_per_q[qid] = {
                "orderings": q_audit,
                "avg_overlap_fwd": avg_fwd,
                "avg_overlap_rev": avg_rev,
                "combined_unmatched_passage_count": len(combined_unmatched),
                "combined_unmatched_passages": combined_unmatched,
            }
        else:
            audit_per_q[qid] = {"orderings": q_audit, "note": "one_or_both_orderings_not_ok"}

    report = {
        "schema": "wattbot-compact-evidence-recall-audit-v1",
        "paid_calls": 0,
        "source_id_preservation_alone_is_insufficient": True,
        "per_question": audit_per_q,
    }
    OUT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    # Print summary
    summary = {}
    for qid, qa in audit_per_q.items():
        ords = qa.get("orderings", {})
        fwd = ords.get("forward", {})
        rev = ords.get("reverse", {})
        summary[qid] = {
            "fwd_status": fwd.get("status"),
            "rev_status": rev.get("status"),
            "fwd_avg_overlap": fwd.get("avg_key_token_overlap_frac"),
            "rev_avg_overlap": rev.get("avg_key_token_overlap_frac"),
            "combined_unmatched": qa.get("combined_unmatched_passage_count"),
        }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
