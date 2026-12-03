# Semantic Reader pilot results

All 24 requests completed, with 12 structurally valid nonempty semantic-note sets, zero valid-empty sets, zero partially invalid outputs, zero empty fallbacks and no blocked questions. This structural result checks schema and visible source IDs only; it does not prove semantic fidelity. Actual cost $0.029272168 under the separate $0.09 cap. No retries; q057’s existing reservation was untouched.

| Equal-question-weighted measure | Native A | Extractive B | Semantic C |
|---|---:|---:|---:|
| Official score | 0.6901 | 0.5611 | 0.6181 |
| Answer accuracy | 0.6667 | 0.5000 | 0.5833 |
| Citation precision | 0.7479 | 0.7083 | 0.6806 |
| Citation recall | 0.7743 | 0.7500 | 0.7083 |
| Citation F1 | 0.7515 | 0.7222 | 0.6917 |
| False abstentions, expected question count | 0.333 | 1 | 1 |
| Genuine NA correct | 2/2 throughout | 2/2 | 2/2 |

Distribution-weighted C vs A: PFR **25.0%**, NFR **25.0%**, Net Recovery **-8.3%**, Baseline Preservation **75.0%**. Weights compare each one C response with every native response for that question, then give each question equal weight. Positive weight is 1/4 + 3/4 = 1 for q052/q183; negative weight is 1 for q004, 1/3 for q176 and 2/3 for q252 = 2. Total native-wrong weight is 4 and native-correct weight is 8. Net is (1−2)/12. C's score delta vs A is -0.0720; vs B is +0.0569. B is a combined diagnostic with repaired blocked cases, not a rerun of the original pilot.

| Question | A correct fraction | B answer / score | C answer / score | C−A score |
|---|---:|---|---|---:|
| q009 | 0.000 | [117,129] / 0.050 | [117,129] / 0.050 | +0.000 |
| q029 | 0.000 | 10 / 0.117 | 10 / 0.117 | -0.000 |
| q052 | 0.250 | 2.907 / 0.250 | 2.9 / 1.000 | +0.562 |
| q183 | 0.750 | 2.9 / 0.250 | 2.907 / 1.000 | +0.188 |
| q176 | 0.333 | public oversight and market responses / 0.250 | transparency and accountability, and the potential for public oversight and market responses / 0.250 | -0.250 |
| q190 | 1.000 | CodeCarbon / 0.867 | CodeCarbon / 0.850 | -0.028 |
| q004 | 1.000 | 40 / 1.000 | 40.1 / 0.250 | -0.750 |
| q061 | 1.000 | is_blank / 1.000 | is_blank / 1.000 | +0.000 |
| q112 | 1.000 | is_blank / 1.000 | is_blank / 1.000 | +0.000 |
| q150 | 1.000 | [304,360] / 0.900 | [304,360] / 0.850 | -0.020 |
| q264 | 1.000 | 4 / 1.000 | 4 / 1.000 | +0.000 |
| q252 | 0.667 | is_blank / 0.050 | is_blank / 0.050 | -0.567 |

C correctly returned q052 `2.9` and q183 `2.907`; both were already present in the exact-body native distributions. No C answer newly recovered a question for which all native answers were scorer-wrong. q004 returned `40.1` instead of the historically scorer-correct pinned `40`, preserving the source-supported derived-ratio nuance but failing the mandatory historical guard. q252 abstained on the scope gap, as had occurred in native and extractive observations; the scorer calls this a false abstention, while the source does not establish the broad 2024 average. q176 selected a longer source-related answer that the scorer rejects. q190 and q150 added alternative references and lost scorer citation points; their semantic source support must be evaluated separately from reference agreement.

Against B, official per-question scores improved on q052/q183, fell on q190/q004/q150 and tied on seven cases. These are descriptive, noncontemporaneous single responses; they do not establish a causal effect or superiority over compute-matched native reasoning. The best-of-observed scorer accuracy remains 10/12 for native alone, native+B, and native+B+C. No C official score exceeds the per-question maximum already observed in native+B. This empirical oracle requires scorer labels and is not a deployable selection policy.

## Note quality review, separate from answer scoring

This is a targeted manual review of the notes against the supplied source passages and prior passage audits, not a complete independent proof of every claim. Valid IDs are not proof of support. All questions retained at least one semantic observation; none used a fallback or had an invalid-ID exclusion.

| Question | Semantic observations: coverage and limitations |
|---|---|
| q009 | Notes distinguish household benchmarks, training-energy representations and possible facility scope. The competing Anthony estimate and IEA/household interpretation require source-context and methodology review; no unique household benchmark is established. Notes may anchor the range already seen natively. |
| q029 | Notes distinguish U.S. off-site water intensity, AWS global WUE, excluded hydro and other estimates; useful scope contrasts. The claim that all differences are due to specific year/methodology is broader than the excerpts alone demonstrate, and the WUE denominator caveat is a qualified inference. |
| q052 | Notes distinguish rounded range endpoint 2.9, table mean 2.907, model extreme 11.49 and IEA GPU-only scope. This is useful relationship representation; it also strongly emphasizes a likely answer, so anchoring cannot be ruled out. |
| q183 | Notes distinguish mean, median and model maximum and mention source scope. They explicitly calculate a competing 1,000-task energy of 1.7 kWh, crossing the instruction against final-answer calculation for a candidate interpretation; the note also identifies 2.907 as the most direct match, a strong anchor. |
| q176 | Notes accurately preserve the stated chain from reduced transparency/accountability to weaker oversight and distinguish access conditions. The Reasoner nevertheless returned the longer scorer-rejected value; source attribution and score are separate. |
| q190 | Notes distinguish multiple study-specific measurement tools, but incorrectly describe `answer_unit=is_blank` as an abstention marker. Native contract says it denotes no unit; this is a concrete unsupported instruction-contract claim. The Reasoner still answered CodeCarbon, with an extra citation. |
| q004 | Notes distinguish the reported over-40 comparison, underlying estimate and model-family scopes, but strongly state which ratio is relevant. The Reasoner used 40.1; this association is not proof of causation. |
| q061 | Notes compare broad global and U.S. PUE figures with the requested AI-dedicated population. The broad claim that no relevant figure exists is an evidence-coverage judgment, not a proof from referenced passages; the Reasoner abstained correctly under the scorer. |
| q112 | Notes correctly recognize metaphorical elephant references and state that no animal weight was found. This approaches an answerability judgment; the Reasoner returned the genuine NA answer. |
| q150 | Notes link annual GPT-4o projected range to a one-time GPT-3 training estimate and discuss unit alignment. Describing the specific ratio can anchor operand roles, though those roles are stated by the question; it did not directly calculate the final ratio. |
| q264 | Notes explicitly state four legend categories and their count, reproducing the final answer from an existing visual observation despite the instruction not to give it. This is a clear anchoring and instruction-boundary issue, not evidence of visual error. |
| q252 | Notes distinguish expert estimate, model assumption, theoretical lifetime and server-vs-GPU scopes. They explicitly emphasize the missing specific average; this can induce overqualification or abstention, but that scope concern is grounded in the evidence. |

## Gate outcome and resources

The predeclared pilot gates **fail**: official score declines vs A; q004 violates the all-native-correct guard; q004 and q252 have severe regressions against native mean; false abstentions increase from an expected 0.333 to 1; macro citation recall falls. Both genuine NA cases remain correct. Semantic source fidelity is mixed despite structurally valid IDs, with a concrete q190 contract error and note-level final-answer/calculation leakage on q264/q183. q004’s historical regression remains unwaived.

Reader cost $0.020421020 for 374,514 prompt and 13,897 completion tokens, including 9,184 reasoning tokens. Reasoner cost $0.008851148 for 378,591 prompt and 7,756 completion tokens, including 6,216 reasoning tokens. Total $0.029272168. All Reader notes, receipts, final Reasoner bodies and hashes, outputs, usage and ledger are retained. No CP changes, q057 action, router, selector, stronger model, automatic promotion or Stage 19.
