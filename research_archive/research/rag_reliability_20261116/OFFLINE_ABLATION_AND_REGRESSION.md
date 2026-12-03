# Offline ablation and regression record

## Scope

No paid call or final 317-question run occurred. This report uses synthetic deterministic tests and read-only saved request/response artifacts. It does not access locked development labels, frozen validation labels, hidden test answers, or answer keys. q222/q243/q133 are exposed smoke diagnostics, not independent validation.

## A/B/C ordering ablation on the same saved q243 context

This is an **assembly-only** ablation over the exact saved second fresh proof request. Control and existing candidate both have `evidence_ordering=false`; under a fixed selected packet list their order is the same. The new candidate row calls the deterministic ordering function locally and does not invoke the proof model.

| Variant | Evidence packets | Dodge page 7 position | Serialized user chars | Packet IDs / provenance | Model calls |
| --- | ---: | ---: | ---: | --- | ---: |
| A. Original control ordering | 54 | 49 | 172,981 | 54/54 retained | 0 |
| B. Existing candidate ordering | 54 | 49 | 172,981 | 54/54 retained | 0 |
| C. Candidate + evidence ordering | 54 | 6 | 172,977 | 54/54 retained, packet content/source metadata unchanged | 0 |

The four-character reduction comes only from dropping `In` from the optional entity list. Ordering changes source sequence; it does not shorten evidence. Token counts were not estimated because the model tokenizer is not part of the safe test subset. The configured 512,000-byte request limit and 1,048,576-token guard are unchanged.

## Fresh and historical q243 outcomes are not a paired inference experiment

| Record | Proof context | Result | What the comparison means |
| --- | --- | --- | --- |
| Latest fresh candidate E2E | Attempt 1: 48 packets/13 docs, no page 7, 148,665 user chars. Attempt 2: 54/13, page 7 at 49/54, 172,981 chars. Same system-prompt hash used by the historical pilot. | Both raw responses say `insufficient`; final verification abstains. | Real fresh native/retrieval and proof execution; request 20 contains the complete relation. This is the current failure being diagnosed. |
| Earlier paid pilot control | 66 packets/18 docs, page 7 at 61/66, 190,010 user chars; proof request hash `85e25d1a527d613cb14cbd293dcfe5e4054beca4df0a7a2ffb081e27bc6ae3d9`. | Answer `6100000000` with Dodge citation. | Paid proof head over authenticated saved native context plus candidate geometry evidence; `fresh_native_inference=false`, `fresh_retrieval=false`. |
| Earlier paid pilot candidate | Same request hash, same 66 packet set and page-7 position as control. | Answer `6100000000` with Dodge citation. | Same proof input hash yielded a different raw response from the control call, yet both answered. This indicates output variability even with the same serialized request. |
| Offline saved-response replay | 71 packets, page 7 at 66/71, 246,848 prompt chars; reuses saved fresh responses and runs no new model calls. | Replayed fresh response remains `insufficient`. Independently supplied historical proof passes the strict source-bound verifier. | Confirms the old proof is source-verifiable against the replayed evidence. It does not measure how a fresh model call would respond. |
| C. Ordered fresh prompt assembly | Same 54 packets as latest fresh attempt 2; page 7 moved 49 -> 6. | Not inferred. | Deterministic assembly improvement only; no fresh accuracy result. |

The pilot success at a similar, even later normalized position and with more context rejects the simple claim that q243 failed solely because page 7 was late or the context was large. Control and candidate in that paid pilot had the same request hash, while their model responses differed; both answered. Retrieval/evidence contents differ from the fresh E2E run, so a controlled source-content comparison is still needed. The saved response replay and historical proof verifier are not fresh generation.

## Deterministic regression coverage

Command:

```text
python -m pytest tests/test_evidence_ordering.py tests/test_scientific.py tests/test_evidence_selection.py tests/test_source_selection.py tests/test_operand_verification.py -q
```

Result after the final negative control: **58 passed in 0.49s**. A separate canonical profile contract test passed (**1 passed in 0.12s**).

| Required control | Offline evidence |
| --- | --- |
| Wrong model/family value and version/scope | `test_versioned_entity_cannot_use_family_number`; exact source anchor checks in operand-verification tests. |
| Wrong study / cross-document join without a verified common entity | `test_scope_quote_fabrication_and_cross_document_binding_rejected`; ordering preserves document groups and never combines packet text. |
| Relevant documents but missing requested operand/role | `test_complete_division_and_missing_operand_role`; missing role fails evidence evaluation. |
| Distractor-heavy prompt and late relevant packet | `test_relevance_order_promotes_same_study_relation_without_cross_study_join`; same context still retains all distractors and packet IDs. |
| Context/request budget fallback | `test_prompt_reordering_preserves_content_and_checks_request_budget` and `test_budget_rejection_falls_back_to_original_order_and_never_drops_packet`. |
| Exact numeric unit, magnitude, scope and table bindings | `test_exact_numeric_span_and_adjacent_units_prevent_borrowing`; operand-verification wrong-unit/wrong-metric tests; table packet atomicity test. |
| Single-source and table answer style | Existing synthetic single-source H100-style packet test and q222-style table packet integrity test pass. These prove source packet preservation, not live answers. |
| Legitimate abstention / insufficient proof | `test_ordering_does_not_turn_an_insufficient_reply_into_an_answer` uses a missing model-to-load link and asserts the strict source-bound path still raises unresolved proof; the ordering layer does not change answer evaluators or verifier policy. |
| Production default | `test_all_canonical_profiles_keep_ordering_off_by_default`; the canonical profile compatibility regression also passes. |

The negative controls show that ranking alone does not accept unsupported cross-source relations; they do not establish calibration of model sufficiency judgments.

## Full suite status and labels

- Baseline: **423 collected, 10 collection errors** before implementation.
- After implementation: **426 collected, 10 collection errors**. A full `pytest -q` attempt fails in collection for missing `dotenv`, `bm25s`, and `pymupdf`; no test bodies run in the full-suite attempt.
- No regression PASS is claimed for the full suite. Package installation was prohibited and none was attempted.
- No locked or frozen labels were read. Historical q222/q133 saved smoke results remain as before; no fresh smoke or answer scoring was run.
- The saved fresh smoke records q222 correct at `24.705148514851485…` with `gao2025` and q133 correct as `H100` with `griggs2024`; these exposed outcomes were not rerun because that would dispatch inference. Synthetic table and single-source regression tests passed.
