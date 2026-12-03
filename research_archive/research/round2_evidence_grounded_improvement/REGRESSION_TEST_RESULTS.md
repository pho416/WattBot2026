# Regression results

**154 passed in 1.17s.** Final command (offline only):

```bash
.venv/bin/python -m pytest tests/test_question_page_recovery.py tests/test_kohaku_production.py tests/test_evidence_selection.py tests/test_source_selection.py tests/test_scientific.py tests/test_scientific_policy.py tests/test_answer_serialization.py tests/test_submission.py tests/test_api_budget.py -q
```

Raw final output: [regression_tests_final.log](./regression_tests_final.log).
Prior gap-check suite: 144 passing cases. Current extension adds ten cases.
First current run: 150 passed/4 failed because the new fixtures supplied a duplicate
`evidence_id` keyword to an existing helper. Corrected fixture construction, not
runtime evidence logic; the original failed run is retained in regression_tests.log.

## Coverage and what each result means

| Requirement | Test/coverage | Result/qualification |
|---|---|---|
| Missing relevant passage/operand | `test_real_source_proof_recovers_missing_operand_in_production_callback` | Two deterministic completions through real source proof and production callback yield 4 kWh with correct source/page; no actual LLM answer measurement. |
| Missing denominator | `test_missing_denominator_remains_unanswered_after_recovery` | No invented operand; explicit native abstention preserved after invalid proofs. |
| Wrong original page | `test_wrong_page_cannot_supply_an_operand_from_another_page` | Page-2 number cannot be taken from page-1 packet; corrected evidence ID binds page 2. |
| Wrong rate scenario | Existing `test_entity_requires_the_question_rate_not_a_nearby_scenario` and scoped hierarchy test | Wrong range rejected; exact-range native recovery preserved. Not a general scenario classifier. |
| Wrong entity/year | `test_scope_distractor_saturation_is_an_explicit_candidate_limitation`; parametrized `test_source_membership_is_not_general_year_or_entity_entailment` | Tests **reproduce limitations**. Passing these tests does not mean wrong entity/year is prevented. |
| Wrong table header | `test_wrong_table_header_unit_is_still_rejected` plus existing cell/row-label tests | Numeric value under liters header cannot be bound as kWh. Same-unit wrong semantic header is not universally detected. |
| Context overflow | `test_actual_request_context_bound_rejects_addition_without_erasing_base` and existing byte-cap tests | Real request bound rejects new packet; existing evidence unmodified. |
| Duplicate/cycle/caps | Existing dedup, node/document/packet/byte cap and cycle tests | Deterministic bounded complement; no new model/index calls. |
| Contradictory evidence | `test_unhelpful_or_conflicting_context_does_not_manufacture_answer` | Both packets preserved; injected insufficient proof remains insufficient. Does not claim automatic contradiction detection. |
| Citation provenance | New wrong-page/distractor citation tests and existing original text/hash/context tests | Used facts retain doc/page/hash; unused distractor document not automatically cited. |
| Already-correct proof | `test_accepted_proof_does_not_trigger_recovery` plus existing Boolean/pair/zero/serializer tests | Accepted proof avoids recovery entirely; original answer preserved. |
| Unhelpful recovery fallback | New missing-denominator/conflict tests and existing fallback tests | Existing `unverified_native_fallback` semantics preserved; may remain a native answer or scientific abstention, never claimed freshly verified. |
| Flag/promotion gates | Existing strict-policy and flag-off tests | Defaults off; strict controlled experiment required; frozen source-hash receipts not overwritten. |

Editor diagnostics reported no problems in the edited test file or new offline
verification script. This is a focused suite, not a claim that the entire historical
repository test suite is green or that deterministic fixtures measure generalization.

## Integrity

[OFFLINE_RESULTS.json](./OFFLINE_RESULTS.json) verifies the original CSV, 317
checkpoint hashes, frozen protocol, 2689 archived historical files (excluding two
previously edited runtime sources), other pinned sources/data/index hashes and
native DB before/after. Both candidate runtime sources match the previous
gap-check hashes; current task changes only tests and new research artifacts.
No protected answer files, new inference or changed accounting required.
