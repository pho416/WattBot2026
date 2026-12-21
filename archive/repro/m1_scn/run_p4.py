"""Authorized P4 (B2-guided Native Reasoning) sequential runner: 4 requests, no retries.

Shared hard cap: USD 0.12 (includes q057 liability + Phase B + Phase B2 + Phase C).
DeepSeek V4.1 Flash 1017 on wafer/us only.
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
PC_LEDGER = P / "PHASE_C_EXECUTION_LEDGER.json"
CP_ARC = P / "FROZEN_60_PINNED_REQUESTS.jsonl.gz"

LEDGER = P / "P4_EXECUTION_LEDGER.json"
OUT = P / "P4_RESPONSES.jsonl"
MANIFEST = P / "P4_B2_GUIDED_MANIFEST.json"
ARCHIVE = P / "P4_B2_GUIDED_REQUESTS.jsonl.gz"

CAP = Decimal("0.12")
LIABILITY = Decimal("0.008842312")
RES = Decimal("0.041844736")
IN = Decimal("0.000000036")
ORATE = Decimal("0.0000005")
EXPECTED_MODEL = "deepseek/deepseek-v4.1-flash-1017"
EXPECTED_COHORT = ["q009", "q029", "q004", "q086"]
EXPECTED_MAX_TOKENS = 8192


def save(state: dict[str, Any]) -> None:
    tmp = LEDGER.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(LEDGER)


def main() -> None:
    if LEDGER.exists() or OUT.exists():
        raise RuntimeError("P4 already started; no automatic retry")

    mbytes = MANIFEST.read_bytes()
    manifest = json.loads(mbytes)
    assert manifest["status"] == "PREPARED_NOT_AUTHORIZED"
    arc_sha = hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()
    assert arc_sha == manifest["p4_primary"]["request_archive_sha256"]

    rs = [json.loads(line) for line in gzip.open(ARCHIVE, "rt", encoding="utf-8")]
    assert [r["question_id"] for r in rs] == EXPECTED_COHORT
    assert all(r["question_id"] != "q057" for r in rs)

    cp_reqs = {r["question_id"]: r for r in (json.loads(l) for l in gzip.open(CP_ARC, "rt", encoding="utf-8"))}

    for r in rs:
        qid = r["question_id"]
        b = r["request"]
        w = json.dumps(b, ensure_ascii=False).encode("utf-8")
        assert digest(b) == r["canonical_sha256"]
        assert hashlib.sha256(w).hexdigest() == r["wire_sha256"]
        assert len(w) <= 256000
        # Native configuration verification
        assert b["model"] == EXPECTED_MODEL
        assert b["max_tokens"] == EXPECTED_MAX_TOKENS
        assert b["temperature"] == 0.0
        assert b["reasoning"] == {"effort": "medium"}
        assert b["provider"]["only"] == ["wafer/us"]
        assert b["provider"]["allow_fallbacks"] is False
        # Original CP evidence and contract verification
        cp_req = cp_reqs[qid]["request"]
        assert b["messages"][0]["content"] == cp_req["messages"][0]["content"]
        orig_prefix = cp_req["messages"][1]["content"][: -len("\n\nJSON Answer:")]
        assert b["messages"][1]["content"].startswith(orig_prefix)
        assert b["messages"][1]["content"].endswith("\n\nJSON Answer:")
        # Gold isolation check
        user_low = b["messages"][1]["content"].lower()
        for bad in ("gold_answer", "gold_label", "correct_answer", "ground_truth"):
            assert bad not in user_low, f"Gold field '{bad}' leaked into {qid}"

    # Reconcile all prior commitments
    hb = HIST.read_bytes()
    hsha = hashlib.sha256(hb).hexdigest()
    hist = json.loads(hb)
    unres = [e for e in hist["entries"] if e["status"] not in ("completed", "cancelled")]
    assert len(unres) == 1 and Decimal(unres[0]["reserved_usd"]) == LIABILITY

    pb_bytes = PB_LEDGER.read_bytes()
    pb_sha = hashlib.sha256(pb_bytes).hexdigest()
    pb_settled = sum(
        (Decimal(e["actual_cost_usd"]) for e in json.loads(pb_bytes)["entries"] if e["status"] == "completed"),
        Decimal("0"),
    )
    b2_bytes = B2_LEDGER.read_bytes()
    b2_sha = hashlib.sha256(b2_bytes).hexdigest()
    b2_settled = sum(
        (Decimal(e["actual_cost_usd"]) for e in json.loads(b2_bytes)["entries"] if e["status"] == "completed"),
        Decimal("0"),
    )
    pc_bytes = PC_LEDGER.read_bytes()
    pc_sha = hashlib.sha256(pc_bytes).hexdigest()
    pc_settled = sum(
        (Decimal(e["actual_cost_usd"]) for e in json.loads(pc_bytes)["entries"] if e["status"] == "completed"),
        Decimal("0"),
    )
    prior_committed = LIABILITY + pb_settled + b2_settled + pc_settled
    assert prior_committed == Decimal("0.067583240"), f"Unexpected prior committed: {prior_committed}"
    print(f"Pre-flight OK. Prior committed: ${prior_committed} / ${CAP} cap", flush=True)

    # Live Wafer endpoint check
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
    assert int(ep["max_completion_tokens"]) >= EXPECTED_MAX_TOKENS
    print(f"Endpoint live: wafer/us status={ep['status']} ctx={ep['context_length']}", flush=True)

    key = _load_openrouter_key()
    state: dict[str, Any] = {
        "status": "running",
        "cap_usd": str(CAP),
        "q057_liability_usd": str(LIABILITY),
        "prior_phase_b_settled_usd": str(pb_settled),
        "prior_phase_b2_settled_usd": str(b2_settled),
        "prior_phase_c_settled_usd": str(pc_settled),
        "prior_committed_usd": str(prior_committed),
        "historical_ledger_sha256": hsha,
        "phase_b_ledger_sha256": pb_sha,
        "phase_b2_ledger_sha256": b2_sha,
        "phase_c_ledger_sha256": pc_sha,
        "manifest_sha256": hashlib.sha256(mbytes).hexdigest(),
        "archive_sha256": arc_sha,
        "entries": [],
    }
    save(state)

    for i, r in enumerate(rs):
        state = json.loads(LEDGER.read_text(encoding="utf-8"))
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
            state.update(status="stopped_cap", next_qid=r["question_id"], committed_usd=str(committed))
            save(state)
            print("STOP cap", committed, flush=True)
            break

        w = json.dumps(r["request"], ensure_ascii=False).encode("utf-8")
        assert hashlib.sha256(w).hexdigest() == r["wire_sha256"]
        state["entries"].append({
            "question_id": r["question_id"],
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
                "X-Title": "CP-Phase-P4-B2-guided",
            },
        )
        start = time.monotonic()
        try:
            with urllib.request.urlopen(request, timeout=240) as f:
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
            print(f"{i+1}/4 {r['question_id']} cost={cost} committed={committed + cost}", flush=True)
            if item["provider"] != "Wafer" or item["model"] != EXPECTED_MODEL or cost > RES:
                state["status"] = "stopped_provider_model_or_cost"
                save(state)
                break
        except Exception as exc:
            state = json.loads(LEDGER.read_text(encoding="utf-8"))
            state["entries"][-1].update(status="uncertain", error_type=type(exc).__name__, error_msg=str(exc)[:200])
            state["status"] = "stopped_uncertain"
            save(state)
            print("STOP uncertain", type(exc).__name__, flush=True)
            break
    else:
        state = json.loads(LEDGER.read_text(encoding="utf-8"))
        state["status"] = "completed"
        save(state)

    print("FINAL", state["status"], flush=True)


if __name__ == "__main__":
    main()
