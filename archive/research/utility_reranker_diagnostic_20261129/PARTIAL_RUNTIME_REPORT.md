# Qwen3-VL-Reranker-2B — partial runtime diagnostic

Status: HOLD; the requested full scorer diagnostic is not complete. No paid calls or model downloads. This report contains only one predeclared synthetic positive/topical-negative pair; it cannot justify a scorer recommendation or measure the requested source-grounded capability categories.

GPU 0: PID 6487, root-owned, `python model_worker.py --host 0.0.0.0 --port 5000`; nvidia-smi showed 6,138 MiB process use and 4,864 MiB free. `/proc/6487/cwd` and `/proc/6487/exe` could not be resolved. Project ownership and permission to reuse its service are unestablished; no service call, injection, termination or allocation was attempted. The existing context is not evidence that a fresh process can initialize CUDA.

The existing local snapshot revision `4bd860ac4f15ad1897a214615cccc700f8f71818` has weights SHA-256 `466ec01961061e9d7f804b4fb1625fb6f406106cd1567e026096d4736fa9d5b9`. The existing visual wrapper uses yes/no next-token logits and crops caption/source context to 500/700 characters; it is not an exact-text text-only diagnostic and was not modified. The official model card documents text ranking and configurable instructions.

The workspace `.venv` could not initialize AutoProcessor because torchvision is missing. The existing `/tmp/wattbot-stage14.VJejE4/venv-vlm` environment loaded the same local checkpoint on CPU in float32, with no network and no download. Tokenizer returned yes=[9693], no=[2152]. Frozen objectives and one small synthetic cohort were written before outputs. Using independent text-only requests with no truncation, score = yes logit minus no logit:

| Objective | Supporting synthetic text | Unrelated synthetic text | Input tokens support / unrelated |
|---|---:|---:|---:|
| C generic relevance | 1.8882713 | -2.2981358 | 94 / 84 |
| D answer-support | 1.6502647 | -2.4800448 | 152 / 142 |

Each was repeated once in a separate CPU process with identical values. Forward passes took approximately 2.5–4.2 seconds each; max RSS about 13,189,016 KiB per process. No output text was generated and the smoke inputs were not truncated. This verifies a narrow execution path only; model-length handling, larger inputs, source-grounded support, ambiguity, comparisons with Salience/Jina, and performance on q029/q004/q009/q052/q183 remain unmeasured. The smoke includes no genuine citation-support or multi-operand controls.

Decision: HOLD, not REJECT or runtime BLOCKED. CPU runtime is available, but the full predeclared source-grounded comparison and acceptance analysis have not been performed. No evidence here establishes that C or D is better than the existing scorers or than each other. Frozen CP and E5, q004, q057, and Stage 19 remain untouched.
