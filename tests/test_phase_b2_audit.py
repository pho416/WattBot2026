"""Focused unit tests for the separate Phase B2 offline audit."""
from __future__ import annotations

from repro.m1_scn.audit_phase_b2_offline import verify_general_equation


def test_verify_general_equation_handles_equations_ranges_and_units() -> None:
    eq_ok = verify_general_equation("1,287,000 / 10,791 = 119.3", 119.3)
    assert eq_ok["status"] == "valid"
    assert eq_ok["arith_ok"] is True

    eq_bad = verify_general_equation("1,287,000 / 10,791 = 999.0", 999.0)
    assert eq_bad["status"] == "incorrect_arithmetic"
    assert eq_bad["arith_ok"] is False

    rng_ok = verify_general_equation("1,287,000 / 11,000 to 1,287,000 / 10,000", [117.0, 128.7])
    assert rng_ok["status"] == "valid"
    assert rng_ok["arith_ok"] is True

    unit_ok = verify_general_equation("377,685 MWh / 35,000 households", 10.791, allow_known_unit_tokens=True)
    assert unit_ok["status"] == "valid"
    assert unit_ok["arith_ok"] is True

    unknown_ident = verify_general_equation("foo / bar", 1.0, allow_known_unit_tokens=True)
    assert unknown_ident["status"] == "unsupported_expression"
    assert unknown_ident["arith_ok"] is False
