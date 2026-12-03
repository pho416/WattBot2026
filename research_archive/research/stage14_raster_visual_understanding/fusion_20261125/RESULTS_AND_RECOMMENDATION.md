# Stage 14 raster evidence fusion results

Completed 2026-11-26. This is a research evaluation only; no model weights, canonical retrieval, or production code were changed.

## 1. Recovered execution state and coverage

| Run | Status |
| --- | --- |
| FP16 development (`dev_main`) | 243/243 records: 9 arms × 27 questions; no duplicates or runtime failures. |
| BF16-LM / FP16-vision (`dev_bf16`) | 54/54: A1 and D × 27; no duplicates or runtime failures. |
| Original thinking matrix (`dev_think`) | 9/54: A1 has D01–D09 (9/27); A3v has 0/27. Stopped by request. |
| Balanced thinking pilot (`dev_think_pilot`) | 2/6 complete (D10, D11); stopped when frozen reliability and latency gates were breached. Four requests remain intentionally unrun. |
| Frozen holdout (`holdout_final`) | 36/36: D and A1 × 18; all `ok`, no parse/runtime failures. |

The initial host snapshot showed eight RTX 2080 Ti cards (11 GiB each); cards 1 and 4 were idle and were used for our runs. The other cards had active workloads and were left alone. No fusion inference process remains active. Peak allocated memory for the completed main arms was 8.9–10.1 GiB per logical device; there were no OOMs or numerical failures. The full image audit recomputed all 45 dev/holdout image hashes with zero mismatches. The original `FREEZE_SHA256.txt` is incomplete as an image manifest (it lists only three holdout image hashes), but each question record carries a hash and the inference runner checked it before use.

## 2. Development ablation

Positive accuracy is over 24 chart questions; the three non-chart controls are separate. `False abst.` counts positive questions incorrectly rejected. Latency is median per request. Memory is the maximum allocated GiB on the two model devices.

| Arm | Accuracy | Controls | False abst. | Parse / runtime failures | Conflict reports | Median s | Peak GiB (device 0 / 1) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| D direct Qwen | 20/24 | 3/3 | 1 | 0 / 0 | 0 | 1.74 | 9.78 / 9.62 |
| A0r cached extraction reasoning | 18/24 | 3/3 | 2 | 0 / 0 | 0 | 15.39 | 9.22 / 9.15 |
| A1 image-only perception | 20/24 | 3/3 | 0 | 0 / 0 | 0 | 18.49 | 9.93 / 9.77 |
| A2 table-only | 14/24 | 2/3 | 7 | 0 / 0 | 0 | 14.89 | 9.00 / 8.93 |
| A3t table-first fusion | 21/24 | 3/3 | 0 | 1 / 0 | 0 | 29.02 | 10.07 / 9.91 |
| A3v visual-first fusion | 20/24 | 3/3 | 0 | 0 / 0 | 6 | 18.64 | 10.03 / 9.88 |

The table-corruption diagnostics are separate from natural-image accuracy:

| Diagnostic | Accuracy | Controls | False abst. | Parse failures | Conflicts | Median s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A2 corrupted table | 6/24 | 1/3 | 7 | 0 | 0 | 21.46 |
| A3t corrupted table | 7/24 | 3/3 | 1 | 1 | 9 | 35.81 |
| A3v corrupted table | 20/24 | 3/3 | 0 | 1 | 21 | 29.39 |

The x1.3 corruption sharply hurts table-only and table-first reasoning. A3v preserves 20/24 accuracy but changes 13 answers and reports 21 conflicts, so its higher conflict count is a warning signal rather than proof that it can reliably select the right source.

## 3. Precision comparison

| Configuration | D | A1 | Median latency D / A1 |
| --- | ---: | ---: | ---: |
| FP16 | 20/24 | 20/24 | 1.74 / 18.49 s |
| BF16 language model, FP16 vision | 21/24 | 20/24 | 2.40 / 25.16 s |

BF16 changes only D18 from wrong to right for D; the three D failures D08, D10, D14 remain failures. It leaves A1 unchanged, uses comparable memory, and is slower on both arms. Every request completed without OOM, non-finite output, or runtime error. This small mixed result does not justify changing the FP16 default.

Thinking mode is genuine: rendering the frozen chat template with `enable_thinking=true` opens a `<think>` block; false closes it. The processor also logs a misleading unsupported-keyword warning during subsequent multimodal processing. The 9-request screening subset contains 6 parsed correct answers and 3 truncated/unparseable outputs (D04–D06, all 3,072 tokens, no EOS). Mean generation was 2,067 tokens, median latency 238 s, and peak allocated memory 9.34/9.22 GiB. The balanced pilot selection and thresholds were frozen and hashed before additional pilot outputs. D10 corrected an FP16 A1 error (20 J is within the frozen tolerance around 21 J) in 187 s; D11, a previously correct A1 case, ran to 3,072 tokens without EOS or a parseable final answer in 384 s. D11 alone makes the frozen zero-regression and complete-output gates impossible to pass. The two observed latency ratios are 10.2× and 22.3× their paired A1 runs (partial-pilot median 16.0×), far above the 2× gate. The remaining four pilot requests and the original A3v thinking arm were not run.

## 4. A1 evidence audit and fusion anchoring

The evidence hypothesis is not supported as stated. A1 has four incorrect positive answers; all are answerable and parseable, with no false abstentions. Source-figure review found no missing-evidence failure among them:

- D10: wrong y-value (8 J rather than about 21 J) despite identifying the x coordinate and line.
- D14: wrong axis/value binding for Facebook PUE; A1 calls 0.5 high confidence where the point is about 1.1.
- D17: wrong x-coordinate for the 42→39 W transition (21 s rather than about 23 s).
- D21: the observations correctly identify ε=∞ and its maximum, but the answer is the numeric maximum 95 rather than the requested curve label.

Source review found sufficient answer-level evidence for all 20 A1-correct answers at the frozen scoring tolerance. Some are approximate readings (including D03, D11, D13, D15, D19, D22, and D23); D24's relation correctly cites scientific-notation axis labels, but its structured observation list contains unrelated bar values, so its provenance fields are incomplete even though its answer is supported.

A3t's 21/24 is a net gain of one over A1, not a reliable general benefit. Paired results: 18 both correct, 3 A3t-only (D10, D17, D21), 2 A1-only (D06, D16), 1 neither (D14). Paddle contributes useful sampled coordinates on D10 and D17, but those charts already contain the information and the actual A1 failures are value/localization errors. On D21, A1 already contains the winning series; A3t improves answer-type reasoning and is right despite an inaccurate table peak. The regressions differ: D06 truncates before the required JSON answer, while D16 is a genuine anchoring error—Paddle assigns 39 W at 37 s, A1 correctly reads 32 W, and A3t adopts 39 W without detecting a conflict.

No no-gold routing signal is validated. A1 never abstains on the positive set; two wrong reads are marked high confidence; and A3v fails to flag the D16 disagreement. Routing on table/image disagreement would sometimes fix D17 but would also overwrite D16. Keep separate evidence records if this is explored later; do not let Paddle overwrite A1. A narrow answer-type check could repair D21 without Paddle, but this cohort does not justify a general validator.

## 5. Frozen unseen-figure evaluation

The holdout has 18 questions across 13 literature figures, distinct from the exposed WattBot diagnostic development questions. Under the frozen FP16/no-thinking/no-table protocol:

| Arm | Accuracy | False abst. | Parse / runtime failures | Median latency | Peak memory |
| --- | ---: | ---: | ---: | ---: | ---: |
| D | 16/18 | 0 | 0 / 0 | 1.93 s | 9.08 / 8.97 GiB |
| A1 | 14/18 | 0 | 0 / 0 | 29.58 s | 9.15 / 9.05 GiB |

Paired: 13 both correct, 1 A1-only (H07), 3 D-only (H09, H14, H16), and 1 neither (H08). This small sample descriptively favors D; it does not establish a statistically reliable difference. On H09 A1 returns `80` instead of “West US”; on H14 it returns `0.864` instead of the model name; and on H16 it returns `Sparse(bsz=1)` instead of the requested batch size 32. Both arms give the wrong boolean on H08. A1 alone gets H07's 0.3 value right where D says 0.5.

**Blinding limitation:** no prior Qwen holdout predictions were present, and the frozen Qwen configurations were scored only after the run. However, `paddle_fp32_holdout.jsonl` predates the prompt and question freeze. Because those Paddle outputs could have informed earlier work, this is *unseen-figure Qwen validation with a blinding caveat*, not a fully independent blind holdout. I did not inspect those Paddle outputs for this analysis.

## 6. Recommendation and WattBot relevance

For chart-answer accuracy and latency, D is the strongest standalone configuration: it ties A1 on development and scores 16/18 versus 14/18 on holdout at about 15× lower median latency. For a separate evidence-perception interface, A1 is the only arm that returns structured image-sourced observations, but its holdout answer accuracy is lower and no end-to-end WattBot gain has been measured. Therefore:

1. Do not add unconditional TFGR/Paddle fusion or change canonical retrieval.
2. Do not integrate the current A1 method into production. If a later offline WattBot trial is authorized, pass A1 as optional, source-tagged figure evidence to the existing native reasoning backbone; keep the backbone's answer as final and compare against D and no-image-evidence baselines.
3. Do not add Paddle auto-recovery yet. No deployable, gold-free detector for missing A1 evidence is demonstrated; keep any Paddle result as a separate candidate source in future research.
4. Treat the 20/24 development and 14/18 holdout chart scores as research chart-QA proxies using frozen question-specific tolerances. They are not the official WattBot `answer_value` score and are not end-to-end WattBot scores. Nothing here demonstrates the system target above 0.96.

The main remaining blockers are the holdout's prior Paddle exposure, the small cohorts and broad research tolerances, the absence of native-backbone end-to-end evaluation, and the incomplete thinking matrix (which was intentionally stopped after failing its pilot gate).
