"""Stage 18D — Deterministic Numerical Execution (Python Decimal) & Precision Provenance.

Preserves original raw values, normalized values, units, source references, operation sequence,
precision, and rounding policy. Never mutates already-verified arithmetic.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from typing import Any, Mapping, Sequence


@dataclass(frozen=True)
class NumericOperand:
    operand_id: str
    raw_value: str
    normalized_value: str
    unit: str
    source_ref: str
    evidence_id: str | None = None
    entity: str | None = None
    metric: str | None = None
    source_precision_digits: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def decimal_precision_digits(raw: str) -> int:
    s = (raw or "").strip().replace(",", "").rstrip("%")
    if "e" in s.lower():
        s = s.lower().split("e", 1)[0]
    if "." not in s:
        return 0
    return len(s.split(".", 1)[1])


def parse_decimal_strict(raw: str) -> Decimal:
    s = (raw or "").strip().replace(",", "")
    if not s:
        raise ValueError("Empty numeric operand")
    try:
        return Decimal(s)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid Decimal operand: {raw!r}") from exc


def execute_deterministic_operation(
    op: str,
    operands: Sequence[NumericOperand],
    *,
    output_unit: str,
    rounding_decimals: int | None = None,
    rounding_policy: str = "exact_unrounded",
) -> dict[str, Any]:
    """Deterministically execute a numerical operation with Python Decimal and full provenance."""
    if not operands:
        raise ValueError("At least one operand is required")
    vals = [parse_decimal_strict(o.normalized_value) for o in operands]
    with localcontext() as ctx:
        ctx.prec = 40
        if op == "identity":
            if len(vals) != 1:
                raise ValueError("identity requires 1 operand")
            res = vals[0]
        elif op == "add":
            res = sum(vals, Decimal(0))
        elif op == "subtract":
            if len(vals) != 2:
                raise ValueError("subtract requires 2 operands")
            res = vals[0] - vals[1]
        elif op == "abs_difference":
            if len(vals) != 2:
                raise ValueError("abs_difference requires 2 operands")
            res = abs(vals[0] - vals[1])
        elif op == "multiply":
            res = Decimal(1)
            for v in vals:
                res *= v
        elif op in ("divide", "ratio"):
            if len(vals) != 2 or vals[1] == 0:
                raise ValueError("divide/ratio requires 2 operands with non-zero denominator")
            res = vals[0] / vals[1]
        elif op == "percent_change":
            if len(vals) != 2 or vals[0] == 0:
                raise ValueError("percent_change requires 2 operands with non-zero baseline")
            res = ((vals[1] - vals[0]) / vals[0]) * Decimal(100)
        elif op == "min":
            res = min(vals)
        elif op == "max":
            res = max(vals)
        else:
            raise ValueError(f"Unsupported deterministic op: {op!r}")

    exact_str = format(res.normalize(), "f")
    if "." in exact_str:
        exact_str = exact_str.rstrip("0").rstrip(".") or "0"

    if rounding_decimals is not None:
        q = Decimal("1") if rounding_decimals == 0 else Decimal("1." + "0" * rounding_decimals)
        displayed = str(res.quantize(q, rounding=ROUND_HALF_UP))
        policy = f"ROUND_HALF_UP({rounding_decimals}dp)"
    else:
        displayed = exact_str
        policy = rounding_policy

    return {
        "operation_sequence": [op],
        "operands": [o.to_dict() for o in operands],
        "exact_value": exact_str,
        "displayed_value": displayed,
        "output_unit": output_unit,
        "source_precision_digits": [decimal_precision_digits(o.raw_value) for o in operands],
        "displayed_precision_digits": decimal_precision_digits(displayed),
        "rounding_policy": policy,
        "source_refs": [o.source_ref for o in operands],
        "executor": "python_decimal_40_prec",
    }
