# Stage 18D — Operand, Scope Binding & Claim-Level Citation Report (Workstream A)

Status: **PASS (Observational Mode — Zero New Abstention Gates, Answer Contract V2 Disabled)**.

## 1. Existing Components Reused
- `wattbot/contracts.py::AnswerProof` — certificate structure (`facts`, `expression`, `claims`, `citations`, `scope_checks`).
- `wattbot/operand_verification.py::verify_operand_bindings` & `wattbot/scope_selection.py::ScopeSelector` — operand/scope/scenario vocabulary and demand-dependent role semantics (without reviving the legacy proof head's hard abstention gate).
- `repro/stage15/stage15_runner.py::parse_native_answer(deterministic_v2=True)` — Stage 18A deterministic serializer integrated verbatim.
- Python `Decimal` (`prec=40`, `repro/stage18d/numerical_executor.py`) — deterministic execution preserving raw value, normalized value, unit, source reference, operation sequence, source precision, and rounding policy.

## 2. Demand-Dependent Scope Validation (`evaluate_demand_dependent_scope`)
- **Required & verified:** eligible for certification (e.g., `q252` `time=['2024']` verified while unspecified `geography` stays `not_required_or_unspecified` and does NOT block).
- **Required & unknown:** flagged `not_certified_required_scope_unknown` (observational only; never forces abstention).
- **Conflicting:** flagged `not_certified_scope_conflict` and prevents unsupported merging.
- **Qualitative / abstention answers:** represented without inventing numerical operations (`operand_bindings=[]`, `numerical_execution=None`).

## 3. Offline Replay Over All 17 Stage 18 Audited Cases (`STAGE18D_NUMERICAL_VALIDATION.csv` & `STAGE18D_CITATION_VALIDATION.csv`)
- **14/14 non-abstention cases:** passed deterministic citation integrity (`valid metadata doc_ids`, `all cited docs in visible_ref_ids`, `0 unsupported claims`, `0 NA bluffs`), while explicitly recording `semantic_verification_performed=False` and `llm_verifier_called=False` (citation ID existence is NEVER treated as proof of semantic support).
- **3/3 abstention cases (`q189`, `q252`, `q410`):** classified `abstention_clean` (no NA citation bluffs).
- **Serialization controls (`q171`, `q515`):** both pass official `Score.py` (`100,000 -> 100000`, `15,14.6 -> (15,14.6)`, `val_ok=True`).
- **`q052` precision audit:** Table 2 reports `2.907` kWh (`3dp`) while gold is `2.9` (`1dp`). Under `Score.py` tolerance `1e-3`, `|2.907 - 2.9| = 0.007 > 0.0029`, so `val_ok_exact=False` and `val_ok_1dp=True`. **No arithmetic hack applied**; deferred to Stage 18E N1 precision provenance investigation.
