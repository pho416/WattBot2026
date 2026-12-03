# M1 model comparison on B's enriched contexts (2026-12-03). Nothing uploaded; no submission changed.

Harness: `wt_sprint/repro/cp_runtime/m1_model_compare.py` (prep / run / score). Records: `arms/*.jsonl`. Metrics: `score_latest.json`.

## Setup
- **Contexts:** the 20 exposed B records (`abc_matched_20261202/B`). For each, the request is the hash-verified production-sample request (`m1:2`; sha256 checked against the log). Retrieval was not rebuilt and no evidence was added.
- **Identity:** the dispatched body is the saved body with only `model` and `provider` replaced. Messages, temperature 0 and max_tokens 8192 are unchanged. Reasoning is `effort: medium`, as in production, except for GLM (see below).
- **Post-processing (identical for every arm, including the reused DeepSeek sample):**
  1. `parse_native_answer(deterministic_v2)`
  2. `validate_and_ground_citations` (visible refs)
  3. numeric normalization
  4. strict ref list
  5. official fields (0.75 value + 0.20 F1 + 0.05 NA)
  - A response the production parser rejects counts as a failed sample, scored as blank.
- **Baseline:** DeepSeek V4.1 Flash, using the saved production sample 0 of B (not B's final vote). Replays use the same pinned route (`wafer/us`, max_price 0.036/0.5).
- **Cohort (14):**
  - B failures: q103 (binding), q291, q432, q441 (answer form).
  - Competing numeric evidence: q045, q548, q022, q203, q426.
  - Cross-source: q083, q215, q072.
  - Controls with year distractors: q044, q046.
  - Extra controls (Qwen only): q055, q201, q424, q011, q028, q365.

## Provider verification (OpenRouter catalog and endpoints, 2026-12-03)

| Model | Route used | USD/M in / out | Reasoning | Structured outputs |
|---|---|---|---|---|
| deepseek/deepseek-v4.1-flash-1017 | wafer/us (production pin) | 0.036 / 0.50 | effort honored (~150–300 tokens) | supported, not used by production |
| z-ai/glm-5.3-flash | wafer/us (nvfp4) | 0.042 / 0.184 | **`effort` ignored (1 token)**; `enabled: true` honored (~250–500) | supported |
| qwen/qwen3.8-flash | alibaba (only live provider) | 0.15 / 0.47 | effort honored (~150–3200) | supported |

The production contract does not use `response_format`, so no arm used it.

## Single-sample comparison (14 questions)

| Arm | Official | Correct | Citation F1 | Numeric correct | Abstain / failed | Context-distractor picks | Cost |
|---|---|---|---|---|---|---|---|
| DeepSeek V4.1 Flash (saved sample) | 0.723 | 9 | 0.952 | 9/10 | 0 / 0 | 0 | 0.0193 |
| GLM 5.3 Flash, reasoning off | 0.708 | 9 | 0.881 | 9/10 | 1 / 1 | 0 | 0.0206 |
| GLM 5.3 Flash, reasoning on | 0.570 | 7 | 0.726 | 7/10 | 3 / 3 | 0 | 0.0232 |
| Qwen3.8 Flash | **0.883** | **12** | 0.952 | 10/10 | 0 / 0 | 0 | 0.0847 |

- **GLM** breaks the output contract under the identical instructions. It adds prose before the JSON, uses YAML-like fields, and with reasoning on returns no JSON in 2 of 14 cases (q044, q215). It never fixed a B failure, so it was not expanded.
- **Qwen's apparent gains:** q045 (365, not [365,1825]), q103 (evaporation) and q441 (renewable energy capacity), with no losses.

## Replication of Qwen's gains (same order, second sample)
- **q103:** evaporation again (2/2). DeepSeek gives "consumption" in 5 of its 6 historical samples (A ×3, B ×2, C ×1); the one exception is C, which gave "evaporation" once.
- **q441:** Qwen reverts to "global renewable energy capacity", DeepSeek's answer in 6 of 6 historical samples.
- **q045:** Qwen reverts to [365,1825]. DeepSeek's own samples split on this question (B: production [365,1825], other two samples 365), and B's 2-of-3 vote already outputs 365.

**Conclusion:** one question (q103) is a stable Qwen-only fix. That is about +0.054 official on 14 questions, at about 4.4× DeepSeek's input price. The other two single-sample "gains" are sampling variance that DeepSeek shows too.

**Extra controls (6 DeepSeek successes):** Qwen gets 6/6 correct; matched Δ +0.006 (q055 citation gain, q424 citation loss).

## Evidence-order permutation (`gold_last`, 8 competing-measurement questions)
- **Method:** whole `[ref_id=…]` blocks are reordered and are byte-identical, with the same block multiset and length (asserted). Blocks from the decisive source move to the end, so the first decisive block sits at 73–97% of the context instead of 0–61% (median ~3%).
- **Results:**
  - DeepSeek: 7/8 → **8/8** (official 0.890 → 0.992).
  - Qwen: 8/8 → 8/8 (0.983 → 0.992).
  - No context-distractor picks by either model under either order.
- **Answer:** DeepSeek's success on these contexts does not depend on the decisive evidence being early, and Qwen is no more robust when several plausible measurements coexist. Both are at ceiling on this subset. Reverse and seeded-shuffle orders move the decisive block much less (both ends hold decisive blocks), so they were not run.

## Complementarity / heterogeneous reasoning
- No question where DeepSeek is right and Qwen wrong. One stable Qwen-only fix (q103). Three shared systematic failures:
  - q291 and q432: answer-form or gold-convention problems.
  - q441: mostly.
- A heterogeneous DS, DS, Qwen 2-of-3 vote would **not** fix q103, because DeepSeek's majority is "consumption". A disagreement trigger on DeepSeek samples would not fire either (they agree).
- Not justified on current evidence. Not run.

## Model × representation (graph interaction): pending, by design
- The corrected question-conditioned representation (binding_experiment_20261203: arms N / G1 / T1 / G2) is still being tuned. Only the q029 pilot exists, and its passage-selection coverage diagnostic is running.
- The harness replays that experiment's recorded `system_addendum` byte for byte, after checking that its base request sha256 equals the cohort's. Reconstruction was verified against the pilot's logged bodies (same 1852-character system base, identical user evidence).
- Command, to run once that experiment has records for the B-context diagnosis questions (q011, q045, q103, q291, q432, q441):

```
PY=../conda_envs/wattbot2026/bin/python; S=repro/cp_runtime/m1_model_compare.py; R=../WattBot2026/outputs/research/binding_experiment_20261203/worker_*/records.jsonl
QW="--model qwen/qwen3.8-flash --provider alibaba alibaba/us-east-1 --max-in 0.15 --max-out 0.47 --cap-usd 0.35 --ids q011 q045 q103 q291 q432 q441"
$PY $S run --arm qwen_N  $QW --addendum-from $R --addendum-arm N
$PY $S run --arm qwen_T1 $QW --addendum-from $R --addendum-arm T1   # or G2, whichever the ablation selects
```

- This gives a 2×2 (DeepSeek vs Qwen) × (N vs representation) on identical bodies. The DeepSeek cells come from the binding experiment itself.
- Estimated cost: about USD 0.07, within the remaining expansion (0.119).

## Spend
- Total: **USD 0.231203** (67 calls; 0 uncertain; 0 errors).
  - Initial comparison and permutations: 0.184179 (cap 0.20).
  - Qwen-only expansion: 0.047024.
- Own cap file: `SHARED_CAP.json`. Separate from the graph / binding experiments' `SHARED_CAP_P2.json`.

## Decision
- **Keep DeepSeek V4.1 Flash as M1.**
- Qwen3.8 Flash has one stable fix in 20 exposed questions, no measurable robustness advantage under competing evidence or permutation, and about 4× the cost per call. A full 317-question single-sample swap would cost about USD 1.9 against about 0.4 for DeepSeek.
- GLM 5.3 Flash is rejected for output-contract non-compliance.
- Preserved and untouched: 0.899, 0.897 and the two-answer visual-recovery submissions.
