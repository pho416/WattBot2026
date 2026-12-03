# Final validity decision — Stage 14

**Bottom line:** The Stage 14 ranking Qwen ≫ DePlot ≫ ChartVerse ≫ PP-Chart2Table is **not scientifically defensible as a statement about model capability.** Qwen's first place survives the audit. The order below it does not: PP-Chart2Table ran with silently broken FP16 numerics, and ChartVerse's score mostly reflects runtime and format failures. Repair Stage 14 (a targeted corrected rerun of R2 and R3 plus evaluator hardening) before Claim Validation.

## 1. Did we run each model correctly?
- **Qwen3.5-9B: yes, with documented deviations** (greedy, FP16). Supported non-thinking switch, explicit placement, 76/76 valid outputs, no NaN signature. Residual risk: silent FP16 degradation short of NaN is not excluded.
- **DePlot: yes.** Official prompt, FP32, same authenticated images. Only P08 hits the 512-token cap, and that output was already degenerate.
- **ChartVerse-8B: no.** FP16 overflow (`language_model.layers.2.mlp`) produced all-NaN logits on 9 requests. The `balanced` placement left GPU1 without headroom (23 unrecovered OOMs). The empty-think JSON prefill forces an unsupported mode that the model escapes (a second `</think>` followed by free-form analysis). The 1.2k budget is far below the published 16k.
- **PP-Chart2Table: no.** PaddleX auto-selected FP16 on sm_75. The official model-card example fails in FP16 (0/17 rows) and reproduces exactly in FP32 (17/17).

## 2. Are the current results scientifically defensible?
Only the **Qwen row**, and the **DePlot row** as an archived baseline. The R2 and R3 rows measure implementation defects. The R2 denominator (8/69) also silently drops 5 unexecuted points. Latency comparisons are contaminated by a saturated host CPU (load ≈ 62/40).

## 3. How much of the gap is explained by confirmed runtime failures?
- **Paddle:** essentially all of it. Strict recovery goes from 2 → **51/74** in FP32 with the unchanged evaluator (Qwen 57). Its gap to Qwen shrinks from 55 points to 6, and to ~0 if P10's `V100 (Watts)` headers are bound fairly (post hoc).
- **ChartVerse:** runtime failures (NaN P03/P06, OOM P05) account for 21 of the 74 points, i.e. coverage of 0 on those figures. Fixing the runtime alone moves strict D0 only 8 → 13, because the recovered outputs still trip the evaluator's format rules.

## 4. How much is explained by confirmed inference or evaluation defects?
For ChartVerse, format/evaluation issues dominate the *scored* loss:
- invalid JSON numerals (`10^3`, bare `7B`);
- a complete JSON object discarded after a later `</think>`;
- tick-indexed categories;
- table-only positional binding.

Predeclared format-tolerant rules (D1) plus the pre-think amendment move corrected ChartVerse from 13 → **48/74**. The same rules change Qwen, DePlot and Paddle by **0**, so the evaluator is not secretly favoring Qwen. The alias table tracks the strings R0/R1 emitted (no-alias: R0 −13, R1 −15) and understates Paddle-FP32 on P10 by 6. The Qwen–ChartVerse gap falls from 49 (as published) to **9** (corrected runtime + D1 + A1).

## 5. Does ChartVerse perform materially better under its intended question-conditioned task?
**No evidence that it does.** Under the official reasoning-mode configuration (published template, sampling, 16k budget; n = 6 frozen questions, single run) it scored 4/6 against Qwen's 6/6 in direct mode. QA mode does improve ChartVerse relative to its own extraction-derived answers (1/5 → 3/5 numeric), but the sample is far too small for a material claim either way. Unresolved at scale.

## 6. Is Paddle's poor performance a genuine model limitation or an implementation problem?
**An implementation/runtime problem (confirmed).** The cause is FP16 on a GPU without BF16. It is silent because logits stay finite, and it produces arithmetic progressions (including P08's −0.2 W/row sequence), index categories and invented labels. In FP32, P08 becomes a correct step table (30 / 41.8 to 23 s / 39.0 / 32 / 30.2 W). The cuDNN and dtype-promotion warnings are not the cause: both appear in the FP32 run that reproduces the official output. **Genuine limitations remain:** no chart/non-chart rejection (numeric tables on 5/7 controls), raw-unit x values (P04), and the dual-axis error on P06.

## 7. Does P08 demonstrate real complementary capability or a representation mismatch?
**A representation mismatch, plus small genuine errors in both models — not complementary capability.**
- Strict 0/5 (Qwen) vs 4/5 (ChartVerse) comes from duplicated-x step vertices and transition-oriented sampling versus 5 s sampling.
- Read as curves, both score 4/5 and both fail at 37 s.
- Against the pixel-traced source curve, Qwen is *more* faithful (0.92 of a 0.5 s grid within 0.8 W) than ChartVerse (0.73). The strict metric inverted the order.
- Asked directly, both give 32 W at 37 s.
- Qwen's real error is ending the 42 W plateau at the 20.24 s red guide instead of 22.97 s. ChartVerse's QA answer makes the same guide error.

## 8. Is Qwen still the strongest feasible primary VLM after the audit?
**Yes**, with a much smaller margin than reported. It leads in every scoring variant (57 strict, fewest wrong values among VLMs, best non-chart rejection, 6/6 QA). The defensible statement is now "Qwen > PP-Chart2Table-FP32 ≈ corrected ChartVerse > DePlot", not "Qwen ≫ all".

PP-Chart2Table-FP32 is the strongest complementary extractor (+7 source-verified points on P02), but only behind a chart gate. Its complementarity was observed with gold-assisted selection on an exposed set and is not a fusion result.

## 9. Which models require a corrected rerun?
| Model | Rerun? | Scope and configuration |
| --- | --- | --- |
| PP-Chart2Table | **Yes (required)** | Full Stage 14 scope (18 requests) in FP32. Already done diagnostically in 4 min (`experiments/paddle_fp32_gpu_all18.jsonl`); repeat through `run.py` in a new run directory with a protocol amendment that pins `dtype=float32`. |
| ChartVerse-8B | **Yes (required for any ranking claim)** | All 76 requests: BF16 language model + FP16 vision tower (or FP32 where memory allows), a layer split that leaves ≥1.5 GiB per GPU, the predeclared 2 MP recovery, and the hardened evaluator rules frozen beforehand. Separately, a larger frozen QA set in official reasoning mode if question-conditioned use is in scope. |
| Qwen3.5-9B | Recommended, low priority | A BF16-LM spot check on a handful of figures to exclude silent FP16 degradation; no full rerun justified by current evidence. |
| DePlot | No | Valid archived baseline. |

## 10. Proceed to Claim Validation, revise the visual evidence representation, or repair Stage 14 first?
**Repair Stage 14 first**, in this order:
1. Freeze evaluator hardening (format tolerance, symmetric binding, provenance-recorded aliases, unit-suffix handling without collisions, separate runtime/parse/visual denominators, an extent check for out-of-range series).
2. Run the corrected R2/R3 reruns under new protocol amendments.
3. **Revise the visual-evidence representation in the same step.** Evidence should carry piecewise-constant / segment descriptions with source-checkable transition intervals, and should record series extent, because strict sparse points mis-score step curves (P08) and miss extrapolation (P09 ε=5).

Claim Validation (C0–C4) should then start from the selected VLM's re-scored outputs. Its scope/extent validator (C3) is directly motivated by findings E14 and P08. Until the reruns exist, do not cite the R2/R3 numbers or the "Paddle adds 0/74" conclusion in `HYBRID_SELECTION_DECISION.md`; that conclusion is refuted.

## Confidence and limits
- Exposed development set (10 positive figures, 74 points).
- QA n = 6, single sampled run.
- D1/A1/D2 were written after some outputs were seen (disclosed).
- Corrected ChartVerse still uses original FP16 outputs for 69/74 points.
- The 20 OOM'd ChartVerse classification items were not rerun.
