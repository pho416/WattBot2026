# Canonical CP implementation update

**Status: PARTIAL.** Verified primitives have been committed, but there is still no working canonical Frozen CP baseline or candidate_v2 profile. No default production profile was changed. Source implementations exist for the remaining historical stages, so this is unfinished integration rather than a claim that the underlying algorithms are unavailable.

## Scoped local commits

- `94610013dabf0107585d6f765444ea8041488999` — canonical post-retrieval CP context construction and tests.
- `a7184e3aa6cf8cc6a65f9fc2c63df87760a3e583` — exact adaptive E5 voting and tests.
- `c952c05f583a2555a81fe3eab826ec70ec2c4ce3` — guarded planner repair and differential tests.
- `c8de30a55cfa5ae0e064d38a988167dd9bf0f393` — native retrieval identity adapter and tests.
- `6fe98fca63b113e851f0f1b3ab1f8c48c2cdb934` — selective evidence recovery, question-requirement extraction, sentence stitching, and tests.
- `0589df2d3d3094ba95dd444df0f202adacaf2801` — protected post-pack expansion and tests.
- `3c9758801f1fa4a004afb35808c3672f41ec5e6c` — fusion-preserving evidence packing and tests.
- `af8572e585f22d1bfd578747208cdbe772da5099` — composition of fusion selection and protected expansion.

All commits are local on `main`; no push or merge occurred. The original 145 working-tree status entries compare exactly to the previous manifest, and the index is empty. No unrelated changes were staged.

## What is connected and checked

`wattbot.cp_retrieval.native_retrieval_receipt` extracts node identities, document identities, text and metadata from native retrieval snippets; it does not mislabel all retrieved nodes as actually packed visible nodes. `wattbot.cp_planner.apply_guarded_planner_repair` reproduces the historical pure repair logic given P0 queries. `wattbot.cp_fusion_packer_v2.select_protected_fusion` composes historical V2 fusion selection with protected sentence expansion, using caller-supplied ranking, node lookup, candidates and packing budget. `wattbot.cp_recovery.make_cp_recoverer` connects canonical R-v2 recovery to `construct_cp_from_runtime_inputs`, using a caller-supplied read-only FTS index.

The historical R-v2 selector uses the question and unit, visible source and node IDs, visible text and the FTS index. It does not consume gold labels, saved per-question decisions or manually selected answer evidence. The canonical selector's full output and receipt match the historical selector on **59/59** exposed fixture inputs; see `CP_CANONICAL_RECOVERY_PARITY.json`. This is a selector replay using saved pre-R intermediate inputs, not fresh retrieval. The existing post-retrieval construction replay was **59/59** request matches, and exact adaptive E5 replay was **59/59** selected-response/stopping matches. Only 22/59 upstream fixture rows recorded the node identity field, and missing node identities in the historical replay were supplied as empty lists: these checks do not establish fresh retrieval identity parity.

Synthetic focused checks exercise the composed fusion/expansion and constructor/recovery stages. They are not a full mocked provider-to-serializer execution and do not establish request parity for fresh inputs. No fresh retrieval, visual model, or provider inference was run.

## Remaining implementation

1. The native `wattbot.kohaku_live.pipeline` produces retrieval snippets, but its standard native path does not produce the authenticated B5 dense backbone, lexical/fused candidate ranks and query/rank receipts expected by the historical CP packer. The historical connection is in `repro/stage18f/prepare_60q_a_vs_b5.py` and `repro/stage17/submit_pipeline.py`; the canonical adapter is not wired into that actual builder. Port and connect the builder and C2 request renderer, preserving the historical rank tracking and context contract.
2. `repro/stage17/submit_pipeline.py:_generate_live_planner_plan` generates P0 output, but a canonical P0 generation/parser path and authoritative budgeted-provider integration have not been connected to the new repair primitive.
3. The historical RAFR and visual producer path, including `repro/stage17/live_visual_runtime.py` and the V1 observations, has not been ported and connected to the canonical runtime. An actual authenticated visual decision/receipt is needed; an absent fixture is not an explicit no-visual decision.
4. The canonical profile/CLI, complete orchestration, original M1 effective request construction, exact adaptive call loop, final parser/grounder/serializer and shared budget wiring still need to be integrated and tested end to end. Candidate_v2's scope prompt, tolerance policy, citation verifier and one-call lock path also remain unported and unwired. None of these profiles is advertised as functional.
5. No complete canonical integrated candidate replay or score is available. Compatible final-answer-specific verifier artifacts and complete adaptive trajectories are required. The known q029, q052, q176 and q150 limitations remain.

Existing native commands remain `python -m wattbot inference prepare --profile baseline --output outputs/runs/<fresh-run>` and `python -m wattbot inference prepare --profile candidate --output outputs/runs/<fresh-run>`. They are not Frozen CP profiles. There is no completed Frozen CP or candidate_v2 CLI invocation yet.

## Verification

Command:

```bash
PYTHONDONTWRITEBYTECODE=1 ../conda_envs/wattbot2026/bin/python -m pytest -q -p no:cacheprovider tests/test_cp_fusion_canonical.py tests/test_cp_protected_canonical.py tests/test_cp_retrieval_canonical.py tests/test_cp_planner_canonical.py tests/test_cp_recovery_canonical.py tests/test_cp_context_canonical.py tests/test_cp_vote_canonical.py tests/test_cp_runtime_assembly.py tests/test_canonical_inference.py::test_all_profiles_use_one_class_and_exact_paid_dependencies tests/test_canonical_inference.py::test_cli_defaults_remain_feature_off_candidate tests/test_canonical_inference.py::test_run_budget_uses_existing_durable_transport_and_blocks_transport_override
```

Result: `33 passed in 1.49s`. Canonical CP modules do not directly import `repro`, `experiments` or `outputs`; historical implementations are used solely by offline differential tests. The stage 19 data and protected 15 questions were not accessed. No paid API calls or local model inference were made. Committed expenditure remains USD 0.651491041 under the USD 0.750 cap.
