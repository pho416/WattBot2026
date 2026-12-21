# Raster resource feasibility

## Local machine (measured)
- **Hardware:** CPU only, no NVIDIA GPU. ~15 GB RAM, with 1–6 GB free in practice. C: has ~2 GB free; E: ~40 GB.
- **Classical (`raster_classical.py`):** numpy + Pillow. Median 0.12 s per image, negligible memory. OpenCV, OCR (tesseract/paddle) and timm are **not installed**.
- **DePlot** (google/deplot, revision `6e76d62430da16986be3426bae32301fb9115397`, Apache-2.0):
  - Weights: `model.safetensors` 1,129,177,976 B (1.1 GB). Cached at `E:\GPU154_Export\stage13_model_cache` (isolated, outside the repo); pin in `DEPLOT_PIN.json`.
  - Runtime, 2 torch threads, greedy, max 512 new tokens: median 144 s and max 844 s per image; RSS ~2.1–2.4 GB.
- **Corpus-scale cost:** 557 raster images ≥300×200 px (330 captioned; `RASTER_INVENTORY.json`). DePlot over all of them would take ~22 CPU-hours at the median latency, ~5.5 h for 4 parallel workers if memory allowed (it does not reliably).
  - This is an offline indexing cost, not a per-request cost. Its precision problem (0/7 negatives rejected) makes the cost moot for now.

## Not feasible locally
- **General VLMs** (Qwen2-VL-7B, ChartGemma-3B-class, LLaVA-class): multi-GB weights and GPU memory. Sizes are UNVERIFIED in this stage. They were not downloaded per the user's choice ("DePlot only").
- **Paid vision APIs:** prohibited.

## GPU-server plan (proposal only, not executed)
1. **Gate first.** Train or adopt a chart/non-chart classifier, and measure precision on the 7 negatives plus a larger negative sample drawn from `RASTER_INVENTORY.json`. Target: ≥0.95 precision before any extraction output is used.
2. **Candidate VLMs** (open-weight, local inference on ≥24 GB GPU):
   - Prompt for structured output with an explicit abstain token ("NOT_A_DATA_CHART").
   - Score on this exact benchmark (`RASTER_BENCHMARK_MANIFEST.json`, unchanged) plus additional frozen positives.
3. **Acceptance criteria:**
   - ≥6/7 negatives rejected;
   - P06 right-axis and P10 log-axis readings correct;
   - P03 printed labels exact;
   - q511 ordering correct.
4. **Offline index only.** Extract once per figure, store as a text sidecar keyed by (document, page, xref, image sha256), and insert through the existing BD_C2_V scoped figure-tie path. No request-time vision calls.
5. **Re-run 13C.** Only after steps 1–4 pass.

## Measured: SmolVLM-500M-Instruct (final focused run)
- **Weights and pin:** 1,015,025,832 B safetensors in `E:\GPU154_Export\stage13_model_cache`; pin and LFS sha check in `SMOLVLM_PIN.json`.
- **Environment:** the existing environment had transformers 4.57.6 with Idefics3 support, so nothing was modified.
- **CPU, 4 threads:** median 32–39 s per prompt, max 70 s; peak RSS 3.38 GB; RAM was checked before start (refuses below 3 GB available). **Feasible locally.**
- **Not useful:** see `RASTER_METHOD_COMPARISON.md`. The blocker is model capability, not resources.

**GPU154 plan (not executed; no larger download made):** run a chart-specialised or larger open VLM through the same frozen harness and unchanged prompts.
- Scripts: `repro/stage13/vlm_run.py` (swap the pin) and `repro/stage13/vlm_eval.py`.
- Sets: `RASTER_CLASSIFICATION_SET.json` (58) and the benchmark (11).
- Acceptance before any integration:
  - non-chart rejection precision ≥0.95 on the 58-image set and on a fresh sample;
  - legend–colour association ≥0.9;
  - trend accuracy counting local reversals as errors;
  - correct dual-axis and log-axis readings;
  - zero invented values on unsupported charts.
