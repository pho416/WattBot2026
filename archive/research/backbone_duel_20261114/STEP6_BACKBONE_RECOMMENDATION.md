# Step 6: backbone comparison and working selection

No confirmed accuracy winner. Use KohakuRAG as the working provisional backbone for controlled improvement because it ties PaperQA2 on confirmation accuracy/score with lower measured cost and latency; preserve PaperQA2 and repaired WattBot as controls.

## Confirmation evidence

All 54 real predictions froze before the 18 selected development labels entered the unchanged official scorer. The source-preservation audit passed all 54; all 122 native document checkpoint hashes and all 24 historical predictions remain unchanged. The balanced 18-case sample is development evidence, not an unbiased hidden-test estimate. The original eight cases remain separate.

- **Repaired WattBot:** official 0.283333; correct 4/18; citation F1 0.333333; false abstentions 12; wrong answered values 2; provider cost $0.013404436; median completed-question latency 32.37s.
- **PaperQA2:** official 0.594074; correct 10/18; citation F1 0.637037; false abstentions 2; wrong answered values 6; provider cost $0.080511758; median completed-question latency 166.70s.
- **KohakuRAG:** official 0.594074; correct 10/18; citation F1 0.637037; false abstentions 3; wrong answered values 5; provider cost $0.027129334; median completed-question latency 5.45s.

PaperQA minus WattBot: mean +0.310741, 95% paired bootstrap CI [0.110741, 0.525556]. PaperQA minus Kohaku: mean 0, CI [-0.130556, 0.149074]. The predeclared PaperQA confirmation gate fails. No three-way accuracy winner is established.

Global accounted liability after confirmation: **$0.349181600**; $1.450818400 remains below the $1.80 working ceiling, plus the preserved $0.20 reserve. Confirmation provider charges total $0.121045528, including the incomplete request-bound attempt; one denied socket attempt dispatched no inference and was settled at zero. Legacy conservative liabilities remain included. The empirical $0.080045190 estimate was low; the three-times estimate was not exceeded. Request volume, rather than dollars, required an administrative call-bound amendment.

PaperQA had two recorded 500-second wall-clock truncations (q083 and q482). These differ from the original q516 12-step truncation at 226.473 seconds under a 300-second timeout. q342 required an operational restart after the aggregate request limit; both failed native sessions, error checkpoints and all charges are preserved. Completed-question latency excludes failed attempts and worker initialization/interruptions. Native embedding loading and CPU execution are part of this configured comparison. LiteLLM cost-map warnings do not replace authenticated provider cost receipts. An upstream unawaited summary-coroutine warning is preserved in logs.

## Mechanisms and interpretation

Kohaku retains genuine pypdf ingestion, Jina sentence/paragraph/section/document indexing and propagation, native query planning, frequency aggregation, duplicate policy and matched-node/parent reconstruction. It supplied all gold documents on 16/18 cases. This is native supplied-context overlap, not recall over every vector hit and not complete operand coverage. q342 demonstrates that the right document can be present without its needed sentence.

PaperQA retains source-bound original Text objects, Tantivy document search, native BGE dense/MMR passage gathering, model-scored evidence summaries, iterative tools, synthesis and context-ID citation reconstruction. Its recorded search-state union contains all gold documents on 13/18 cases, versus 11/18 in final gathered contexts. Iteration finds the missing 88-model sentence on q342, but repeated gathering also loops without changing documents or recovering missing operands. q279 has a correct scored Boolean without the required comparative evidence; score alone does not establish reasoning fidelity.

WattBot retrieval ranks include every gold document on 18/18 and final packets include them on 17/18, yet correctness is 4/18. The central failures are source-unit binding, table coordinates, verbatim quote conformance and output wording. Blanket transplantation of its strict proof acceptance policy would risk reproducing twelve false abstentions. Preserve its exact-source identities, Decimal computation, source coordinates and provenance; test their integration separately from an all-or-abstain policy.

Native parsers, embeddings, prompts, temperatures and output caps differ. The measurements compare configured backbones, not an isolated architecture ablation. Gold-set citation disagreement is distinguished from fabricated or scientifically irrelevant citation. Document coverage does not measure supporting-fact coverage.

All three figure-stratum cases have answer-bearing text, captions or assertions; their scores do not certify pixel reading. Current equation-structure and genuine chart-value limitations remain separate. No new PDF audit or fabricated source evidence was used.

## Controlled improvement priorities

Use Kohaku as the working provisional implementation on operational evidence, preserving PaperQA and the repaired baseline as controls. First test source-bound minimal-answer serialization and deterministic calculations from explicitly scoped operands. Source coordinates should reconstruct exact quotations rather than ask the model to reproduce HTML footnotes. Next test bounded recovery of missing source facets using complete existing retrieval/context mechanisms; q482 and q342 provide concrete within-document/document retrieval failures. Any accepted integration must improve official-scored development outcomes without silently changing native controls; fresh permitted cases must remain label-blind until prediction freeze.

The inspected MIT-licensed TAT-QA utilities explicitly handle magnitude/percent conventions but use floats and rounding; their normalizer is not a suitable source verifier. Program-of-Thoughts separates semantic operand/program generation from execution, but its unrestricted exec and answer coercion are not adopted. Use the existing bounded Decimal expression evaluator with verified source leaves. Exact pinned source and license copies are in [TAT-QA reference](tatqa_source_reference.json) and [Program-of-Thoughts reference](pot_source_reference.json). Benson exact-type/citation utilities remain useful references; fallback citations and lossy floating-point voting are rejected.

No TableRAG, M3DocRAG or graph subsystem is justified solely by these category labels. q518 is a wrong cost-parity baseline despite both source operands being supplied; its failure chain requires operand selection and computation, not merely a new parser. The 90% target remains unachieved and must not be inferred from offline checks.

## Per-question mechanism comparison

The [structured evidence](confirmation/mechanism_evidence.json) contains complete retrieved/supplied document IDs, original source IDs/text, native summaries, tool actions, official per-question outcomes and cost/latency. The [historical eight-case analysis](step6_mechanism_analysis.md) remains unchanged.

### q154: An energy benchmark reports GPU rankings using mean power draw rather than peak draw. Averaging over the whole run captures which periods that a peak figure omits? Answer with a single word.

Gold: `idle`; primary stratum: Quote.

**Repaired WattBot** — `idle`; value correct True; citation F1 1.0000. Exact active/idle source phrase and citation. [Original prediction](confirmation/live/repaired_wattbot/questions/q154.json).

**PaperQA2** — `Idle`; value correct True; citation F1 1.0000. Native gathering finds the exact idle-period statement; aliases bind to one original paper. [Original prediction](confirmation/live/paperqa_source_native/questions/q154.json).

**KohakuRAG** — `Idle`; value correct True; citation F1 0.6667. Correct idle answer; an extra document lowers gold-set citation precision. [Original prediction](confirmation/live/kohaku_source_native/questions/q154.json).

### q432: A research review notes that fine-tuned small domain-specific models often outperform much larger general models. On diabetes-related tasks, a small domain-specific LLM is reported to outperform which two frontier models?

Gold: `(GPT-4,Claude-3.5)`; primary stratum: Quote.

**Repaired WattBot** — `GPT-4 and Claude-3.5`; value correct False; citation F1 1.0000. Correct two model names are exported as a prose phrase, while the official contract requires a collection. [Original prediction](confirmation/live/repaired_wattbot/questions/q432.json).

**PaperQA2** — `GPT-4 and Claude-3.5`; value correct False; citation F1 1.0000. Correct two model names survive gathering and synthesis; the formatter exports prose rather than the required pair. [Original prediction](confirmation/live/paperqa_source_native/questions/q432.json).

**KohakuRAG** — `is_blank`; value correct False; citation F1 0.0000. Raw native answer names GPT-4 and Claude-3.5 but answer_value is is_blank. The contradictory unit-sentinel/value output is generated upstream, despite the neutral contract. [Original prediction](confirmation/live/kohaku_source_native/questions/q432.json).

### q279: True or False: model size accounts for more of the variation in inference emissions than task structure does.

Gold: `0`; primary stratum: Figure.

**Repaired WattBot** — `0`; value correct True; citation F1 1.0000. Direct Luccioni statement contradicts the proposition. [Original prediction](confirmation/live/repaired_wattbot/questions/q279.json).

**PaperQA2** — `0`; value correct True; citation F1 0.0000. Correct Boolean value is reached without the gold paper in gathered evidence. The answer explicitly admits no relative-variance comparison is supplied, then treats lack of support as False. This is not established entailment. [Original prediction](confirmation/live/paperqa_source_native/questions/q279.json).

**KohakuRAG** — `0`; value correct True; citation F1 1.0000. Original Luccioni comparison explicitly supports False. [Original prediction](confirmation/live/kohaku_source_native/questions/q279.json).

### q201: How many metric tons of CO2 equivalent were reported for training Llama 3.1 405B?

Gold: `8930`; primary stratum: Table.

**Repaired WattBot** — `is_blank`; value correct False; citation F1 0.0000. Correct document is supplied; the proof verifier rejects the proposed table unit binding. [Original prediction](confirmation/live/repaired_wattbot/questions/q201.json).

**PaperQA2** — `8,930`; value correct False; citation F1 0.0000. Native synthesis states the correct 8930 for 405B, but the formatter emits 8,930, which the unchanged official numeric parser does not accept. It cites a real secondary table outside the gold Gao set. [Original prediction](confirmation/live/paperqa_source_native/questions/q201.json).

**KohakuRAG** — `11390`; value correct False; citation F1 0.0000. Uses the Llama family 11390 value for a question about the individual 405B model, although Gao is among supplied documents. [Original prediction](confirmation/live/kohaku_source_native/questions/q201.json).

### q274: What is the floor on carbon emissions per thousand queries for a system that extracts answers from a supplied passage?

Gold: `0.3`; primary stratum: Figure.

**Repaired WattBot** — `is_blank`; value correct False; citation F1 0.0000. Gold document is supplied; strict source-value/unit adjacency rejects the proof. [Original prediction](confirmation/live/repaired_wattbot/questions/q274.json).

**PaperQA2** — `0.3`; value correct True; citation F1 1.0000. Gathering distinguishes the 0.3 floor from a particular BERT measurement of 0.70. [Original prediction](confirmation/live/paperqa_source_native/questions/q274.json).

**KohakuRAG** — `0.3`; value correct True; citation F1 1.0000. Original context supplies the 0.3 floor; generation distinguishes it from 0.70. [Original prediction](confirmation/live/kohaku_source_native/questions/q274.json).

### q083: Approximately how many times more electricity is used to train GPT-3 than to fully train a 6.1-billion-parameter language model?

Gold: `[12,12.68]`; primary stratum: CrossPaper.

**Repaired WattBot** — `is_blank`; value correct False; citation F1 0.0000. Both gold documents are supplied; source-unit binding prevents a verified ratio. [Original prediction](confirmation/live/repaired_wattbot/questions/q083.json).

**PaperQA2** — `is_blank`; value correct False; citation F1 0.0000. Final gathered evidence omits the 6.1B training operand. Repeated gathering injects speculative 103 MWh/OLMo assumptions into queries but does not ground the operand. A recorded 500-second timeout produces the genuine native fallback abstention. [Original prediction](confirmation/live/paperqa_source_native/questions/q083.json).

**KohakuRAG** — `[12.4,12.4]`; value correct False; citation F1 0.5000. Both operands are present and prose calculation is about 12.4. The generated value is the manufactured point range [12.4,12.4], which the official range contract rejects. A secondary GPT-3 citation replaces the gold Patterson citation. [Original prediction](confirmation/live/kohaku_source_native/questions/q083.json).

### q058: Using a national laboratory report's figures for the direct and the electricity-related indirect water footprint of U.S. data centers, how many times larger is the indirect footprint than the direct one?

Gold: `[11.88,12.36]`; primary stratum: Math.

**Repaired WattBot** — `is_blank`; value correct False; citation F1 0.0000. Both water operands are supplied; source-unit adjacency fails verification. [Original prediction](confirmation/live/repaired_wattbot/questions/q058.json).

**PaperQA2** — `12`; value correct True; citation F1 1.0000. Uses indirect nearly 800 billion liters divided by direct 66 billion liters. [Original prediction](confirmation/live/paperqa_source_native/questions/q058.json).

**KohakuRAG** — `12`; value correct True; citation F1 1.0000. Uses the same scoped indirect/direct operands and approximately 12 multiplier. [Original prediction](confirmation/live/kohaku_source_native/questions/q058.json).

### q465: In a study of model-attention disaggregation, what hourly price is listed for an NVIDIA H20?

Gold: `4.63`; primary stratum: Table.

**Repaired WattBot** — `is_blank`; value correct False; citation F1 0.0000. Correct H20 table is supplied; the generated source-unit string does not pass the exact table unit contract. [Original prediction](confirmation/live/repaired_wattbot/questions/q465.json).

**PaperQA2** — `4.63`; value correct True; citation F1 1.0000. Gathered original table preserves H20 and $4.63/hr. [Original prediction](confirmation/live/paperqa_source_native/questions/q465.json).

**KohakuRAG** — `4.63`; value correct True; citation F1 1.0000. Native table/parent context supplies H20 $4.63/hr. [Original prediction](confirmation/live/kohaku_source_native/questions/q465.json).

### q257: What was the total operational energy footprint reduction achieved at Facebook over a two-year period (2019 to 2021) due to iterative hardware-software optimization, as a percentage?

Gold: `28.5`; primary stratum: Figure.

**Repaired WattBot** — `28.5`; value correct True; citation F1 1.0000. Printed caption and body statement supply 28.5%; no pixels are estimated. [Original prediction](confirmation/live/repaired_wattbot/questions/q257.json).

**PaperQA2** — `28.5`; value correct True; citation F1 1.0000. Native caption/body contexts supply 28.5% and the period. [Original prediction](confirmation/live/paperqa_source_native/questions/q257.json).

**KohakuRAG** — `28.5`; value correct True; citation F1 1.0000. Native paragraph/caption supplies 28.5%. [Original prediction](confirmation/live/kohaku_source_native/questions/q257.json).

### q482: Given the total pre-training GPU hours and the number of GPUs used, estimate the total wall-clock time in days required to pre-train the JetMoE-8B model.

Gold: `13`; primary stratum: numeric_unit.

**Repaired WattBot** — `is_blank`; value correct False; citation F1 0.0000. Final evidence provides 30000 GPU hours but not the GPU count; genuine operand insufficiency. [Original prediction](confirmation/live/repaired_wattbot/questions/q482.json).

**PaperQA2** — `is_blank`; value correct False; citation F1 0.0000. Shen is searched but final selected excerpt contains training data, not GPU hours/count. Repeated searches/resets end in a separately recorded 500-second timeout and native fallback abstention. [Original prediction](confirmation/live/paperqa_source_native/questions/q482.json).

**KohakuRAG** — `is_blank`; value correct False; citation F1 0.0000. Shen is absent from supplied native context; no grounded JetMoE GPU count is available. [Original prediction](confirmation/live/kohaku_source_native/questions/q482.json).

### q518: Fetch the amount of energy (in kWh) required for a full training run of a 6.1B parameter model. Using that information, and using the energy cost of a comparable model (BLOOMz-7B), approximately how many inferences are needed to match this training energy cost?

Gold: `[995000000,1036000000]`; primary stratum: Table.

**Repaired WattBot** — `is_blank`; value correct False; citation F1 0.0000. Both gold documents are supplied; selected numeric value is not in the referenced cell. [Original prediction](confirmation/live/repaired_wattbot/questions/q518.json).

**PaperQA2** — `592570000`; value correct False; citation F1 0.6667. Dodge training operand is missing from final contexts. Synthesis substitutes BLOOMz own training/cost-parity baseline and even states 51686/1e-4 is 5.17e8 while exporting 5.9257e8. [Original prediction](confirmation/live/paperqa_source_native/questions/q518.json).

**KohakuRAG** — `592570000`; value correct False; citation F1 1.0000. Both requested source operands are present, including 103593 kWh and 1e-4 kWh/inference. Generation copies the table cost-parity count for a different training-plus-finetuning baseline instead of computing the requested quotient. [Original prediction](confirmation/live/kohaku_source_native/questions/q518.json).

### q214: Meta's reported training emissions for the Llama 3 family are how many times larger than the reported training emissions of GPT-3?

Gold: `[20.2,21.1]`; primary stratum: Math.

**Repaired WattBot** — `is_blank`; value correct False; citation F1 0.0000. Both gold documents are supplied; unit adjacency blocks the proposed proof. [Original prediction](confirmation/live/repaired_wattbot/questions/q214.json).

**PaperQA2** — `16.18`; value correct False; citation F1 0.5000. Uses single-model 8930/552 despite explicitly recognizing that the question asks about the family. This is wrong-scope operand selection, not a division mistake. [Original prediction](confirmation/live/paperqa_source_native/questions/q214.json).

**KohakuRAG** — `20.7`; value correct True; citation F1 0.5000. Correct family 11390/550 ratio about 20.7; citations omit one gold document despite its presence in supplied context. [Original prediction](confirmation/live/kohaku_source_native/questions/q214.json).

### q342: How many different machine learning models were sampled and analyzed for a study of the deployment cost of AI?

Gold: `88`; primary stratum: numeric_unit.

**Repaired WattBot** — `88`; value correct True; citation F1 1.0000. Exact original sampled 88 models statement. [Original prediction](confirmation/live/repaired_wattbot/questions/q342.json).

**PaperQA2** — `88`; value correct True; citation F1 1.0000. Real agent gathers and cites the 88-model sentence. Earlier request-bound and pre-connection socket errors remain preserved and charged/settled separately. [Original prediction](confirmation/live/paperqa_source_native/questions/q342.json).

**KohakuRAG** — `is_blank`; value correct False; citation F1 0.0000. Luccioni document is present but supplied paragraph says small sample without the count. The needed within-document passage was not supplied. [Original prediction](confirmation/live/kohaku_source_native/questions/q342.json).

### q055: A measurement framework attributes energy separately to the two stages of every inference request, rather than reporting one number per request. What are those two stages?

Gold: `prefill and decode`; primary stratum: Quote.

**Repaired WattBot** — `prefill and decode stages`; value correct False; citation F1 1.0000. Semantically correct phrase includes the extra word stages, which the unchanged exact categorical scorer rejects. [Original prediction](confirmation/live/repaired_wattbot/questions/q055.json).

**PaperQA2** — `prompt prefill and autoregressive decoding`; value correct False; citation F1 0.5000. Semantically correct prompt prefill/autoregressive decoding is paraphrased rather than the canonical source phrase; an additional framework citation lowers gold-set precision. [Original prediction](confirmation/live/paperqa_source_native/questions/q055.json).

**KohakuRAG** — `prefill, decode`; value correct False; citation F1 1.0000. Semantically correct prefill, decode lacks the source conjunction expected by exact categorical scoring. [Original prediction](confirmation/live/kohaku_source_native/questions/q055.json).

### q576: A popular claim puts an AI chat query at ten times the energy of a conventional search, and a 2024 academic estimate puts AI-generated search answers at 60 to 70 times. A 2025 benchmark measured a short GPT-4o query at 0.42 Wh, and the per-search figure the popular claim rests on is 0.3 Wh. True or False: that measured pair supports the 60-70x estimate.

Gold: `0`; primary stratum: CrossPaper.

**Repaired WattBot** — `is_blank`; value correct False; citation F1 0.0000. All gold documents are supplied; strict numeric-unit binding prevents the Boolean proof. [Original prediction](confirmation/live/repaired_wattbot/questions/q576.json).

**PaperQA2** — `0`; value correct True; citation F1 0.8000. Correct scoped 0.42/0.30 about 1.4 comparison contradicts 60-70x; two of three gold documents are cited. [Original prediction](confirmation/live/paperqa_source_native/questions/q576.json).

**KohakuRAG** — `0`; value correct True; citation F1 0.8000. Same correct comparison; two of three gold documents are cited, though all three are supplied. [Original prediction](confirmation/live/kohaku_source_native/questions/q576.json).

### q435: For a long prompt, the o3 reasoning model consumes how many times the energy of a short GPT-4o query?

Gold: `[91.5,95.2]`; primary stratum: Math.

**Repaired WattBot** — `is_blank`; value correct False; citation F1 0.0000. Correct source table is supplied; full-row quote/cell conformance fails. [Original prediction](confirmation/live/repaired_wattbot/questions/q435.json).

**PaperQA2** — `93`; value correct True; citation F1 1.0000. Correct long-o3 versus short-GPT-4o scope and approximately 93 multiplier. [Original prediction](confirmation/live/paperqa_source_native/questions/q435.json).

**KohakuRAG** — `93`; value correct True; citation F1 1.0000. Correct 39.223/0.42 calculation and requested scope. [Original prediction](confirmation/live/kohaku_source_native/questions/q435.json).

### q220: A major cloud provider reports the water used at its own data centers per kilowatt-hour of IT electricity, and the U.S. average water consumed generating a kilowatt-hour is reported elsewhere. Taken together, how many liters of water does one kilowatt-hour of data center electricity account for?

Gold: `[3.21,3.35]`; primary stratum: CrossPaper.

**Repaired WattBot** — `is_blank`; value correct False; citation F1 0.0000. Retrieval ranks include both gold papers, but final packets omit Li. The model declines to choose among authentic differently scoped national water factors. [Original prediction](confirmation/live/repaired_wattbot/questions/q220.json).

**PaperQA2** — `4.73`; value correct False; citation F1 0.0000. Uses an Americas hyperscaler proxy 0.38 plus a different national estimate 4.35. Neither intended gold document is gathered. Arithmetic is correct for those operands, but provider and source scope differ. [Original prediction](confirmation/live/paperqa_source_native/questions/q220.json).

**KohakuRAG** — `[4.35,4.52]`; value correct False; citation F1 0.0000. Amazon on-site operand is missing. Generation exports an indirect-only [4.35,4.52] range without the requested on-site addition. Authentic alternate estimates and an underspecified provider/year make intended-source ambiguity a separate limitation. [Original prediction](confirmation/live/kohaku_source_native/questions/q220.json).

### q160: When training a Llama-3.1 scale model in Altoona, Iowa, the health cost was what percentage of the electricity cost?

Gold: `122`; primary stratum: numeric_unit.

**Repaired WattBot** — `is_blank`; value correct False; citation F1 0.0000. Correct source table is supplied; source-unit binding fails verification. [Original prediction](confirmation/live/repaired_wattbot/questions/q160.json).

**PaperQA2** — `122`; value correct True; citation F1 1.0000. Direct reported percentage 122 is preserved. [Original prediction](confirmation/live/paperqa_source_native/questions/q160.json).

**KohakuRAG** — `122`; value correct True; citation F1 1.0000. Uses the table reported 122%; does not replace it with a ratio of rounded cost columns. [Original prediction](confirmation/live/kohaku_source_native/questions/q160.json).

## Reproducibility

[Frozen protocol](confirmation/protocol.json), [official results](confirmation/paired_evaluation.json), [per-question CSV](confirmation/per_question_results.csv), [prediction freeze](confirmation/prediction_freeze.json), [fidelity audit](confirmation/source_fidelity.json), [request-bound recovery](confirmation/request_bound_recovery.json), [native failed sessions](confirmation/q342_preserved_native_failure_sessions.json). No scorer, protected data, historical prediction or native source checkpoint was modified; no commit or push.
