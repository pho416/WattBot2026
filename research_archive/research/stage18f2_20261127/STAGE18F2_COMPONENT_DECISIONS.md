# Stage 18F.2 — Component Decisions & `q220` Provenance Verification

## 1. `q220` Redundant C2 Span Provenance Confirmation (WP1 Follow-Up)
Verified verbatim in `node_fts` that `B5`'s protected post-Packer expansion of `li2025b:sec3:p3:s77` (`[s76, s77, s78]`, `document_id='li2025b'`, `page=3`) retains complete entity, metric, scope, qualifiers, and source provenance — not merely numeric values:
- `s76`: *"With good water quality, roughly 80% of water withdrawal is evaporated and considered 'consumption' [4]."* (qualifier: water quality; metric: water consumption/evaporation).
- `s77`: *"On average, depending on the weather conditions and operational settings, data centers can evaporate approximately 1 – 9 liters per kWh of server energy: 1 L/kWh for Google's annualized global on-site water efficiency [4] and 9 L/kWh for a large commercial data center during the summer in Arizona [16]."* (entities: Google, large commercial data center; metric: L/kWh on-site water efficiency; scopes: annualized global, summer in Arizona).
- `s78`: *"Air cooling with water evaporation assistance."* (experimental/operational condition).

C2's `novel_numbers` filter skipped `li2025b:pdf3:box10` purely because this full context was already present on `li2025b` page 3.

## 2. Independent Component Verdicts

| Component | Matched 12q Measured Effect (`Score.py`) | Verdict | Rationale |
|---|---|---|---|
| **Native A + Stage 18A `D1` Serializer** | `0.7839` fresh (`0.7881` H), `10/12` Acc, `q516=1.0`, `q469=1.0`; `D1` fixes `q171`/`q515` with `0` regressions | **`KEEP_BASELINE`** | Cleanest, smallest verified configuration; preserves canonical `candidate.json` untouched. |
| **`B4` (`T1_depth192 + R1-C`)** | `0.7811` (`-0.0028` vs A; **`0W / 1L (`q438`) / 11T`**) | **`HOLD` / Do Not Promote** | Zero standalone downstream gain on 12q despite 77q offline recall lift. |
| **`B5` (`B4` + Protected Post-Packer `R1-B`)** | `0.7992` (`+0.0153` vs A, `+0.0181` vs B4, `+0.0111` vs H; **`2W/0L/10T` vs A**, **`3W/0L/9T` vs B4**; CitF1 `+0.0750` vs A; FalseAbs `2/12 -> 1/12`; `q516=1.0`, `q469=1.0`) | **`HOLD` (Opt-in Challenger Only)** | Zero losses and cleanly fixed `q516` + improved CitF1, **but** `0` answer-accuracy wins (`10/12` across all arms), `q176`/`q189` still `val_ok=False`, and its 2 wins vs `A` (`q468`, `q214`) coincide with `Fresh A vs Hist H` generation variance (`2W/2L`). Insufficient evidence to replace Native A. |
| **Pre-Packer `R1-B` (`B2`, Stage 18F `B`)** | `-0.0340` on 24q, `q516` `1.00 -> 0.05` | **`REJECT` (Permanent)** | Mutates Packer V2 stub/scoring inputs and evicts original selected evidence. |
| **`V1-Layer2` (`shows X, not Y`)** | Offline cached `q515` revenue chart rejected, `0` regressions | **`HOLD` (Opt-In Only)** | Retained as opt-in; not promoted without downstream M1 evaluation. |
| **`P1` Planner, `S1`, `N1`, `T3`/`T3b` Floors, ECLL Bundles, `V1-Prompt`** | Previously verified regressions / blocks | **`HOLD`** | No reopening of optimization. |
| **Observational ECLL (M1/M2/M4/M5) & Stage 18A `LineageRecorder`** | Diagnostic telemetry only | **`KEEP_BASELINE` (Switchable Diagnostics)** | Zero score gain attributed; kept independently switchable outside hot path. |
