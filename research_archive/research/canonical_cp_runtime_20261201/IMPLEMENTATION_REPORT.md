# Canonical CP runtime implementation update

**Status: incomplete; no new profile is exposed.** The requested fresh-input Frozen CP baseline and candidate_v2 are not runnable through the official CLI. The existing native default remains unchanged. The code below is committed as independently tested components, not represented as the completed pipeline.

## New local commits

- `3c885e5` — canonical historical P0 request and parser contract in `wattbot/cp_p0_contract.py`.
- `3615667` — P0 dispatch and guarded repair composition in `wattbot/cp_planner.py`; transport and budget exceptions propagate.
- `5e143a7` — canonical tolerance-aware complete-link E5 and Layer 2 trigger in `wattbot/cp_tolerance.py`.
- `fd7b10f` — canonical opt-in scope v2 prompt in `wattbot/cp_scope_v2.py`.
- `6a5db87` — 59-exposed-question saved-pool tolerance score parity test.
- `f990aad` — `wattbot/cp_citation_lock.py`, `wattbot/cp_api_verifier.py`, and `wattbot/cp_layer2.py`, with unchanged parser/grounder injected rather than importing experimental runtime code.
- `ea5e64f` — injected sequential answer-stage orchestration in `wattbot/cp_inference.py`, including exact or tolerance vote, at most one Layer 2 call and serialization callback.

These are on `main`, alongside the previous eight commits. The original 145 status entries remain present; no unrelated file was staged, pushed or merged.

## Verification

The focused test command is:

```bash
PYTHONDONTWRITEBYTECODE=1 ../conda_envs/wattbot2026/bin/python -m pytest -q -p no:cacheprovider tests/test_cp_p0_contract.py tests/test_cp_scope_v2_canonical.py tests/test_cp_tolerance_canonical.py tests/test_cp_layer2_canonical.py tests/test_cp_inference_canonical.py tests/test_cp_fusion_canonical.py tests/test_cp_protected_canonical.py tests/test_cp_retrieval_canonical.py tests/test_cp_planner_canonical.py tests/test_cp_recovery_canonical.py tests/test_cp_context_canonical.py tests/test_cp_vote_canonical.py tests/test_cp_runtime_assembly.py tests/test_canonical_inference.py::test_all_profiles_use_one_class_and_exact_paid_dependencies tests/test_canonical_inference.py::test_cli_defaults_remain_feature_off_candidate tests/test_canonical_inference.py::test_run_budget_uses_existing_durable_transport_and_blocks_transport_override
```

Result: **55 passed in 2.07s**. Tests cover historical P0 parser equivalence, prompt hash, tolerance vote and 59-question score parity, citation ADD/REMOVE and answer lock, a mocked answer-stage flow including serializer callback and one verifier call, skip cases, dispatch failure propagation, and native default/budget guards. The dispatch and serializer were mock/injected; this does not test a complete official provider-to-serializer pipeline or actual reservation/settlement for CP.

Previously authenticated historical **59/59 post-retrieval request parity** remains evidence for the committed context packing boundary using saved upstream fixtures and historical recovery inputs. It does not establish newly integrated fresh retrieval, ranking or visual parity. Existing Exact E5 saved-pool selection matches 59/59; the new tolerance test has 0 wins, 59 ties and 0 losses in saved scores. These are separate results and not an integrated candidate_v2 score.

## Exact remaining gaps

- The native `wattbot/cp_retrieval.py:native_retrieval_receipt` only exposes retrieved identities; it does not provide historical depth-192 fusion ranking or the post-packing visible-node set. For the 22 exposed reconciled B5 fixture rows that recorded node IDs, a read-only scan of the historical recovery FTS found 1,386 of 1,648 node occurrences with a unique FTS document ID, 262 absent and none ambiguous. The fixture stores do not provide complete ranked fusion inputs or source-level mappings needed to prove equivalence; absence from this FTS alone does not mean the node was invalid. See `RETRIEVAL_IDENTITY_CHECK.json`. The historical builder and its actual node store must be integrated before claiming retrieval identity parity.
- The real historical `Builder.build` BD_C2 request renderer, C2 and figure-tie application, and conditional RAFR A1-E0 and V1 producers have not been wired to the official canonical runtime. Existing tests use injected synthetic components or saved post-retrieval requests, not live or mocked full upstream construction. The historical B5/RAFR code is available in `repro/stage18f/prepare_60q_a_vs_b5.py`, `repro/stage17/submit_pipeline.py`, and associated visual modules; translating and verifying their runtime contracts remains implementation work.
- The existing authoritative `wattbot/run_budget.py:RunBudget.call` rejects reasoning configurations other than `{'enabled': False}`. Historical P0 omits the reasoning field and frozen M1 and verifier use medium reasoning. An explicitly authorized profile-specific budget/protocol extension preserving existing defaults, provider limits, reservations and settlement is required before actual provider execution. The new answer-stage `dispatch` callback alone does not enforce a budget.
- The official profile resolver/CLI has not been wired to this chain. Existing parser/grounder and final serializer are injected only in focused tests; no full mocked official entrypoint run exists. There is no valid Frozen CP baseline or candidate_v2 invocation to report yet. Existing native preparation remains `python -m wattbot inference prepare --profile candidate --output outputs/runs/<fresh-run>`.

No paid calls, local model inference, protected-question exposure or Stage 19 access occurred. Spend remains $0.651491041 and the hard cap remains $0.750. Fresh retrieval and visual inference, matched end-to-end evaluation, and candidate_v2 integrated score all remain unmeasured.
