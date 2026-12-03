# Stage 10B.2 follow-up — source-grounded figure selection

**Status: `FIGURE_SELECTION_AMBIGUOUS`** (`AMBIGUOUS_FIGURE_SCOPE`). The Stage 10B.1 verdict remains **`SOURCE_SPECIFIC_FEASIBILITY_ONLY`**.

## Question (frozen cohort manifest; no labels or scorer read)
> What is the total execution time, in seconds, of a sparse Mixtral model with a batch size of 1 fine-tuned with a NVIDIA A40-48 GB GPU?  (answer_unit: seconds)

## Source scope of the two candidate figures (xia2024, PDF hash verified)
- **Fig. 4. "Execution time breakdown."** Body text: *high-level execution time breakdown*; fine-tuning *divided into three stages: (1) forward, (2) backward, (3) optimizer*. Stack total = whole fine-tuning step.
- **Fig. 5. "Execution time breakdown in terms of different model layers."** Body text: *layer-level latency breakdown*; input normalization / attention / post-attention norm. / MoE; *MoE … encompasses both the forward and backward passes*; called the *overall execution time*.

## Attribute analysis
| Attribute | Fig. 4 Mixtral | Fig. 5 Mixtral |
|---|---|---|
| Model "Mixtral" (panel) | match | match |
| Configuration "sparse", "batch size of 1" (category Sparse(bsz=1)) | match | match |
| Unit "seconds" (axis "(seconds)") | match | match |
| Hardware "A40-48 GB" | unknown; paper-wide setup, not figure-specific | unknown, same |
| Scope "fine-tuned" | paper-wide | paper-wide |
| Measurement "total execution time" | compatible (stage-stack total) | compatible (layer-stack total) |
| Stage-level terms (forward/backward/optimizer) | not in question | — |
| Layer-level terms (layer/MoE/attention/normalization) | — | not in question |
| Explicit figure reference | none | none |
| Contradictions | none | none |

**Root cause:** once geometry repairs made Fig. 4 VERIFIED, two figures measure *different quantities* (step time vs. summed layer time) for the same model, configuration and unit. The question names neither measurement definition. A "broadest scope" rule, or a lexical body-text match (Fig. 4's section text happens to say "batch size of 1"), would pick Fig. 4 for incidental reasons. Neither is evidence, so no source-grounded basis exists to choose.

## Selector (`wattbot/figure_evidence.py::select_record`)
The rules are applied in this order. No numeric value is consulted.
1. An explicit figure number in the question.
2. Unit, normalized only between spellings of the same unit (s/sec/seconds, µs/us, …). A conflict excludes the candidate.
3. Entity identity: if the question names a panel's title, panels with other titles are excluded.
4. Measurement-definition support: question terms found in the caption, the axis title or component names.

A record is selected only if its support strictly dominates every other remaining candidate. Otherwise the result is `AMBIGUOUS_FIGURE_SCOPE`.

## Before / after for frozen q565 BD+C2
- **Before (Stage 10B.2):** token-count overlap, so Fig. 4 Mixtral and Fig. 5 Mixtral tied at 5 and the selector abstained. The Mamba panels ranked lower but were not excluded.
- **After:** 10 VERIFIED records were reduced to 2 with stated reasons:
  - erben2023 (4): unit unknown
  - Fig. 6 (2): unit conflict (µs ≠ seconds)
  - Fig. 4 and Fig. 5 Mamba: entity not named by the question

  The two survivors have identical support `{execution, mixtral, second(s), sparse}`, so the result is `AMBIGUOUS_FIGURE_SCOPE`. The decision is deterministic.
- **Final request:** no figure evidence is inserted. The BD+C2 request is unchanged (wire sha256 `d32c771b…`), and its Stage 10A hash is verified against the Stage 11A frozen replay.

## Remaining issues
- q565 needs a question-side cue (e.g. "per layer", "forward/backward/optimizer", "Fig. 5") to be source-resolvable. Tests show that the same real source evidence resolves to Fig. 5 or Fig. 4 when such a cue is present.
- **Han2026 "Year" axis title (unresolved):** the x-axis title lies inside the category-label band and is equidistant from two groups, so the panel abstains. No small, independently tested generic fix was attempted; this stays open.
