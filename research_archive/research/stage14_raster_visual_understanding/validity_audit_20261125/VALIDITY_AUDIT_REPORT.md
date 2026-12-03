# Stage 14 validity audit — report

Audit of `outputs/research/stage14_raster_visual_understanding/stage14_20261125/` (GPU154, 2026-11-25), performed as an adversarial review of the reported ranking: R0 DePlot 21/74, R1 Qwen3.5-9B 57/74, R2 ChartVerse-8B 8/69, R3 PP-Chart2Table 2/74.

## Headline
Two of the four arms were not run correctly. **PP-Chart2Table** suffered silent FP16 numerical degradation: the official example fails in FP16 and reproduces exactly in FP32, where the model scores **51/74** with the unchanged evaluator. **ChartVerse** suffered FP16 NaN overflow, a placement-induced OOM, an unsupported prompt mode and evaluator format rejections; corrected and scored format-tolerantly it reaches **48/74**. **Qwen remains first (57/74)** under every scoring variant, but its margin is far smaller than reported. Decision: **repair Stage 14 before Claim Validation** (`FINAL_VALIDITY_DECISION.md`).

## Deliverables
| File | Content |
| --- | --- |
| `OFFICIAL_INFERENCE_PARITY.md` | Adapter vs pinned upstream for each model; deliberate vs accidental deviations |
| `HARDWARE_RUNTIME_FINDINGS.md` | H1–H13: CPU/RAM/I/O, OOM attribution, FP16 NaN (R2), FP16 silent degradation (R3), Paddle warnings |
| `CHECKPOINT_AND_PREPROCESSING_AUDIT.json` | Independent re-hash (R1 14/14, R2 16/16, R3 8/8 files match upstream), dtypes, processors, templates, image formats |
| `GENERATION_FAILURE_ATTRIBUTION.csv` | 188 rows, one per unique request, with failure class, layer, mechanism, points at stake and corrected-run outcome |
| `EVALUATOR_VALIDITY_AUDIT.md` | E1–E14 evaluator findings, alias ablation, conditional vs full-coverage recall |
| `P08_REPRESENTATION_TRACE.json` | Pixel-traced source curve, claim-by-claim audit, D0/D2/D3 and QA |
| `CONTROLLED_SANITY_CHECK_RESULTS.json` | Tests A–D |
| `REVISED_MODEL_COMPARISON.md` | All arms × scoring variants, paired overlaps, per-figure table, QA |
| `FINAL_VALIDITY_DECISION.md` | Answers to the ten decision questions |
| `PREDECLARED_DIAGNOSTIC_RULES.md` | Rules frozen before alternative scoring (with a disclosed amendment) |
| `experiments/`, `scripts/`, `tests/`, `upstream/`, `snapshots/` | Raw audit outputs, code, 12 passing tests, pinned upstream files, hash snapshots |

## Issue register
| Issue | Status | Models / requests | Layer | Impact on ranking | Corrective action | Rerun? |
| --- | --- | --- | --- | --- | --- | --- |
| FP16 silent degradation in PP-Chart2Table (auto-selected, no BF16 on sm_75) | **confirmed** | R3, all 18 | prediction correctness (runtime numerics) | 2 → 51/74; R3 moves from last to second | Pin FP32 | **yes** (done diagnostically) |
| FP16 NaN overflow in ChartVerse LM layer 2 | **confirmed** | R2, 9 requests (16 points, 7 cls) | prediction validity | Unscorable outputs counted as missing | BF16 LM + FP16 vision | **yes** |
| ChartVerse placement starves GPU1 | **confirmed** | R2, 23 requests | runtime / coverage | 5 points + 20 cls items missing | Explicit layer split | **yes** |
| ChartVerse prefill forces an unsupported direct mode; 1.2k budget vs 16k | **confirmed** (P10 second `</think>`) | R2 | task formulation / parsing | Truncation and discarded JSON | Use supported mode or tolerant parsing | in R2 rerun |
| Evaluator rejects `10^k`, bare tokens, tick-indexed categories, pre-think JSON | **confirmed** | R2 (0 effect on others) | parsing / scoring | R2c 13 → 48 | Freeze hardened rules | rescoring only |
| Table-only positional binding | **confirmed asymmetry** | R2 P04 (+4) | binding | small | Make symmetric | rescoring only |
| Alias table tracks R0/R1 strings | **confirmed** | R0 (−13), R1 (−15) without aliases; R3c P10 (−6) | binding | Qwen lead persists | Source-derived aliases with provenance | rescoring only |
| Strict sparse points mis-score step curves | **confirmed** | P08 (R1 0/5 → 4/5 under D2; dense trace favors Qwen) | scoring / representation | Inverted P08 order | Segment-aware secondary metric | no |
| Out-of-extent points unpenalized | **confirmed** | P09 ε=5 (R1, R2) | scoring | precision overstated | Extent check | no |
| CPU saturation altered answers | **ruled out** | all | performance only | none (latency invalid) | Do not rank latency | no |
| RAM/swap/I/O, co-tenant GPU memory | **ruled out** | all | — | none | — | no |
| Paddle cuDNN / dtype-promotion warnings as cause | **ruled out** (also present in correct FP32 run) | R3 | — | none | — | no |
| Checkpoint corruption / wrong revision | **ruled out** (full re-hash) | R1–R3 | — | none | — | no |
| Preprocessing (RGB, orientation, resize) defects | **ruled out** | all | — | none | — | no |
| Silent FP16 degradation in Qwen | **unresolved** (no NaN signature) | R1 | prediction | unknown, likely small | BF16 spot check | low priority |
| ChartVerse better in its intended QA task | **not supported** (4/6 vs Qwen 6/6, n = 6) | R2 | task | none established | Larger frozen QA set if in scope | optional |

## Experiments run (all local, zero paid API calls, GPUs 1 and 4 only after idle checks)
- Paddle FP16 vs FP32 on the official example + 5 predeclared images; FP32 full 18-request corrected run (~4 min).
- ChartVerse FP16 first-token NaN localization (5 requests).
- Pure BF16 attempt (preserved; OOM on sm_75).
- BF16-LM/FP16-vision rerun of the 8 runtime-invalid requests (+ q511/P07 parity controls).
- P05 under the predeclared 2 MP recovery.
- Frozen 6-question QA: Qwen direct and ChartVerse official reasoning mode.

No full benchmark rerun of any VLM was performed.

## Protection receipt
- `snapshots/PRE_AUDIT_SHA256.txt` (taken before any audit action) vs `snapshots/POST_AUDIT_SHA256.txt`: **220/220 files identical**. Covered: every file in the Stage 14 run directory (raw predictions, protocols, runtime records, metrics), every file in `stage13_20261124` (frozen references, figures, manifests), and all `repro/stage13` and `repro/stage14` sources.
- No new files were created in either protected directory. The evaluator and the frozen references were not modified; all alternative scoring imports them read-only.
- Git: HEAD `7af8d62` unchanged. Nothing staged or committed; no push. Working-tree modifications are the two pre-existing files (`repro/stage8f/native_ab_runner.py`, `tests/test_native20_run.py`), identical to the pre-audit state. All audit files are untracked under `validity_audit_20261125/`.
- Canonical retrieval backbone, production profiles and the project `.venv` were not changed. Inference used the existing isolated `/tmp/wattbot-stage14.VJejE4` environments and model caches; no new packages were installed. Upstream model cards/configs and the DePlot tokenizer were downloaded into `upstream/` only.
- No other user's process was touched. Only this audit's own probe was stopped once (the pure-BF16 attempt), and both GPUs were released at the end.
