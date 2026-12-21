# Authoritative pipeline (restored, verified offline)

> Written on 2026-12-01, before the source reorganization. `candidate_v2` below is now profile `final` in
> `configs/pipeline.json`; `frozen_cp` and the registry quoted here are in `archive/candidates/`. Module paths are the
> old ones: see `archive/RENAMES.md`.

Authoritative configuration: `configs/authoritative_pipeline.json`; resolved per run by `repro/cp_runtime/pipeline_config.py` (fingerprint written to `EFFECTIVE_CONFIG.json` before any dispatch; the run refuses to continue in a directory started with a different fingerprint, and refuses when live code constants differ from the registry).

## What the accepted baseline actually is
Frozen CP + Original M1 + Exact Adaptive E5 = **0.942897498**, an offline replay of 295 saved responses on 59 pinned requests (47 selected samples reused from earlier runs of identical requests, 12 fresh). It is not a unified live run. The upstream planner outputs it used came from the Stage 17 Gate 3 live P0 planner: reasoning omitted, temperature 0, **max_tokens 256**, no provider field. All 60 Gate 3 planner request hashes are reproduced by the current P0 builder; 13-14 of 60 historical calls used exactly 256 completion tokens (truncated), the same order as the 16/59 fresh Wafer-pinned truncations (p=0.68). 256 was executed and is retained; it was never accidental drift.

## Pipeline (both profiles share it)
P0 planner (256 tokens) -> guarded repair (saved P1 candidates for the 4 eligible questions, else deterministic clause fallback) -> B5 retrieval (depth-192 fusion, R1-C, Packer V2, protected expansion 4 KB) -> BD_C2 -> conditional RAFR/A1-E0 (+ saved/fresh V1 for 4 questions) -> R-v2 table + child recovery -> placement -> pinned M1 request (Wafer) -> parse/ground -> selector.

| | frozen_cp | candidate_v2 |
|---|---|---|
| M1 prompt | original | + Scope v2 (ACTIVE_CHALLENGER) |
| selector | Exact Adaptive E5 (FROZEN_BASELINE) | tolerance E5, complete-link 0.002 (ACTIVE_CHALLENGER) |
| citations | grounding only | + Layer 2 answer-locked citation, <=1 call (ACTIVE_CHALLENGER) |
| planner repair | historical (saved P1 receipts else deterministic fallback) | conditional live P1 repair, default for this profile (ACTIVE_CHALLENGER; `--planner-repair historical` overrides) |
Everything else is identical (`effective_config_diff` is tested to return exactly these four components).

## Verified offline reproducibility (59 exposed fixtures, zero paid calls)
- Replay with saved Gate 3 P0 plans + saved P1 receipts: **49/59** CP requests byte-identical to the historical requests; **49/59** effective M1 requests identical to the historical pinned canonical requests. The 10 mismatches (q015, q052, q061, q108, q183, q190, q266, q272, q471, q541) differ only in recovery-selected nodes: planner outputs, base requests, RAFR status and V1 are identical. The canonical recovery selector reproduces the historical selections 59/59 given the historical saved inputs, so these are historical recovery-input gaps (visible node IDs not recorded for 9; q266's recorded IDs belong to the B5 base while the final base is P-rebuilt), not configuration drift.
- A fresh live run is stochastic (P0 truncation, M1 samples): it can reproduce the distribution, not the realization, of the replay.

## Known deviations from history (documented, not hidden)
- Planner routing: history sent the planner request unpinned (14 distinct serving providers were observed for unpinned planner calls in Stage 18B1; the Gate 3 serving providers were not recorded: UNVERIFIED); the canonical runtime pins every call, including the planner, to `wafer/us` with a price ceiling.
- `--planner-preset P1` (reasoning explicitly disabled, same 256 tokens) is an EXPERIMENTAL opt-in challenger, not part of the baseline.

## Guarded planner repair: what exists (verified in code, 2026-12-01)
- Default (`--planner-repair historical`, FROZEN_BASELINE): eligibility by `detect_planner_failure` on the fresh P0 queries; candidates are saved P1 receipts if supplied for that question, else the deterministic clause fallback. No live P1 call exists in this mode (`repro/cp_runtime/profiles.py`, `repro/post_oracle/prv_unified.py:40-64`, `repro/post_oracle/guarded_planner.py`).
- `--planner-repair live_p1` (ACTIVE_CHALLENGER; the default of candidate_v2 only, never of frozen_cp): same eligibility; if eligible, authenticated saved receipt (question, config hash, effective request hash) else <=1 budgeted live P1 call (reasoning disabled, 256 tokens); candidates pass through the unchanged guard; malformed/rejected P1 -> deterministic fallback; transport/budget failure raises. Execution sources recorded per question: original_p0, historical_p1_receipt, live_p1_candidate, deterministic_clause_fallback. Code: `repro/cp_runtime/live_p1_repair.py`.
- `--planner-preset P1` is different: it replaces the initial planner request globally and does not enable repair.

## Deterministic verifier (candidate_v2 default)
`--verifier on|off` (default per registry: candidate_v2 on, frozen_cp off only). Runs after E5 selection and before the Layer 2 citation lock; no LLM call. CORRECT is applied only if the rewritten answer/explanation/ref_id pass: only-expected-fields-changed, new value in answer and explanation, mismatched operand removed, arithmetic reproduces, grounding+serialization pass, and re-verification of the corrected response is KEEP. Otherwise (KEEP, UNRESOLVED, error, failed check) the selected answer is preserved. The checkpoint record persists `verifier` (original_raw, corrected_raw, diagnosis, replacement evidence with source/occurrence/sha256, checks). Effective fingerprint: candidate_v2 `f3f26fd1`; `--verifier off` reproduces `33cff655`.

## Packer query top-1 protection (candidate_v2 default)
`--packer-top1 on|off` (default per registry: candidate_v2 on, frozen_cp off only). Inside Packer V2 supplemental selection; no LLM call. Output is unchanged unless a planner query's rank-1 lexical hit is missing from the selected supplemental spans; then that hit is appended (displacing the last-picked unprotected span at the 16-span cap) subject to the existing dedup, containment and 20 KB byte budget. Effective configuration fingerprints: candidate_v2 default 3d8eeab7; `--packer-top1 off` f3f26fd1; frozen_cp 96e80359.

## Source-local query recovery (candidate_v2 default)
`--source-local on|off` (default per registry: candidate_v2 on, frozen_cp off only). After the Stage 17 build and before the M1 answer stage; no LLM call (`wattbot/cp_source_local.py`). The two sources with the most context snippets are searched with every planner query (BM25 over their sentence nodes, read-only FTS5); up to 3 hits not already visible (3000 B) are appended with the same `[ref_id=...]` rendering. Existing context is never removed or reordered. Fingerprints: candidate_v2 default 7c9078d4; `--source-local off` 3d8eeab7. Full submission: `python -m repro.cp_runtime.submission` (sharded, one ledger per shard).
