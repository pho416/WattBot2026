"""Focused unit tests for Stage 15 native reasoning runner, budget cap, and deterministic serialization."""
from __future__ import annotations

from decimal import Decimal
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from repro.stage15.stage15_runner import (
    ModelResponseError,
    Stage15BudgetLedger,
    build_arm_request_body,
    conservative_reservation_usd,
    parse_native_answer,
)

S15_DIR = ROOT / "outputs/research/stage15_native_reasoning/stage15_20261126"


def test_budget_ledger_enforces_hard_cap_and_reserve_floor(tmp_path: Path) -> None:
    ledger = Stage15BudgetLedger(path=tmp_path / "ledger.json", hard_cap=Decimal("2.00"))
    e1 = ledger.reserve(
        arm_id="A",
        cohort="dev",
        question_id="q1",
        model_id="m",
        wire_bytes=1000,
        max_tokens=100,
        reserved_usd=Decimal("1.20"),
        request_sha256="abc",
        reserve_floor_usd=Decimal("0.50"),
    )
    assert e1 == 1
    assert Decimal(ledger.summary()["unresolved_reservations_usd"]) == Decimal("1.20")
    assert Decimal(ledger.summary()["remaining_available_usd"]) == Decimal("0.80")

    # Reserving $0.35 would leave $0.45 < $0.50 reserve floor -> must raise RuntimeError!
    with pytest.raises(RuntimeError, match="budget cap exceeded"):
        ledger.reserve(
            arm_id="A",
            cohort="dev",
            question_id="q2",
            model_id="m",
            wire_bytes=1000,
            max_tokens=100,
            reserved_usd=Decimal("0.35"),
            request_sha256="def",
            reserve_floor_usd=Decimal("0.50"),
        )

    # Completing entry 1 at $0.10 frees up $1.10 of reservation
    ledger.settle(e1, status="completed", actual_cost_usd=Decimal("0.10"), meta={"finish_reason": "stop"})
    assert Decimal(ledger.summary()["confirmed_spend_usd"]) == Decimal("0.10")
    assert Decimal(ledger.summary()["unresolved_reservations_usd"]) == Decimal("0.00")
    assert Decimal(ledger.summary()["remaining_available_usd"]) == Decimal("1.90")

    # Exceeding hard cap must fail closed
    with pytest.raises(RuntimeError, match="budget cap exceeded"):
        ledger.reserve(
            arm_id="A",
            cohort="dev",
            question_id="q3",
            model_id="m",
            wire_bytes=1000,
            max_tokens=100,
            reserved_usd=Decimal("1.95"),
            request_sha256="ghi",
            reserve_floor_usd=Decimal("0.00"),
        )


def test_budget_ledger_timeout_stays_unresolved_while_http400_cancels(tmp_path: Path) -> None:
    ledger = Stage15BudgetLedger(path=tmp_path / "ledger.json", hard_cap=Decimal("2.00"))
    e_timeout = ledger.reserve(
        arm_id="A", cohort="dev", question_id="q1", model_id="m",
        wire_bytes=1000, max_tokens=100, reserved_usd=Decimal("0.25"),
        request_sha256="aaa", reserve_floor_usd=Decimal("0.00"),
    )
    ledger.settle(e_timeout, status="uncertain", meta={"error": "timeout"})
    assert Decimal(ledger.summary()["unresolved_reservations_usd"]) == Decimal("0.25")
    assert Decimal(ledger.summary()["remaining_available_usd"]) == Decimal("1.75")

    e_400 = ledger.reserve(
        arm_id="A", cohort="dev", question_id="q2", model_id="m",
        wire_bytes=1000, max_tokens=100, reserved_usd=Decimal("0.25"),
        request_sha256="bbb", reserve_floor_usd=Decimal("0.00"),
    )
    ledger.settle(e_400, status="cancelled", meta={"error": "HTTP 400 invalid parameter"})
    assert Decimal(ledger.summary()["unresolved_reservations_usd"]) == Decimal("0.25")
    assert Decimal(ledger.summary()["remaining_available_usd"]) == Decimal("1.75")


def test_conservative_reservation_math() -> None:
    pricing = {"prompt_per_token": Decimal("0.0000001"), "completion_per_token": Decimal("0.0000005")}
    est = conservative_reservation_usd(wire_bytes=140000, max_tokens=8192, pricing=pricing)
    # 140000/2.8 + 2048 = 52048 in * 1e-7 = 0.0052048; 8192 * 5e-7 = 0.004096 -> 0.0093008
    assert est == Decimal("0.009300800")


def test_parse_native_answer_boolean_and_unit_stripping() -> None:
    raw_yes = json.dumps({
        "explanation": "Linear relationship confirmed.",
        "answer": "Yes.",
        "answer_value": "Yes",
        "ref_id": ["zschache2025"],
    })
    p_raw = parse_native_answer(raw_yes, "In experiments, was the relationship linear?", "is_blank", deterministic_v2=False)
    p_v2 = parse_native_answer(raw_yes, "In experiments, was the relationship linear?", "is_blank", deterministic_v2=True)
    assert p_raw["answer_value"] == "Yes"
    assert p_v2["answer_value"] == "1"

    raw_false = json.dumps({
        "explanation": "1.58 matched 2018 average.",
        "answer": "False.",
        "answer_value": "False",
        "ref_id": ["patterson2021", "strubell2019"],
    })
    p_f2 = parse_native_answer(raw_false, "An early estimate assumed 1.58; was that materially wrong?", "is_blank", deterministic_v2=True)
    assert p_f2["answer_value"] == "0"

    raw_pct = json.dumps({"explanation": "53%", "answer": "53%", "answer_value": "53%", "ref_id": ["doc1"]})
    p_pct = parse_native_answer(raw_pct, "What share?", "percent", deterministic_v2=True)
    assert p_pct["answer_value"] == "53"


def test_parse_native_answer_tolerant_json_recovery_and_fail_closed() -> None:
    malformed = (
        '```json\n{\n'
        '  "explanation": "Because answer_unit is "is_blank", no unit applies.",\n'
        '  "answer": "True.",\n'
        '  "answer_value": "True",\n'
        '  "ref_id": ["argerich2026"]\n'
        '}\n```'
    )
    with pytest.raises(ModelResponseError):
        parse_native_answer(malformed, "True or False: X?", "is_blank", deterministic_v2=False)

    recovered = parse_native_answer(malformed, "True or False: X?", "is_blank", deterministic_v2=True)
    assert recovered["answer_value"] == "1"
    assert recovered["ref_id"] == "['argerich2026']"

    # Missing answer_value must still fail closed even with deterministic_v2=True
    with pytest.raises(ModelResponseError):
        parse_native_answer("Not JSON at all", "Question?", "is_blank", deterministic_v2=True)


def test_build_arm_request_body_preserves_messages_byte_identically() -> None:
    base = {"messages": [{"role": "system", "content": "SYS"}, {"role": "user", "content": "USR"}]}
    body = build_arm_request_body(base, model_id="deepseek/deepseek-v4.1-flash-1017", reasoning_enabled=True, reasoning_effort="medium", max_tokens=8192, temperature=0.0)
    assert body["messages"] == base["messages"]
    assert body["reasoning"] == {"effort": "medium"}
    assert body["max_tokens"] == 8192


def test_frozen_cohorts_non_overlapping_and_config_frozen() -> None:
    dev = json.loads((S15_DIR / "DEV_COHORT_FROZEN.json").read_text(encoding="utf-8"))
    ind = json.loads((S15_DIR / "IND_VAL_COHORT_FROZEN.json").read_text(encoding="utf-8"))
    mm = json.loads((S15_DIR / "MULTIMODAL_COMPAT_FROZEN.json").read_text(encoding="utf-8"))
    cfg = json.loads((S15_DIR / "STAGE15_FROZEN_CONFIG.json").read_text(encoding="utf-8"))

    assert dev["n"] == 24
    assert ind["n"] == 15
    assert mm["n"] == 6
    dev_ids = {x["question_id"] for x in dev["items"]}
    ind_ids = {x["question_id"] for x in ind["items"]}
    assert dev_ids.isdisjoint(ind_ids)
    assert cfg["frozen_before_independent_validation"] is True
