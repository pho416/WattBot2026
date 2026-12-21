# Stage 18F.2 — Final Architecture Decision

## Decision: **`KEEP_NATIVE_A`** (Native Stage 17 Baseline + Approved Stage 18A `D1` Serializer)

> [!NOTE]
> The 12-question failure-enriched development cohort is **diagnostic only**, not an independent or representative estimate of competition performance. All 15 strict zero-touch validation questions remain uninspected and untouched.

## 1. Complete Matched Official Scorecard (12q, `Score.py`, All 31/31 Fresh Calls on `Wafer`)

| Treatment | Official Score | Answer Acc | Cit Prec / Rec / F1 | NA Acc | False Abs | False Ans on NA | Prompt / Comp Tokens | Cost (Arm-Attributed) | Mean Latency |
|---|---:|---:|---|---:|---:|---:|---|---:|---:|
| **`H`** (Hist. Ref.) | `0.7881` | `0.8333` (10/12) | `0.579 / 0.806 / 0.6306` | `1.00` | `1/12` | `0/0` | `424,043 / 6,073` | `$0.018277` | `4.11s` |
| **`A`** (Fresh Native) | `0.7839` | `0.8333` (10/12) | `0.572 / 0.681 / 0.5972` | `1.00` | `2/12` | `0/0` | `420,489 / 6,228` | `$0.018454` | `4.26s` |
| **`B4`** (`A+T1+R1-C`) | `0.7811` | `0.8333` (10/12) | `0.558 / 0.681 / 0.5833` | `1.00` | `2/12` | `0/0` | `420,164 / 6,161` | `$0.012678` | `3.89s` |
| **`B5`** (`B4`+Prot. Exp.) | **`0.7992`** | `0.8333` (10/12) | `0.635 / 0.806 / 0.6722` | `1.00` | **`1/12`** | `0/0` | `426,773 / 6,258` | `$0.009608` | `4.13s` |

*(Total actual new Stage 18F.2 spend: **`$0.032775`** across 31 sequential requests vs `$0.08` hard cap; `$0.047225` unused; `0` retries, `0` planner/vision calls. Lower attributed costs on B4/B5 reflect `Wafer` prompt-prefix caching from sequential dispatch.)*

## 2. Four Required Paired Contrasts
1. **`B4 vs Fresh A` (Retrieval remediation `T1_depth192 + R1-C`):** `-0.0028` Official Score (`0 WINS, 1 LOSS [q438], 11 TIES`). No downstream gain.
2. **`B5 vs B4` (WP3 Protected post-Packer expansion):** `+0.0181` Official Score, `+0.0889` CitF1 (`3 WINS [q468, q438, q214], 0 LOSSES, 9 TIES`). Clean citation gain and `1` fewer false abstention (`q176`), `0` answer-accuracy wins.
3. **`B5 vs Fresh A` (Combined):** `+0.0153` Official Score, `+0.0750` CitF1 (`2 WINS [q468, q214], 0 LOSSES, 10 TIES`).
4. **`Fresh A vs Historical H` (Observed generation variance on identical baseline):** `-0.0042` Official Score (`2 WINS [q438, q454], 2 LOSSES [q468, q214], 8 TIES`).

## 3. Target Diagnostics (`q516`, `q469`, `q176`, `q189`)
- **`q516` (`gold=64`):** `H=64 (1.0)`, `A=64 (1.0)`, `B4=64 (1.0)`, `B5=64 (1.0)` — `B5` confirmed to eliminate Stage 18F's `q516` regression.
- **`q469` (`gold=0`):** `H=0 (1.0)`, `A=0 (1.0)`, `B4=0 (1.0)`, `B5=0 (1.0)` — hard guard passed across all arms.
- **`q176` (`gold=transparency and accountability`):** `A` and `B4` falsely abstained (`is_blank`, `0.05`); `B5` avoided abstention (`estimation of AI energy consumption...`, `0.05`) but still scored `val_ok=False` because `ebert2024:sec6:p6:s245` was not retrieved.
- **`q189` (`gold=1.59`):** `is_blank` (`0.05`) across all four arms (`H, A, B4, B5`).

## 4. Why `KEEP_NATIVE_A` (Smallest-Treatment Principle)
- **Zero answer-accuracy gain:** All four arms scored identical `10/12 (0.8333)` Answer Accuracy; neither `q176` nor `q189` flipped to `val_ok=True`.
- **Variance overlap:** Both of `B5`'s wins over `Fresh A` (`q468`, `q214`) are citation-only deltas on the exact two questions where `Fresh A` drifted below `Historical H` (`2W/2L` generation variance even on identical provider `Wafer` at `temperature=0.0`).
- **Discipline:** Retaining **`KEEP_NATIVE_A`** (+ zero-regression Stage 18A `D1` serializer + read-only `LineageRecorder`, keeping `B5` and `V1-Layer2` as independently switchable opt-in modules, and permanently rejecting pre-Packer `R1-B`) maximizes reliability without unverified complexity.

## 5. Frozen Artifacts & Stopping Conditions
- Canonical `configs/inference/candidate.json` untouched; `configs/inference/semantic_candidate.json` unpromoted; historical Stage 13–17 artifacts untouched.
- Immutable final-validation manifest preserved at `outputs/research/stage18f_20261127/STAGE18F_FINAL_VALIDATION_MANIFEST.json` (`15` strict zero-touch IDs uninspected).
- **STOPPED after Stage 18F.2.** Stage 19 not started; no competition submission generated.
