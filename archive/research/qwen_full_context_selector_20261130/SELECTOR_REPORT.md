# Bounded evidence localization experiment

**Decision: HOLD.** The requirement-conditioned formulation did not improve the completed q004 localization comparison; q029 is incomplete, including the Li table, so its full-context performance remains unresolved. No operational local instruction-following solver was identified for the alternative direct-selection diagnostic. This is an evidence and runtime limitation, not proof that either approach cannot work. No further questions were scored.

The universe was every original main-context occurrence: q029 100 and q004 65. Pointwise generic Qwen A had complete cached scores. Requirement-conditioned B used the previously tested generic requirement instruction and the same checkpoint and serialized original question and evidence; it completed 88/100 and 65/65 respectively. Three exact B inputs were cached (one q029 and two q004); 150 were newly scored. No positive-score or top-k filter was used. Ranks descend by score margin, with original position breaking ties. The temporary environment used in the earlier pilot no longer existed: the existing checkpoint ran in the project CPU environment using its text tokenizer. Rendered token counts matched all 14 saved pilot inputs, but identical logits across environments were not established.

## Localization results

Recall denominators are the predeclared authenticated supporting **occurrences**, not independent facts: q029 AWS occurrences 3 and 4, Li 60, 61 and 99; q004 occurrences 1 and 39. Short and long overlapping passages count separately. Annotation serves evaluation only. q029 B bounds account for 12 missing occurrences and independently bound each result; upper recall bounds need not be jointly attainable.

| Question | Coverage A / B | Recall@1 A / B | Recall@3 A / B | Recall@5 A / B | Recall@10 A / B |
|---|---:|---:|---:|---:|---:|
| q029 | 100/100; 88/100 | 0 / 0–0.2 | 0.4 / 0–0.4 | 0.4 / 0–0.4 | 0.4 / 0–0.6 |
| q004 | 65/65; 65/65 | 0.5 / 0.5 | 0.5 / 0.5 | 0.5 / 0.5 | 0.5 / 0.5 |

| Question, authenticated occurrence | A rank | B rank or bound |
|---|---:|---:|
| q029 AWS 3 | 3 | 2–14 |
| q029 AWS 4 | 2 | 7–19 |
| q029 Li 60 | 30 | 18–30 |
| q029 Li definitions 61 | 12 | 13–25 |
| q029 Li table 99 | 16 | unscored, 1–100 |
| q029 competing Talukder 30 | 73 | 66–78 |
| q029 competing Han 53 | 9 | 15–27 |
| q029 competing Talukder 92 | 52 | unscored, 1–100 |
| q004 direct Luccioni 1 | 1 | 1 |
| q004 required Strubell operand 39 | 37 | 45 |
| q004 related Luccioni 31 | 4 | 4 |
| q004 competing Patterson 34 | 3 | 3 |

On q004, B moves the required Strubell operand eight places lower, with no recall improvement at any requested cutoff. On q029, Li definitions 61 and Han 53 are certainly ranked lower under B, while Li 60's range is no worse than A and AWS 3's rank may improve or worsen. Other bounds overlap. Incomplete q029 coverage prevents establishing its top candidate or table rank, and the scoring gate for extension was not met.

## Promotion and exact replay

Ranking does not establish that any evidence needs promotion. For q004, both formulations' highest-ranked eligible main occurrence is Luccioni 1, already first; applying the existing stable single-occurrence operator produces the original request, so this is a no-op and not a measured intervention. Existing original requests match historical archives, but a no-op does not demonstrate a safe nontrivial promotion. Its historical unwaived regression remains in force.

For q029, A ranks Han occurrence 27 first. B also ranks it highest among the 88 scored occurrences, but its full-context rank is not established. An in-memory probe of the existing stable single-occurrence operator on the A top candidate produced canonical request hash `7fde5f1ebb25b1f7d70e7adf213f9f027d78fe71274aa573a9705ab17b20a039`; no exact match was found in the searched historical request archives. Its downstream utility is **UNMEASURED**, and no generation-configuration-equivalent response was assumed. This probe is not a new selection policy or a claim of usefulness.

## Runtime and constraints

Completed new model forwards took 1,641.70 seconds; the run stopped normally at 1,693.25 seconds wall time under its preset limit. There were no failed forwards and no paid provider calls. The committed expenditure remains USD 0.341334648. CPU inference was available, but the inspected local assets did not establish an operational instruction-following solver capable of this full-context selection task; cached rerankers and vision assets were not treated as such. No checkpoint was downloaded and no protected-question exposure occurred. Exact Adaptive E5 was not changed or continued.

The next step is to hold selection development until a suitable existing full-context instruction-following solver or separately authorized local compute is available; neither is established by this pilot. The remaining q029 ranking and all downstream promotion outcomes are unmeasured. Preserve frozen CP, historical failed gates and all original evidence.
