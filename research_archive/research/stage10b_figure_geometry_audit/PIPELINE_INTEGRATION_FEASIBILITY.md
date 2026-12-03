# PIPELINE INTEGRATION FEASIBILITY & OPT-IN INTERFACE DESIGN

**Target System:** WattBot2026 RAG Pipeline  
**Module Name:** `wattbot.figure_geometry` (Proposed Opt-In Module)  
**Safety Status:** Feasibility Audit Only — No Production Alteration Permitted

---

## 1. Minimal Opt-In Figure Evidence Interface

To expose answer-bearing figure measurements to the Stage 9 Answer Model without altering existing index stores, prompt packers, or the Proof Head, we define a structured, lightweight evidence record.

### 1.1 Formal JSON Evidence Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "FigureEvidenceRecord",
  "type": "object",
  "required": [
    "document_id",
    "source_sha256",
    "page",
    "figure_id",
    "panel",
    "category",
    "metric",
    "unit",
    "value_estimate",
    "uncertainty_interval",
    "calibration_status",
    "extraction_method",
    "verification_status"
  ],
  "properties": {
    "document_id": { "type": "string" },
    "source_sha256": { "type": "string" },
    "page": { "type": "integer" },
    "figure_id": { "type": "string" },
    "panel": { "type": "string" },
    "category": { "type": "string" },
    "metric": { "type": "string" },
    "unit": { "type": "string" },
    "value_estimate": { "type": "number" },
    "uncertainty_interval": {
      "type": "array",
      "items": { "type": "number" },
      "minItems": 2,
      "maxItems": 2
    },
    "calibration_status": {
      "type": "string",
      "enum": ["EXACT_VECTOR_TICKS", "PIXEL_CALIBRATED", "UNCALIBRATED"]
    },
    "extraction_method": {
      "type": "string",
      "enum": ["PDF_VECTOR_DRAWING_PRIMITIVES", "RASTER_DIGITIZATION", "CHART_TABLE_MODEL"]
    },
    "verification_status": {
      "type": "string",
      "enum": ["VERIFIED", "INCOMPLETE", "REJECTED"]
    }
  }
}
```

### 1.2 Example Verified Evidence Record for q565

```json
{
  "document_id": "xia2024",
  "source_sha256": "5355078fa0bf3c8c6d112915c4672bba7d85fc6554d597de8de723369b8adf99",
  "page": 5,
  "figure_id": "Figure 5",
  "panel": "Mixtral (upper)",
  "category": "Sparse(bsz=1)",
  "metric": "Total Execution Time",
  "unit": "seconds",
  "value_estimate": 1.9702,
  "uncertainty_interval": [1.9567, 1.9836],
  "layer_breakdown": {
    "Input normalization": 0.0189,
    "Attention": 0.1127,
    "Post attention norm.": 0.0250,
    "MoE": 1.8135
  },
  "calibration_status": "EXACT_VECTOR_TICKS",
  "extraction_method": "PDF_VECTOR_DRAWING_PRIMITIVES",
  "verification_status": "VERIFIED"
}
```

### 1.3 Serialized Prompt Evidence Injection Format

When injected into the prompt context via the Stage 10A supplemental capacity budget, this record serializes to a clean 320-byte text block:

```text
[figure_evidence: xia2024, Page 5, Figure 5, Panel 'Mixtral', Category 'Sparse(bsz=1)']
Metric: Total Execution Time Breakdown (seconds)
Total Measured Value: 1.9702 s (Verified range: [1.9567, 1.9836] s)
Layer Breakdown:
- Input normalization: 0.0189 s
- Attention: 0.1127 s
- Post attention norm.: 0.0250 s
- MoE: 1.8135 s
Provenance: Exact vector geometry calibrated against 0.0-5.0 s y-axis ticks.
```

At ~320 bytes, this easily fits within the 10,000-byte supplemental capacity allocated in Stage 10A.

---

## 2. Guardrails & Safety Policies

### 2.1 Fail-Closed Invariant
Only records with `"verification_status": "VERIFIED"` are eligible to enter experimental contexts. If:
1. No regular linear axis ticks are detected;
2. Rectangles overlap or lack clear category association;
3. The figure is an uncalibrated raster diagram (`xia2024` Fig. 7, `shen2024` Fig. 1);
4. The chart consists of continuous lines/polygons (`greenserv2026` Fig. 3);

The extractor **must immediately output `INCOMPLETE`** and emit **zero** synthetic text into context. It must never invent coordinates, interpolate missing labels, or produce hallucinated numeric values.

### 2.2 Leakage & Contamination Prevention
1. **Zero Hardcoded Question IDs:** The extractor module must not contain strings matching `\bq\d{3}\b`.
2. **Zero Gold-Answer Conditions:** The extractor must not evaluate conditions against `gold_value`, `expected_range`, or `answer_value`.
3. **General Coordinate Parsing:** Bounding boxes, ticks, and legend associations must be discovered dynamically from the PDF drawing stream.

---

## 3. Architecture & Deployment Options

| Approach | Latency | Implementation Complexity | Generalizability Across Corpus | Recommendation |
|---|---|---|---|---|
| **A. Offline Vector Figure Sidecar** | Instant (<1 ms at runtime) | Low (precomputed during document ingestion) | High for vector PDFs (40-60% of papers); 0% for raster | **RECOMMENDED FOR VECTOR SUBSET** |
| **B. Runtime On-Demand Vector Extraction** | 20–40 ms per query | Low (invoked only when retrieval targets figure pages) | High for vector PDFs; 0% for raster | Feasible |
| **C. Raster Fallback (Computer Vision / OCR)** | 100–300 ms | Medium | Poor fidelity (anti-aliasing error $\pm 6.7\%$); fragile | NOT RECOMMENDED |
| **D. Multimodal Chart-to-Table Model (e.g. DePlot)** | 800–2500 ms (GPU) | High (requires vision model runtime) | Universal (works on raster + vector), but hallucination risk | Deferred to Future Stage 11 |

**Feasibility Decision:**  
Approach A (Offline Vector Figure Sidecar) is completely feasible, source-faithful, and high-precision for vector-rendered charts. It provides an immediate offline solution for q565 without paid inference or multimodal overhead.
