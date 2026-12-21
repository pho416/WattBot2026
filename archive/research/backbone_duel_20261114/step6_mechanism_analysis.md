# Mechanism-level backbone assessment

Retain PaperQA2 provisionally; the eight-case result is confounded by task-contract/serialization and mixed stopping bounds and does not establish stronger native retrieval.

All 24 saved predictions, native traces, source contexts, original paid requests/responses and the first official evaluation were read. Historical predictions, scores, native source checkpoints and protected data are unchanged. The original eight are exposed development/debugging cases.

## What the first scores establish

- PaperQA2: official 0.762500, correct 6/8, mean citation F1 0.750000.
- Repaired WattBot: official 0.635417, correct 5/8, citation F1 0.583333.
- KohakuRAG: official 0.550000, correct 4/8, citation F1 0.625000.
- No altered-rule rescoring or counterfactual corrected score is used. Citation-set penalties are distinguished from fabricated or scientifically irrelevant citations.

## Important corrections to the earlier runtime narrative

Kohaku q301 is a proven unit-sentinel adapter failure: native prose says False, but its value field becomes is_blank. Kohaku q215 is a proven list-serialization failure. Neither establishes weak native reasoning.

PaperQA q516 is recorded as native status truncated. Twelve paid tool-selection turns end in reset, then upstream fallback gen_answer; the original failed-adapter receipt reports 226.473 seconds with a 300-second timeout and a 12-timestep cap. This supports a step-cap truncation, not a wall-clock timeout. The misleading historical native_timeout_fallback flag is a test of generic status==truncated. The original receipt/output is preserved.

On q514, PaperQA earns the correct value without gathering the exact Griggs requirement sentence: it infers a lower bound from 80GB GPU capacity and a 140GB model-weight assumption introduced in a gather question. Kohaku and WattBot retrieve the direct statement. A high score is not evidence that PaperQA passage retrieval is stronger.

PaperQA historical search tools returned paper counts, not a complete ID list. Gathered-context IDs and all saved paid actions/requests are available. Kohaku doc citations do not identify which individual snippets the model attended to.

## Per-question comparison

### q562: What percentage of the running time does the optimizer stage in BlackMamba sparse fine-tuning take with a NVIDIA A40-48GB GPU when the batch size = 1?

**Repaired WattBot** — answer `53`; official row 1.000000; citation F1 1.000000.

Retrieved/supplied documents: arputharaj2025, caravaca2025, chen2024, chen2025grid, chung2025, dutt2025, fu2024, hankendi2026, inoue2019, johnson2026, kim2025, lei2026, li2025a, liang2026, liu2021, ngoho2026, rhee2025, samsi2024, shen2024, tokenpowerbench2025, wang2019, xia2024, yang2023, yeo2024.

Exported answer citations: xia2024.

Mechanism: **success**. Exact Xia p4 statement supplies 53%; source quote and unit are verified. No chart estimation is needed.

[Historical prediction](live/repaired_wattbot/questions/q562.json) contains the full original context, quotes and native answer; the [structured assessment](step6_mechanism_analysis.json) preserves the source IDs/pages, evidence text/summaries, proof fields and paid trajectory actions.

**PaperQA2** — answer `53`; official row 1.000000; citation F1 1.000000.

Retrieved/supplied documents (gathered-context subset; complete search-hit IDs not saved): xia2024.

Exported answer citations: xia2024.

Mechanism: **success**. Native gathered/used Xia p4 summaries preserve the printed 53% statement; aliases remain bound to xia2024. The answer adds unnecessary caveats but the required value is supported.

[Historical prediction](live/paperqa_source_native/questions/q562.json) contains the full original context, quotes and native answer; the [structured assessment](step6_mechanism_analysis.json) preserves the source IDs/pages, evidence text/summaries, proof fields and paid trajectory actions.

**KohakuRAG** — answer `53`; official row 1.000000; citation F1 1.000000.

Retrieved/supplied documents: sunny2021, wang2019, xia2024, yeo2024.

Exported answer citations: xia2024.

Mechanism: **success**. The native sentence/parent context includes the printed 53% statement. Retrieval, native generation and source citation succeed.

[Historical prediction](live/kohaku_source_native/questions/q562.json) contains the full original context, quotes and native answer; the [structured assessment](step6_mechanism_analysis.json) preserves the source IDs/pages, evidence text/summaries, proof fields and paid trajectory actions.

### q516: Against a baseline that sends every query to the largest model in the pool, an energy-aware LLM router is reported to reduce energy consumption by what percentage?

**Repaired WattBot** — answer `is_blank`; official row 0.050000; citation F1 0.000000.

Retrieved/supplied documents: abera2026, agl2025, amazon2023, anthony2020, arafa2020, argerich2026, arputharaj2025, bakhtiarifard2022, calafiore2025, caravaca2025, chen2024, chen2025grid, chung2025, dodge2022, dutt2025, ebert2024, eiadc2025, erben2023, eshratifar2019, fernandez2025, ferreira2026, fu2024, gao2025, greenserv2026, guidi2026, guidiburden2024, haase2025, han2024, han2026, hanafy2025, hankendi2026, hassid2024, hossen2025, husom2024, hybridcluster2024, iea2025, jegham2025, johnson2026, khalatbarisoltani2026, khan2025, lazzaro2023, lechowicz2025, li2025a, liu2019, luccioni2023, luccioni2024, mehlin2023, meulemeester2022, mlperfpower2024, ngoho2026, patterson2021, qiu2021, rubei2025, santos2022, schwartz2019, selvam2021, shaikh2021, shehabi2024, shumba2024, sukprasert2023, sunny2021, syed2026, tokenpowerbench2025, vanderbauwhede2024, wang2026, wattgpu2026, xia2024, yarally2023, yeo2024, yousefpour2023, zschache2025.

Exported answer citations: none.

Mechanism: **incomplete_supporting_evidence, wrong_scope_avoided, genuine_abstention**. GreenServ is retrieved, but assembled evidence contains the 31% RANDOM-baseline statement rather than the 64% LARGEST-baseline statement. The model genuinely abstains instead of substituting a different comparator. This is a false abstention against the unchanged gold, not a corpus-unanswerable case.

[Historical prediction](live/repaired_wattbot/questions/q516.json) contains the full original context, quotes and native answer; the [structured assessment](step6_mechanism_analysis.json) preserves the source IDs/pages, evidence text/summaries, proof fields and paid trajectory actions.

**PaperQA2** — answer `is_blank`; official row 0.050000; citation F1 0.000000.

Retrieved/supplied documents (gathered-context subset; complete search-hit IDs not saved): greenserv2026, zhang2026.

Exported answer citations: none.

Mechanism: **incomplete_supporting_evidence, runtime_truncation, genuine_abstention**. Repeated gathering retains GreenServ p2 random-routing 31% and unrelated CarbonEdge savings. None of its historical paid request text contains the required largest (64%) passage. Twelve tool-selection turns finish with reset, followed by upstream fallback gen_answer. Original execution_error elapsed=226.473s, below the configured 300s timeout, with max_timesteps=12: the evidence supports STEP-LIMIT truncation, not a wall-clock timeout. The final genuine native fallback cannot answer from its incomplete evidence.

[Historical prediction](live/paperqa_source_native/questions/q516.json) contains the full original context, quotes and native answer; the [structured assessment](step6_mechanism_analysis.json) preserves the source IDs/pages, evidence text/summaries, proof fields and paid trajectory actions.

**KohakuRAG** — answer `is_blank`; official row 0.050000; citation F1 0.000000.

Retrieved/supplied documents: argerich2026, caravaca2025, chung2025, dutt2025, fernandez2025, husom2024, hybridcluster2024, johnson2026, khan2025, qiu2021, shumba2024, zschache2025.

Exported answer citations: none.

Mechanism: **retrieval_failure, incomplete_supporting_evidence, wrong_scope_avoided, genuine_abstention**. GreenServ is absent from the native supplied-context documents. A 70% result against a workload-unaware baseline is correctly rejected as the wrong comparator. This is a document retrieval miss followed by a genuine, scored false abstention.

[Historical prediction](live/kohaku_source_native/questions/q516.json) contains the full original context, quotes and native answer; the [structured assessment](step6_mechanism_analysis.json) preserves the source IDs/pages, evidence text/summaries, proof fields and paid trajectory actions.

### q470: How many electric delivery vans does Amazon report having deployed cumulatively by 2023?

**Repaired WattBot** — answer `19000`; official row 1.000000; citation F1 1.000000.

Retrieved/supplied documents: amazon2023, sukprasert2023.

Exported answer citations: amazon2023.

Mechanism: **success**. Amazon p17 explicitly reports 19,000 vans within 24,000 electric vehicles. No double-counting of earlier-year vans occurs.

[Historical prediction](live/repaired_wattbot/questions/q470.json) contains the full original context, quotes and native answer; the [structured assessment](step6_mechanism_analysis.json) preserves the source IDs/pages, evidence text/summaries, proof fields and paid trajectory actions.

**PaperQA2** — answer `19000`; official row 1.000000; citation F1 1.000000.

Retrieved/supplied documents (gathered-context subset; complete search-hit IDs not saved): amazon2023.

Exported answer citations: amazon2023.

Mechanism: **success**. The relevant Amazon passage is gathered and used. Native summaries distinguish 19,000 global vans from 11,800 US Rivian vans and 300+ European Rivian vans.

[Historical prediction](live/paperqa_source_native/questions/q470.json) contains the full original context, quotes and native answer; the [structured assessment](step6_mechanism_analysis.json) preserves the source IDs/pages, evidence text/summaries, proof fields and paid trajectory actions.

**KohakuRAG** — answer `19000`; official row 1.000000; citation F1 1.000000.

Retrieved/supplied documents: amazon2023, iea2025, sukprasert2023.

Exported answer citations: amazon2023.

Mechanism: **success**. The native Amazon context preserves 19K+ vans; generation returns 19000 with the original document ID.

[Historical prediction](live/kohaku_source_native/questions/q470.json) contains the full original context, quotes and native answer; the [structured assessment](step6_mechanism_analysis.json) preserves the source IDs/pages, evidence text/summaries, proof fields and paid trajectory actions.

### q514: Serving a Llama2-70b model at BF16 precision requires how many NVIDIA A100-80GB GPUs?

**Repaired WattBot** — answer `2`; official row 1.000000; citation F1 1.000000.

Retrieved/supplied documents: abera2026, arafa2020, argerich2026, caravaca2025, chung2025, cottier2024, erben2023, eshratifar2019, fu2024, griggs2024, haase2025, hankendi2026, hassid2024, jegham2025, johnson2026, khalatbarisoltani2026, lei2026, liang2026, liu2019, mlperfpower2024, ngoho2026, rhee2025, rubei2025, samsi2024, shehabi2024, shen2024, shumba2024, tokenpowerbench2025, tokens2watthours2026, wang2019, wang2026, wattgpu2026, xia2024, yeo2024, zhang2025cpu.

Exported answer citations: griggs2024.

Mechanism: **success**. The exact Griggs p1 sentence states that Llama2-70b BF16 requires two A100-80GB GPUs; the proof anchors that quote.

[Historical prediction](live/repaired_wattbot/questions/q514.json) contains the full original context, quotes and native answer; the [structured assessment](step6_mechanism_analysis.json) preserves the source IDs/pages, evidence text/summaries, proof fields and paid trajectory actions.

**PaperQA2** — answer `2`; official row 0.933333; citation F1 0.666667.

Retrieved/supplied documents (gathered-context subset; complete search-hit IDs not saved): caravaca2025, griggs2024.

Exported answer citations: caravaca2025, griggs2024.

Mechanism: **incomplete_supporting_evidence, reasoning_beyond_supplied_evidence, citation_attribution_failure**. The final gathered contexts omit the exact Griggs p1 sentence. Used material is the Griggs p9 GPU-specification table and an unrelated Caravaca model table. A gather question introduces 140GB BF16 weights, and summaries/answer infer ceil(140/80)=2. The official value is correct, but the stated model-specific requirement is not directly supported by the used passages; the answer calls it a lower bound. Extra Caravaca citation reduces official F1 to 2/3.

[Historical prediction](live/paperqa_source_native/questions/q514.json) contains the full original context, quotes and native answer; the [structured assessment](step6_mechanism_analysis.json) preserves the source IDs/pages, evidence text/summaries, proof fields and paid trajectory actions.

**KohakuRAG** — answer `2`; official row 1.000000; citation F1 1.000000.

Retrieved/supplied documents: argerich2026, chen2024, chung2025, griggs2024, han2024, lei2026, mlperfpower2024, quach2025, rubei2025, samsi2024, shin2018, wang2026, xia2024, zschache2025.

Exported answer citations: griggs2024.

Mechanism: **success**. Native Griggs p1 sentence and parent contain the exact two-GPU requirement. The direct answer and citation succeed without the memory-capacity inference.

[Historical prediction](live/kohaku_source_native/questions/q514.json) contains the full original context, quotes and native answer; the [structured assessment](step6_mechanism_analysis.json) preserves the source IDs/pages, evidence text/summaries, proof fields and paid trajectory actions.

### q338: What is the name of the benchmark suite presented in a recent paper for measuring inference energy consumption?

**Repaired WattBot** — answer `ML.ENERGY Benchmark`; official row 1.000000; citation F1 1.000000.

Retrieved/supplied documents: arafa2020, argerich2026, bakhtiarifard2022, caravaca2025, chung2025, dodge2022, dutt2025, husom2024, hybridcluster2024, iea2025, jegham2025, johnston2018, liang2026, lin2023, liu2019, luccioni2023, mehlin2023, meulemeester2022, mlperfpower2024, morrison2025, patterson2021, pronk2025, rubei2025, samsi2024, santos2022, sobhani2025, tokenpowerbench2025, wang2019, wattgpu2026, zhang2026, zschache2025.

Exported answer citations: chung2025.

Mechanism: **success**. Chung p1 exact self-introduction names ML.ENERGY Benchmark, which the verified answer quotes.

[Historical prediction](live/repaired_wattbot/questions/q338.json) contains the full original context, quotes and native answer; the [structured assessment](step6_mechanism_analysis.json) preserves the source IDs/pages, evidence text/summaries, proof fields and paid trajectory actions.

**PaperQA2** — answer `ML.ENERGY Benchmark`; official row 0.933333; citation F1 0.666667.

Retrieved/supplied documents (gathered-context subset; complete search-hit IDs not saved): argerich2026, caravaca2025, chung2025, zschache2025.

Exported answer citations: argerich2026, chung2025.

Mechanism: **citation_attribution_failure**. Adaptive gathering identifies ML.ENERGY correctly, but synthesis also discusses Watt Counts. The exported union of all used-context document IDs includes Argerich in addition to the gold Chung document, reducing F1 to 2/3. Argerich does discuss related benchmarks, so this is gold-set over-attribution rather than a fabricated source.

[Historical prediction](live/paperqa_source_native/questions/q338.json) contains the full original context, quotes and native answer; the [structured assessment](step6_mechanism_analysis.json) preserves the source IDs/pages, evidence text/summaries, proof fields and paid trajectory actions.

**KohakuRAG** — answer `is_blank`; official row 0.050000; citation F1 0.000000.

Retrieved/supplied documents: argerich2026, caravaca2025, chen2025grid, chung2025, fernandez2025, haase2025, hybridcluster2024, inoue2019, khan2025, liang2026, mlperfpower2024, pronk2025, samsi2024, shumba2024, tokenpowerbench2025, wattgpu2026.

Exported answer citations: none.

Mechanism: **evidence_selection_or_ambiguity, genuine_abstention**. Chung p1 and its exact We present the ML.ENERGY Benchmark sentence are in the supplied native parent context. Retrieval did not miss the answer. Generation refuses to select one among several plausible benchmark suites for the underspecified recent-paper stem. The unit placeholder is understood here; this is conservative ambiguity handling, not the proven q301 sentinel failure.

[Historical prediction](live/kohaku_source_native/questions/q338.json) contains the full original context, quotes and native answer; the [structured assessment](step6_mechanism_analysis.json) preserves the source IDs/pages, evidence text/summaries, proof fields and paid trajectory actions.

### q301: True or False: the energy consumed while a GPU is running accounts for its full lifetime environmental footprint.

**Repaired WattBot** — answer `0`; official row 0.933333; citation F1 0.666667.

Retrieved/supplied documents: amazon2023, anthony2020, arafa2020, argerich2026, bakhtiarifard2022, bisht2022, caravaca2025, chung2025, claen2023, cottier2024, dodge2022, dutt2025, ebert2024, fernandez2025, fritze2021, fu2024, gao2025, greenserv2026, guidi2026, guidiburden2024, gultekin2023, haghshenas2024, han2026, hoskins2019, husom2024, hybridcluster2024, iea2025, jegham2025, jiang2019, johnson2026, khan2025, lazzaro2023, lei2026, li2025b, liang2026, luccioni2023, luccioni2024, luccioni2025a, luccioni2025b, luccioni2025c, mehlin2023, meulemeester2022, morrison2025, naidu2021, ngoho2026, patterson2021, pronk2025, qiu2021, samsi2024, santos2022, shehabi2024, shumba2024, sobhani2025, stone2022, strubell2019, sukprasert2023, syed2026, talukder2026, tokenpowerbench2025, tokens2watthours2026, vanderbauwhede2024, wattgpu2026, wpf2026, wu2021a, wu2021b, xia2024, yang2023, yarally2023, yeo2024, yousefpour2023, zhang2025cpu, zhang2026, zschache2025.

Exported answer citations: anthony2020, morrison2025.

Mechanism: **citation_attribution_failure**. Morrison embodied manufacturing impacts support False. An additional Anthony CPU/DRAM-vs-GPU energy citation is outside the one-document gold set; F1=2/3. The lifetime claim is supported by Morrison, while the operational-component argument alone would not establish lifecycle scope.

[Historical prediction](live/repaired_wattbot/questions/q301.json) contains the full original context, quotes and native answer; the [structured assessment](step6_mechanism_analysis.json) preserves the source IDs/pages, evidence text/summaries, proof fields and paid trajectory actions.

**PaperQA2** — answer `0`; official row 0.933333; citation F1 0.666667.

Retrieved/supplied documents (gathered-context subset; complete search-hit IDs not saved): caravaca2025, dodge2022, morrison2025, wu2021a, zhang2026.

Exported answer citations: morrison2025, wu2021a.

Mechanism: **citation_attribution_failure**. The native answer correctly distinguishes operational from embodied impacts using Morrison and Wu. Wu is scientifically relevant additional lifecycle evidence, but outside the one-document gold set, so official F1=2/3. This is citation-set precision, not an invented reference.

[Historical prediction](live/paperqa_source_native/questions/q301.json) contains the full original context, quotes and native answer; the [structured assessment](step6_mechanism_analysis.json) preserves the source IDs/pages, evidence text/summaries, proof fields and paid trajectory actions.

**KohakuRAG** — answer `is_blank`; official row 0.050000; citation F1 0.000000.

Retrieved/supplied documents: arafa2020, argerich2026, caravaca2025, chung2025, dodge2022, dutt2025, ebert2024, khan2025, lei2026, luccioni2025b, morrison2025, rubei2025, tokens2watthours2026, wang2019, wu2021a, zhang2025cpu, zschache2025.

Exported answer citations: none.

Mechanism: **answer_format_adapter_error, wrong_unit_sentinel_semantics**. Native prose explicitly answers False and cites manufacturing/lifecycle passages. Its explanation then says answer_unit is is_blank, so answer_value must be is_blank. The task adapter trusts that value, clears references and exports an abstention. This is a unit-sentinel/task-contract failure despite a semantically correct native answer; it must not be attributed to weak retrieval or reasoning.

[Historical prediction](live/kohaku_source_native/questions/q301.json) contains the full original context, quotes and native answer; the [structured assessment](step6_mechanism_analysis.json) preserves the source IDs/pages, evidence text/summaries, proof fields and paid trajectory actions.

### q085: Training GPT-3 consumed how many times the energy of training GShard-600B?

**Repaired WattBot** — answer `is_blank`; official row 0.050000; citation F1 0.000000.

Retrieved/supplied documents: anthony2020, caravaca2025, chen2025grid, cottier2024, dodge2022, gao2025, haghshenas2024, han2024, hybridcluster2024, iea2025, jegham2025, johnson2026, lazzaro2023, li2025a, li2025b, liang2026, liu2019, luccioni2023, luccioni2024, luccioni2025c, meulemeester2022, morrison2025, patterson2021, qiu2021, rubei2025, samsi2024, schwartz2019, shen2024, shumba2024, strubell2019, vanderbauwhede2024, wang2019, wu2021a, yang2023, yarally2023, yousefpour2023.

Exported answer citations: none.

Mechanism: **answer_format_adapter_error, proof_table_coordinate_failure**. Both energy operands are supplied. The actual generated proof proposes 1287/24.1 using a quoted energy row, but its cell row=13 points elsewhere in the parsed grid; the unchanged verifier rejects it with Table fact must quote its complete original row. This is failed proof-coordinate/quote conformance, not missing retrieval or a demonstrated division error.

[Historical prediction](live/repaired_wattbot/questions/q085.json) contains the full original context, quotes and native answer; the [structured assessment](step6_mechanism_analysis.json) preserves the source IDs/pages, evidence text/summaries, proof fields and paid trajectory actions.

**PaperQA2** — answer `55`; official row 0.250000; citation F1 1.000000.

Retrieved/supplied documents (gathered-context subset; complete search-hit IDs not saved): patterson2021.

Exported answer citations: patterson2021.

Mechanism: **wrong_numeric_precision, evidence_selection_or_ambiguity**. The original paper genuinely says ~55X less energy; PaperQA uses that rounded comparison. It also gathers a 24 MWh GShard passage but does not use it to calculate the ratio. Gold accepts the range [52.5,54.7], so 55 is outside the original tolerance. This is numeric granularity/evidence choice rather than a fabricated 55 or a shown arithmetic mistake.

[Historical prediction](live/paperqa_source_native/questions/q085.json) contains the full original context, quotes and native answer; the [structured assessment](step6_mechanism_analysis.json) preserves the source IDs/pages, evidence text/summaries, proof fields and paid trajectory actions.

**KohakuRAG** — answer `53.625`; official row 1.000000; citation F1 1.000000.

Retrieved/supplied documents: abera2026, anthony2020, chen2025grid, dodge2022, hybridcluster2024, iea2025, jegham2025, johnson2026, li2025b, luccioni2023, morrison2025, patterson2021, samsi2024, shumba2024.

Exported answer citations: patterson2021.

Mechanism: **success**. Native paragraph reconstruction supplies GPT-3 1287 MWh and GShard 24 MWh. Generation calculates 1287/24=53.625, within the original gold range. Both operands, scope and units survive the native context.

[Historical prediction](live/kohaku_source_native/questions/q085.json) contains the full original context, quotes and native answer; the [structured assessment](step6_mechanism_analysis.json) preserves the source IDs/pages, evidence text/summaries, proof fields and paid trajectory actions.

### q215: One report lists Microsoft's Asia-Pacific water-use effectiveness at more than three times its global average. What are the two values, in L/kWh?

**Repaired WattBot** — answer `is_blank`; official row 0.050000; citation F1 0.000000.

Retrieved/supplied documents: agl2025, amazon2023, bolaoszuiga2026, erben2023, gao2025, glc2025, guidi2026, han2026, iea2025, jegham2025, li2025b, luccioni2023, luccioni2024, morrison2025, shehabi2024, shumba2024, strubell2019, sukprasert2023, syed2026, talukder2026, vanderbauwhede2024, wpf2026.

Exported answer citations: none.

Mechanism: **answer_format_adapter_error, proof_quote_fidelity_failure**. The IEA p244 packet contains both 1.65 and 0.5 L/kWh. Two actual proof attempts propose those values and a pair, but change the HTML superscript/footnote in the original WUE<sup>5</sup> quote. The unchanged exact-quote verifier rejects the purported verbatim quote. No operand/unit or retrieval miss is established.

[Historical prediction](live/repaired_wattbot/questions/q215.json) contains the full original context, quotes and native answer; the [structured assessment](step6_mechanism_analysis.json) preserves the source IDs/pages, evidence text/summaries, proof fields and paid trajectory actions.

**PaperQA2** — answer `(1.65,0.5)`; official row 1.000000; citation F1 1.000000.

Retrieved/supplied documents (gathered-context subset; complete search-hit IDs not saved): amazon2023, han2026, iea2025, li2025b, shehabi2024.

Exported answer citations: iea2025.

Mechanism: **success**. Native used IEA p244 context supplies both values; the existing paid task formatter emits (1.65,0.5), retaining the bound original citation.

[Historical prediction](live/paperqa_source_native/questions/q215.json) contains the full original context, quotes and native answer; the [structured assessment](step6_mechanism_analysis.json) preserves the source IDs/pages, evidence text/summaries, proof fields and paid trajectory actions.

**KohakuRAG** — answer `1.65, 0.5`; official row 0.250000; citation F1 1.000000.

Retrieved/supplied documents: agl2025, bolaoszuiga2026, glc2025, han2026, iea2025, li2025b, luccioni2025a, shumba2024, talukder2026.

Exported answer citations: iea2025.

Mechanism: **answer_format_adapter_error**. Native retrieval, prose, numbers, units and iea2025 citation are correct. answer_value is the bare string 1.65, 0.5. The unchanged official parser does not treat bare comma-separated text as its required list syntax. This is purely final serialization; the historical submission and score remain untouched.

[Historical prediction](live/kohaku_source_native/questions/q215.json) contains the full original context, quotes and native answer; the [structured assessment](step6_mechanism_analysis.json) preserves the source IDs/pages, evidence text/summaries, proof fields and paid trajectory actions.

## Actual architectural strengths and limits

- **Native retrieval:** PaperQA searches documents lexically with Tantivy, then embeds/ranks chunks with local BGE and MMR inside fetched documents. Its agent can repeat or refine searches. Kohaku uses global Jina vector search over native sentence/paragraph/section/document nodes, query expansion and frequency reranking. It is not a top-down hierarchical routing search. Different parsers, chunk boundaries, embedding models and settings confound an architecture-only comparison.
- **Context reconstruction:** Kohaku explicitly expands native parents; this exposes complete nearby prose/tables and both operands on q085, but adds duplicate/long contexts and required a larger finite request ceiling. PaperQA compresses and scores evidence before synthesis; useful focus also risks omitting operands or preferring approximate summaries. On q085, raw 24 MWh evidence survives but is not used in the final reasoning.
- **Evidence gathering:** PaperQA can change questions/searches and revisit evidence. This supplies the successful IEA pair and categorical answers, but q516 repeats incomplete gathering without recovering the largest-baseline passage. Kohaku performs a bounded planner/retrieve/generate pass, and on q516 misses GreenServ entirely. Document presence alone does not measure supporting-passage recall.
- **Citations:** PaperQA binds native context IDs through immutable provenance; extra contextual discussion expands exported document citations and can lower official precision. Kohaku returns model-selected document IDs checked against its actual context; this validates identity, not entailment. WattBot verifies original quotes/operand bindings but rejects malformed proof coordinates/quotes even when the needed facts are available.
- **Reasoning:** All use the same paid answer-model family here, but evidence compression, question prompting and task serialization differ. PaperQA does not show superior arithmetic on q085; Kohaku calculates the right ratio. The baseline offers executable numeric/unit checking, with costly false refusals caused by proof-format fidelity errors.
- **Stopping:** PaperQA owns an iterative native tool loop, native Complete and fallback generation after truncation. Kohaku has a short fixed planner/answer path. WattBot has one bounded evidence recovery and a retained verifier. The initial PaperQA mixed 12-step/300s and uncapped/500s settings are a comparison confound; confirmation must use one predeclared setting.
- **Operating cost:** Current-ledger charges include 303 PaperQA calls/$0.019069390, 16 Kohaku calls/$0.010427156 and 12 WattBot calls/$0.006079094. All are cheap with this model, but PaperQA uses far more model calls. Cohort HTTP wait totals and adapter-reprocessing times do not establish an end-to-end speed ranking.

## Highest-value controlled tests later

1. Keep source leaf/parent context as a controlled evidence-preservation factor, especially for tables and paired numeric operands, without assuming Kohaku retrieval wins globally.
2. Test the WattBot quote/operand/unit verifier with independently corrected proof-coordinate serialization; retain checks and measure both false answers and false abstentions.
3. Test evidence-progress-aware stopping and primary-answer-only citation attribution for PaperQA separately. No architecture merger, TableRAG, M3DocRAG or HippoRAG is implemented.

## Decision and confirmation gate

Retain PaperQA2 provisionally. The next protocol must exclude these eight and all documented historical exposure, balance permitted evidence types, retain all 64 locked development and 49 frozen validation IDs, repair the native task-contract asymmetry without changing scientific reasoning, capture complete search-state provenance, and use uniform stopping bounds. A confirmation comparison must be judged as a complete paired sample, with no error-to-NA conversion or case replacement.

Verified global accounted liability is $0.228136072; remaining working allowance is $1.571863928 beneath the $1.80 ceiling, with $0.20 reserved under the $2.00 hard cap. Every one of the 331 current-ledger entries matches its saved provider usage.cost receipt. This assessment itself uses no paid calls.

## Additional source-level checks

The [q516 source-availability receipt](step6_q516_source_availability.json) locates the required largest (64%) comparison in existing GreenServ page 8 chunk `greenserv2026:c:61e489a51c5c930e4b2f` and in the original Kohaku document root. This isolates an existing-source passage-selection failure from missing-PDF or parsing failure, without reparsing PDFs.

The [parser/truncation diagnostic receipt](step6_diagnostic_receipts.json) uses the unchanged official parser only: bare `1.65, 0.5` parses as no collection, while parenthesized syntax parses as two numeric values. No score was recomputed. It also records q516's 12 pre-fallback turns and original 226.473-second runtime.

WattBot q085's actual referenced table row 13 is `Trainingtime(days)`; the quoted `EnergyConsumption(MWh)` line is row 15 in the supplied parsed grid. Its proposed division uses 1,287 and 24.1 MWh, so the demonstrated failure precedes calculation and concerns cell-coordinate/quote binding. The source narrative also contains the rounded 24 MWh used by Kohaku.
