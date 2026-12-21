# Six-request M1 capability diagnostic

Six frozen requests completed sequentially through `wafer/us` with `finish_reason=stop`; no retries. The original labels, source passages, prompts and scoring rubric were hash-verified before dispatch. Raw response ledger SHA-256 `6e833c43b4c94f1f6d8a1968bd10f3a5fd810a615a4cfe9300755a16cbee56db` was frozen before scoring. This is a paired, batched, source-grounded capability diagnostic, **not** a frozen-CP or held-out benchmark evaluation.

## Results

| Capability | Individual questions | Both members correct | Output changed when factor changed | Parse / truncation |
|---|---:|---:|---:|---|
| Statistical roles | 16/16 | 8/8 | 8/8 | 0 / 0 |
| Reported versus derived quantities | 16/16 | 8/8 | 8/8 | 0 / 0 |
| Measurement boundaries | 16/16 | 8/8 | 8/8 | 0 / 0 |
| Reference populations / comparison baselines | 16/16 | 8/8 | 8/8 | 0 / 0 |
| Quantifiers | 16/16 | 8/8 | 8/8 | 0 / 0 |
| Citation relevance | 16/16 | 8/8 | 8/8 | 0 / 0 |
| **Total** | **96/96** | **48/48** | **48/48** | **0 / 0** |

No explicit pair was excluded after outputs. Case, unit and range formatting were scored according to the frozen rubric: e.g. “up to 63.3×” preserves the source qualifier, and “about 97% to 98%” matches the approximate source range. There was no global rounding. The complete per-side values, labels, rubric identities and usage are in `CAPABILITY_PILOT_RESULTS.json`.

## Interpretation and limitations

All prepared requirement phrases appeared verbatim in their questions, and all requested distinctions received correct answers in this batch. The model was not asked to extract or cite those phrases as requirements, however, so **explicit-requirement recognition was not independently measured**. Correct source-grounded answers and the available reasoning traces show use of the listed quantities and operations in these cases; no source-grounding or arithmetic error was observed in the reviewed traces. This does not prove faithful reasoning in general or rule out unobserved reasoning errors.

Each A/B pair appeared together in a single category request, along with seven other pairs; the model could compare questions jointly and reuse the same passage. Thus 48/48 measures **joint contrast performance**, not independent single-question understanding. No unpaired or separate-call control was run. Some answer-position patterns are especially strong: in all eight citation pairs, the correct response to A was `A` and to B was `B`; perfect results on that category can be partly explained by position regularity. The quantifier thresholds avoid equality boundaries, and reference-population items largely concern methods, hardware baselines, networks or train/test sets rather than demographic populations. Reported-versus-derived pairs contrast a stated value with a difference; they do not fully test q052/q183's same-quantity source-precision convention.

The 48 pairs reuse 12 passages from eight PDFs. Forty-four pairs use four PDFs absent from the frozen 59-question contexts, but their repetitions are correlated and absence from those contexts does not establish independence from pretraining or earlier work. The labels were authored after known development failures; attribution labels were made with a no-gold packet by an analyst who had already seen earlier gold. Neither label independence nor a representative scientific-QA distribution is established.

With no failures on this small set, it supplies **no observed failure pattern** distinguishing question understanding, evidence utilization, ambiguity, or reasoning limitations. It does show that the model can produce the expected contrasts in a short shared-passage, jointly presented format. It does not demonstrate that native M1 will make the same choices in full CP context, that Planner or QuestionRequirementContract can extract the requirements, that citations can be selected safely, or that the ambiguous q009/q029 or precision q052/q183 failures are solved. q004's historical regression remains unwaived. No QSG, Planner change, selector or promotion was made.

## Cost and request integrity

Provider price metadata was rechecked as $0.036/M input and $0.50/M output; all bodies pinned `wafer/us` with fallback disabled, temperature 0, medium reasoning, and max output 8,192. Gold/expected labels were absent from model-visible payload fields. Before each dispatch the shared ledger rechecked committed spend and reserved $0.041844736; no new unresolved reservation remains.

- Prior committed including the $0.008842312 q057 liability: **$0.176179676**.
- Six settled requests: **$0.002466388**; input **7,733 tokens**; billed output **4,376 tokens**, including **3,209 reasoning tokens**.
- Total committed: **$0.178646064**; remaining under the $0.235 cap: **$0.056353936**.
- The six-call pre-inference expected-plus-buffer estimate was $0.015815580; actual output was far shorter than the historical proxy, so actual spend was lower. No further requests are authorized by the result.

Focused budget, routing, frozen-contrast and ledger checks passed; the two unrelated previously known numeric-normalization regression tests remained expected failures. No Stage 19 access.
