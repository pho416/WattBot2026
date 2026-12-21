"""Stage 18D — ECLL Module 5: Claim-level Citation Mapping (Observational, Deterministic Integrity).

Validates deterministic citation integrity per claim WITHOUT treating citation ID existence as proof
of semantic support and WITHOUT introducing a per-request LLM verifier.
"""
from __future__ import annotations

import ast
import re
from typing import Any, Mapping, Sequence

CLAIM_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def parse_ref_ids(raw_ref: Any) -> list[str]:
    if isinstance(raw_ref, list):
        return [str(x).strip() for x in raw_ref if str(x).strip() and str(x).strip().lower() != "is_blank"]
    s = str(raw_ref or "").strip()
    if not s or s.lower() == "is_blank":
        return []
    try:
        v = ast.literal_eval(s)
        if isinstance(v, list):
            return [str(x).strip() for x in v if str(x).strip() and str(x).strip().lower() != "is_blank"]
    except Exception:
        pass
    return [s]


def split_factual_claims(answer_text: str, explanation_text: str) -> list[dict[str, Any]]:
    """Extract compact claim units from answer/explanation text (observational)."""
    base = (answer_text or "").strip()
    if not base or base.lower() in {"is_blank", "na", "n/a"}:
        base = (explanation_text or "").strip()
    if not base:
        return []
    sents = [s.strip() for s in CLAIM_SPLIT_RE.split(base) if s.strip()]
    return [{"claim_id": f"C{i+1}", "text": s} for i, s in enumerate(sents[:8])]


def validate_claim_citations(
    *,
    prediction: Mapping[str, Any],
    visible_ref_ids: Sequence[str],
    metadata_doc_ids: set[str] | None = None,
    ledger_entries: Sequence[Mapping[str, Any]] = (),
) -> dict[str, Any]:
    """Build claim-level citation mapping and run deterministic integrity checks.

    Never claims semantic entailment from citation ID existence. Never mutates or rejects the answer.
    """
    cited_docs = parse_ref_ids(prediction.get("ref_id"))
    visible_set = {str(x).strip() for x in visible_ref_ids if str(x).strip()}
    is_abstention = str(prediction.get("answer_value") or "").strip().lower() in {"", "is_blank", "na", "n/a"}

    # Index ledger entries by document_id for deterministic evidence-ID / anchor / span checks
    entries_by_doc: dict[str, list[Mapping[str, Any]]] = {}
    for e in ledger_entries:
        doc = (e.get("source") or {}).get("document_id")
        if doc:
            entries_by_doc.setdefault(str(doc), []).append(e)

    claims = split_factual_claims(str(prediction.get("answer") or ""), str(prediction.get("explanation") or ""))
    claim_mappings: list[dict[str, Any]] = []
    unsupported_claims: list[str] = []

    for c in claims:
        txt_low = c["text"].casefold()
        # Match explicitly mentioned cited doc IDs in claim text, or fall back to prediction-level cited_docs
        explicit_in_claim = [d for d in cited_docs if d.casefold() in txt_low]
        bound_docs = explicit_in_claim if explicit_in_claim else list(cited_docs)
        ev_ids: list[str] = []
        anchor_ok = 0
        span_hash_ok = 0
        for d in bound_docs:
            for e in entries_by_doc.get(d, []):
                ev_ids.append(str(e.get("evidence_id")))
                if e.get("anchor_ref"):
                    anchor_ok += 1
                if (e.get("source") or {}).get("source_sha256"):
                    span_hash_ok += 1
        if not is_abstention and not bound_docs:
            unsupported_claims.append(c["claim_id"])
        claim_mappings.append({
            "claim_id": c["claim_id"],
            "claim_text": c["text"],
            "cited_doc_ids": bound_docs,
            "binding_basis": "explicit_doc_mention" if explicit_in_claim else ("prediction_level_ref_id" if bound_docs else "unmapped"),
            "supporting_evidence_ids": ev_ids[:10],
            "supporting_evidence_count": len(ev_ids),
            "anchor_ref_count": anchor_ok,
            "source_sha256_count": span_hash_ok,
            "deterministic_integrity_ok": bool(bound_docs) and all(d in visible_set for d in bound_docs),
            "semantic_support_verified": False,  # explicitly NOT inferred from citation ID existence!
        })

    invalid_unknown_docs = [d for d in cited_docs if metadata_doc_ids is not None and d not in metadata_doc_ids]
    out_of_context_docs = [d for d in cited_docs if visible_set and d not in visible_set]
    na_bluff = is_abstention and bool(cited_docs)

    return {
        "schema": "wattbot-stage18d-claim-citation-map-v1",
        "mode": "observational_deterministic_integrity",
        "is_abstention": is_abstention,
        "cited_doc_ids": cited_docs,
        "claim_count": len(claim_mappings),
        "claims": claim_mappings,
        "unsupported_claim_ids": unsupported_claims,
        "invalid_unknown_doc_ids": invalid_unknown_docs,
        "out_of_context_doc_ids": out_of_context_docs,
        "na_citation_bluff": na_bluff,
        "deterministic_integrity_pass": (
            (not is_abstention and bool(cited_docs) and not invalid_unknown_docs and not out_of_context_docs and not unsupported_claims)
            or (is_abstention and not na_bluff)
        ),
        "semantic_verification_performed": False,
        "llm_verifier_called": False,
    }
