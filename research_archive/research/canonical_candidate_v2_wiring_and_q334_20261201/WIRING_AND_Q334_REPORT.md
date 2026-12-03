# Phase 1: RAFR cache + P1 wiring, Qwen restore, q334 (2026-12-01)
Commit `0f8a490` feat(cp): wire RAFR receipt cache and P1 candidate queries (scoped: only my 9-line hunk of repro/stage17/submit_pipeline.py was staged; the 5 pre-existing uncommitted modifications in repro/ were left alone).
## Edits (all default-off, backwards compatible)
- repro/stage17/submit_pipeline.py: new optional `rafr_cache_seed_dir` in run_unified_pipeline; validated (needs a1_e0_receipts/vl_reranker/images) and COPIED into the run-local v6_live_cache (never linked, source untouched). Cache hits are reused; misses fall through to live A1-E0.
- repro/cp_runtime/profiles.py: `run_profile_case(..., p1_queries_by_q=None)` forwards saved P1 candidates to resolve_prv_planner_queries; new `stage17_builder_with_inputs` forwards P1 + seed to the offline build.
- Beyond the two files named in the brief (needed for plumbing, disclosed): repro/cp_runtime/run_profile.py (flags --rafr-cache-seed, --p1-receipts; assemble-input carries p1_queries_by_q).
- Tests: 27 focused tests pass (new: P1 reaches guarded repair, default None; P1 receipts loader; seed validation and default-off).
## Qwen restore
Pinned Qwen3.5-9B c2022362..., 4/4 SHA-256 shards OK, torch 2.7.1+cu118, transformers 5.3.0, CUDA 8 GPUs (python -m repro.cp_runtime.visual_setup install/verify --cuda; WATTBOT_VLM_ROOT=/tmp/wattbot-vlm).
## Offline request parity ($0, saved P0 + saved P1 + RAFR cache seed)
| qid | result |
|---|---|
| q334 | MATCH 9b4544bc (RAFR enriched via cache seed; was 5eea0f7d without the seed) |
| q156 | MATCH acca1f09 (P1 wiring; was differ) |
| q515 | MATCH b48a0170 (P1 + historical V1 receipt) |
| q149 | MATCH abe94103 after the venv finished: live A1-E0 executed on Qwen and reproduced the enrichment (first attempt hit "No module named torch" because the venv was still installing; the build fell back to unenriched) |
## Live q334 (candidate_v2, official CLI, cumulative floor 0.666821249, cap 1.000)
Completed: 3 M1 samples (quorum 1 x3), answer 1 = gold, ref erben2023 = gold, score 1.000; RAFR triggered+enriched, VL-reranker cache hit; Layer 2 not triggered (single citation); 4 calls all settled; cost USD 0.002473788; cumulative committed USD 0.669295037.
Live request hash differs from the historical one only because the fresh P0 plan was valid (`preserved_valid_p0`) whereas the historical P0 needed `deterministic_clause_fallback`: fresh-P0 variation, not a wiring defect (offline parity with the saved P0 matched exactly).
Gate: PASS (0 parser/grounding/lock errors).
