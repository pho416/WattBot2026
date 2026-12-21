# AUTHOR DATA INVESTIGATION REPORT

**Target Repository:** `https://github.com/stsxxx/finetune`  
**Reference Paper:** Xia et al. (2024), *"Understanding the Performance and Estimating the Cost of LLM Fine-Tuning"*, arXiv:2408.04693  
**Target Figure:** Figure 5, Physical Page 5 (`data/papers/xia2024.pdf`)  
**Primary Diagnostic:** Question q565 (Mixtral fine-tuning latency on NVIDIA A40 GPU)

---

## 1. Executive Summary

An exhaustive inspection of the public GitHub repository `stsxxx/finetune` was conducted via the GitHub REST API and recursive tree analysis. The repository contains:
1. **Profiling Infrastructure:** Modified LLaMA-Factory scripts and bash wrappers used to run fine-tuning and profile layer-by-layer execution time.
2. **Published Tabular Measurements:** Exact numerical outputs and pre-aggregated data tables stored in text format that were used directly to generate the figures in the paper.
3. **Figure Generation Code:** The authoritative Matplotlib plotting script (`analytical_model/stack_bar_layer/sweep_per.py`) that generated Figure 5.

The investigation definitively confirms that authentic numerical measurements for Figure 5 **already exist in published tabular form** within the author repository. Specifically, `analytical_model/stack_bar_layer/sweep_per.txt` records the exact numbers plotted in Figure 5's upper (Mixtral) panel, yielding a total execution time of **1.97018 seconds** for `Sparse(bsz=1)`.

---

## 2. Distinction: Source Code vs. Published Measurement Data

Under scientific and competition evaluation protocols, we strictly distinguish between executable profiling source code and published empirical measurement artifacts:

| Category | Repository Path | Description | Evaluation Role |
|---|---|---|---|
| **Profiling Source Code** | `LLaMA-Factory/mixtral_latency.py` | Python log parser using regexes (`moe layer time: (\d+\.\d+)`, `self-attention layer time: (\d+\.\d+)`, etc.) | Tooling artifact; requires GPU hardware to re-run |
| **Execution Wrapper** | `LLaMA-Factory/mixtral_lt.sh` | Shell script configuring LLaMA-Factory, batch sizes (1, 10, 32), and invoking `train_bash.py` on `mistralai/Mixtral-8x7B-v0.1` | Experiment runner; requires Hugging Face checkpoints |
| **Published Measurement Table (Upper Panel)** | `analytical_model/stack_bar_layer/sweep_per.txt` | Tab-delimited measurement data containing layer execution times in seconds for Mixtral | **Ground-Truth Validation Evidence** |
| **Published Measurement Table (Lower Panel)** | `analytical_model/stack_bar_layer/sweep_per_256.txt` | Tab-delimited measurement data containing layer execution times in seconds for BlackMamba | **Ground-Truth Validation Evidence** |
| **Kernel Measurement Table** | `analytical_model/stack_bar_kernel/sweep_per.txt` | Microsecond-level kernel execution times for Figure 6 | Ground-Truth Validation Evidence |
| **Figure Plotting Script** | `analytical_model/stack_bar_layer/sweep_per.py` | Matplotlib code defining axes, tick limits, colors, and layout for Figure 5 | Authoritative visual specification |

---

## 3. Analysis of Target Scripts

### 3.1 `LLaMA-Factory/mixtral_latency.py`
This script parses standard output logs produced by LLaMA-Factory during training runs. It extracts:
- `self-attention layer time`
- `moe layer time`
- `input normlization layer time`
- `post attention normlization layer time`
- `forward time`, `backward time`, `optimizer iteration time`
- Token distribution per expert (`token num for expert (\d+): (\d+)`)
- Memory consumption per layer (`Attention used (\d+\.\d+) GB`, `MOE used (\d+\.\d+) GB`)

It averages these quantities across warmup and measured steps and exports layer summaries.

### 3.2 `LLaMA-Factory/mixtral_lt.sh`
The shell wrapper automates the latency sweep across batch sizes `(1, 10, 32)` with sequence length 128. It patches `modeling_mixtral.py` and `trainer.py` to inject timing probes, sets `num_experts_per_tok = 2`, and executes SFT on the `math` dataset using GPU 0 (an NVIDIA A40-48GB in the paper's experimental setup).

---

## 4. Published Numerical Measurements for Figure 5

The repository contains the exact numerical data plotted in Figure 5:

### 4.1 Upper Panel: Mixtral Layer Execution Time (`sweep_per.txt`)
Units: **seconds**

| Model Configuration | Input Norm (`#b2182b`) | Attention (`#f4a582`) | Post-Attn Norm (`#d1e5f0`) | MoE Layer (`#4393c3`) | **Total Execution Time (s)** |
|---|---:|---:|---:|---:|---:|
| `Dense(bsz=1)` | 0.014939 | 0.117987 | 0.015013 | 1.909423 | **2.057362** |
| `Dense(bsz=10)` | 0.025740 | 0.191622 | 0.025755 | 4.554351 | **4.797468** |
| **`Sparse(bsz=1)`** | **0.018921** | **0.112744** | **0.025020** | **1.813495** | **1.970180** |
| `Sparse(bsz=10)` | 0.025475 | 0.187889 | 0.025545 | 2.437810 | **2.676719** |
| `Sparse(bsz=32)` | 0.073236 | 0.440725 | 0.073176 | 4.166429 | **4.753566** |

**Crucial Finding for q565:**  
For `Sparse(bsz=1)`, the MoE component is 1.8135 s, while the total execution time (summing all 4 layers) is **1.97018 seconds**.  
This aligns with the WattBot benchmark ground-truth annotation in `train_QA.csv`:
> `supporting_materials`: *"Fig. 5, upper (Mixtral) panel, Sparse(bsz=1) bar: ~1.97 s."*  
> `answer`: *"About 2.0 seconds"*  
> `answer_value`: *"[1.85, 2.1]"*

### 4.2 Lower Panel: BlackMamba Layer Execution Time (`sweep_per_256.txt`)
Units: **seconds**

| Model Configuration | RMS Layernorm (`#33a02c`) | Mamba Layer (`#b2df8a`) | MoE Layer (`#4393c3`) | **Total Execution Time (s)** |
|---|---:|---:|---:|---:|
| `Dense(bsz=1)` | 0.00736 | 0.02367 | 0.09807 | **0.12910** |
| `Dense(bsz=30)` | 0.01564 | 0.10589 | 0.89965 | **1.02118** |
| `Sparse(bsz=1)` | 0.00723 | 0.02444 | 0.08896 | **0.12063** |
| `Sparse(bsz=30)` | 0.01022 | 0.10370 | 0.30174 | **0.41566** |
| `Sparse(bsz=84)` | 0.02170 | 0.14578 | 0.52286 | **0.69034** |

---

## 5. Regulatory and Methodological Guardrails

1. **External Repository Data as Validation Evidence Only:**  
   Under WattBot evaluation rules, context provided to answer models must derive strictly from the authenticated corpus PDF (`xia2024.pdf`), not from live GitHub scrapes. External repository tables are used here solely as a **zero-leakage ground-truth reference** to quantify the mathematical accuracy of PDF vector extraction.
2. **No Model Profiling Executed:**  
   Per audit instructions, no training or profiling scripts were executed; only static inspection of repository files was performed.
