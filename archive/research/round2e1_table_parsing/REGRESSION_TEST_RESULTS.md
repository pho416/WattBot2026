# Offline regression results

Full suite: **462 passed, 3 warnings in 23.12 seconds**. All 448 previously passing tests remain passing; 14 new structural/source-proof checks passed. Warnings are the existing official scorer's pandas join deprecation; Score.py was not modified.

Initial focused suite (before two additional structural tests): 70 passed in 9.72 seconds. Full final output: [full_tests.log](./full_tests.log). Editor diagnostics report no errors in the added test/inspection files.

| Check | Result | Meaning |
| --- | --- | --- |
| Raw suffixes `50.5a`, `50.5b`, `50.5kg`, `50.5unknown` | PASS: not silently accepted | No unsupported suffix stripping; **not** a positive footnote parser result |
| Previously correct unmarked table values / equivalent Decimal assertions | PASS | Numeric value, unit header and Decimal result unchanged |
| Mutated marked cell without table-local note receipt | PASS: rejected | Source-integrity guard cannot be bypassed |
| Real q222 body-cell raw text and geometry | PASS | Both numeric strings and their original column-5 coordinates survive |
| Real q222 malformed external header and missing caption/notes | PASS: blocker observed | Structural acceptance gate **FAIL/HOLD**, not repaired |
| Real q222 `50.5a` scientific proof | PASS: rejection reproduced | Complete correct operand verification still unsupported |
| Real q222 company-vs-model columns | PASS: distinction preserved | No silent first-column model substitution |
| Adjacent caption injection into native packet | PASS: rejected | Unit/caption provenance cannot be borrowed by mutating a native packet |
| q243 / q133 saved proofs on fixed A context | PASS | Existing operand verification accepts them; submission payload and original evidence packets unchanged |
| Existing generic wrong-unit/header, multi-document, scope, model-generation, caption and arithmetic tests | PASS | Previously passing safeguards remain intact |

Tests clear provider key environment variables and set Hugging Face / Transformers offline mode. No paid request was launched; no dataset parsing, native index search, model download or reindex occurred. Actual original-page table detection was used, not mocked geometry for q222. Synthetic fixture successes are not independent evidence of answer accuracy.

The source review's four detector calls are **per recorded diagnostic invocation**; exploratory inspections and pytest page extraction are additional offline work. No total full-suite detector count was instrumented. Model context, inference cost and token usage are unchanged because no production adapter was integrated and no model request occurred.

## Acceptance outcome

Safety and regression tests pass. **The requested correct-footnote/correct-Gao-binding acceptance gate does not pass.** This distinction is why the candidate remains HOLD rather than being declared pilot-ready.
