"""Authorized Phase B2 candidate experiment: single sequential pass, no retries."""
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
LEDGER = P / "PHASE_B2_EXECUTION_LEDGER.json"
OUT = P / "PHASE_B2_RESPONSES.jsonl"

CAP = Decimal("0.10")
LIABILITY = Decimal("0.008842312")
RES = Decimal("0.045940736")
IN = Decimal("0.000000036")
ORATE = Decimal("0.0000005")
EXPECTED_MODEL = "deepseek/deepseek-v4.1-flash-1017"
EXPECTED_COHORT = ["q009", "q029", "q004", "q086"]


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
        raise RuntimeError("Phase B2 already started; no automatic retry")

    mbytes = (P / "PHASE_B2_MANIFEST.json").read_bytes()
    manifest = json.loads(mbytes)
    arc = P / "PHASE_B2_REQUESTS.jsonl.gz"
    assert hashlib.sha256(arc.read_bytes()).hexdigest() == manifest["request_archive_sha256"]
    assert manifest["status"] == "PREPARED_NOT_AUTHORIZED"
    assert Decimal(manifest["budget"]["per_request_conservative_reservation_usd"]) == RES

    rs = [json.loads(line) for line in gzip.open(arc, "rt", encoding="utf-8")]
    assert [r["question_id"] for r in rs] == EXPECTED_COHORT
    assert all(r["question_id"] != "q057" for r in rs)

    for r in rs:
        b = r["request"]
        w = json.dumps(b, ensure_ascii=False).encode("utf-8")
        assert digest(b) == r["canonical_sha256"]
        assert hashlib.sha256(w).hexdigest() == r["wire_sha256"]
        assert len(w) <= 256000
        assert b["model"] == EXPECTED_MODEL
        assert b["max_tokens"] == 16384
        assert b["provider"]["only"] == ["wafer/us"]
        assert b["provider"]["allow_fallbacks"] is False
        assert Decimal(str(b["provider"]["max_price"]["prompt"])) == Decimal("0.036")
        assert Decimal(str(b["provider"]["max_price"]["completion"])) == Decimal("0.5")

    hb = HIST.read_bytes()
    hsha = hashlib.sha256(hb).hexdigest()
    hist = json.loads(hb)
    unres = [e for e in hist["entries"] if e["status"] not in ("completed", "cancelled")]
    assert len(unres) == 1 and Decimal(unres[0]["reserved_usd"]) == LIABILITY
    assert any(x[0] == "q057" for x in unres[0]["rows"])

    pb_bytes = PB_LEDGER.read_bytes()
    pb_sha = hashlib.sha256(pb_bytes).hexdigest()
    pb = json.loads(pb_bytes)
    assert all(e["status"] in ("completed", "cancelled") for e in pb["entries"])
    pb_settled = sum(
        (Decimal(e["actual_cost_usd"]) for e in pb["entries"] if e["status"] == "completed"),
        Decimal("0"),
    )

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
    assert int(ep["max_completion_tokens"]) >= 16384

    key = _load_openrouter_key()
    state: dict[str, Any] = {
        "status": "running",
        "cap_usd": str(CAP),
        "q057_liability_usd": str(LIABILITY),
        "prior_phase_b_settled_usd": str(pb_settled),
        "historical_ledger_sha256": hsha,
        "phase_b_ledger_sha256": pb_sha,
        "manifest_sha256": hashlib.sha256(mbytes).hexdigest(),
        "entries": [],
    }
    save(state)

    for i, r in enumerate(rs):
        state = json.loads(LEDGER.read_text(encoding="utf-8"))
        assert hashlib.sha256(HIST.read_bytes()).hexdigest() == hsha
        assert hashlib.sha256(PB_LEDGER.read_bytes()).hexdigest() == pb_sha
        if any(x["status"] not in ("completed", "cancelled") for x in state["entries"]):
            state["status"] = "stopped_uncertain"
            save(state)
            break

        committed = LIABILITY + pb_settled + sum(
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
                "X-Title": "CP-Phase-B2-candidates",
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
            print(f"{i+1}/{len(rs)} {r['question_id']} cost={cost} committed={committed + cost}", flush=True)
            if item["provider"] != "Wafer" or item["model"] != EXPECTED_MODEL or cost > RES:
                state["status"] = "stopped_provider_model_or_cost"
                save(state)
                break
        except Exception as exc:
            state = json.loads(LEDGER.read_text(encoding="utf-8"))
            state["entries"][-1].update(status="uncertain", error_type=type(exc).__name__)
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
