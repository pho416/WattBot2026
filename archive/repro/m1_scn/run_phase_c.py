"""Authorized Phase C: Cooperative Candidate Evaluation sequential runner.

Dispatches 8 frozen evaluator requests (4 questions × 2 orderings) against the shared
USD 0.12 hard cap that includes all prior committed costs and q057 liability.

No retries. No fallbacks. DeepSeek V4.1 Flash 1017 on wafer/us only.
Gold strictly offline. No CP changes. No Stage 19.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
import sys
import time
import urllib.request
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from wattbot.generation.native_answer import _load_openrouter_key  # noqa: E402
from wattbot.common import digest  # noqa: E402

P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"
HIST = ROOT / "outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_EXECUTION_LEDGER.json"
PB_LEDGER = P / "PHASE_B_EXECUTION_LEDGER.json"
B2_LEDGER = P / "PHASE_B2_EXECUTION_LEDGER.json"
LEDGER = P / "PHASE_C_EXECUTION_LEDGER.json"
OUT = P / "PHASE_C_RESPONSES.jsonl"

CAP = Decimal("0.12")
LIABILITY = Decimal("0.008842312")
# Conservative full-context reservation matching manifest
RES = Decimal("0.039796736")
IN = Decimal("0.000000036")
ORATE = Decimal("0.0000005")
EXPECTED_MODEL = "deepseek/deepseek-v4.1-flash-1017"
# 8 requests: q009 fwd, q009 rev, q029 fwd, q029 rev, q004 fwd, q004 rev, q086 fwd, q086 rev
EXPECTED_SEQUENCE = [
    ("q009", "forward"), ("q009", "reverse"),
    ("q029", "forward"), ("q029", "reverse"),
    ("q004", "forward"), ("q004", "reverse"),
    ("q086", "forward"), ("q086", "reverse"),
]
EXPECTED_ARC_SHA = "d3add78ae8ab2decdec3c49783b0384d072b6ed4c5e3961b711c68c98e7e13a0"
EVAL_MAX_TOKENS = 4096


def save(state: dict[str, Any]) -> None:
    tmp = LEDGER.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(LEDGER)


def _preflight_candidate_representation(man_path: Path) -> dict[str, Any]:
    """Verify gold isolation and representation fairness from frozen manifest."""
    man = json.loads(man_path.read_text(encoding="utf-8"))
    pool = json.loads((P / "PHASE_C_CANDIDATE_POOL.json").read_text(encoding="utf-8"))
    checks = {}
    for qid, entry in pool.items():
        prov = entry["hidden_provenance_offline_only"]
        n_native = sum(1 for p in prov if "native" in p["origin"])
        n_b2 = sum(1 for p in prov if "phase_b2" in p["origin"])
        total = entry["pool_size"]
        assert total == n_native + n_b2, f"{qid}: pool_size mismatch"
        # Verify native fallback is present
        fallback_hash = entry["native_fallback_content_hash"]
        fwd_hashes = set(entry["orderings"]["forward"]["candidate_id_to_content_hash"].values())
        rev_hashes = set(entry["orderings"]["reverse"]["candidate_id_to_content_hash"].values())
        assert fallback_hash in fwd_hashes, f"{qid}: fallback not in forward ordering"
        assert fallback_hash in rev_hashes, f"{qid}: fallback not in reverse ordering"
        # Verify forward/reverse are exact reverses
        fwd_list = list(entry["orderings"]["forward"]["candidate_id_to_content_hash"].values())
        rev_list = list(entry["orderings"]["reverse"]["candidate_id_to_content_hash"].values())
        assert fwd_list == list(reversed(rev_list)), f"{qid}: forward/reverse hash mismatch"
        # Verify no gold field present
        pool_str = json.dumps(entry["orderings"])
        assert "gold" not in pool_str.lower() or "gold_offline_only" in pool_str, \
            f"{qid}: possible gold leakage in ordering blob"
        checks[qid] = {"n_native": n_native, "n_b2": n_b2, "total": total,
                       "fallback_in_both": True, "fwd_rev_consistent": True}
    # Verify rubric prohibits vote-frequency inference (must not reward it)
    rubric = man["rubric"]["system_prompt"]
    assert "never infer or reward" in rubric.lower() or "vote_frequency_hidden" in json.dumps(man["rubric"]), \
        "Rubric does not forbid vote-frequency inference"
    # Verify gold_offline_only flag
    assert man["rubric"]["gold_offline_only"] is True
    assert man["rubric"]["vote_frequency_hidden"] is True
    assert man["rubric"]["origin_hidden"] is True
    assert man["status"] == "PREPARED_NOT_AUTHORIZED"
    return checks


def main() -> None:
    if LEDGER.exists() or OUT.exists():
        raise RuntimeError("Phase C already started; no automatic retry (delete ledger+responses to restart)")

    # 1. Load and verify manifest + archive
    man_path = P / "PHASE_C_MANIFEST.json"
    man = json.loads(man_path.read_text(encoding="utf-8"))
    arc = P / "PHASE_C_EVALUATOR_REQUESTS.jsonl.gz"
    arc_sha = hashlib.sha256(arc.read_bytes()).hexdigest()
    assert arc_sha == EXPECTED_ARC_SHA, f"Archive SHA mismatch: {arc_sha}"
    assert man["evaluator_archive_sha256"] == EXPECTED_ARC_SHA

    # 2. Candidate representation + gold isolation pre-flight
    rep_checks = _preflight_candidate_representation(man_path)
    print("Candidate representation check:", json.dumps(rep_checks, indent=2), flush=True)

    # 3. Load all 8 requests and verify
    rs = [json.loads(line) for line in gzip.open(arc, "rt", encoding="utf-8")]
    assert len(rs) == 8, f"Expected 8 requests, got {len(rs)}"
    actual_seq = [(r["question_id"], r["ordering"]) for r in rs]
    assert actual_seq == EXPECTED_SEQUENCE, f"Request ordering mismatch: {actual_seq}"
    assert all(r["question_id"] != "q057" for r in rs)

    for r in rs:
        b = r["request"]
        w = json.dumps(b, ensure_ascii=False).encode("utf-8")
        assert digest(b) == r["canonical_sha256"], f"Canon SHA mismatch on {r['question_id']} {r['ordering']}"
        assert hashlib.sha256(w).hexdigest() == r["wire_sha256"], f"Wire SHA mismatch"
        assert len(w) <= 256000, f"Wire limit exceeded: {len(w)}"
        assert b["model"] == EXPECTED_MODEL
        assert b["max_tokens"] == EVAL_MAX_TOKENS
        assert b["provider"]["only"] == ["wafer/us"]
        assert b["provider"]["allow_fallbacks"] is False
        # Gold labels must not appear as structured fields in evaluator user message
        user_msg = b["messages"][1]["content"]
        for bad in ("gold_answer", "gold_label", "correct_answer", "ground_truth"):
            assert bad not in user_msg.lower(), f"Gold field '{bad}' in evaluator user message for {r['question_id']}"
    print(f"All {len(rs)} request hashes verified. No gold in evaluator messages.", flush=True)

    # 4. Prior-committed accounting
    hb = HIST.read_bytes()
    hsha = hashlib.sha256(hb).hexdigest()
    hist = json.loads(hb)
    unres = [e for e in hist["entries"] if e["status"] not in ("completed", "cancelled")]
    assert len(unres) == 1 and Decimal(unres[0]["reserved_usd"]) == LIABILITY
    assert any(x[0] == "q057" for x in unres[0]["rows"])

    pb_bytes = PB_LEDGER.read_bytes()
    pb_sha = hashlib.sha256(pb_bytes).hexdigest()
    pb = json.loads(pb_bytes)
    pb_settled = sum(
        (Decimal(e["actual_cost_usd"]) for e in pb["entries"] if e["status"] == "completed"),
        Decimal("0"),
    )
    b2_bytes = B2_LEDGER.read_bytes()
    b2_sha = hashlib.sha256(b2_bytes).hexdigest()
    b2 = json.loads(b2_bytes)
    b2_settled = sum(
        (Decimal(e["actual_cost_usd"]) for e in b2["entries"] if e["status"] == "completed"),
        Decimal("0"),
    )
    prior_committed = LIABILITY + pb_settled + b2_settled
    assert prior_committed == Decimal("0.049915532"), f"Unexpected prior committed: {prior_committed}"
    print(f"Prior committed: ${prior_committed} / ${CAP} cap", flush=True)

    # 5. Endpoint live check
    with urllib.request.urlopen(
        f"https://openrouter.ai/api/v1/models/{EXPECTED_MODEL}/endpoints", timeout=30
    ) as f:
        ep_list = json.load(f)["data"]["endpoints"]
    ep_list = [x for x in ep_list if x.get("tag") == "wafer/us" and x.get("provider_name") == "Wafer"]
    assert len(ep_list) == 1
    ep = ep_list[0]
    assert ep["status"] == 0
    assert Decimal(ep["pricing"]["prompt"]) <= IN
    assert Decimal(ep["pricing"]["completion"]) <= ORATE
    assert int(ep["context_length"]) >= 1048576
    assert int(ep["max_completion_tokens"]) >= EVAL_MAX_TOKENS
    print(f"Endpoint live: wafer/us status={ep['status']} ctx={ep['context_length']}", flush=True)

    key = _load_openrouter_key()
    state: dict[str, Any] = {
        "status": "running",
        "cap_usd": str(CAP),
        "q057_liability_usd": str(LIABILITY),
        "prior_phase_b_settled_usd": str(pb_settled),
        "prior_phase_b2_settled_usd": str(b2_settled),
        "prior_committed_usd": str(prior_committed),
        "historical_ledger_sha256": hsha,
        "phase_b_ledger_sha256": pb_sha,
        "phase_b2_ledger_sha256": b2_sha,
        "manifest_sha256": hashlib.sha256(man_path.read_bytes()).hexdigest(),
        "archive_sha256": arc_sha,
        "representation_check": rep_checks,
        "entries": [],
    }
    save(state)

    for i, r in enumerate(rs):
        state = json.loads(LEDGER.read_text(encoding="utf-8"))
        assert hashlib.sha256(HIST.read_bytes()).hexdigest() == hsha
        assert hashlib.sha256(PB_LEDGER.read_bytes()).hexdigest() == pb_sha
        assert hashlib.sha256(B2_LEDGER.read_bytes()).hexdigest() == b2_sha

        if any(x["status"] not in ("completed", "cancelled") for x in state["entries"]):
            state["status"] = "stopped_uncertain"
            save(state)
            break

        committed = prior_committed + sum(
            (
                Decimal(x["actual_cost_usd"]) if x["status"] == "completed" else Decimal(x["reserved_usd"])
                for x in state["entries"]
                if x["status"] != "cancelled"
            ),
            Decimal("0"),
        )
        if committed + RES > CAP:
            state.update(status="stopped_cap", next_qid=r["question_id"], next_ordering=r["ordering"],
                         committed_usd=str(committed))
            save(state)
            print(f"STOP cap committed={committed}", flush=True)
            break

        w = json.dumps(r["request"], ensure_ascii=False).encode("utf-8")
        assert hashlib.sha256(w).hexdigest() == r["wire_sha256"]
        state["entries"].append({
            "question_id": r["question_id"],
            "ordering": r["ordering"],
            "request_sha256": r["canonical_sha256"],
            "wire_sha256": r["wire_sha256"],
            "reserved_usd": str(RES),
            "committed_before_usd": str(committed),
            "status": "reserved",
        })
        save(state)

        request = urllib.request.Request(
            "https://openrouter.ai/api/v1/chat/completions",
            data=w,
            method="POST",
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://wattbot2026.local",
                "X-Title": "CP-Phase-C-evaluator",
            },
        )
        start = time.monotonic()
        try:
            with urllib.request.urlopen(request, timeout=300) as f:
                response = json.load(f)
            usage = response.get("usage") or {}
            choice = (response.get("choices") or [{}])[0]
            cost = (
                Decimal(str(usage["cost"]))
                if usage.get("cost") is not None
                else Decimal(int(usage["prompt_tokens"])) * IN + Decimal(int(usage["completion_tokens"])) * ORATE
            )
            if not cost.is_finite() or cost < 0:
                raise ValueError("invalid cost")
            raw_content = (choice.get("message") or {}).get("content") or ""
            item = {
                "question_id": r["question_id"],
                "ordering": r["ordering"],
                "request_sha256": r["canonical_sha256"],
                "wire_sha256": r["wire_sha256"],
                "raw_content": raw_content,
                "finish_reason": choice.get("finish_reason"),
                "provider": response.get("provider"),
                "model": response.get("model"),
                "usage": usage,
                "actual_cost_usd": str(cost),
                "elapsed_seconds": round(time.monotonic() - start, 3),
                "response_id": response.get("id"),
            }
            with OUT.open("a", encoding="utf-8") as f:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")
                f.flush()
                os.fsync(f.fileno())
            state = json.loads(LEDGER.read_text(encoding="utf-8"))
            state["entries"][-1].update(
                status="completed",
                actual_cost_usd=str(cost),
                provider=item["provider"],
                response_id=item["response_id"],
                finish_reason=item["finish_reason"],
            )
            save(state)
            print(f"{i+1}/8 {r['question_id']} {r['ordering']} cost={cost}", flush=True)
            if item["provider"] != "Wafer" or item["model"] != EXPECTED_MODEL or cost > RES:
                state["status"] = "stopped_provider_model_or_cost"
                save(state)
                break
        except Exception as exc:
            state = json.loads(LEDGER.read_text(encoding="utf-8"))
            state["entries"][-1].update(status="uncertain", error_type=type(exc).__name__,
                                        error_msg=str(exc)[:200])
            state["status"] = "stopped_uncertain"
            save(state)
            print(f"STOP uncertain {type(exc).__name__}: {exc}", flush=True)
            break
    else:
        state = json.loads(LEDGER.read_text(encoding="utf-8"))
        state["status"] = "completed"
        save(state)

    print("FINAL", state["status"], flush=True)


if __name__ == "__main__":
    main()
