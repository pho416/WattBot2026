# TFGR vs. our parallel-fusion proposal: a critical comparison

Source read in full: Aziz et al., *Table-First Guarded Reasoning: Outperforming Larger MLLMs in Chart Question Answering*, IEEE CAI 2026, pp. 1599–1604 (`upstream/TFGR_CAI2026.pdf`, sha256 `06a28178…`). Implementation facts come from the installed PaddleX 3.3.10 source and the Stage 14 validity audit.

## What TFGR actually claims and shows
- **Pipeline (Sec. III-A):** Chart2Table extracts a table; the table is injected with the original image; Qwen2.5-VL-7B answers under a six-step zero-shot CoT "guard": chart type → relevant columns → cross-verify table vs chart → stepwise arithmetic → sanity check → `Final Answer:`. The model is told to treat the table "as ground truth" and to use the image for what the table cannot provide, such as colours (Sec. III-C).
- **Evidence (Table I, ChartQA test, 5% relative tolerance):** baseline 88.00 → +CoT 90.84 → +CoT+DePlot 92.84 → +CoT+Chart2Table 93.96. Latency rises from 1.48 s to 6.64 s to 9.38 s (Table II).
- **Negative results (Sec. IV-D):** QLoRA fine-tuning and Chart2Text fine-tuning hurt; Phi-4 and a DINOv2 projector underperformed; synthetic data hurt; Graph-of-Thought hurt; a Python solver gave no net gain; a chart-type classifier gave negligible gain.
- **Error analysis (Sec. IV-E):** compound arithmetic drift and legend colour confusion (dark blue vs black).

## Where TFGR's evidence does not transfer to WattBot
| Issue | Why it matters for us |
| --- | --- |
| **Extractor mischaracterised.** The paper calls Chart2Table "a deterministic pipeline: it detects text via OCR and maps it to coordinates" (Sec. III-B.2). The released PP-Chart2Table is a `GOTQwenForCausalLM`: a 0.58B autoregressive decoder over a vision encoder, with greedy decoding, `no_repeat_ngram_size=20` and a 1,024-token budget (`paddlex/.../GOT_ocr_2_0.py:816-829`). | Its tables are generated, not read. In our audit, FP16 produced fabricated arithmetic progressions (P08, 0.2 W per row), invented labels (q511 "WMT/CPI/China") and numeric tables for 5/7 non-chart or out-of-scope images, even in FP32. "Ground truth" status is unjustified. |
| **Confounded ablation.** The arms are cumulative; there is no table-only arm, no image+table arm without CoT, and no arm where the table is supplied but the prompt is unchanged. | The +3.12 pt gain over CoT cannot be split between better perception, extra text tokens and prompt interaction. Our A1/A2/A3 design isolates these. |
| **No error-propagation analysis.** It never reports cases where a wrong table overrode a correct visual reading. | This is the central risk for scientific charts. Our dev smoke test showed it on the first try (P08 at 37 s: image-only 32 W correct; all table-fed arms adopt the table's 39 W). |
| **Benchmark regime.** ChartQA charts are mostly business or statistical graphics, often with printed data labels, which favours OCR-like extraction. | WattBot raster figures are scientific plots (log axes, dual axes, step curves, dense multi-series, error bars). Printed labels are the exception (argerich Fig. 2, jegham Fig. 6). |
| **Metric mismatch.** ChartQA scores at 5% relative tolerance. | WattBot `answer_value` uses ±0.1% (except range golds), plus 0.20 citation and 0.05 NA. A chart reading inside 5% earns nothing for a scalar gold. Raster perception pays off mainly for relations, identities, categories, counts and range golds. |
| **Statistics.** One run, no confidence intervals or paired tests (≈1.1 pt over DePlot on n = 2,500). | Effects of a few points need paired analysis before generalising. |
| **Different base model and hardware** (Qwen2.5-VL-7B on an RTX 3090 24 GB; we use Qwen3.5-9B split across 2 × 11 GB sm_75). | Qwen3.5 has a stronger visual baseline (Stage 14: 57/74 points at 5% of span), which leaves less headroom for table grounding. |

## Our earlier parallel-fusion proposal, criticised equally
The proposal (Stage 14 `NEXT_VALIDATION_EXPERIMENT.md`, audit recommendations) ran independent Qwen and Paddle extractions, aligned series externally, and validated claims with C1–C3 validators.
- **Strength:** independent predictions keep error propagation auditable; agreement and disagreement are observable; nothing is overwritten silently.
- **Weaknesses:**
  - It needs a cross-model series-alignment engine. The audit showed series binding is itself the dominant failure mode (aliases, unit suffixes, tick indices, MGD/MLD collisions).
  - It defers question relevance to a later stage, so it extracts everything (A0), and the audit found question-independent extraction misses or mis-samples the operands a question needs (P08, P09 ε=5 extent).
  - Agreement between two models is not proof of correctness. Both VLMs read Facebook's PUE on the wrong axis in P06.
  - It is engineering-heavy for a capability that, in WattBot training data, decides about 5 of 245 questions directly (17 carry a figure flag; 12 of those also have quote or table evidence).

## What the experiments must decide
1. Does a question-conditioned image read (A1) already beat question-independent extraction (A0 → A0r)?
2. Does adding the Paddle table help (A3 vs A1)? Is any gain explained by table-only reasoning (A2)?
3. How often does a wrong table overwrite a correct visual reading (A1 correct → A3 wrong), under TFGR's table-as-truth framing (A3t) vs an image-authoritative framing (A3v)? Controlled table corruption ×1.3 measures susceptibility directly.
4. Is any of this visible at WattBot granularity (official ±0.1% value rule; relation and categorical questions)?

Conclusions are in `RESULTS_AND_RECOMMENDATION.md`, which cites the experiment files.
