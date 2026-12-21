# candidate_v2 live smoke, official CLI (`wattbot cp run --profile candidate_v2`), 2026-12-01
Verdict: **HOLD_FIX_BUG** (4 of 5 questions run; no 54-question run started).

## Spend
Starting committed USD 0.651491041. Actual spend this gate USD 0.015330208 (20 settled calls, 0 unresolved, 0 retries, concurrency 1).
New cumulative committed USD 0.666821249. Headroom: 0.0832 to the earlier 0.750 cap; 0.3332 to the USD 1.000 envelope named in the brief.
Per-call reservation 0.0418 (M1) / 0.0379 (P0) was enforced with floor 0.651491041 and cap 0.730; every call settled to actual `usage.cost` before the next.
Projection for 54 questions: mean 0.00383/question -> ~USD 0.207 (cumulative ~0.874); at the q009 rate (0.0062, five samples + Layer 2) -> ~USD 0.334 (cumulative ~1.001). Fits under 1.000 on average, not under 0.750.

## Pre-flight ($0)
- Invocation per question (one process each, because two builds in one process trip the "fresh CLI process" guard):
  `OPENROUTER_API_KEY=<repo key loader> WATTBOT_VLM_ROOT=/tmp/wattbot-vlm python -m wattbot cp run --profile candidate_v2 --input <out>/inputs/<qid>.json --out <out> --cap-usd 0.730 --existing-reservation-usd 0.651491041 --live --i-authorize-paid-calls`
- git status: committed canonical work is clean, but `repro/` has 5 tracked modifications that predate this task and were left alone: cp_runtime/__main__.py, cp_runtime/assembly.py, stage17/submit_pipeline.py, stage18a/lineage.py, stage8f/native_ab_runner.py (observer wiring, default-off). 83 untracked files under repro/wattbot.
- 5th question rule: lowest qid with historical RAFR status `enriched`, outside {q410, q009, q171, q061, q183}, whose repair needs no saved P1 receipt and no live V1: q149 and q515 need P1 receipts, q219 needs V1 -> **q334**.

## Per-question
| qid | parity vs historical CP request | E5 (tol 0.002) | Layer 2 | answer / gold | official score (hist selected) | cost |
|---|---|---|---|---|---|---|
| q009 | MATCH (755b008a) | 5 samples, clusters {123.5 x2},{[117,129] x2},{123}, no quorum -> FALLBACK_SAMPLE_1 | applied: KEEP chen2025grid, shehabi2024, ADD jegham2025 | 123.5 / [116.9,121.7] | 0.13 (0.05) | 0.00618 |
| q171 | MATCH (86c61195) | 3 samples, quorum 100000 x3 | applied: KEEP agl2025, REMOVE glc2025; answer locked at 100000 | 100000 / 100000 | 1.000 (0.933) | 0.00363 |
| q061 | differs (recovery node, see below) | 3 samples, is_blank x3 | skipped (abstention), 0 verifier calls | is_blank / is_blank | 1.000 (1.000) | 0.00330 |
| q183 | differs (recovery node) | 3 samples, 2.907 x3 (not merged with 2.9) | skipped (single citation) | 2.907 / 2.907 | 1.000 (1.000) | 0.00222 |
| q334 | NOT RUN | | | | (hist 1.000) | 0 |

Expectations in the brief: q009 >= 0.900 NOT met (stochastic fresh samples never produced the 119.5/119.3 cluster); q171 met; q061 met; q183 met; q334 not run.
Scores use Score.py row_bits/ref_prf with weights 0.75/0.20/0.05. The baseline-E5 comparison is against the historical selected score; baseline E5 was not re-run on the fresh samples (samples are not persisted in the checkpoint).
Grounding: every cited ref was visible in the request and present in metadata; no parser, schema, lock, guard or transport error occurred.

## Defects / gaps (why HOLD)
1. **RAFR/V6 receipts not connected to the CP path.** `repro/stage17/submit_pipeline.py:722` sets `v6_live_cache_dir = out_dir / "v6_live_cache"` (always empty in a CP run) and `:694-695` forbids `v6_receipt_dirs`, so historical enriched questions (q334, q149, q219, q515...) cannot reuse the persistent A1-E0/VL-reranker caches and need live Qwen. q334 offline build: RAFR triggered, 5 candidates, `no_candidate_passed_admission`, hash 5eea0f7d != historical 9b4544bc. Not run live: Qwen weights/venv were removed at the requested cleanup.
2. **No input for saved P1 candidate queries.** `repro/cp_runtime/profiles.py:56` calls `resolve_prv_planner_queries` without `p1_cache_by_q` (supported at `repro/post_oracle/prv_unified.py:46`), so P_rebuilt questions with historical source `eligible_p1_receipt_guarded` (q149, q156, q515) cannot reproduce the historical request.
3. Known class, not a defect: q061/q183 differ from historical only in one recovered node each because historical visible-node IDs were never recorded (fresh recovery uses the real visible IDs).
4. Provenance: q009 historical selected score 0.05 and fresh 0.13 differ because samples are stochastic; no pipeline defect.
Not changed in this gate (no code edits allowed): fix 1 and 2, restore Qwen (python -m repro.cp_runtime.visual_setup install) and rerun q334.
