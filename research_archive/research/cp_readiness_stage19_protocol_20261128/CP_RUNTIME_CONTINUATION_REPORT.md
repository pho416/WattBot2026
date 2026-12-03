# CP runtime continuation — offline integration

Status: **not ready for Stage 19; live CP dispatch intentionally disabled**. This report supersedes the prior readiness report only where explicitly stated. No paid calls, reserved-question inspection or q057 reservation changes.

## Implemented and verified

- The opt-in `cp_offline_inputs` branch in `repro/stage17/submit_pipeline.py` uses explicitly provided rows, isolated P0 inputs, existing guarded planner repair, the real Stage 17 builder/retrieval/packer, optional existing RAFR, then `assemble_cp` for frozen R_v2 child descent and placement. It records exact assembled request and provenance. It rejects live dispatch, old planner caches, nonempty output directories and implicit datasets; oversized C2 exceptions are not bypassed in this mode. It does not yet generate P0 or V1 visual receipts.
- `python -m repro.cp_runtime.run_builder` exposes this path for explicit offline inputs, with `tests/fixtures/cp_runtime/synthetic_input.json` as a synthetic diagnostic. No automatic export of dry-run placeholder predictions occurs.
- `export_submission_csv(..., strict_cp=True)` integrates opt-in checks for exact unique coverage, completed predictions, explicit answer values, source visibility and metadata-backed citations before writing. Existing default behavior remains unchanged. This is not yet connected to a live CP execution.
- Replayed all 60 frozen exposed CP post-retrieval bodies: **60/60 canonical SHA-256 matches**. This does not prove fresh retrieval or planner equivalence.
- The old visual assertion expected the literal word `argmax`, while the frozen prompt requires all positions and the global maximum in plain language. The test now checks those actual instructions; the frozen prompt was not changed. **32 relevant tests passed**, including Stage 17, CP adapter, placement, PRV and visual tests.
- Captured the .venv package freeze and hashes of selected sources. This is a reproducibility aid, not a complete portable release.

## Remaining gates

1. Complete a fresh real retrieval/packing build and compare it with exposed references, including planner and provenance. The default Python lacks PyMuPDF; `.venv` provides it. The extended CPU-only synthetic run timed out after 300 seconds (exit 124) after loading Jina, with no completed request; it did not prove fresh execution. Its captured log is `CP_FRESH_SYNTHETIC_CPU_LOG.txt`. The historical 60-case replay supplies saved retrieval/visual receipts and cannot substitute for this test.
2. Fresh RAFR/Qwen visual inference remains blocked: `torch.cuda.is_available()` is false, device count is zero, `nvidia-smi` cannot communicate with a driver, and `check_live_visual_assets()` reports missing dependencies. Saved V1 observations are not a live visual check. Obtain a correctly provisioned local GPU environment and the exact licensed assets; verify Qwen V1 and RAFR path without modifying the prompt.
3. Implement and test a pinned paid path with hard-ledger accounting, actual planner generation, verified wire/token limits and source-complete cache/resume integration. The offline path's cache isolation and export guard do not establish these live properties. Revalidate pricing before use. Any paid verification requires separate authorization with exact purpose and cost.
4. Package and fingerprint complete code, index, corpus, visual and model assets and verify on an independent host. The current `.venv`, untracked research sources and `/tmp` model location are not a portable release.
5. The $0.0194 estimated M1-only 15-request spend ($0.0213 with 10% buffer) remains a partial planning estimate. No defensible revised complete evaluation budget is available until P0 and visual/live paths, pricing and resource usage are validated. It is not an evaluation authorization.

The four accepted evidence-displacement exceptions remain scoped to their historical cases; q004 remains unwaived. Preserve the frozen CP and fallback, prior results, and q057's USD 0.008842312 reservation.
