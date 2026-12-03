# Fresh CP reconstruction probe: incomplete

**No paid calls were made and no fresh CP request or M1 answer was produced.** The probe stopped before dispatch because the historical full-context reservation for one P0 call is **$0.037876736**, exceeding the authorized **$0.020000** incremental cap. The global guard alone would have passed: $0.651491041 + $0.037876736 = $0.689367777 <= $0.750. An estimated per-call cost is not a reservation, and no smaller maximum liability was authenticated. The existing full-context M1 reservation is $0.041844736 and also exceeds the incremental cap. `EXECUTION_LEDGER.json` records zero calls and unchanged cumulative committed $0.651491041.

A free live GET of `https://openrouter.ai/api/v1/models/deepseek/deepseek-v4.1-flash-1017/endpoints` found one active `wafer/us` route, input $0.036/M, output $0.50/M, context 1,048,576 and max completion 943,718. This verifies metadata only; it does not authorize dispatch, establish a narrower enforceable input bound or make the pipeline ready. `RunBudget.call` also currently rejects the historical reasoning settings, so it was not bypassed or modified.

## Actual independent checks

The selected seven questions were checked against the 59-question exposed set and the 15 protected IDs before opening question-bearing fixtures. For each, the historical `run_selective_evidence_recovery` and canonical `wattbot.cp_recovery.run_selective_evidence_recovery` were invoked on identical saved post-retrieval, pre-recovery body inputs, and `wattbot.cp_context.construct_cp_from_runtime_inputs` reconstructed the historical post-recovery request. **7/7** recovery outputs and receipts matched, and **7/7** reconstructed requests matched both the saved unpinned and pinned request bodies. These are deterministic saved-input checks, not fresh retrieval or fresh visual results. Missing historical B5 node IDs were passed as empty exactly as in the historical replay; saved visual fixtures were used as fixtures only. Full result and selected node IDs are in `BOUNDARY_RESULTS.json`.

| QID | Saved base | Recovery / full pinned parity | Fresh upstream and M1 | Earliest unverified boundary |
|---|---|---|---|---|
| q156 | P-rebuilt | match / match | not completed | fresh P0, guarded repair and ranked retrieval |
| q015 | B5 | match / match | local fixture builder timed out; no paid call | actual fixture-backed ranked retrieval/build |
| q189 | B5 | match / match | not completed | fresh P0 and ranked retrieval |
| q410 | B5 + saved V1 fixture | match / match | fresh visual unavailable; no paid call | fresh P0/retrieval and visual producer |
| q176 | B5 | match / match | not completed | fresh P0 and ranked retrieval |
| q029 | B5 | match / match | not completed | fresh P0 and ranked retrieval |
| q061 | B5 | match / match | not completed | fresh P0 and ranked retrieval |

No fresh M1 response, citation provenance, official score, evidence ordering comparison or stochastic-variation classification is available. All fresh-path gaps are **unresolved dependencies**, not demonstrated implementation regressions. The historical q156 P1-based path may also differ from a fresh deterministic fallback; this is a potential historical-routing difference, not a result observed here.

## Local execution attempt and visual dependency

An independent local attempt used `python -m repro.cp_runtime.run_builder` for exposed q015, with its saved P0 query and an explicit empty visual fixture, to exercise the historical offline builder without a paid call. It was bounded with `timeout 90s`; it exited **124** without a request or checkpoint. The log `Q015_LOCAL_BUILDER.log` shows Jina model/tokenizer initialization warnings, but no stage timing sufficient to locate the timeout. This attempt does not establish that retrieval completed, and it is not a fresh P0 or fresh visual run. It was stopped; there is no background continuation.

`nvidia-smi -L` returned an error that it could not communicate with the NVIDIA driver; `/dev/nvidia*` was absent. Historical A1-E0/V1 visual producers need the specified GPUs. A CPU substitute or saved visual receipt would not verify the requested fresh visual path. The observed host condition therefore blocks that independent path; it is not evidence that the visual algorithm is defective.

## Remaining verified-path work

The historical `repro/stage17/submit_pipeline.py:run_unified_pipeline` plus its existing Stage 16 builder/fusion and `repro/post_oracle` recovery/placement functions are the reference candidates, but the full fresh execution path has **not** been verified. Its CP input mode is explicitly offline-only, requires supplied planner/visual receipts, and the bounded q015 builder did not finish. A subsequent run needs a working historical local retrieval/visual environment and a safe, provider-enforced liability bound that fits an explicitly authorized incremental cap; it also needs the reasoning-compatible authoritative accounting path. Only after fresh stage receipts and an M1 response pass those checks can any execution path be called verified for canonical CLI integration.

No source code was changed, no source correction was committed, no E5 or Layer 2 call was made, and no production profile was changed. Prior commits and the 145 unrelated working-tree status entries remain. No Stage 19 or strict-zero-touch question content was accessed.
