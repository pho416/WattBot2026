"""Conditional live P1 repair (EXPERIMENTAL opt-in challenger, ``--planner-repair live_p1``).

Extends the historically accepted guarded planner repair (src/wattbot/evidence/post_packer/guarded_planner.py, unchanged) with a producer of P1
candidates for questions it has no saved receipt for. Contract:
  1. P0 has already run (historical configuration, untouched).
  2. Eligibility = the existing ``detect_planner_failure`` on the fresh P0 queries. Truncation alone is NOT eligibility
     (a plan that parses validly despite finish_reason=length is preserved and costs no extra call).
  3. Not eligible -> queries preserved exactly, no extra planner call.
  4. Eligible -> candidates come from (a) an AUTHENTICATED saved P1 receipt (compatible question, config hash and effective request),
     else (b) exactly ONE live P1 call (existing P1 request spec: same model/prompt/temperature, max_tokens=256, reasoning disabled)
     through the caller's budgeted dispatch. No retry.
  5. Candidates go through the unchanged guard (acceptance, leakage rejection, deterministic fallback). A malformed/failed P1 response yields
     no candidates -> the existing deterministic clause fallback. Transport/budget failure raises (fail closed).
Historical question membership is never a trigger. Execution sources: original_p0, historical_p1_receipt, live_p1_candidate,
deterministic_clause_fallback.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from wattbot.evidence.post_packer.guarded_planner import detect_planner_failure
from wattbot.evidence.post_packer.unified import resolve_prv_planner_queries
from wattbot.generation import planner as pcn

EXECUTION_SOURCES = ("original_p0", "historical_p1_receipt", "live_p1_candidate", "deterministic_clause_fallback")
MODEL = "deepseek/deepseek-v4.1-flash-1017"


def p1_config():
    return pcn.PLANNER_PRESETS["P1"]


def load_p1_receipts(path) -> dict[str, dict]:
    """Saved P1 planner receipts (JSONL) keyed by question id; authenticity is checked per use, not at load time."""
    out = {}
    for line in Path(path).read_text().splitlines():
        if line.strip():
            r = json.loads(line)
            if (r.get("planner_config") or {}).get("name") == "P1":
                out[r["question_id"]] = r
    return out


def authenticate_p1_receipt(receipt: Mapping[str, Any], qid: str, question: str) -> tuple[bool, str]:
    """A saved receipt may be reused only if it was produced for this question by the current P1 request specification."""
    cfg = p1_config()
    if receipt.get("question_id") != qid:
        return False, "question_id_mismatch"
    if receipt.get("planner_config_sha256") != cfg.config_sha256():
        return False, "planner_config_hash_mismatch"
    req = receipt.get("request") or {}
    if req.get("model") != MODEL:
        return False, "model_mismatch"
    if req.get("request_sha256") != pcn._sha(pcn.build_planner_request(MODEL, question, cfg)):
        return False, "effective_request_hash_mismatch"
    if receipt.get("planner_status") != "success" or receipt.get("fallback_used") or not receipt.get("queries"):
        return False, "receipt_not_a_successful_p1_plan"
    return True, "authenticated"


def resolve_conditional_p1_repair(*, qid: str, question: str, answer_unit: str, p0_queries: Sequence[str],
                                  send_p1: Callable[[dict], tuple[int | None, str]],
                                  historical_receipts: Mapping[str, Mapping[str, Any]] | None = None) -> tuple[list[str], dict]:
    p1: dict[str, Any] = {"calls": 0, "candidates": None, "origin": None}
    diag = detect_planner_failure(question=question, answer_unit=answer_unit, p0_queries=list(p0_queries))
    if not diag["needs_repair"]:
        queries, rcpt = resolve_prv_planner_queries(qid=qid, question=question, answer_unit=answer_unit, p0_queries=p0_queries)
        rcpt.update(execution_source="original_p0", p1=p1)
        return queries, rcpt
    hist = (historical_receipts or {}).get(qid)
    if hist is not None:
        ok, why = authenticate_p1_receipt(hist, qid, question)
        p1["historical_receipt_authentication"] = {"ok": ok, "reason": why}
        if ok:
            p1.update(candidates=list(hist["queries"]), origin="historical_p1_receipt")
    if p1["candidates"] is None:
        r = pcn.run_planner(qid=qid, question=question, model_id=MODEL, cfg=p1_config(), send=send_p1)
        p1["calls"] = 1
        p1.update(request_sha256=(r.get("request") or {}).get("request_sha256"), finish_reason=r.get("finish_reason"), usage=r.get("usage"),
                  planner_status=r.get("planner_status"), fallback_reason=r.get("fallback_reason"), raw_response=r.get("raw_response"),
                  response_id=r.get("response_id"))
        if r.get("fallback_reason") == "provider_error":
            raise RuntimeError("live P1 dispatch failed; failing closed (no retry, no silent fallback)")
        if r.get("planner_status") == "success" and not r.get("fallback_used"):
            p1.update(candidates=list(r["queries"]), origin="live_p1_candidate")
    cands = p1["candidates"]
    queries, rcpt = resolve_prv_planner_queries(qid=qid, question=question, answer_unit=answer_unit, p0_queries=p0_queries,
                                                p1_cache_by_q={qid: cands} if cands else None)
    rcpt["execution_source"] = p1["origin"] if rcpt.get("source") == "eligible_p1_receipt_guarded" else "deterministic_clause_fallback"
    rcpt["p1"] = p1
    return queries, rcpt
