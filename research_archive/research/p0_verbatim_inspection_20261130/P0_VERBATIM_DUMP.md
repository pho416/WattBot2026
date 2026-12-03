# P0 verbatim dump

## 1. Baseline M1 vs M1-Scope v1 prompt

`outputs/research/m1_scope_and_citation_impl_20261130/wp2_m1_scope/M1_SCOPE_V1_PROMPT_DIFF.patch`

```diff
--- original-system
+++ scope-system
@@ -5,3 +5,9 @@
 You MUST reason about this unit explicitly in your explanation (e.g., what the unit means and how it is applied or converted) and ensure answer_value is expressed in that unit with no unit name included.
 
 Task serialization contract: Answer-field contract: answer_unit specifies a measurement unit only. If it is "is_blank", no unit applies: do not treat this as abstention or explain/convert a unit. Give a supported unitless answer in answer_value. Use answer_value="is_blank" only when the substantive answer is unsupported by the provided context.
+
+Before selecting a measurement, identify the requested entity, property, statistical role, unit, timeframe, population, boundaries and material qualifiers where stated; distinguish explicit requirements, reasonable inferences and unspecified dimensions, and revise an initial interpretation if later evidence warrants it. Check candidate measurements for compatible scope: treat insufficient information as unknown, not automatically a match or conflict. If a candidate has an incompatible qualifier, reconsider relevant remaining passages and tables rather than stopping at a topical number.
+
+For arithmetic, bind each required operand to its property, entity, unit, scope and supporting source, and check that the operands can be combined for the requested calculation. An auxiliary operand or conversion factor may describe a different property from the final answer. Preserve requested precision; do not invent a rounding rule. Distinct entities, component types, populations, boundaries, metrics, statistical roles or timeframes are not direct contradictions solely because values differ. Do not invent missing constraints, force an unsupported interpretation, or abstain solely because differently scoped sources differ; abstain when essential support remains unavailable.
+
+Cite visible sources that support actual claims, necessary operands or conversions, checking scope and attribution. Do not cite a source merely because it is topical, repeats a value or is mentioned by another source; retain necessary multi-source support and only attribute an original source when its contribution is supported in the provided context. Follow the existing JSON, unit, range and abstention contract without adding fields.
```

## M1-Scope v1 (A) vs Baseline E5 traces

### q029 — M1-Scope v1 (A)

#### answer

```
The off-site electricity water consumption is 10 times the AWS on-site data center water use.
```

#### answer_value

```
10
```

#### citations

```
['talukder2026', 'amazon2023']
```

#### official_score

```
0.15000000000000002
```

#### explanation

```
The context reports U.S. electricity generation water consumption as 1.8 L/kWh (talukder2026) and AWS data center WUE as 0.18 L/kWh (amazon2023). Dividing 1.8 by 0.18 gives 10, so the requested multiplier is dimensionless and expressed as 10.
```

### q029 — Baseline E5

#### answer

```
The off-site electricity water consumption is about 10 times the AWS data center on-site water use.
```

#### answer_value

```
10
```

#### citations

```
['talukder2026', 'amazon2023']
```

#### official_score

```
0.15000000000000002
```

#### explanation

```
The context reports U.S. electricity generation water consumption as high as 1.8 L/kWh and AWS data center WUE as 0.18 L/kWh. Dividing 1.8 by 0.18 gives 10; the answer_unit is a dimensionless multiplier, so the result is expressed as 10 without units.
```

### q004 — M1-Scope v1 (A)

#### answer

```
Meta's Llama 3 family emissions are about 40.1 times the 284 metric-ton basis of the “five cars” estimate.
```

#### answer_value

```
40.1
```

#### citations

```
['luccioni2025c']
```

#### official_score

```
0.25
```

#### explanation

```
The context states the 2019 NAS estimate basis was 284 metric tons CO2e and that Meta reported 11,390 tons CO2e for Llama 3, described as over 40x the “five cars” estimate. The answer_unit is a dimensionless multiplier, so I apply it as the ratio 11,390 / 284 ≈ 40.1, consistent with the stated “over 40x.”
```

### q004 — Baseline E5

#### answer

```
Meta's reported Llama 3 family emissions are over 40 times the basis of the 'five cars' estimate.
```

#### answer_value

```
40
```

#### citations

```
['luccioni2025c']
```

#### official_score

```
1.0
```

#### explanation

```
The context states that Meta reported the Llama 3 family emitted 11,390 tons CO2e, which is 'over 40x' the 'five cars' estimate. The requested unit is a multiplier, i.e., a dimensionless ratio, so the answer is expressed as 40 without including the unit name.
```

### q176 — M1-Scope v1 (A)

#### answer

```
Limited availability of energy-reporting data weakens transparency and accountability, and the potential for public oversight and market responses.
```

#### answer_value

```
transparency and accountability, and the potential for public oversight and market responses
```

#### citations

```
['ebert2024']
```

#### official_score

```
0.25
```

#### explanation

```
The context states that limited availability of mandated energy-consumption data reduces transparency and accountability, thereby weakening public oversight and market responses. The answer_unit is "is_blank", so no measurement unit applies and the answer is qualitative.
```

### q176 — Baseline E5

#### answer

```
Limited availability of energy-reporting data weakens transparency and accountability, and thereby the potential for public oversight and market responses.
```

#### answer_value

```
transparency and accountability
```

#### citations

```
['ebert2024']
```

#### official_score

```
1.0
```

#### explanation

```
The ebert2024 passage states that limited availability of energy-reporting data significantly reduces transparency and accountability, thereby weakening the potential for public oversight and market responses. The answer_unit is "is_blank", so no measurement unit applies and the answer_value is a unitless categorical phrase.
```

### q293 — M1-Scope v1 (A)

#### answer

```
The rebound is known as the income effect, specifically a real income effect.
```

#### answer_value

```
income effect
```

#### citations

```
['luccioni2025a']
```

#### official_score

```
0.25
```

#### explanation

```
The context states that this indirect rebound is also known as a "real income effect" because lower prices leave consumers with more income to spend on other goods. The requested two-word economic term is the core term "income effect"; the answer_unit is "is_blank", so no measurement unit applies and the answer is categorical.
```

### q293 — Baseline E5

#### answer

```
It is also known as the real income effect.
```

#### answer_value

```
real income effect
```

#### citations

```
['luccioni2025a']
```

#### official_score

```
1.0
```

#### explanation

```
The context states that this kind of rebound effect is also known as a real income effect because reduced prices leave consumers with more income to spend on other goods and services. The answer_unit is "is_blank", so no measurement unit applies and the answer is given as a categorical term.
```

### q150 — M1-Scope v1 (A)

#### answer

```
GPT-4o's projected 2025 inference energy is roughly 304 to 360 times the energy used to train GPT-3.
```

#### answer_value

```
[304,360]
```

#### citations

```
['jegham2025', 'hybridcluster2024']
```

#### official_score

```
0.9
```

#### explanation

```
GPT-4o's projected 2025 inference energy is 391,509–463,269 MWh, while GPT-3 training is estimated at 1,287 MWh. Dividing the GPT-4o range by 1,287 MWh gives about 304–360, so the answer is expressed as a multiplier with no unit name included.
```

### q150 — Baseline E5

#### answer

```
GPT-4o's projected 2025 inference energy is roughly 304 to 360 times the energy used to train GPT-3.
```

#### answer_value

```
[304,360]
```

#### citations

```
['jegham2025', 'li2025b', 'hybridcluster2024', 'patterson2021', 'chen2025grid']
```

#### official_score

```
0.9142857142857144
```

#### explanation

```
The context gives GPT-4o's projected 2025 inference energy as 391,509–463,269 MWh/year and GPT-3's training energy as 1,287 MWh. The answer_unit is 'multiplier', so I compute the dimensionless ratio by dividing GPT-4o annual inference energy by GPT-3 training energy: 391,509/1,287 ≈ 304 and 463,269/1,287 ≈ 360.
```

### q025 — M1-Scope v1 (A)

#### answer

```
They accounted for almost 30% of all corporate PPAs worldwide in 2020.
```

#### answer_value

```
30
```

#### citations

```
['luccioni2025a']
```

#### official_score

```
1.0
```

#### explanation

```
The context states that in 2020 Amazon, Microsoft, Meta, and Google alone accounted for almost 30% of all PPAs purchased by corporations worldwide. The requested answer_unit is percent, so the value is expressed as a percentage without including the unit name.
```

### q025 — Baseline E5

#### answer

```
They accounted for almost 30% of all corporate PPAs worldwide in 2020.
```

#### answer_value

```
30
```

#### citations

```
['luccioni2025a', 'wu2021b']
```

#### official_score

```
0.9333333333333333
```

#### explanation

```
The context states that in 2020 Amazon, Microsoft, Meta, and Google alone accounted for almost 30% of all PPAs purchased by corporations worldwide. The answer_unit is percent, so the value is expressed as the percentage share without including the unit name.
```

## 2. Recovered Map cards and V2-F Reduce traces

### q029 — recovered Map cards

```json
[
  {
    "source_id": "talukder2026",
    "value_or_claim": "the national average water consumption by electricity power plants in the U.S. is as high as 1.8 L/kWh",
    "verbatim_excerpt": "Excluding hydroelectricity, which itself is a major water consumer, the national average water consumption by electricity power plants in the U.S. is as high as 1.8 L/kWh [20].",
    "target_entity": "electricity power plants in the U.S.",
    "metric_and_role": "national average water consumption",
    "qualifiers_and_boundaries": "Excluding hydroelectricity, which itself is a major water consumer",
    "timeframe": "unstated"
  },
  {
    "source_id": "amazon2023",
    "value_or_claim": "0.18 liters of water per kilowatt-hour (L/kWh) in 2023",
    "verbatim_excerpt": "improve AWS’s industry-leading global data center WUE to \n0.18 liters of water per kilowatt-hour (L/kWh) in 2023 from \n0.19 L/kWh in 2022—a 5% improvement year over year and \na 28% improvement since 2021.",
    "target_entity": "AWS’s industry-leading global data center WUE",
    "metric_and_role": "WUE",
    "qualifiers_and_boundaries": "industry-leading global data center",
    "timeframe": "2023"
  },
  {
    "source_id": "shehabi2024",
    "value_or_claim": "the average water intensity factor for electricity use in the U.S. overall is 4.35 L/kWh",
    "verbatim_excerpt": "In comparison, the average water intensity factor for electricity use in the U.S. \noverall is 4.35 L/kWh, while the emission factor is 0.35 kg/kWh of CO₂ equivalent.",
    "target_entity": "electricity use in the U.S. overall",
    "metric_and_role": "average water intensity factor",
    "qualifiers_and_boundaries": "U.S. overall",
    "timeframe": "In 2023"
  },
  {
    "source_id": "shehabi2024",
    "value_or_claim": "national average of 4.52 L/kWh of indirect water consumption",
    "verbatim_excerpt": "In 2023, energy consumption by a data center \ntranslates to national average of 4.52 L/kWh of indirect water consumption, along with 0.34 kg/\nkWh emissions.",
    "target_entity": "energy consumption by a data center",
    "metric_and_role": "indirect water consumption",
    "qualifiers_and_boundaries": "national average",
    "timeframe": "In 2023"
  },
  {
    "source_id": "guidi2026",
    "value_or_claim": "litres of site water consumption per kWh of IT electricity",
    "verbatim_excerpt": "Scope 1 was estimated using Water Usage Effectiveness (WUE), defined in ISO/IEC 30134-9 as litres of site water consumption per kWh of IT electricity [2].",
    "target_entity": "Water Usage Effectiveness (WUE)",
    "metric_and_role": "litres of site water consumption per kWh of IT electricity",
    "qualifiers_and_boundaries": "defined in ISO/IEC 30134-9",
    "timeframe": "unstated"
  },
  {
    "source_id": "guidi2026",
    "value_or_claim": "8.0 L kWh−1",
    "verbatim_excerpt": "We attribute reservoir evaporation to hydropower generation at 8.0 L kWh−1 in the baseline [4], a convention that is methodologically contested [15].",
    "target_entity": "hydropower generation",
    "metric_and_role": "reservoir evaporation",
    "qualifiers_and_boundaries": "in the baseline; methodologically contested",
    "timeframe": "baseline"
  },
  {
    "source_id": "guidi2026",
    "value_or_claim": "roughly three times the Scope 1 contribution",
    "verbatim_excerpt": "Scope 2 therefore contributes about 75% of the national total, roughly three times the Scope 1 contribution.",
    "target_entity": "Scope 2",
    "metric_and_role": "contributes about 75% of the national total",
    "qualifiers_and_boundaries": "national total",
    "timeframe": "unstated"
  },
  {
    "source_id": "guidi2026",
    "value_or_claim": "same scenario-based WUE",
    "verbatim_excerpt": "same scenario-based WUE, so the spatial heterogeneity of Scope 1 reflects capacity distribution and location rather than observed differences in cooling technology across sites. The Scope 1 estimates should therefore be understood as showing where cooling-water exposure is largest given current siting, not as measured consumption at individual facilities. Hydropower attribution remains contested and substantially affects the Scope 2 estimate, as described above. The boundary excludes embodied and supply-chain water.",
    "target_entity": "Scope 1",
    "metric_and_role": "spatial heterogeneity of Scope 1",
    "qualifiers_and_boundaries": "reflects capacity distribution and location rather than observed differences in cooling technology across sites; not as measured consumption at individual facilities; hydropower attribution remains contested; boundary excludes embodied and supply-chain water",
    "timeframe": "unstated"
  },
  {
    "source_id": "li2025b",
    "value_or_claim": "3.14 L/kWh",
    "verbatim_excerpt": "Thus, in our estimate, we use the U.S.\naverage electricity water withdrawal intensity factor 43.83 L/kWh [35], and electricity water consumption\nintensity factor 3.14 L/kWh [8], respectively.",
    "target_entity": "U.S. average electricity",
    "metric_and_role": "electricity water consumption intensity factor",
    "qualifiers_and_boundaries": "average",
    "timeframe": "unstated"
  },
  {
    "source_id": "li2025b",
    "value_or_claim": "3.1 L/kWh",
    "verbatim_excerpt": "For electricity gener-\nation, the U.S. national average water withdrawal and consumption are estimated at about 43.8 L/kWh [20]\nand 3.1 L/kWh [8], respectively.",
    "target_entity": "U.S. national average",
    "metric_and_role": "water consumption",
    "qualifiers_and_boundaries": "estimated at about",
    "timeframe": "unstated"
  },
  {
    "source_id": "li2025b",
    "value_or_claim": "3.142",
    "verbatim_excerpt": "|U.S. Average|1.170|0.550|3.142|0.708|4.731|**5.439**|2.200|14.704|**16.904**|**29.6**|",
    "target_entity": "U.S. Average",
    "metric_and_role": "EWIF",
    "qualifiers_and_boundaries": "U.S. Average",
    "timeframe": "unstated"
  }
]
```

### q029 — V2-F Reduce

#### explanation

```
The context reports U.S. electricity generation water consumption as high as 1.8 L/kWh and Amazon's AWS data center WUE as 0.18 L/kWh in 2023. Dividing 1.8 by 0.18 gives 10, so the off-site electricity water use is 10 times the on-site data center water use; the requested unit is a multiplier, which is dimensionless and applied as this ratio.
```

#### answer

```
The electricity consumes about 10 times more water off-site than the AWS data center uses on-site.
```

#### answer_value

```
10
```

#### citations

```
['talukder2026', 'amazon2023']
```

### q252 — recovered Map cards

```json
[
  {
    "source_id": "gao2025",
    "value_or_claim": "the lifetime \nof a graphics processing unit (GPU) is 4 years.",
    "verbatim_excerpt": "According to one industry expert, the lifetime \nof a graphics processing unit (GPU) is 4 years. \nThis means, after 4 years, the GPU’s \nperformance is no longer guaranteed.",
    "target_entity": "graphics processing unit (GPU)",
    "metric_and_role": "lifetime",
    "qualifiers_and_boundaries": "According to one industry expert",
    "timeframe": "after 4 years"
  },
  {
    "source_id": "shehabi2024",
    "value_or_claim": "For this study, the lifetime assumption for 2000–2019 is 4.4 years, increasing to 5 \nyears in 2020, and to 5.7 years by 2023, following trends of hyperscale data centers and trends \nprovided by Omdia (2024) and IDC (2023b), as shown in Figure 3.8.",
    "verbatim_excerpt": "For this study, the lifetime assumption for 2000–2019 is 4.4 years, increasing to 5 \nyears in 2020, and to 5.7 years by 2023, following trends of hyperscale data centers and trends \nprovided by Omdia (2024) and IDC (2023b), as shown in Figure 3.8.",
    "target_entity": "unstated",
    "metric_and_role": "lifetime assumption",
    "qualifiers_and_boundaries": "following trends of hyperscale data centers and trends \nprovided by Omdia (2024) and IDC (2023b)",
    "timeframe": "2000–2019; 2020; 2023"
  },
  {
    "source_id": "shehabi2024",
    "value_or_claim": "For AI accelerated and nonaccelerated servers, the same lifetime assumptions are used.",
    "verbatim_excerpt": "For AI accelerated and nonaccelerated servers, the same lifetime assumptions are used.",
    "target_entity": "AI accelerated and nonaccelerated servers",
    "metric_and_role": "lifetime assumptions",
    "qualifiers_and_boundaries": "same",
    "timeframe": "unstated"
  },
  {
    "source_id": "luccioni2025a",
    "value_or_claim": "GPUs can theoretically last about five years",
    "verbatim_excerpt": "although GPUs can theoretically last about five years, the push for higher performance is prompting more frequent upgrades",
    "target_entity": "GPUs",
    "metric_and_role": "theoretically last",
    "qualifiers_and_boundaries": "theoretically; about",
    "timeframe": "unstated"
  },
  {
    "source_id": "amazon2023",
    "value_or_claim": "the average expected server lifetime had improved \nfrom five to six years",
    "verbatim_excerpt": "In February 2024, AWS announced \nthat the average expected server lifetime had improved \nfrom five to six years.",
    "target_entity": "server",
    "metric_and_role": "average expected server lifetime",
    "qualifiers_and_boundaries": "AWS announced",
    "timeframe": "In February 2024"
  },
  {
    "source_id": "morrison2025",
    "value_or_claim": "we assume a 4 year lifespan for our GPUs",
    "verbatim_excerpt": "Internally, we assume a 4 year lifespan for our GPUs, which leads to an embodied emissions of 0.013 kg of CO2eq and 0.003 liters of water consumed per GPU hour when the estimated embodied impacts is amortized over the assumed lifetime of the GPU.",
    "target_entity": "our GPUs",
    "metric_and_role": "4 year lifespan",
    "qualifiers_and_boundaries": "Internally",
    "timeframe": "4 year lifespan"
  },
  {
    "source_id": "iea2025",
    "value_or_claim": "more than 80 MWh for operation in a five-year lifetime",
    "verbatim_excerpt": "For a typical high-performance server configuration, this amounts to more than 10 MWh for manufacturing compared with more than 80 MWh for operation in a five-year lifetime (Figure 1.14).",
    "target_entity": "typical high-performance server configuration",
    "metric_and_role": "five-year lifetime",
    "qualifiers_and_boundaries": "typical high-performance server configuration",
    "timeframe": "five-year lifetime"
  }
]
```

### q252 — V2-F Reduce

#### explanation

```
The context does not provide an estimated average GPU lifetime specifically for AI data centers in 2024. It gives server lifetime assumptions (5.7 years by 2023, also applied to AI accelerated servers), an expert claim of 4 years for GPU lifetime, and a theoretical GPU lifetime of about five years, but none clearly supports the requested 2024 average GPU retirement lifetime.
```

#### answer

```
is_blank
```

#### answer_value

```
is_blank
```

#### citations

```
is_blank
```

### q183 — recovered Map cards

```json
[
  {
    "source_id": "luccioni2024",
    "value_or_claim": "image generation 2.907 3.31",
    "verbatim_excerpt": "image generation 2.907 3.31",
    "target_entity": "image generation",
    "metric_and_role": "Mean and standard deviation of energy per 1,000 queries",
    "qualifiers_and_boundaries": "Table 2",
    "timeframe": "unstated"
  },
  {
    "source_id": "luccioni2024",
    "value_or_claim": "image generation, whose mean consumption is 2.9kWh",
    "verbatim_excerpt": "from the least energy-intensive\ntask, text classification, with mean consumption of 0.002 KwH per 1,000 inferences, to the most energy-intensive one,\nimage generation, whose mean consumption is 2.9kWh.",
    "target_entity": "image generation",
    "metric_and_role": "mean consumption",
    "qualifiers_and_boundaries": "per 1,000 inferences",
    "timeframe": "unstated"
  },
  {
    "source_id": "luccioni2024",
    "value_or_claim": "0.06-2.9 kWh for 1,000 inferences",
    "verbatim_excerpt": "multimodal tasks such as image captioning and image\ngeneration are on the highest end of the spectrum (0.06-2.9 kWh for 1,000 inferences).",
    "target_entity": "multimodal tasks such as image captioning and image generation",
    "metric_and_role": "for 1,000 inferences",
    "qualifiers_and_boundaries": "on the highest end of the spectrum",
    "timeframe": "unstated"
  },
  {
    "source_id": "luccioni2024",
    "value_or_claim": "least efficient image generation model uses as much energy as\n522 smartphone charges (11.49 kWh)",
    "verbatim_excerpt": "whereas the least efficient image generation model uses as much energy as\n522 smartphone charges (11.49 kWh), or around half a charge per image generation",
    "target_entity": "least efficient image generation model",
    "metric_and_role": "energy",
    "qualifiers_and_boundaries": "least efficient image generation model",
    "timeframe": "unstated"
  },
  {
    "source_id": "iea2025",
    "value_or_claim": "Image generation takes  around \n1.7 Wh per task.",
    "verbatim_excerpt": "Image generation takes  around \n1.7 Wh per task.",
    "target_entity": "Image generation",
    "metric_and_role": "GPU energy consumption",
    "qualifiers_and_boundaries": "under test conditions; around",
    "timeframe": "unstated"
  },
  {
    "source_id": "chen2025grid",
    "value_or_claim": "Reference [65] compares inference energy consumption across\na wide range of tasks and shows that image generation is\namong the most energy-intensive, whereas simpler tasks, such\nas text classification, consume significantly less electricity.",
    "verbatim_excerpt": "Reference [65] compares inference energy consumption across\na wide range of tasks and shows that image generation is\namong the most energy-intensive, whereas simpler tasks, such\nas text classification, consume significantly less electricity.",
    "target_entity": "image generation",
    "metric_and_role": "inference energy consumption",
    "qualifiers_and_boundaries": "among the most energy-intensive, whereas simpler tasks, such as text classification, consume significantly less electricity",
    "timeframe": "unstated"
  },
  {
    "source_id": "mlperfpower2024",
    "value_or_claim": "Stable Diffusion [73] computes 673× more MACs and con-\nsumes 1082× more energy for a single image generation\ninference compared to RetinaNet’s image object detection\nnetwork.",
    "verbatim_excerpt": "Stable Diffusion [73] computes 673× more MACs and con-\nsumes 1082× more energy for a single image generation\ninference compared to RetinaNet’s image object detection\nnetwork.",
    "target_entity": "Stable Diffusion [73]",
    "metric_and_role": "energy for a single image generation\ninference",
    "qualifiers_and_boundaries": "compared to RetinaNet’s image object detection\nnetwork",
    "timeframe": "unstated"
  },
  {
    "source_id": "mlperfpower2024",
    "value_or_claim": "The host then integrates\nthe power over the indicated interval and divides by the\nnumber of inferences to calculate the energy per inference.",
    "verbatim_excerpt": "The host then integrates\nthe power over the indicated interval and divides by the\nnumber of inferences to calculate the energy per inference.",
    "target_entity": "host",
    "metric_and_role": "energy per inference",
    "qualifiers_and_boundaries": "over the indicated interval; divides by the number of inferences",
    "timeframe": "unstated"
  },
  {
    "source_id": "mlperfpower2024",
    "value_or_claim": "we use the energy per\nbenchmark inference to evaluate its computational demands\nand efficiency.",
    "verbatim_excerpt": "we use the energy per\nbenchmark inference to evaluate its computational demands\nand efficiency.",
    "target_entity": "unstated",
    "metric_and_role": "energy per\nbenchmark inference",
    "qualifiers_and_boundaries": "computational demands\nand efficiency",
    "timeframe": "unstated"
  },
  {
    "source_id": "chung2025",
    "value_or_claim": "Per-request energy consumption across various generative AI models.",
    "verbatim_excerpt": "Figure 3: Per-request energy consumption across various generative AI models. Black and orange represents text and vision modalities, respectively. Solid bars are energy measurements, whereas dimmed bars behind each solid bar are estimations based on the GPU’s TDP, with numbers showing the ratio of overestimation. Note the log scale Y-axis.",
    "target_entity": "various generative AI models",
    "metric_and_role": "Per-request energy consumption",
    "qualifiers_and_boundaries": "Black and orange represents text and vision modalities, respectively. Solid bars are energy measurements, whereas dimmed bars behind each solid bar are estimations based on the GPU’s TDP, with numbers showing the ratio of overestimation. Note the log scale Y-axis.",
    "timeframe": "unstated"
  },
  {
    "source_id": "chung2025",
    "value_or_claim": "Diffusion models generally consume energy that is on par with larger LLMs (e.g., Mistral Large (123B)).",
    "verbatim_excerpt": "In particular, Diffusion models generally consume energy that is on par with larger LLMs (e.g., Mistral Large (123B)).",
    "target_entity": "Diffusion models",
    "metric_and_role": "consume energy",
    "qualifiers_and_boundaries": "generally; on par with larger LLMs (e.g., Mistral Large (123B))",
    "timeframe": "unstated"
  },
  {
    "source_id": "chung2025",
    "value_or_claim": "Energyrequest = Energybatch B",
    "verbatim_excerpt": "Diffusion models. We begin with the relatively more straightforward case of diffusion models, which are used for text-to-image, text-to-video, and image-to-video generation. Diffusion models are typically batched as a whole, meaning that the energy consumption of a single request is:\nEnergyrequest = Energybatch B (1)\nwhere the batch consists of B image or video generation requests.",
    "target_entity": "Diffusion models",
    "metric_and_role": "energy consumption of a single request",
    "qualifiers_and_boundaries": "where the batch consists of B image or video generation requests",
    "timeframe": "unstated"
  },
  {
    "source_id": "ebert2024",
    "value_or_claim": "However, to calculate the overall energy consumption for inferences, the total number of inferences would need to be available as well.",
    "verbatim_excerpt": "However, to calculate the overall\nenergy consumption for inferences, the total number of inferences\nwould need to be available as well.",
    "target_entity": "inferences",
    "metric_and_role": "overall energy consumption for inferences",
    "qualifiers_and_boundaries": "total number of inferences would need to be available as well",
    "timeframe": "unstated"
  },
  {
    "source_id": "luccioni2024",
    "value_or_claim": "mean consumption is 2.9kWh",
    "verbatim_excerpt": "to the most energy-intensive one, image generation, whose mean consumption is 2.9kWh.",
    "target_entity": "image generation",
    "metric_and_role": "mean consumption",
    "qualifiers_and_boundaries": "per 1,000 inferences",
    "timeframe": "unstated"
  }
]
```

### q183 — V2-F Reduce

#### explanation

```
The context states that image generation has a mean consumption of 2.9 kWh per 1,000 inferences, and Table 2 reports a mean of 2.907 kWh per 1,000 queries. The answer_unit is kWh, meaning the numeric value is expressed in kilowatt-hours without including the unit name in answer_value.
```

#### answer

```
The average energy consumption for 1,000 image generation inferences is 2.9 kWh.
```

#### answer_value

```
2.9
```

#### citations

```
['luccioni2024']
```

### q052 — recovered Map cards

```json
[
  {
    "source_id": "luccioni2024",
    "value_or_claim": "multimodal tasks such as image captioning and image generation are on the highest end of the spectrum (0.06-2.9 kWh for 1,000 inferences).",
    "verbatim_excerpt": "multimodal tasks such as image captioning and image generation are on the highest end of the spectrum (0.06-2.9 kWh for 1,000 inferences).",
    "target_entity": "multimodal tasks such as image captioning and image generation",
    "metric_and_role": "0.06-2.9 kWh for 1,000 inferences",
    "qualifiers_and_boundaries": "on the highest end of the spectrum",
    "timeframe": "unstated"
  },
  {
    "source_id": "luccioni2024",
    "value_or_claim": "image generation, whose mean consumption is 2.9kWh.",
    "verbatim_excerpt": "We can also observe that there is a large variation in the amount of energy used, from the least energy-intensive task, text classification, with mean consumption of 0.002 KwH per 1,000 inferences, to the most energy-intensive one, image generation, whose mean consumption is 2.9kWh.",
    "target_entity": "image generation",
    "metric_and_role": "mean consumption",
    "qualifiers_and_boundaries": "most energy-intensive one",
    "timeframe": "unstated"
  },
  {
    "source_id": "luccioni2024",
    "value_or_claim": "image generation 2.907 3.31",
    "verbatim_excerpt": "image generation 2.907 3.31",
    "target_entity": "image generation",
    "metric_and_role": "mean std",
    "qualifiers_and_boundaries": "per 1,000 queries",
    "timeframe": "unstated"
  },
  {
    "source_id": "luccioni2024",
    "value_or_claim": "Mean and standard deviation of energy per 1,000 queries for the ten tasks examined in our analysis.",
    "verbatim_excerpt": "Mean and standard deviation of energy per 1,000 queries for the ten tasks examined in our analysis.",
    "target_entity": "ten tasks examined in our analysis",
    "metric_and_role": "Mean and standard deviation of energy per 1,000 queries",
    "qualifiers_and_boundaries": "unstated",
    "timeframe": "unstated"
  },
  {
    "source_id": "luccioni2025c",
    "value_or_claim": "Stable Diffusion XL Base Stability AI 1,639.85 Image Generation",
    "verbatim_excerpt": "Stable Diffusion XL Base Stability AI 1,639.85 Image Generation",
    "target_entity": "Stable Diffusion XL Base",
    "metric_and_role": "GPU Energy for 1k Queries (Wh)",
    "qualifiers_and_boundaries": "Image Generation",
    "timeframe": "unstated"
  },
  {
    "source_id": "luccioni2025c",
    "value_or_claim": "Mitsua Diffusion One Mitsua 186.81 Image Generation",
    "verbatim_excerpt": "Mitsua Diffusion One Mitsua 186.81 Image Generation",
    "target_entity": "Mitsua Diffusion One",
    "metric_and_role": "GPU Energy for 1k Queries (Wh)",
    "qualifiers_and_boundaries": "Image Generation",
    "timeframe": "unstated"
  },
  {
    "source_id": "luccioni2025c",
    "value_or_claim": "Command-R Plus Cohere 3,426.38 Text Generation",
    "verbatim_excerpt": "Command-R Plus Cohere 3,426.38 Text Generation",
    "target_entity": "Command-R Plus",
    "metric_and_role": "GPU Energy for 1k Queries (Wh)",
    "qualifiers_and_boundaries": "Text Generation",
    "timeframe": "unstated"
  },
  {
    "source_id": "iea2025",
    "value_or_claim": "Image generation takes  around \n1.7 Wh per task.",
    "verbatim_excerpt": "Image generation takes  around \n1.7 Wh per task.",
    "target_entity": "Image generation",
    "metric_and_role": "Wh per task",
    "qualifiers_and_boundaries": "around",
    "timeframe": "unstated"
  },
  {
    "source_id": "chen2025grid",
    "value_or_claim": "Reference [65] compares inference energy consumption across\na wide range of tasks and shows that image generation is\namong the most energy-intensive, whereas simpler tasks, such\nas text classification, consume significantly less electricity.",
    "verbatim_excerpt": "Reference [65] compares inference energy consumption across\na wide range of tasks and shows that image generation is\namong the most energy-intensive, whereas simpler tasks, such\nas text classification, consume significantly less electricity.",
    "target_entity": "image generation",
    "metric_and_role": "inference energy consumption across a wide range of tasks",
    "qualifiers_and_boundaries": "among the most energy-intensive",
    "timeframe": "unstated"
  },
  {
    "source_id": "iea2025",
    "value_or_claim": "Image generation = SD-XL 1.0-base model.",
    "verbatim_excerpt": "Image generation = SD-XL 1.0-base model.",
    "target_entity": "Image generation",
    "metric_and_role": "unstated",
    "qualifiers_and_boundaries": "SD-XL 1.0-base model",
    "timeframe": "unstated"
  },
  {
    "source_id": "mlperfpower2024",
    "value_or_claim": "Stable Diffusion [73] computes 673× more MACs and con-\nsumes 1082× more energy for a single image generation",
    "verbatim_excerpt": "Stable Diffusion [73] computes 673× more MACs and con-\nsumes 1082× more energy for a single image generation",
    "target_entity": "Stable Diffusion",
    "metric_and_role": "energy",
    "qualifiers_and_boundaries": "for a single image generation",
    "timeframe": "unstated"
  },
  {
    "source_id": "mlperfpower2024",
    "value_or_claim": "Energy consumption and total MAC operations per\ninference for each MLPerf Inference and MLPerf Tiny bench-\nmarks.",
    "verbatim_excerpt": "Energy consumption and total MAC operations per\ninference for each MLPerf Inference and MLPerf Tiny bench-\nmarks.",
    "target_entity": "each MLPerf Inference and MLPerf Tiny bench-\nmarks",
    "metric_and_role": "Energy consumption and total MAC operations per\ninference",
    "qualifiers_and_boundaries": "for each MLPerf Inference and MLPerf Tiny bench-\nmarks",
    "timeframe": "unstated"
  },
  {
    "source_id": "rubei2025",
    "value_or_claim": "we focus on the value of gpu energy\nwhich calculates the energy consumed during in the inference,\nexpressed in kWh.",
    "verbatim_excerpt": "we focus on the value of gpu energy\nwhich calculates the energy consumed during in the inference,\nexpressed in kWh.",
    "target_entity": "gpu energy",
    "metric_and_role": "energy consumed during in the inference,\nexpressed in kWh",
    "qualifiers_and_boundaries": "during in the inference",
    "timeframe": "unstated"
  },
  {
    "source_id": "rubei2025",
    "value_or_claim": "To reduce biases related to unprecise mon-\nitoring, we repeated the tests 5 times, calculating eventually\nthe average.",
    "verbatim_excerpt": "To reduce biases related to unprecise mon-\nitoring, we repeated the tests 5 times, calculating eventually\nthe average.",
    "target_entity": "tests",
    "metric_and_role": "average",
    "qualifiers_and_boundaries": "To reduce biases related to unprecise mon-\nitoring",
    "timeframe": "unstated"
  },
  {
    "source_id": "zhang2026",
    "value_or_claim": "We compute total energy over\nthe full 50-inference run (multi-second duration) and report\nper-inference averages.",
    "verbatim_excerpt": "We compute total energy over\nthe full 50-inference run (multi-second duration) and report\nper-inference averages.",
    "target_entity": "total energy",
    "metric_and_role": "per-inference averages",
    "qualifiers_and_boundaries": "over\nthe full 50-inference run (multi-second duration)",
    "timeframe": "full 50-inference run (multi-second duration)"
  },
  {
    "source_id": "fu2024",
    "value_or_claim": "Each infer-\nence was executed 5 times, and the average energy consumption was recorded as the ground truth.",
    "verbatim_excerpt": "Each infer-\nence was executed 5 times, and the average energy consumption was recorded as the ground truth.",
    "target_entity": "average energy consumption",
    "metric_and_role": "average energy consumption",
    "qualifiers_and_boundaries": "Each infer-\nence was executed 5 times",
    "timeframe": "unstated"
  },
  {
    "source_id": "rubei2025",
    "value_or_claim": "code generation or text\nsummarization might require different energy resources.",
    "verbatim_excerpt": "code generation or text\nsummarization might require different energy resources.",
    "target_entity": "code generation or text\nsummarization",
    "metric_and_role": "energy resources",
    "qualifiers_and_boundaries": "without any customization",
    "timeframe": "unstated"
  },
  {
    "source_id": "johnson2026",
    "value_or_claim": "They also established that image generation tasks consume dramatically more energy than\ntext-based tasks, with Stable Diffusion XL consuming nearly one smartphone charge worth of energy per generation.",
    "verbatim_excerpt": "They also established that image generation tasks consume dramatically more energy than\ntext-based tasks, with Stable Diffusion XL consuming nearly one smartphone charge worth of energy per generation.",
    "target_entity": "image generation tasks",
    "metric_and_role": "energy per generation",
    "qualifiers_and_boundaries": "dramatically more energy than text-based tasks; nearly one smartphone charge worth",
    "timeframe": "unstated"
  },
  {
    "source_id": "ebert2024",
    "value_or_claim": "However, to calculate the overall\nenergy consumption for inferences, the total number of inferences\nwould need to be available as well.",
    "verbatim_excerpt": "However, to calculate the overall\nenergy consumption for inferences, the total number of inferences\nwould need to be available as well.",
    "target_entity": "overall energy consumption for inferences",
    "metric_and_role": "energy consumption for inferences",
    "qualifiers_and_boundaries": "total number of inferences would need to be available as well",
    "timeframe": "unstated"
  },
  {
    "source_id": "husom2024",
    "value_or_claim": "Our raw data consists of power usage\nover time, which we aggregate to calculate the energy con-\nsumption for each inference process as outlined in Section 3.",
    "verbatim_excerpt": "Our raw data consists of power usage\nover time, which we aggregate to calculate the energy con-\nsumption for each inference process as outlined in Section 3.",
    "target_entity": "each inference process",
    "metric_and_role": "energy consumption",
    "qualifiers_and_boundaries": "raw data consists of power usage over time",
    "timeframe": "unstated"
  },
  {
    "source_id": "luccioni2024",
    "value_or_claim": "mean consumption is 2.9kWh",
    "verbatim_excerpt": "from the least energy-intensive\ntask, text classification, with mean consumption of 0.002 KwH per 1,000 inferences, to the most energy-intensive one,\nimage generation, whose mean consumption is 2.9kWh.",
    "target_entity": "image generation",
    "metric_and_role": "mean consumption",
    "qualifiers_and_boundaries": "most energy-intensive one",
    "timeframe": "unstated"
  }
]
```

### q052 — V2-F Reduce

#### explanation

```
The context states that image generation is the most energy-intensive task and has a mean consumption of 2.9 kWh per 1,000 inferences, matching the top of the reported 0.06–2.9 kWh range. The answer_unit is kWh, so the numeric value is expressed in kWh without including the unit name.
```

#### answer

```
The average energy consumption at the top of the range, reached by image generation, is 2.9 kWh per 1,000 inferences.
```

#### answer_value

```
2.9
```

#### citations

```
['luccioni2024']
```

## 3. Answer-Locked Citation module

`experiments/m1_scope_and_citation_v1/citation_lock.py`

```python
"""Citation-only, fail-closed host lock. No built-in semantic verifier or gold access.

Verifier is trusted host code, not a model-provided status. With no verifier all
edits are unresolved and the original response is returned. The verifier must
judge the full available occurrences for removal, not merely a retrieved packet.
"""
from copy import deepcopy
import hashlib,json,re
from repro.stage15.stage15_runner import parse_native_answer, ModelResponseError
from repro.post_oracle.evidence_prioritization_segmented import _segments, _TAG
from repro.stage17.submit_pipeline import validate_and_ground_citations


def _digest(text):return hashlib.sha256(text.encode('utf-8')).hexdigest()

def build_packet(request, raw_response, question, unit):
    """Preserve all visible evidence; no gold/answer-based filtering.

    Source occurrences are bounded by the next visible source tag or the end of
    the user message. Presence or literal matching is not semantic support.
    """
    msg=request['messages'][1]['content']
    if not isinstance(msg,str) or 'Context:' not in msg or 'JSON Answer:' not in msg:raise ValueError('invalid context')
    original=json.loads(raw_response)
    if not isinstance(original,dict) or not {'answer_value','answer','explanation','ref_id'} <= set(original):raise ValueError('invalid output')
    parsed=parse_native_answer(raw_response,question,unit,deterministic_v2=True)
    a,b,c=_segments(msg); actual_question=msg.split('Question: ',1)[1].split('\n\nContext:',1)[0].strip()
    actual_unit=json.loads(msg.split('Additional info (JSON): ',1)[1].split('\n',1)[0])['answer_unit']
    if actual_question!=question or actual_unit!=unit:raise ValueError('question or unit binding mismatch')
    occ=[]
    for lo,hi in ((a,b),(b,c)):
        region=msg[lo:hi];matches=list(_TAG.finditer(region))
        for i,m in enumerate(matches):
            end=matches[i+1].start() if i+1<len(matches) else len(region)
            text=region[m.start():end];occ.append({'source_id':m.group(1),'occurrence':len(occ)+1,'text':text,'sha256':_digest(text)})
    if msg.count('[ref_id=')!=len(occ):raise ValueError('unrecognized source tags')
    if not occ:raise ValueError('no visible sources')
    return {'question':question,'answer':original['answer'],'answer_value':original['answer_value'],
            'unit':unit,'explanation':original['explanation'],'original_ref_id':deepcopy(original['ref_id']),
            'abstention':parsed['answer_value']=='is_blank','occurrences':occ,
            'context_sha256':_digest(msg),'note':'full evidence is candidate-neutral; lexical match is not entailment'}

def apply_citation_proposal(request,raw_response,question,unit,proposal,verifier=None,metadata_index=None):
    """Return (JSON response, receipt); any invalid or unverified edit fails closed.

    `verifier` is an explicitly trusted host-supplied function. Its verdict must
    be SUPPORTED for ADD, UNSUPPORTED for REMOVE. Model-proposed verdicts are
    never accepted in the proposal. This module ships with no such verifier.
    """
    receipt={'changed':False,'status':'unchanged','operations':[]}
    try:
        packet=build_packet(request,raw_response,question,unit); original=json.loads(raw_response)
        if not isinstance(proposal,dict) or set(proposal)!={'operations'} or not isinstance(proposal['operations'],list):raise ValueError('invalid proposal shape')
        refs=original['ref_id'];
        if packet['abstention']:
            if proposal['operations']:raise ValueError('abstention locked')
            return raw_response,receipt
        if not isinstance(refs,list) or any(not isinstance(r,str) for r in refs) or len(set(refs))!=len(refs):raise ValueError('citation representation unsupported')
        refs=list(refs); byid={x['occurrence']:x for x in packet['occurrences']};seen=set()
        for op in proposal['operations']:
            if not isinstance(op,dict) or op.get('operation') not in {'KEEP','ADD','REMOVE'}:raise ValueError('unknown operation')
            typ=op['operation']; expected={'operation','source_id'} if typ=='KEEP' else {'operation','source_id','claim','evidence','justification'}
            if set(op)!=expected:raise ValueError('unexpected fields')
            src=op['source_id']
            if not isinstance(src,str) or src not in {x['source_id'] for x in packet['occurrences']} or src in seen:raise ValueError('unknown or repeated source')
            seen.add(src)
            if typ=='KEEP':
                if src not in refs:raise ValueError('cannot keep absent citation')
                receipt['operations'].append({'operation':typ,'source_id':src});continue
            ev=op['evidence']; claim=op['claim'];just=op['justification']
            if not isinstance(claim,str) or not claim.strip() or not isinstance(just,str) or not just.strip():raise ValueError('claim or justification missing')
            if claim not in str(original['answer']) and claim not in str(original['explanation']):raise ValueError('claim not in locked response')
            if not isinstance(ev,dict) or set(ev)!={'occurrence','quote'} or type(ev['occurrence']) is not int or not isinstance(ev['quote'],str) or not ev['quote'].strip():raise ValueError('invalid evidence')
            item=byid.get(ev['occurrence'])
            if item is None or item['source_id']!=src or ev['quote'] not in item['text']:raise ValueError('unauthenticated evidence')
            if typ=='ADD' and src in refs or typ=='REMOVE' and src not in refs:raise ValueError('invalid citation edit')
            if not isinstance(metadata_index,dict) or src not in metadata_index:raise ValueError('unverified source metadata')
            # Context, locked claim and full occurrences are supplied to trusted
            # verifier; a quote alone never establishes support or non-support.
            verdict=verifier(typ,src,claim,packet,ev) if verifier else 'UNRESOLVED'
            if verdict!=('SUPPORTED' if typ=='ADD' else 'UNSUPPORTED'):raise ValueError('unverified semantic attribution')
            refs.remove(src) if typ=='REMOVE' else refs.append(src)
            receipt['operations'].append({'operation':typ,'source_id':src,'verdict':verdict})
        if not refs:raise ValueError('nonblank answer cannot lose all citations')
        if proposal['operations'] and (not isinstance(metadata_index,dict) or any(r not in metadata_index or r not in {o['source_id'] for o in packet['occurrences']} for r in refs)):
            raise ValueError('final citation not visible or absent from metadata')
        updated=deepcopy(original);updated['ref_id']=refs
        if {k:v for k,v in updated.items() if k!='ref_id'}!={k:v for k,v in original.items() if k!='ref_id'}:raise ValueError('answer lock violation')
        result=json.dumps(updated,ensure_ascii=False);old=parse_native_answer(raw_response,question,unit,deterministic_v2=True);new=parse_native_answer(result,question,unit,deterministic_v2=True)
        if {k:v for k,v in old.items() if k not in {'ref_id','ref_url','supporting_materials'}}!={k:v for k,v in new.items() if k not in {'ref_id','ref_url','supporting_materials'}}:raise ValueError('parsed lock violation')
        if proposal['operations']:
            _, grounding=validate_and_ground_citations(new,visible_refs={o['source_id'] for o in packet['occurrences']},metadata_index=metadata_index)
            if grounding.get('dropped_unknown') or grounding.get('dropped_out_of_context') or grounding.get('kept')!=refs:raise ValueError('final citation grounding failed')
        if refs==original['ref_id']:return raw_response,receipt
        receipt.update(changed=True,status='applied');return result,receipt
    except Exception as e:
        return raw_response,{'changed':False,'status':'rejected','reason':str(e),'operations':[]}
```
