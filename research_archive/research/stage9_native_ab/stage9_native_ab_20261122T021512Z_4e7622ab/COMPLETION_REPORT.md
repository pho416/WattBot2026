# Stage 9 Native A/B completion

**Run:** `stage9_native_ab_20261122T021512Z_4e7622ab`  
**Status:** `COMPLETED_AND_SCORED`  
**Execution:** 20 frozen questions, paired A/B, 60 physical provider requests (20 shared planners + 20 A + 20 B), 0 failed requests, 0 unresolved reservations, 0 Proof calls.

## Request-size diagnosis and amendment

The q203 A request was reconstructed from its frozen question, authenticated planner output, actual local retrieval, native renderer, and `llm_io.request_json` transport encoder without dispatch. Its exact wire JSON was **130,108 UTF-8 bytes**: system message 550 bytes; user message 125,174 bytes; evidence context 123,986 bytes (122,129 evidence-text bytes, 1,512 source/citation-header bytes, 345 separators); JSON/SDK overhead 4,384 bytes. The old 128,000-byte limit was WattBot's internal `WaferLimit`, not a documented provider body-size limit. OpenRouter route metadata specified a 1,048,576-token context and 943,718-token maximum completion; this experiment requested at most 4,096 output tokens. Exact compatible DeepSeek input-token counting was unavailable, so byte counts are not presented as token counts.

The first append-only correction raised the internal bound to 160,000 bytes, with context validation retained. Full-cohort preflight then measured q054 at 200,772 bytes for A and 201,126 for B. No A/B answer was dispatched at that point. A second versioned correction raised the bound to **256,000 bytes**, retaining the context guard and adding an exact whole-schedule reservation check before answer dispatch. No prompt, evidence, retrieval, model, answer contract, question, scorer, or output limit changed. No scientific evidence was truncated.

Protocol SHA-256 chain:

- Original: `c864d4708a931616c70d8b715472e8b2a6af30b30bd78b3cd03d5a7d354aab24`
- First amendment: `bf858e60118ee56857713ab46d74aa2ea5c535062e22c53659245cad106508a0`
- Final amended protocol: `05c70fbad5bb6c38e547151ac288d5f216e0365109efd5607338a2c60ec5a27d`

The original protocol and partial-run receipts remain intact. Versioned amendments and q203/q054 size diagnostics are in this run directory.

## Execution and score

All 20 planner outputs were frozen and all 40 exact A/B requests passed size, source, prompt-identity, and aggregate budget preflight before answer dispatch. The original q418 planner/A/B responses and q203 planner were authenticated and reused; no successful provider request was resent. A/B user messages and evidence hashes matched; only the frozen Stage 9 system instruction differed. Predictions were frozen before authorized labels were read. The unchanged scorer hash is `73f3099ae1e680f71abddc5be8a6fd462c693ad021289acf3022f261c7edd5c4`.

| Metric | A — canonical | B — Stage 9 |
|---|---:|---:|
| Correct / 20 | 16 | 17 |
| Answer accuracy | 0.80 | 0.85 |
| Citation precision | 0.735 | 0.785 |
| Citation recall | 0.80 | 0.85 |
| Citation F1 | 0.75 | 0.80 |
| Official Score | 0.8000 | 0.8475 |
| NA component | 1.00 | 1.00 |
| False abstentions | 4 | 3 |
| Incorrect nonblank | 0 | 0 |

Paired outcomes: B 1 win, A 0 wins, 19 ties. The only changed scored outcome was q381: A abstained; B's raw response was `False`, serialized by the frozen Boolean serializer to `0`, with citation `ebert2024`. The scorer marked B correct and A incorrect. The paired gain therefore reflects both a different generated answer and its canonical Boolean serialization; it is not solely a formatting-only gain. This single recovery is directional evidence, not a generalization claim. No baseline-correct answer regressed.

## Accounting and frozen artifacts

- Actual new charge: **$0.052178204**.
- Physical requests: **60/60**, all completed.
- Run working cap / hard cap: **$0.55 / $0.60**; within both and the separate user-authorized $1.00 ceiling.
- Shared headroom at final full preflight: **$0.748430039**.
- Full-cohort answer schedule preflight: 38 pending answer requests at that checkpoint; worst-case reservation $0.302966020; projected run exposure $0.305766828; passed aggregate run/shared/account checks. Final realized charge is lower; the ledger retains every request and reservation.
- Cohort manifest SHA-256: `739fa794198316565052915d62b433f4e11ce142b95af676a8e772f34e103abd`.
- Frozen challenger manifest SHA-256: `28988d295d48b1adb2358ed819706ddde9bd84734359666c0f6d07c4304b07a5`.
- Prediction freeze SHA-256: `6f44f22e0ed907f4cef09c376f2ef9313a6ee571aa7f9423ca2ed63e4bf840bd`.
- Amended raw predictions SHA-256: `5818a2ea15ad6e5660163e0cc892ec73a5222a49655fc819d87b74aea7ad8f42`.
- Official scorer SHA-256: `73f3099ae1e680f71abddc5be8a6fd462c693ad021289acf3022f261c7edd5c4`.

See `RUN_RECEIPT.json`, `BUDGET_LEDGER.json`, `PREDICTION_FREEZE.json`, `OFFICIAL_SCORE.json`, `RAW_PREDICTIONS_STAGE9_AMENDED.jsonl`, and `PAIRED_SCORES.csv` for the authoritative machine-readable records. Historical partial reports and pre-amendment snapshots were not overwritten.

## Focused validation

Final focused command:

```powershell
.step5-local-env\Scripts\python.exe -m py_compile repro\stage9\native_ab_runner.py wattbot\run_budget.py wattbot\openrouter_resume.py wattbot\submission_run.py wattbot\kohaku_production.py
.step5-local-env\Scripts\python.exe -m pytest -q tests\test_stage9_native_ab_runner.py tests\test_openrouter_resume.py -k "not modelapi_revocation_preserves_all_old_accounting" tests\test_stage9_answer_contract.py tests\test_answer_serialization.py tests\test_canonical_inference.py
```

Result: **90 passed, 1 deselected, exit code 0**. The deselected test imports POSIX-only `fcntl` on Windows; it is unrelated to this native-only runner. The completed execution and official scoring command exited 0.

Candidate promotion details and rollback are recorded in `CANDIDATE_PROMOTION_REPORT.md`.
