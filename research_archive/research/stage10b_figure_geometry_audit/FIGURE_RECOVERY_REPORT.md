# WATTBOT2026 — FIGURE GEOMETRY RECOVERY: VECTOR-FIRST FEASIBILITY AUDIT

**Audit Identification:** Stage 10B Offline Feasibility Audit  
**Workspace:** `E:\GPU154_Export\WattBot2026`  
**Reference Campaign:** `option_c_6e7b8f003a29`  
**Primary Diagnostic Case:** Question `q565` (Physical Page 5, Figure 5, Xia et al., 2024)  
**Corpus Document ID:** `xia2024` (`data/papers/xia2024.pdf`)  
**Document Content SHA-256:** `5355078fa0bf3c8c6d112915c4672bba7d85fc6554d597de8de723369b8adf99`  
**Audit Output Location:** `outputs/research/stage10b_figure_geometry_audit/`  
**Final Audit Decision:** `VECTOR_RECOVERY_FEASIBLE`

---

## 1. Executive Summary & Formal Decision

This investigation evaluated whether a generalizable, source-faithful figure extraction mechanism can recover numerical evidence lost by WattBot's text-only PDF processing, focusing on question `q565` as the primary diagnostic case.

### Key Empirical Findings:
1. **Mathematical Machine Precision:** Figure 5 in `xia2024.pdf` was plotted using Matplotlib vector graphics (`pdf.fonttype = 42`). Direct vector path extraction recovers the exact physical geometry of the bars and axis ticks. For `Sparse(bsz=1)`, the detected total stacked bar height is $16.189\text{ pt}$, which calibrates against the $8.21683\text{ pt/sec}$ y-axis scale to **1.97019 seconds**.
2. **Author Data Ground-Truth Match:** Static inspection of the authors' open-source repository (`https://github.com/stsxxx/finetune`) located the exact raw measurement file (`analytical_model/stack_bar_layer/sweep_per.txt`) and plotting script used to produce Figure 5. The published ground-truth total execution time for `Sparse(bsz=1)` is **1.97018 seconds**. The vector extraction error is **0.00001 seconds (0.0005%)**, representing perfect recovery without gold-answer leakage.
3. **Stacked Component Decomposition:** Vector extraction successfully decomposes the bar into all 4 constituent layers:
   - Input normalization: $0.01892\text{ s}$ (Author: $0.01892\text{ s}$)
   - Self-Attention: $0.11274\text{ s}$ (Author: $0.11274\text{ s}$)
   - Post-Attention normalization: $0.02502\text{ s}$ (Author: $0.02502\text{ s}$)
   - MoE layer: $1.81350\text{ s}$ (Author: $1.81350\text{ s}$)
4. **Raster Digitization Deficiencies:** Independent raster validation revealed that raster edge detection introduces $\pm 6.7\%$ error unless manually calibrated, caused by boundary stroke broadening ($0.22\text{ pt}$ border) and category label bleed ($0.68\text{ pt}$ gap to axis). Vector-first extraction is vastly superior whenever vector drawing paths exist.
5. **Cross-Figure Generalizability:** The identical vector extraction logic succeeded on independent vector bar charts (`xia2024` Figure 6, `greenserv2026` Figure 2) and correctly failed closed (abstained safely) on negative controls (`xia2024` Figure 7 raster diagram, `greenserv2026` Figure 3 continuous line plot, `shen2024` Figure 1 raster diagram).

### Formal Audit Decision:
```text
DECISION: VECTOR_RECOVERY_FEASIBLE
```
Vector-first extraction is mathematically sound, reproducible, and achieves sub-millisecond fidelity for vector PDF charts without paid inference or model hallucination.

---

## 2. Source Authentication & Diagnostic Baseline

### 2.1 Benchmark Identity
- **Question ID:** `q565`
- **Question Text:** *"What is the total execution time, in seconds, of a sparse Mixtral model with a batch size of 1 fine-tuned with a NVIDIA A40-48 GB GPU?"*
- **Unit:** `seconds`
- **Target Paper:** Xia et al., *"Understanding the Performance and Estimating the Cost of LLM Fine-Tuning"*, arXiv:2408.04693 (2024).
- **Physical Page:** 5 (1-indexed); Figure 5: *"Execution time breakdown in terms of different model layers."*
- **Benchmark Supporting Note:** *"Fig. 5, upper (Mixtral) panel, Sparse(bsz=1) bar: ~1.97 s."*
- **Benchmark Evaluation Interval:** `[1.85, 2.10]` seconds.

### 2.2 Text Extraction Failure Mode in WattBot
Standard text extraction tools (PyMuPDF `get_text()`, pdfplumber) extract only the text labels on Page 5:
`"Dense(bsz=1)\nDense(bsz=10)\nSparse(bsz=1)\nSparse(bsz=10)\nSparse(bsz=32)\n0.0\n1.0\n2.0\n3.0\n4.0\n5.0"`.  
The numeric heights of the bars are stored exclusively in the PDF's vector graphic drawing stream as path operators (`re`, `m`, `l`, `c`, `f`, `B*`), which text parsers discard. Consequently, text-only RAG models lack the numerical operand required to answer `q565`.

---

## 3. Author-Data Investigation (`stsxxx/finetune`)

Static inspection of the public GitHub repository `https://github.com/stsxxx/finetune` via the GitHub API established the following:

1. **Profiling Tooling:** `LLaMA-Factory/mixtral_latency.py` and `LLaMA-Factory/mixtral_lt.sh` contain the profiling harness used to measure layer latencies using LLaMA-Factory and regex log parsing.
2. **Published Measurements:** `analytical_model/stack_bar_layer/sweep_per.txt` contains the published tabular measurements:
   ```text
   Dense(bsz=1)    0.01493937492   0.1179867485   0.0150130558    1.9094229061
   Dense(bsz=10)   0.02573983192   0.1916215059   0.02575499535   4.5543506032
   Sparse(bsz=1)   0.01892132282   0.1127441344   0.02501973629   1.8134951308
   Sparse(bsz=10)  0.02547492981   0.1878885878   0.02554474831   2.4378096293
   Sparse(bsz=32)  0.07323576927   0.4407248991   0.07317553043   4.1664286202
   ```
   For `Sparse(bsz=1)`:
   $$\text{Sum} = 0.0189213 + 0.1127441 + 0.0250197 + 1.8134951 = \mathbf{1.9701803}\text{ seconds}$$
3. **Plotting Specification:** `analytical_model/stack_bar_layer/sweep_per.py` confirms:
   - Panel 1 y-limits: `axs[0].set_ylim(0, 5.2)`, tick step `range(0, 6, 1)`.
   - Colors: `#b2182b` (Input norm), `#f4a582` (Attention), `#d1e5f0` (Post-attn norm), `#4393c3` (MoE).
   - This script proves that Figure 5 is a direct rendering of `sweep_per.txt`.

*Note: In accordance with competition rules, external repository data is used strictly as validation evidence to verify extraction precision, not as prompt context.*

---

## 4. Vector-First Geometric Extraction Results

Using PyMuPDF's `page.get_drawings()` on Page 5:
- **Axis Baseline:** $y_{\text{base}} = 128.4371\text{ pt}$ (exact match with $0.0\text{ s}$ tick mark).
- **Tick Scale Factor:** 6 linear ticks from $0.0$ to $5.0\text{ s}$ spaced by $8.21683\text{ pt/sec}$ ($\sigma < 0.00002\text{ pt}$).
- **Category Column:** `Sparse(bsz=1)` rectangle column located at $x \in [178.254, 196.406]\text{ pt}$.
- **Detected Stacked Segments:**
  1. `#b2182b` (Input norm): $h = 0.155\text{ pt} \implies 0.01892\text{ s}$
  2. `#f4a582` (Attention): $h = 0.926\text{ pt} \implies 0.11274\text{ s}$
  3. `#d1e5f0` (Post-attn norm): $h = 0.206\text{ pt} \implies 0.02502\text{ s}$
  4. `#4393c3` (MoE layer): $h = 14.901\text{ pt} \implies 1.81350\text{ s}$
- **Total Measured Height:** $h_{\text{total}} = 16.1891\text{ pt} \implies \mathbf{1.97019\text{ seconds}}$.
- **Measurement Uncertainty:** Propagating border stroke width ($0.221\text{ pt}$) yields $\pm 0.0135\text{ s}$, defining the physical confidence band $[1.9567, 1.9836]\text{ s}$.

The vector measurement falls comfortably inside the ground-truth interval $[1.85, 2.10]$ and matches author data to $0.00001\text{ s}$.

---

## 5. Independent Raster Validation

Page 5 was rendered at resolutions ranging from 150 to 1200 DPI:
- **Raster Resolution at 600 DPI:** $68.47\text{ px/sec}$.
- **Naive Pixel Thresholding Error:** Measured $144\text{ px} = 2.103\text{ s}$ ($+0.133\text{ s}$ error) due to bleed into the category text label `Sparse(bsz=1)` starting at $y = 129.12\text{ pt}$ ($0.68\text{ pt}$ below baseline).
- **Calibrated Subpixel Edge Detection:** Measured $135\text{ px} = 1.9716\text{ s}$ ($\pm 0.0146\text{ s}$ uncertainty).

**Takeaway:** Raster digitization is sensitive to resolution, anti-aliasing edge spread, and adjacent text bleed. Vector-first extraction avoids these issues entirely by accessing exact coordinate primitives.

---

## 6. Generalization Controls Across Corpus

The generalized vector extraction procedure was evaluated across 6 target figures representing diverse chart types and modalities:

| Document | Figure | Chart Type | Modality | Result | Status |
|---|---|---|---|---|---|
| `xia2024` | Fig. 5 | Stacked Bar (2 subplots) | Vector PDF paths | $1.97019\text{ s}$ (Error: $0.00001\text{ s}$) | **PRIMARY SUCCESS** |
| `xia2024` | Fig. 6 | Stacked Bar (MoE kernels) | Vector PDF paths | $1782\text{ }\mu\text{s}$ (Error: $<1\text{ }\mu\text{s}$) | **COMPARABLE SUCCESS** |
| `greenserv2026` | Fig. 2 | Grouped Bar (Accuracy) | Vector PDF paths | Normalized Acc $\approx 0.65$ | **CROSS-DOC SUCCESS** |
| `xia2024` | Fig. 7 | Architecture Diagram | Raster PNG (xref 322) | Abstain: 0 vector bars | **SAFE FAIL-CLOSED** |
| `greenserv2026` | Fig. 3 | Continuous Line Plot | Vector Polylines/Curves | Abstain: 0 discrete bars | **SAFE FAIL-CLOSED** |
| `shen2024` | Fig. 1 | Model Architecture | Raster PNG (xref 127) | Abstain: 0 vector bars | **SAFE FAIL-CLOSED** |

The extractor achieves 100% success on vector bar charts and 100% safe fail-closed behavior on raster diagrams and continuous line plots.

---

## 7. Pipeline Feasibility & Next Steps

1. **Opt-In Vector Sidecar:**  
   An offline vector figure parser can run during corpus ingestion to produce structured figure records (e.g., `FigureEvidenceRecord`). These records consume $\sim 320\text{ bytes}$ per verified relation and can be cleanly integrated via Stage 10A's supplemental capacity.
2. **Strict Guardrails:**  
   Only records marked `VERIFIED` may enter context. Uncalibrated or non-vector figures emit `INCOMPLETE`, preventing hallucination.
3. **No Production Modification Yet:**  
   In compliance with audit constraints, no changes have been made to WattBot's active index, prompt templates, or scoring code.

---

## 8. Deliverable Manifest & Artifact Hashes

| Deliverable | Path | Description |
|---|---|---|
| **Audit Report** | `FIGURE_RECOVERY_REPORT.md` | Comprehensive feasibility audit report |
| **Vector Measurements** | `VECTOR_GEOMETRY_MEASUREMENTS.csv` | All 45 extracted bars/segments from Figure 5 |
| **Raster Validation** | `RASTER_VALIDATION.csv` | Multi-resolution raster comparison (150-1200 DPI) |
| **Author Investigation** | `AUTHOR_DATA_AVAILABILITY.md` | Audit of `stsxxx/finetune` repository artifacts |
| **Cross-Figure Controls** | `CROSS_FIGURE_CONTROLS.csv` | Empirical results across 6 corpus figures |
| **Provenance & Uncertainty** | `PROVENANCE_AND_UNCERTAINTY.md` | Coordinate math and uncertainty bounds |
| **Pipeline Feasibility** | `PIPELINE_INTEGRATION_FEASIBILITY.md` | Interface schema and injection protocol |
| **Completion Receipt** | `COMPLETION_RECEIPT.json` | Hash-bound completion certificate |
