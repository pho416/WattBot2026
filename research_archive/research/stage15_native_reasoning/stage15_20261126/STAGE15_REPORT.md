# WattBot 2026 — Stage 15: Native Scientific Reasoning & Optimal Model Selection Report

**Date**: 2026-11-26  
**Backbone Contexts**: Frozen `BD_C2_V` / `BD_C2` + Stage 14 RAFR-v1 Arm D multimodal compatibility contexts  
**Official Metric** (`data/raw/Score.py`): `0.75 * Answer Accuracy + 0.20 * Citation F1 + 0.05 * NA Accuracy`  
**Recommended Competition Model**: **`deepseek/deepseek-v4.1-flash-1017`** with **`reasoning={"effort": "medium"}`**, **`max_tokens=8192`**, **`temperature=0.0`**, and frozen **`deterministic_v2`** serialization (`Option B`, single native reasoning model; **~\$0.90 total** for all 317 Kaggle test questions).

---

## A. Native Model Inventory (Live OpenRouter Snapshot, 2026-11-26)

Queried live from OpenRouter `/api/v1/models` (438 models total; 86 non-batch ≥128k-context candidates saved in `openrouter_models_snapshot.json`).

| Model ID | Family | Ctx | Live Pricing (\$/M in / out) | Reasoning | JSON | Est. Cost/q (50k in + 500 out) | Stage 15 Disposition |
|---|---|---:|---:|:---:|:---:|---:|---|
| `deepseek/deepseek-v4.1-flash-1017` (OFF) | DeepSeek | 1.05M | \$0.036 / \$0.500 | OFF | Yes | \$0.0018 | **Baseline Control (`M0`)** — reused on Dev (`\$0.00`), fresh on Ind Val (`\$0.0207`) |
| `deepseek/deepseek-v4.1-flash-1017` (ON `medium`) | DeepSeek | 1.05M | \$0.036 / \$0.500 | **ON** | Yes | \$0.0018 | **SELECTED WINNER (`M1`)** — evaluated on Dev, Ind Val, & Multimodal Compat |
| `anthropic/claude-haiku-5.5` (ON `medium`) | Anthropic | 1.00M | \$0.100 / \$0.500 | **ON** | Yes | \$0.0069 | **Evaluated (`M2`)** — highest Dev `DET_V2` (`0.8951`), but regressed on Ind Val (`0.7778`) + 5/39 JSON quote-escape errors |
| `deepseek/deepseek-v4-pro-0813` (ON `medium`) | DeepSeek | 1.05M | \$0.111 / \$4.440 | **ON** | Yes | \$0.0086 | **Evaluated (`M4`)** — exact 24/24 tie with `M1` on Dev (`0.8625`) at 4.8× cost & 3.1× latency; dominated |
| `qwen/qwen3.7-flash` (ON `medium`) | Qwen | 1.00M | \$0.030 / \$0.130 | **ON** | Yes | \$0.0054 | **Evaluated (`M5`)** — scored `0.8132` (`1W/6L/17T` vs `M1`) at 3.0× cost & 5.0× latency; dominated |
| `openai/gpt-5.6-luna-pro` (ON `medium`) | OpenAI | 1.05M | \$0.200 / \$1.200 | **ON** | Yes | \$0.0320 | **1-q Smoke (`M3`)** — tokenized `q519` at 249.5k tokens (4.1× DeepSeek's 61k) → \$0.032/q; rejected on cost |
| `google/gemini-3.1-flash-lite` | Google | 1.05M | \$0.250 / \$1.500 | ON | Yes | ~\$0.0150 | Not needed — `M1` already achieved 0.9286 sufficient-evidence Dev & 0.8853 Ind Val at 8× lower cost |
| `google/gemini-3.8-flash` / `claude-sonnet-5.5` | Google / Anthropic | 1.00M | \$0.75–\$2.00 / \$3.75–\$10.00 | ON | Yes | \$0.04–\$0.12 | Rejected — prohibitive 317q deployment cost (\$13–\$38) without clear ceiling need |

---

## B. Actual Evaluation Results (Cohorts Reported Separately — Never Pooled)

### B.1 Frozen Dev Cohort (`DEV_COHORT_FROZEN.json`, `n = 24`: 17 `native20c:BD_C2_V` + 7 `a_vs_bd_c2:BD_C2`)
*Disclosure*: `M0` on Dev reuses byte-identical historical responses from `native20c` and `a_vs_bd_c2` (`\$0.00` incremental spend); all other arms were executed live on identical frozen messages.

| Arm | Model & Reasoning | RAW Official | **DET_V2 Official** | DET_V2 Acc | Cit F1 | NA Acc | FA / Inc | Suff-21 (`DET_V2`) | Parse Err | Actual Cost | Mean Lat | Paired vs `M0` (`DET_V2`) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `M0` | `deepseek-v4.1-flash-1017` OFF (reused) | 0.7067 | 0.7379 | 17/24 (0.708) | 0.7833 | 1.000 | 4 / 3 | 0.8362 | 0 | \$0.0000 | 2.43s | — |
| **`M1`** | **`deepseek-v4.1-flash-1017` ON `medium`** | **0.8000** | **0.8625** | **20/24 (0.833)** | **0.9375** | **1.000** | **1 / 3** | **0.9286** | **0** | **\$0.0427** | **3.44s** | **6W / 1L / 17T (+0.1246)** |
| `M2` | `claude-haiku-5.5` ON `medium` | 0.7056 | 0.8951 | 21/24 (0.875) | 0.9444 | 1.000 | 1 / 2 | 0.9254 | 4 | \$0.1666 | 4.52s | 6W / 2L / 16T (+0.1572) |
| `M4` | `deepseek-v4-pro-0813` ON `medium` | 0.8000 | 0.8625 | 20/24 (0.833) | 0.9375 | 1.000 | 1 / 3 | 0.9286 | 0 | \$0.2060 | 10.80s | 6W / 1L / 17T (+0.1246) |
| `M5` | `qwen3.7-flash` ON `medium` | 0.7507 | 0.8132 | 19/24 (0.792) | 0.8472 | 1.000 | 0 / 5 | 0.9127 | 0 | \$0.1292 | 17.23s | 4W / 3L / 17T (+0.0753) |

### B.2 Frozen Independent Validation Cohort (`IND_VAL_COHORT_FROZEN.json`, `n = 15` genuinely untouched `stage13 R0:BD_C2` questions)
*Frozen before evaluation* (`STAGE15_FROZEN_CONFIG.json`). Zero tuning or parser changes were made after inspecting these predictions.

| Arm | Model & Reasoning | RAW Official | **DET_V2 Official** | DET_V2 Acc | Cit F1 | NA Acc | FA / Inc | Parse Err | Actual Cost | Mean Lat | Paired vs `M0` | Paired vs `M1` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| `M0` | `deepseek-v4.1-flash-1017` OFF | **0.8920** | **0.8920** | 13/15 (0.867) | **0.9600** | 1.000 | 0 / 2 | 0 | \$0.0207 | 2.25s | — | — |
| **`M1`** | **`deepseek-v4.1-flash-1017` ON `medium`** | **0.8853** | **0.8853** | **13/15 (0.867)** | 0.9267 | **1.000** | **0 / 2** | **0** | **\$0.0220** | **2.98s** | **0W / 1L / 14T** | — |
| `M2` | `claude-haiku-5.5` ON `medium` | 0.7644 | 0.7778 | 11/15 (0.733) | 0.8889 | 1.000 | 0 / 4 | 1 | \$0.0865 | 3.09s | 0W / 4L / 11T | 1W / 3L / 11T |

*Sample-size note*: With `n = 15`, 1 question = `0.0667` accuracy (`0.050`–`0.067` official score). On Ind Val, `M0` and `M1` tied identically on answer accuracy (`13/15`); the sole `-0.0067` difference was `q162` citation precision (`['luccioni2025a', 'li2025b', 'gao2025']` vs `['luccioni2025a']`). Meanwhile `M2` dropped `-0.1075` below `M1` (`1W/3L/11T`) due to over-broadening `q102` (`[2,4]` vs `2`), verbose categorical phrasing on `q460`, and another JSON escape failure.

### B.3 Stage 14 RAFR-v1 Multimodal Compatibility Cohort (`MULTIMODAL_COMPAT_FROZEN.json`, `n = 6`: `q504` V6-enriched + 5 baseline controls)

| Arm | Model & Reasoning | RAW Official | DET_V2 Official | Acc | Cit F1 | NA Acc | Actual Cost | Mean Lat |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **`M1`** | **`deepseek-v4.1-flash-1017` ON `medium`** | **1.0000** | **1.0000** | **6/6** | **1.0000** | **1.0000** | **\$0.005659** | **2.73s** |
| `M2` | `claude-haiku-5.5` ON `medium` | 1.0000 | 1.0000 | 6/6 | 1.0000 | 1.0000 | \$0.020219 | 2.59s |

Both models cleanly consumed the authenticated Stage 14 V6 visual evidence snippet on `q504` (`val='2.9'`, `ref=['wu2021a']`), preserved `q003` (`Alphabet`) under RAFR-v1 gating, and abstained cleanly on `q021` (`is_blank`).

---

## C. Residual Failure Analysis (Evidence Acquisition vs Reasoning vs Answer Contract)

### Dev Residual Failures for Selected Winner `M1` (`4/24` imperfect under `DET_V2`)
1. **`q222` (`0.0500`, `is_blank` vs `[24.21, 25.2]` `gao2025`) — Evidence Acquisition**: Required Gemma2 vs BLOOM comparison table is missing from the frozen `BD_C2` context; all 4 models abstained (except `M5`, which hallucinated `50.5`).
2. **`q565` (`0.2500`, `2.870` vs `[1.85, 2.1]` `xia2024`) — Evidence Acquisition (Vector Figure Bug)**: The frozen `BD_C2_V` context explicitly injects a vector-figure annotation stating `2.870 seconds (±0.030)` for Fig. 4 sparse Mixtral batch-size-1; all three reasoning models (`M1`, `M2`, `M4`) faithfully reported `2.870`.
3. **`q482` (`0.2500`, `13.02` vs `13` `shen2024`) — Answer Contract / Rounding**: Exact arithmetic `80,000 / 256 / 24 = 13.02083` exceeds `Score.py`'s ±0.1% relative tolerance against rounded integer gold `13`; all 5 models emitted `13.02`.
4. **`q220` (`0.1500`, `4.53` `['amazon2023', 'shehabi2024']` vs `[3.21, 3.35]` `['amazon2023', 'li2025b']`) — Reasoning / Source Disambiguation**: Both `shehabi2024` (4.35 L/kWh) and `li2025b` (3.14 L/kWh) appeared in context; `M1` & `M4` chose `shehabi2024`, whereas `M2` chose `li2025b`.

### Independent Validation Residual Failures for `M1` (`2/15` answer misses + `2` partial citations)
- **`q440` (`0.2500`) & `q506` (`0.2500`) — Answer Contract (Categorical Exact-Match Phrasing)**: On both questions `M1` (and `M0`) retrieved the exact right concept and 1.00 citation (`luccioni2025a`, `mlperfpower2024`) — e.g. `'system-level measurement'` vs gold `'system level'` — failing strict string match.
- **`q016` (`0.8800`) & `q162` (`0.9000`) — Multi-Document Citation Set Calibration**: Exact right `answer_value` (`'2'`, `'[10,50]'`), partial citation F1.

### Impact of Frozen `deterministic_v2` Serialization Repair
- Verified against `data/raw/train_QA.csv`: **49/49** boolean rows (`answer_unit == is_blank`) use `'0'`/`'1'` and **0/245** use `'true'`/`'false'`/`'yes'`/`'no'`.
- Adding universal unitless boolean normalization (`yes/true -> 1`, `no/false -> 0` when `answer_unit == is_blank`) fixed `q387` (`Yes -> 1`) and `q216` (`False -> 0`) on `M1` with **+0.0625** Dev gain (`0.8000 -> 0.8625`) and **0 regressions** on Independent Validation or Multimodal Compat.

---

## D. Accuracy-Cost Pareto Recommendation & 317-Question Test Cost Estimate

- **Highest-Scoring Dev Model**: `anthropic/claude-haiku-5.5` (`DET_V2: 0.8951` on Dev), **NOT recommended** due to `-0.1075` regression on Independent Validation (`0.7778`), 3.9× higher cost, and 5/39 strict-JSON quote-escaping errors.
- **Best Accuracy-Cost & Recommended Competition Model**: **`deepseek/deepseek-v4.1-flash-1017`** (`reasoning={"effort": "medium"}`, `max_tokens=8192`, `temperature=0.0`, `deterministic_v2=True`):
  - **Dev (`n=24`)**: **0.8625** (`+0.1246` over `M0` OFF; **0.9286** on sufficient-evidence subset), **0** parse errors, **3.44s** latency.
  - **Independent Validation (`n=15`)**: **0.8853** (`13/15` acc, `0` false abstentions, `1.000` NA), **0** parse errors, **2.98s** latency.
  - **Stage 14 RAFR-v1 Multimodal Compat (`n=6`)**: **1.0000 (6/6)**, **2.73s** latency.
- **Selective Escalation (`Option C`)**: **Not justified**. Escalating `M1 -> M2` on abstention yielded `+0.0000` on Dev; escalating on multi-doc queries hurt Independent Validation because `M2` underperformed `M1` (`1W/3L/11T`).
- **Full 317-Question Kaggle Test Cost Estimate (No Prompt-Cache Assumptions)**:
  - Native answer inference (`M1` @ observed Dev mean `\$0.00178/q`): **~\$0.56**
  - C2 planner / retrieval LLM calls (est. `\$0.0005/q`): **~\$0.16**
  - 25% retry & token-length variance margin: **~\$0.18**
  - **Total estimated 317-question submission cost**: **~\$0.90 USD** (well under \$1.00!).

---

## E. Exact Stage 15 Budget Reconciliation

| Item | Amount (USD) |
|---|---:|
| Authorized Stage 15 Incremental Cap | **\$2.000000** |
| Confirmed Stage 15 Spend (`STAGE15_BUDGET_LEDGER.json`, 154/154 completed) | **\$0.731433** |
| Outstanding Unresolved Stage 15 Reservations (0 entries) | **\$0.000000** |
| **Total Stage 15 Committed** | **\$0.731433** |
| **Remaining Stage 15 Authorized Budget** | **\$1.268567** |
| Live OpenRouter Pre-Stage-15 Usage → Post-Stage-15 Usage (`delta`) | \$2.378429 → \$3.088332 (**+\$0.709903**) |
| Live OpenRouter Account Remaining Balance (out of \$5.00 credits) | **\$1.911668** |

*Historical ledgers in `outputs/research/backbone_api_budget/` were untouched (`\$2.022681` completed + `\$0.266797` historical unresolved).*

---

## F. Reproducible Artifacts & Verification

- Runner & Ledger: `repro/stage15/stage15_runner.py`
- Frozen Cohorts & Config: `DEV_COHORT_FROZEN.json`, `DEV_M0_REUSED_BASELINE.json`, `IND_VAL_COHORT_FROZEN.json`, `MULTIMODAL_COMPAT_FROZEN.json`, `STAGE15_FROZEN_CONFIG.json`, `STAGE15_BUDGET_LEDGER.json`, `STAGE15_SELECTION_DECISION.json`, `openrouter_models_snapshot.json` in `outputs/research/stage15_native_reasoning/stage15_20261126/`.
- Focused Tests: `tests/test_stage15_reasoning.py` + `tests/test_stage14_v6.py` + `tests/test_stage14_rafr.py` → **17/17 passed** (`pytest -q`).

---

## G. Prioritized Stage 16 Readiness List (Closing the Gap to ≥ 0.96)

1. **Fix Vector-Figure Extraction Bug on `xia2024` (`q565`)**: Audit why `BD_C2_V` injected `2.870s` instead of `1.970s` for Fig. 4 sparse Mixtral batch-size-1; fixing evidence corruption recovers high-leverage vector questions cleanly.
2. **Evidence Acquisition for Missing Tables (`q222`)**: Recover missing comparison tables (e.g., `gao2025` Gemma2 vs BLOOM) via C2 table-aware recovery before answer generation.
3. **Categorical Conciseness & Citation Precision Prompting (Dev-Validated)**: Tighten the native system prompt for concise noun-phrase categorical answers (`q440`, `q506`) and minimal-sufficient citation sets (`q162`) without relaxing refusal rigor.
4. **Promote `M1` (`deepseek-v4.1-flash-1017` ON `medium` + `deterministic_v2`) into Stage 16 End-to-End Integration**: Combine `BD_C2_V` + Stage 14 RAFR-v1 + `M1` and run a full-pipeline held-out validation sweep (~50–100 questions, ~\$0.15–\$0.25) before executing the 317-question Kaggle test submission (~\$0.90).
