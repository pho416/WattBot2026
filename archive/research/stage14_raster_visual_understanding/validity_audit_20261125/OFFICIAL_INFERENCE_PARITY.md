# Official inference parity

Scope: each Stage 14 adapter (`repro/stage14/run.py`) compared with the pinned upstream model card, configuration files and the installed upstream inference code. Upstream files fetched at the pinned revisions are stored in `upstream/` and are byte-identical to the cached `config.json`, `generation_config.json`, `preprocessor_config.json` and `chat_template.jinja` for ChartVerse (checked with `cmp`).

Legend: **match** = same as upstream; **deliberate** = documented experimental adaptation; **accidental** = undocumented discrepancy with a measured effect; **hardware-forced** = upstream code selected it on this GPU.

## PP-Chart2Table (R3) — highest priority

| Item | Upstream | Stage 14 | Verdict |
| --- | --- | --- | --- |
| Checkpoint | `PaddlePaddle/PP-Chart2Table@c3b56301…` | same; all weights reported loaded by PaddleX 3.3.10 | match (independent re-hash: see `CHECKPOINT_AND_PREPROCESSING_AUDIT.json`) |
| API | `paddlex.create_model('PP-Chart2Table').predict({'image': path})` ([model card](https://huggingface.co/PaddlePaddle/PP-Chart2Table/blob/c3b56301c8bd63a82bcc602927e0f797d9f38096/README.md)) | `paddleocr.ChartParsing(...)` → same PaddleX `DocVLMPredictor` | match |
| Runtime versions | card: `paddlepaddle-gpu==3.0.0`, latest `paddlex` | paddlepaddle-gpu 3.2.0, paddlex 3.3.10, paddleocr 3.3.0 | deliberate (documented loader-defect workaround); not the cause of failure (see below) |
| Image loading | `PPChart2TableProcessor._load_image`: PIL `convert("RGB")` from the path | path string passed unchanged | match (RGB, no BGR swap) |
| Resize/normalize | `GOTImageProcessor`: bicubic 1024×1024 (aspect not preserved), CLIP mean/std | same code | match |
| Prompt | fixed "Chart to table" GOT prompt | same code | match |
| Decoding | `PPChart2TableInference.generate`: greedy, `max_new_tokens=1024`, `no_repeat_ngram_size=20` (`paddlex/inference/models/doc_vlm/modeling/GOT_ocr_2_0.py:816-829`) | same defaults | match |
| Precision | `DocVLMPredictor.__init__` picks bf16 → fp16 → fp32 by availability (`predictor.py:57-62`). Checkpoint `config.json` says `"dtype": "bfloat16"` | **float16** (sm_75 has no BF16) | **hardware-forced; confirmed defect in effect** |
| Output | `res['result']` string | saved verbatim in `structured_result` | match; no loss of content between model and evaluator |

**Official sanity check (Test A).** The model-card example image (sha256 `baf70cfa…`) under the Stage 14 configuration (FP16, GPU) returned `Company | Value / Coca-Cola | 77% / Vestas医疗 | 16% …` (0/17 expected rows). Under FP32 on the same GPU, with identical checkpoint, image, preprocessing and decoding, it reproduced the published output **exactly (17/17 rows, byte-identical)**. The Stage 14 Paddle configuration therefore does not reproduce the official result, and the cause is precision.

## ChartVerse-8B (R2)

| Item | Upstream ([card @4fb8561](https://huggingface.co/opendatalab/ChartVerse-8B/blob/4fb8561ef7173d122095456477d28f1416f31a0b/README.md)) | Stage 14 | Verdict |
| --- | --- | --- | --- |
| Architecture / processor | `Qwen3VLForConditionalGeneration`, `Qwen3VLProcessor` (Qwen2VL fast image processor, patch 16, merge 2, ≤16.7 MP) | same classes, unchanged processor | match |
| Precision | `torch_dtype="auto"`; `config.json` declares `float32` (weights stored BF16) | **FP16** | **deliberate deviation with an accidental consequence**: FP16 overflow in `language_model.layers.2.mlp` → all-NaN logits on 9 requests (E1) |
| Device placement | `device_map="auto"` | `device_map="balanced"`, `max_memory` 9.8 GiB/GPU → GPU1 holds 22 layers + LM head, ≈0.2–0.5 GiB free | **accidental**: 33/46 OOM events on GPU1; Qwen received an explicit hand-tuned placement, ChartVerse did not |
| Chat template | published template always opens `<think>`; no direct-answer switch | prefill renders `assistant\n<think>\n\n</think>\n\n{"status":` | **deliberate** adaptation; conflicts with the model's trained reasoning format (P10 emitted complete JSON, then a second `</think>` and a long free-form analysis) |
| Task | question-conditioned chart reasoning | question-independent JSON extraction | deliberate task change; not the intended use |
| Generation | published `generation_config`: sampling T=0.7, top-k 20, top-p 0.8; example `max_new_tokens=16384` | greedy; 192 / 1,200 tokens | deliberate; screening budget is 1.2–7% of the published example |
| Decoding | `batch_decode(skip_special_tokens=True)` | `decode(skip_special_tokens=True)` + prefill prepended | match |

Test A for ChartVerse: the card provides no example image or expected output. Only a qualitative check is possible; it is folded into Test C (`CONTROLLED_SANITY_CHECK_RESULTS.json`).

## Qwen3.5-9B (R1)

| Item | Upstream ([card @c202236](https://huggingface.co/Qwen/Qwen3.5-9B/blob/c202236235762e1c871ad0ccb60c8ee5ba337b9a/README.md)) | Stage 14 | Verdict |
| --- | --- | --- | --- |
| Architecture / processor | `Qwen3_5ForConditionalGeneration`; same image processor family as ChartVerse | same | match |
| Thinking mode | officially supported `enable_thinking=False` (card §Instruct/Non-Thinking) | `enable_thinking=False` | match (supported switch) |
| Sampling | non-thinking recommendation T=0.7, top-p 0.8, top-k 20, presence penalty 1.5 | greedy | deliberate (same deviation as ChartVerse) |
| Precision | weights BF16 (727 tensors) + 48 FP32 tensors | FP16 | deviation; **no NaN signature in any of 76 outputs** (longest identical-token run ≤ 4) |
| Placement | auto | explicit split, layers 0–14 / 15–31, embeddings and head on separate GPUs | deliberate; 13 OOMs (all GPU0, vision tower on ≥2 MP images) recovered by the predeclared 2 MP downscale |

Qwen's adapter follows supported usage more closely than ChartVerse's. Its FP16 deviation produced no detectable numerical failure, but this is evidence of absence only for the NaN failure mode. Silent FP16 degradation short of NaN cannot be excluded without a BF16 or FP32 rerun.

## DePlot (R0, archived)

Pinned `google/deplot@6e76d624…`, CPU FP32, greedy, card prompt `Generate underlying data table of the figure below:`, `max_new_tokens=512` (`repro/stage13/raster_run.py:23,66`). It used the same frozen image files that Stage 14 authenticates by SHA-256. Only P08 reaches the 512-token cap (511 tokens, measured with the pinned tokenizer), and that output is degenerate from its first row (x values 0.0149…). DePlot is comparable in image identity, task scope and scoring code.
