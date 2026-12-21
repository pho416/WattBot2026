# Stage 18E — N1 Numerical Provenance Investigation (`q052`)

## Verdict: **HOLD (Zero-Regression Provenance Cue Does Not Exist)**

## 1. Exact Source Provenance (`luccioni2024:sec6:p7`)
Inspecting `node_fts` proved that **both `2.9` and `2.907` appear verbatim inside the exact same paragraph (`luccioni2024:sec6:p7`)**:
- **Prose summary (char 357, 1dp):**
  > *"multimodal tasks such as image captioning and image generation are on the highest end of the spectrum (**0.06-2.9 kWh** for 1,000 inferences)."*
- **Table 2 (`luccioni2024:sec6:p7:s119`, char 1526, 3dp):**
  > *"image generation **2.907** 3.31"* (mean & std in kWh per 1,000 queries)

## 2. Scorer Tolerance & Cross-Question Regression Proof
- `q052` asks for *"the average energy consumption, in kWh per 1,000 inferences, at the very top of the range reported across tasks, which is reached by image generation"*; gold is **`2.9`** (`1dp`, from the prose range summary). M1 faithfully extracted Table 2's exact mean **`2.907`** (`3dp`).
- Under official `Score.py` (`rel_tol=1e-3, abs_tol=1e-3`): `|2.907 - 2.9| = 0.007 > 0.0029`, so `val_ok=False`.
- **Decisive regression proof on the same Gate 3 cohort:** Replaying a 1dp rounding rule on Gate 3's 2+dp numeric predictions causes **4 immediate regressions**:
  - **`q183`:** `2.907 -> 2.9` (**GOLD IS `2.907`!** — the exact same `luccioni2024` image-generation Table 2 figure!)
  - `q104`: `1.33 -> 1.3` (gold `1.33`)
  - `q193`: `0.42 -> 0.4` (gold `0.42`)
  - `q416`: `0.002 -> 0.0` (gold `0.002`)

## 3. Decision
Because `q052` (`gold=2.9`) and `q183` (`gold=2.907`) reference the exact same `luccioni2024` image-generation energy figure from the same paragraph with different gold rounding conventions, **no zero-regression numerical provenance rule exists**. **Mark N1 = HOLD.** Preserve exact source precision (`2.907`) and do not modify arithmetic or rounding to chase `q052`.
