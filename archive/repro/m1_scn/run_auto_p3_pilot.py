"""
run_auto_p3_pilot.py
====================
Dispatcher for 8 Automatic P3 v2 requests (q009, q029, q004, q086 × 2 orderings).

Constraints:
  - Hard cap: USD 0.185 (shared with all prior including q057 liability)
  - Prior committed: USD 0.110991636 (from P3 pilot + q009 16K)
  - 10% cost buffer applied to each request reservation
  - Sequential dispatch: enforce reservation before each request
  - No retries
  - On truncation/invalid JSON/unresolved mapping: preserve_e5, record non-recovery
  - Zero paid calls in evaluator; dispatch only
  - No additional B2 controls, Compact P3, runtime promotion, Stage 19

Budget calculation:
  prior            = 0.110991636
  per-request est  = derived from wire_bytes at ~$0.00003/input_token + ~$0.0006/output_token
  conservative_res = max(est * 1.10, 0.045940736)  per request
  cap              = 0.185
  headroom         = 0.185 - 0.110991636 = 0.074008364
  8-request peak   = prior + sum(conservative_reservation_per_request)
                   = must not exceed 0.185
"""
from __future__ import annotations

import gzip
import hashlib
import json
import pathlib
import sys
import time
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from typing import Any, Dict, List, Optional, Tuple

try:
    import openai
    from openai import OpenAI
except ImportError:
    openai = None

BASE = pathlib.Path("outputs/research/cp_full60_stability_prep_20261128")
REQUESTS_ARCHIVE = BASE / "AUTO_P3_4Q_REQUESTS.jsonl.gz"
EXPECTED_ARCHIVE_SHA = "25e1754e98f5ca0f73131bf1bcd9b375aea1fd2683d3d4a1c78ca3d6926e804a"
RESPONSES_FILE = BASE / "AUTO_P3_8Q_RESPONSES.jsonl"
LEDGER_FILE = BASE / "AUTO_P3_8Q_EXECUTION_LEDGER.json"
E5_FROZEN_FILE = BASE / "ADAPTIVE_E5_BACKBONE_FROZEN.json"
COMPACT_MANIFEST_FILE = BASE / "P3_COMPACT_MANIFEST.json"

# ── Hard constraints ──────────────────────────────────────────────────────────
CAP_USD = Decimal("0.185")
PRIOR_COMMITTED = Decimal("0.110991636")
HEADROOM = CAP_USD - PRIOR_COMMITTED  # 0.074008364
BUFFER_FACTOR = Decimal("1.10")
# Per-request conservative reservation from pilot protocol
PER_REQUEST_CONSERVATIVE_RESERVATION = Decimal("0.045940736")

# ── Dispatch parameters (frozen) ─────────────────────────────────────────────
MODEL = "deepseek/deepseek-v4.1-flash-1017"
TEMPERATURE = 0.0
REASONING_EFFORT = "medium"
ROUTER = "wafer/us"
ALLOW_FALLBACKS = False
MAX_TOKENS = 4096

# ── Integrity checks ──────────────────────────────────────────────────────────

def _sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def _verify_archive(path: pathlib.Path, expected_sha: str) -> None:
    actual = _sha256_file(path)
    assert actual == expected_sha, (
        f"Archive SHA mismatch!\n  expected: {expected_sha}\n  actual:   {actual}"
    )

def _assert_e5_frozen() -> None:
    e5 = json.loads(E5_FROZEN_FILE.read_text())
    policy = e5.get("frozen_backbone_policy", "")
    assert policy == "exact_e5_early_stop_3votes", (
        f"E5 backbone NOT frozen correctly! Got: {policy}"
    )

def _assert_compact_not_authorized() -> None:
    compact = json.loads(COMPACT_MANIFEST_FILE.read_text())
    status = compact.get("status", "")
    assert status == "PREPARED_NOT_AUTHORIZED", (
        f"Compact P3 must remain PREPARED_NOT_AUTHORIZED! Got: {status}"
    )

def _assert_prior_committed() -> None:
    # Also verify q009 16K evaluation total
    q009ev_path = BASE / "P3_Q009_16K_EVALUATION_RESULTS.json"
    q009ev = json.loads(q009ev_path.read_text())
    actual = Decimal(str(q009ev["total_committed_usd"]))
    assert actual == PRIOR_COMMITTED, (
        f"Prior committed mismatch! Expected {PRIOR_COMMITTED}, got {actual}"
    )

# ── Budget enforcement ────────────────────────────────────────────────────────

def compute_reservation(est_cost_usd: Optional[str]) -> Decimal:
    """Conservative reservation = max(est * 1.10, PER_REQUEST_CONSERVATIVE_RESERVATION)."""
    if est_cost_usd:
        try:
            est = Decimal(str(est_cost_usd)) * BUFFER_FACTOR
            return max(est, PER_REQUEST_CONSERVATIVE_RESERVATION)
        except InvalidOperation:
            pass
    return PER_REQUEST_CONSERVATIVE_RESERVATION

def precheck_budget(requests: List[Dict[str, Any]]) -> Tuple[Decimal, List[Decimal]]:
    """
    Compute sequential peak = prior + sum(all reservations).
    Returns (sequential_peak, per_request_reservations).
    Raises AssertionError if the complete 8-request plan exceeds cap.
    """
    reservations = [compute_reservation(r.get("estimated_cost_usd")) for r in requests]
    total_reserved = sum(reservations)
    sequential_peak = PRIOR_COMMITTED + total_reserved
    print(f"Budget check:")
    print(f"  prior committed:          ${PRIOR_COMMITTED}")
    print(f"  total reserved (8 reqs):  ${total_reserved}")
    print(f"  sequential peak:          ${sequential_peak}")
    print(f"  cap:                      ${CAP_USD}")
    print(f"  headroom after all 8:     ${CAP_USD - sequential_peak}")
    assert sequential_peak <= CAP_USD, (
        f"DISPATCH BLOCKED: sequential peak ${sequential_peak} exceeds cap ${CAP_USD}. "
        f"Do not dispatch."
    )
    return sequential_peak, reservations

# ── API dispatch ──────────────────────────────────────────────────────────────

def _make_client():
    """Create OpenAI-compatible client for OpenRouter."""
    if openai is None:
        raise ImportError("openai package required for dispatch")
    import os
    api_key = os.environ.get("OPENROUTER_API_KEY", "")
    if not api_key:
        raise ValueError("OPENROUTER_API_KEY not set")
    return OpenAI(
        api_key=api_key,
        base_url="https://openrouter.ai/api/v1",
    )

def dispatch_one(
    client,
    request: Dict[str, Any],
    reservation: Decimal,
    running_committed: Decimal,
) -> Dict[str, Any]:
    """Dispatch a single request. No retries. Returns response record."""
    qid = request["question_id"]
    ordering = request["ordering"]
    wire_bytes = request.get("wire_bytes", 0)
    wire_sha = request.get("wire_sha256", "")

    # Enforce reservation before dispatch
    if running_committed + reservation > CAP_USD:
        return {
            "question_id": qid,
            "ordering": ordering,
            "status": "cap_blocked",
            "decision": "preserve_e5",
            "decision_reason": "reservation_would_exceed_cap",
            "finish_reason": "cap_blocked",
            "confidence": 0.0,
        }

    messages = request["messages"]
    model_params = request.get("model_params", {})

    print(f"  Dispatching {qid}/{ordering} ... wire_bytes={wire_bytes} reservation=${reservation}", flush=True)
    t0 = time.time()
    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            temperature=TEMPERATURE,
            max_tokens=MAX_TOKENS,
            extra_body={
                "reasoning": {"effort": REASONING_EFFORT},
                "router": ROUTER,
                "allow_fallbacks": ALLOW_FALLBACKS,
            },
        )
        elapsed = time.time() - t0
        content = response.choices[0].message.content or ""
        finish_reason = response.choices[0].finish_reason
        truncated = finish_reason not in ("stop", "end_turn")

        usage = response.usage
        input_tokens = usage.prompt_tokens if usage else 0
        output_tokens = usage.completion_tokens if usage else 0
        # Approximate cost: input at $0.03/1M + output at $0.08/1M (DeepSeek flash)
        cost_usd = Decimal(str(input_tokens)) * Decimal("0.000000030") + \
                   Decimal(str(output_tokens)) * Decimal("0.000000080")

        # Parse response content as JSON
        try:
            parsed_content = json.loads(content)
            status = "ok"
        except json.JSONDecodeError:
            parsed_content = {}
            status = "invalid_json"

        # Check for preserve_e5 or unresolved mapping
        if status == "invalid_json" or truncated:
            decision = "preserve_e5"
            decision_reason = "invalid_json_fallback" if status == "invalid_json" else "truncation_fallback"
        else:
            decision = parsed_content.get("preservation_recommendation", "resolve_to_option")
            decision_reason = "parsed_response"

        result = {
            "question_id": qid,
            "ordering": ordering,
            "status": status,
            "finish_reason": finish_reason,
            "truncated": truncated,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost_usd": str(cost_usd),
            "elapsed_seconds": round(elapsed, 2),
            "wire_sha256": wire_sha,
            "decision": decision,
            "decision_reason": decision_reason,
            "confidence": parsed_content.get("confidence", 0.0),
            "preservation_recommendation": parsed_content.get("preservation_recommendation", ""),
            "resolved_option_id": parsed_content.get("resolved_option_id", ""),
            "conditions": parsed_content.get("conditions", {}),
            "evidence_refs": parsed_content.get("evidence_refs", []),
            "unsupported_conclusions": parsed_content.get("unsupported_conclusions", []),
            "raw_response": content[:8000],  # cap stored content
        }
    except Exception as e:
        elapsed = time.time() - t0
        result = {
            "question_id": qid,
            "ordering": ordering,
            "status": "api_error",
            "error": str(e),
            "finish_reason": "error",
            "truncated": False,
            "cost_usd": "0.0",
            "elapsed_seconds": round(elapsed, 2),
            "decision": "preserve_e5",
            "decision_reason": "api_error_fallback",
            "confidence": 0.0,
        }

    return result

# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    # The draft dispatcher does not faithfully send the frozen 16K request,
    # pin the complete provider body, retain uncertain reservations, or settle
    # provider-reported cost.  Never execute it until replaced and reviewed.
    raise RuntimeError(
        "Automatic P3 dispatch disabled: draft transport, accounting and "
        "mapping are not verified against the frozen protocol"
    )
    print("=" * 60)
    print("AUTO P3 v2 PILOT DISPATCHER")
    print("=" * 60)

    # ── Pre-dispatch integrity checks ─────────────────────────────────────
    print("\n[1/5] Integrity checks...")
    _assert_e5_frozen()
    print("  ✓ E5 backbone frozen: exact_e5_early_stop_3votes")
    _assert_compact_not_authorized()
    print("  ✓ Compact P3: PREPARED_NOT_AUTHORIZED")
    _assert_prior_committed()
    print(f"  ✓ Prior committed: ${PRIOR_COMMITTED}")
    _verify_archive(REQUESTS_ARCHIVE, EXPECTED_ARCHIVE_SHA)
    print(f"  ✓ Archive SHA verified: {EXPECTED_ARCHIVE_SHA[:16]}...")

    # ── Load requests ─────────────────────────────────────────────────────
    print("\n[2/5] Loading frozen requests...")
    with gzip.open(REQUESTS_ARCHIVE) as f:
        requests = [json.loads(line) for line in f]
    assert len(requests) == 8, f"Expected 8 requests, got {len(requests)}"
    for r in requests:
        print(f"  {r['question_id']}/{r['ordering']} wire_bytes={r.get('wire_bytes',0)} sha={r.get('wire_sha256','?')[:12]}...")

    # ── Budget pre-check ──────────────────────────────────────────────────
    print("\n[3/5] Budget pre-check...")
    sequential_peak, reservations = precheck_budget(requests)
    print(f"  ✓ All 8 requests fit under cap ${CAP_USD}")

    # ── Dispatch ──────────────────────────────────────────────────────────
    print("\n[4/5] Dispatching 8 requests sequentially (no retries)...")
    client = _make_client()
    running_committed = PRIOR_COMMITTED
    responses_out = []
    ledger_entries = []

    for i, (request, reservation) in enumerate(zip(requests, reservations), 1):
        qid = request["question_id"]
        ordering = request["ordering"]
        print(f"\n  Request {i}/8: {qid}/{ordering}")
        result = dispatch_one(client, request, reservation, running_committed)

        cost = Decimal(str(result.get("cost_usd", "0.0")))
        running_committed += cost

        ledger_entries.append({
            "request_num": i,
            "question_id": qid,
            "ordering": ordering,
            "status": result["status"],
            "finish_reason": result.get("finish_reason", ""),
            "truncated": result.get("truncated", False),
            "cost_usd": str(cost),
            "running_committed_usd": str(running_committed),
            "cap_respected": running_committed <= CAP_USD,
        })

        responses_out.append(result)
        print(f"    status={result['status']}  finish={result.get('finish_reason','')}  "
              f"cost=${cost}  running=${running_committed}")

        if result["status"] == "cap_blocked":
            print("  !! CAP BLOCKED — stopping dispatch", file=sys.stderr)
            break

        # Small delay between requests
        time.sleep(1.0)

    # ── Write outputs ─────────────────────────────────────────────────────
    print("\n[5/5] Writing outputs...")
    with open(RESPONSES_FILE, "w") as f:
        for r in responses_out:
            f.write(json.dumps(r) + "\n")
    print(f"  Responses: {RESPONSES_FILE}")

    total_pilot_cost = running_committed - PRIOR_COMMITTED
    ledger = {
        "schema": "wattbot-auto-p3-8q-execution-ledger-v1",
        "status": "completed",
        "paid_calls": len([r for r in responses_out if r.get("status") == "ok"]),
        "request_count": len(responses_out),
        "prior_committed_usd": str(PRIOR_COMMITTED),
        "total_pilot_cost_usd": str(total_pilot_cost),
        "total_committed_usd": str(running_committed),
        "cap_usd": str(CAP_USD),
        "cap_respected": running_committed <= CAP_USD,
        "backbone_policy": "exact_e5_early_stop_3votes",
        "compact_p3_status": "PREPARED_NOT_AUTHORIZED",
        "nine_question_protocol_unchanged": True,
        "entries": ledger_entries,
    }
    LEDGER_FILE.write_text(json.dumps(ledger, indent=2, default=str))
    print(f"  Ledger:    {LEDGER_FILE}")

    print(f"\n  Total pilot cost: ${total_pilot_cost}")
    print(f"  Total committed:  ${running_committed}")
    print(f"  Cap respected:    {running_committed <= CAP_USD}")

if __name__ == "__main__":
    main()
