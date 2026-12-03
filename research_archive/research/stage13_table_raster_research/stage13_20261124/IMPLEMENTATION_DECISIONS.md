# Implementation decisions (Stage 13)

## Evidence levels
| Mechanism | Research hypothesis | Reproduced implementation | Diagnostic-case improvement | Independent validation | Native improvement |
|---|---|---|---|---|---|
| Depth 64 sidecar (BD_C2_R) | yes: recall depth limits admission | yes (`retrieval_ablation.py`; R0 = frozen 17/17) | **yes, q222** | **no**: 0 gains / 50; 46/50 requests churned; 72% of additions off-gold | not measured |
| BM25L, default δ (BD_C2_L) | yes: lower length penalty (bm25s / Kamphuis 2020) | yes (`lexical_ranking.py`, FTS5 re-implementation validated; `lexical_e2e.py`) | **yes, q222** | lexical stage yes (recall@16 0.773 → 0.909); **end-to-end no**: 0 gains, **1 regression (q469)** | not measured |
| BM25+ / b sensitivity | yes | lexical stage only | yes (q222 @16) | lexical stage only; not run end-to-end (same direction as BM25L; b was sensitivity only) | not measured |
| Reranking (S) | not needed: admitted table nodes are already selected | not run | — | — | — |
| Table index | not needed: the q222 table is one FTS5 node; the failure is admission | not built | — | — | — |
| Classical raster digitiser | yes | yes (`raster_classical.py`) | **yes, q511 ordering** | **no**: 5/10 positives; 2/7 negative false positives; no values | not measured |
| DePlot chart-to-table | yes | yes (pinned revision, CPU) | **yes, q511 ordering** (values approximate) | **no**: 7/7 negative false positives; dual-axis and log-axis failures | not measured |
| VLM | yes | not run (resources; user scope) | — | — | — |
| BD_C2_V (Stage 12 figure ties) | — | preserved; rebuilt in 13C | Stage 12 (q565) | unchanged: changes only q565 in 61 | not measured |

## Integrated
- **Keep:** BD_C2 (control) and BD_C2_V (Stage 12 opt-in, unchanged).
- **Do not integrate:** BD_C2_R, BD_C2_L, BD_C2_VR or BD_C2_R_VR.
- **Not built:** VR arms, because no raster method validated.
- **Unchanged:** canonical Kohaku retrieval, the planner, the answer model, Stage 9, scoring, Proof Head, C2, Score.py and `candidate.json`.

## Evaluation infrastructure (adopted for experiments only)
Persistent extraction cache, `repro/stage13/extraction_cache.py`:
- **Scope:** an experiment-scoped rebind of `wattbot.stage8d_sources.table_records` and `runner.s8dq.extract_boundary_pairs`. The pinned runner is not modified.
- **Verified:**
  - Cold: 17/17 frozen native hashes.
  - Warm: 17/17, equal to cold, 100% hits.
  - Fill: 44/44 equal to the uncached R0.
  - 13C: 122 rebuilds hash-equal to the uncached R0/R2, with 8,996 table-page hits and 0 misses.
- **Runtime:** cold median ≈ 70 s per build → warm ≈ 4–7 s. The 17-question set dropped from 842 s to 64 s.
- **Storage:** `E:\GPU154_Export\stage13_extraction_cache`, outside the repo.
- **Not cached:** dense retrieval (live KVault node objects; seconds per build) and lexical ranking (the variable under test).

## Research hypothesis left open
**Length-aware lexical admission per node kind.** Example: a separate paragraph/table channel at default BM25 while sentences keep b = 0.75.
- It is motivated by q222 (long node under-ranked) and q469 (short node displaced). It was designed after seeing both, so it may not be evaluated on this manifest.
- It needs a fresh, frozen independent set with real end-to-end headroom. Here only q016 and q516 lack evidence, and neither is lexically reachable.

## FINAL DECISIONS (supersede the tables above where they differ)

| Mechanism | Hypothesis | Reproduced | Diagnostic | Independent validation | Native |
|---|---|---|---|---|---|
| **F1: BM25 + BM25L per-query RRF (BD_C2_F)** | yes | yes (`lexical_e2e.py F1`, `integrated_fusion.py`; 61/61 hash-equal) | q222 recovered; q469 preserved | **q516 gained, 0 losses** (50 independent / 5 control / 5 out-of-scope); 42/50 requests changed; 90 off-gold additions | not measured |
| L2: BM25L@64 | yes | yes | q222 recovered | **q469 regression** → rejected | — |
| SmolVLM-500M | yes | yes (pinned, CPU) | q511: no correct relation | classification 0/22 non-charts rejected; structure 0/11; qualitative 0/21; numeric 0 → rejected | — |
| VLM structure + classical geometry | conditional | **not tested**: VLM structure 0% correct | — | — | — |

### Final candidate architecture
- **Retrieval:**
  - canonical Kohaku dense retrieval, unchanged;
  - BD lexical sidecar = per-query RRF(k=60) of FTS5 bm25 (top-96) and BM25L δ=0.5 (top-96), pinned top-16;
  - unchanged union, bounded selection (20,000 B / 16 spans), packing and Stage 9.
- **Evidence:** C2 unchanged, plus Stage 12 scoped figure ties for vector figures (BD_C2_V).
- **Raster figures:** none integrated.
- **Status:** a *candidate* (BD_C2_F_V) for native evaluation. Production stays BD_C2 until native evidence exists.
- **Fallbacks:**
  - If fusion fails natively, keep the existing BM25 sidecar (BD_C2_V or BD_C2).
  - If figure ties fail natively, keep BD_C2.

### Integration form (when authorised; not done here)
- **Lexical:** an opt-in, experiment-scoped search function, equivalent to `make_fusion_search` in `repro/stage13/lexical_e2e.py`, that takes a BM25L index built read-only from the existing FTS5 sidecar.
- **Unchanged:** the pinned runner, the canonical index and the FTS5 file.

## Exact reproduction
Run from `WattBot2026/` with `.step5-local-env\Scripts\python.exe` (shown as `py`), and `OUT=outputs/research/stage13_table_raster_research/stage13_20261124`.

```
py repro/stage13/manifest.py $OUT                      # frozen EVAL_MANIFEST.json
py repro/stage13/retrieval_ablation.py $OUT            # R0-R3 (uncached reference)
py repro/stage13/lexical_ranking.py $OUT               # LEXICAL_RANKING_ABLATION.csv, LEXICAL_AUDIT.json
py repro/stage13/lexical_e2e.py $OUT L1|L2|F1          # BM25L@16, BM25L@64, BM25+BM25L RRF
py repro/stage13/integrated_fusion.py $OUT             # BD_C2_F, BD_C2_F_V rows
py repro/stage13/cls_sample.py $OUT ; py repro/stage13/cls_labels.py $OUT   # 58-image classification set
py repro/stage13/vlm_run.py $OUT ABCD ; py repro/stage13/vlm_eval.py $OUT   # SmolVLM-500M
py repro/stage13/prepare_native20.py $OUT '<configs json>'  # NATIVE20_EVALUATION_MANIFEST.json
py repro/stage13/aggregate_retrieval.py $OUT           # RETRIEVAL_DEPTH_ABLATION.csv, RETRIEVAL_SUMMARY.json
py repro/stage13/q222_trace.py $OUT
py repro/stage13/raster_run.py $OUT                    # DePlot (pinned, E: cache) + classical
py repro/stage13/raster_eval.py $OUT                   # RASTER_EVALUATION.json
py repro/stage13/q511_trace.py $OUT
py repro/stage13/cache_verify.py $OUT cold|warm|fill   # extraction-cache equivalence
py repro/stage13/integrated_ablation.py $OUT           # INTEGRATED_OFFLINE_ABLATION.csv
py repro/stage13/finalize.py $OUT manifest ; py repro/stage13/finalize.py $OUT
py -m pytest -q tests/test_stage13_mechanisms.py tests/test_stage13_extraction_cache.py
```
