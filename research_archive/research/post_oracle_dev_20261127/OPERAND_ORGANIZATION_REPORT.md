# WP5 — Source-Grounded Operand Organization Report

**Date (UTC):** 2026-11-27  
**Implementation:** [`repro/post_oracle/operand_organization.py`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/repro/post_oracle/operand_organization.py)  
**Decision:** **`HOLD_CONSERVATIVE`** (authentic non-calculating extraction verified, but held because non-oracle disambiguation on `q009` remains unproven).

## 1. Design & Guardrails
- Extracts candidate numeric operands from visible `[ref_id=...]` spans ONLY, binding: `entity`, `metric`, `value`, `unit`, `scope`, `temporal_qualifiers`, `exclusions_or_caveats`, `source_ref_id`, `locator`, `verbatim_quote`, and `question_relation_type`.
- **Strict safety invariants:** `calculated_final_answer_included=False`, zero gold operands, zero per-question rules, zero S1 strict verification/abstention gates, bounded separate byte cap (`<= 3,200 B`).
- **Explicit ambiguity preservation:** When multiple sources report competing benchmarks (e.g., `q009`'s `patterson2021` / `chen2025grid` / `jegham2025` / `shehabi2024`), ALL grounded candidates are preserved with `ambiguous_or_multi_source_explicit=True`.

## 2. Offline 60q Audit Findings (WP8 Arm `B`)
- **Triggered:** `15/60` relational numeric questions (`60/60` original evidence preserved, mean `+153.8` tokens / `+640.8` bytes, `10` perfect `1.0` controls modified).
- **Why marked `HOLD`:** WP1 revealed that `q009 O3` implicitly supplied oracle source assignments (`patterson2021` + `jegham2025`). Because deployable `B` rightly refuses to hard-select a single source pair, there is not yet offline evidence that appending an un-disambiguated JSON candidate table improves `q009` without risking regressions on the `10` modified `1.0` controls.
