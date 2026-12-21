# Native evaluation readiness (Stage 13, final)

**Status: frozen preparation only. No paid inference executed.**
Manifest: `NATIVE20_EVALUATION_MANIFEST.json` (sha256 `31c4653e33fe11c7ad1983102b05df8213c771f42e9e4732216b1908e1c7abeb`).

## Configurations (three)
| Name | Role | Definition | Offline: requests differing from BD_C2 (of 61) |
|---|---|---|---|
| BD_C2 | control | pinned BD_C2 (FTS5 bm25 sidecar, depth 16) + C2 | — |
| BD_C2_V | existing opt-in | BD_C2 + Stage 12 scoped figure ties (vector figures) | 1 (q565) |
| BD_C2_F_V | Stage 13 challenger | BD_C2_V with the lexical sidecar = per-query RRF (k=60) of FTS5 bm25 and BM25L (δ=0.5) top-96 lists, pinned top-16 | 52 |

**Attribution:** BD_C2 → BD_C2_V isolates figure ties; BD_C2_V → BD_C2_F_V isolates lexical fusion.

## Questions (exactly 20)
**Diagnostic (4).** Reported separately, never counted as validation. Planners were frozen earlier.

| Question | Distinct requests across the 3 configurations | Already answered byte-identically in the native A vs BD_C2 run | New answer calls |
|---|---|---|---|
| q222 | 2 | 1 | 1 |
| q469 | 2 | 1 | 1 |
| q565 | 3 | 1 | 2 |
| q511 | 2 | 1 | 1 |

**Untouched (16).** q053 (general), q063 (general), q088 (table_numerical), q387 (figure), q436 (general), q438 (general), q439 (table_numerical), q445 (figure), q452 (general), q454 (general), q510 (figure), q522 (table_numerical), q546 (general), q566 (figure), q571 (table_numerical), q573 (general)
- **Source pool:** the 19 training questions whose only appearance in `outputs/research` is the eligible-pool listing of the earlier fresh-cohort run. They were never selected, planned, answered or used in Stages 12–13.
- **Selection:** every figure question and every table/numerical question is taken. General questions are filled in SHA-256 order.
- **Data read:** strata come from metadata flags only; no answers were read.
- **Planner:** none frozen yet; each needs one planner call. Requests are then built offline on the verified extraction cache. Byte-identical requests across configurations are sent once.

## Cost estimate (not executed)
| Item | Count |
|---|---|
| Planner calls | 16 |
| Diagnostic answer calls (new) | 5 |
| Untouched answer calls (upper bound; dedup reduces this) | 48 |
| **Expected cost** | **$0.055** |
| Worst case | $0.1224 |
| Conservative reservation | $0.4689 |

Cost basis: the per-call actuals of run `a_vs_bd_c2_2aeaacdc_916e0bcb` (planner ≈ $0.00004, answer ≈ $0.0010, max $0.0023).

## Procedure when authorised
1. Freeze 16 planner outputs (16 paid planner calls).
2. Build all three configurations offline with `integrated_ablation.py` / `integrated_fusion.py` on the cache. Hash-check against an uncached reference for at least the 4 diagnostics.
3. Deduplicate byte-identical requests and reuse the 4 already-answered diagnostic BD_C2 requests.
4. Answer, score with the unchanged `Score.py`, and report diagnostics and untouched results separately.

## Decision rule (pre-declared)
- **Adopt BD_C2_F_V** only if, on the 16 untouched questions, it has no score regressions against BD_C2_V and at least one gain. With n=16 this is a screen, not proof.
- **Otherwise keep BD_C2_V**, or BD_C2 if V itself regresses.
