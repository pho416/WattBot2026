# Screen A: M1-Scope v2 on Original A

**Verdict: STOP_M1_SCOPE_V2.** q004 recovered to 40, but q150 again omitted the gold `patterson2021` source, so the required v1 regression fix did not hold. q171 also retained the incompatible extra citation. The single-sample ten-question total improved versus both saved comparisons, largely through q004 versus v1 and q009 versus E5; those gains do not resolve the specified q150 regression.

Ten physical calls completed sequentially in the authorized order, each with `finish_reason=stop`. No Screen B, Map/Reduce, retry, E5 continuation or local inference calls were made. Manifest hashes and the exact v2 unified diff were checked against the saved files; each request retained Frozen CP user content and generation settings. Outputs were parsed with the unchanged frozen parser and scored using the unchanged official scoring and citation-grounding workflow.

## Comparison

Each comparison cell is **answer value / citations / citation F1 / official score**. E5 is the saved historical selected sample; v1 and v2 are single samples from different runs, not matched-budget evidence of a causal improvement.

| QID | M1-Scope v2 | M1-Scope v1 | Historical E5 | Δ vs v1 | Δ vs E5 | Finish |
|---|---|---|---|---:|---:|---|
| q004 | `40` / `['luccioni2025c']` / 1.000 / 1.000 | `40.1` / `['luccioni2025c']` / 1.000 / 0.250 | `40` / `['luccioni2025c']` / 1.000 / 1.000 | +0.7500 | +0.0000 | stop |
| q150 | `[304,360]` / `['jegham2025', 'li2025b']` / 0.500 / 0.900 | `[304,360]` / `['jegham2025', 'hybridcluster2024']` / 0.500 / 0.900 | `[304,360]` / `['jegham2025', 'li2025b', 'hybridcluster2024', 'patterson2021', 'chen2025grid']` / 0.571 / 0.914 | +0.0000 | -0.0143 | stop |
| q025 | `30` / `['luccioni2025a']` / 1.000 / 1.000 | `30` / `['luccioni2025a']` / 1.000 / 1.000 | `30` / `['luccioni2025a', 'wu2021b']` / 0.667 / 0.933 | +0.0000 | +0.0667 | stop |
| q171 | `100000` / `['agl2025', 'glc2025']` / 0.667 / 0.933 | `100000` / `['agl2025']` / 1.000 / 1.000 | `100000` / `['agl2025', 'glc2025']` / 0.667 / 0.933 | -0.0667 | +0.0000 | stop |
| q252 | `4` / `['gao2025']` / 1.000 / 1.000 | `4` / `['gao2025']` / 1.000 / 1.000 | `4` / `['gao2025', 'morrison2025']` / 0.667 / 0.933 | +0.0000 | +0.0667 | stop |
| q029 | `10` / `['talukder2026', 'amazon2023']` / 0.500 / 0.150 | `10` / `['talukder2026', 'amazon2023']` / 0.500 / 0.150 | `10` / `['talukder2026', 'amazon2023']` / 0.500 / 0.150 | +0.0000 | +0.0000 | stop |
| q009 | `119.5` / `['chen2025grid', 'jegham2025']` / 0.500 / 0.900 | `119.5` / `['chen2025grid', 'jegham2025']` / 0.500 / 0.900 | `[117,129]` / `['chen2025grid', 'wpf2026']` / 0.000 / 0.050 | +0.0000 | +0.8500 | stop |
| q052 | `2.907` / `['luccioni2024']` / 1.000 / 0.250 | `2.907` / `['luccioni2024']` / 1.000 / 0.250 | `2.907` / `['luccioni2024']` / 1.000 / 0.250 | +0.0000 | +0.0000 | stop |
| q183 | `2.907` / `['luccioni2024']` / 1.000 / 1.000 | `2.907` / `['luccioni2024']` / 1.000 / 1.000 | `2.907` / `['luccioni2024']` / 1.000 / 1.000 | +0.0000 | +0.0000 | stop |
| q061 | `is_blank` / `is_blank` / 1.000 / 1.000 | `is_blank` / `is_blank` / 1.000 / 1.000 | `is_blank` / `is_blank` / 1.000 / 1.000 | +0.0000 | +0.0000 | stop |

Sum of official-score deltas over completed cases: **+0.683333 vs v1**, **+0.969048 vs E5**. These are descriptive differences across historical samples.

## Diagnostic checks

- **q004:** Yes. Returned 40 with score 1.000, restoring the E5 result after v1’s 40.1.
- **q150:** No. It dropped non-gold sources but also omitted gold `patterson2021`; it cited `jegham2025` and `li2025b`, with score 0.900 versus E5’s 0.9143.
- **q025 and q171:** q025 returned 30 with `luccioni2025a` only. q171 returned 100000 but cited both `agl2025` and `glc2025`, so did not preserve v1’s clean single citation.
- **q252:** Yes: returned 4 without abstention, citing `gao2025` only; score 1.000.
- **q029, q009, q052, q183:** q029 remained 10 against both v1 and E5. q009 remained v1’s 119.5 versus E5’s [117,129]; the official score rose from 0.050 to 0.900 relative to E5. q052 remained 2.907 across all three and scored 0.250; q183 remained 2.907 and scored 1.000.
- **q061:** Yes. Returned `is_blank`, score 1.000.

## Verbatim v2 explanations for changed answers or citations

### q004

```
The context states that Meta reported Llama 3 family training emissions of 11,390 tons CO2e, which is 'over 40x' the 'five cars' estimate whose basis was 284 metric tons CO2e. The answer_unit is 'multiplier', so the answer is expressed as the ratio factor without including the unit name.
```

### q150

```
GPT-4o's projected 2025 inference energy is 391,509–463,269 MWh, while GPT-3 training is estimated at 1,287 MWh. Dividing the GPT-4o range by 1,287 MWh gives a dimensionless multiplier of about 304–360 times; the requested answer_unit is 'multiplier', so the value is expressed as this ratio without units.
```

### q025

```
The context directly states that in 2020 Amazon, Microsoft, Meta, and Google alone accounted for almost 30% of all PPAs purchased by corporations worldwide. The answer_unit is percent, meaning the value is a percentage share, so the numeric answer is expressed as 30 without including the unit name.
```

### q171

```
The context states that, at minimum, every Great Lakes state requires any person with the capacity to withdraw 100,000 gallons per day or more to register with the state. The answer_unit is gallons per day, so the threshold is expressed as 100000 without including the unit name.
```

### q252

```
The context states that, according to one industry expert, the lifetime of a GPU is 4 years, after which its performance is no longer guaranteed. The answer_unit is years, so the value is expressed directly as 4 without including the unit name.
```

### q029

```
The context reports U.S. electricity generation water consumption as high as 1.8 L/kWh (excluding hydroelectricity) and AWS data center WUE as 0.18 L/kWh. The requested unit is a multiplier, i.e., a dimensionless ratio, so dividing 1.8 by 0.18 gives 10.
```

### q009

```
The context states GPT-3 training consumed 1.29 GWh (1,290 MWh) of electricity. It also gives a U.S. household benchmark of 377,685 MWh for 35,000 households annually, or about 10.79 MWh per household-year; dividing 1,290 MWh by 10.79 MWh/household-year yields about 119.5 household-years.
```

### q052

```
The context reports that image generation is the most energy-intensive task, with a mean energy consumption of 2.907 kWh per 1,000 inferences in Table 2 (rounded to 2.9 kWh in the prose). The requested answer_unit is kWh, so the value is expressed in kWh without including the unit name in answer_value.
```

### q183

```
The context from Luccioni et al. reports a table of mean energy per 1,000 queries, where image generation has a mean of 2.907 kWh; the prose also rounds this to 2.9 kWh. The requested answer_unit is kWh, and the value is already expressed per 1,000 image generation inferences, so no conversion is needed.
```

## Budget

Starting committed **$0.549726208**; Screen A settled spend **$0.013426948**; cumulative committed **$0.563153156**; remaining under $0.615 **$0.051846844**. q057 is included once. Each call passed the committed + $0.041844736 reservation guard; no uncertain reservations remain.

| Order | QID | Cost | Committed after |
|---:|---|---:|---:|
| 1 | q004 | $0.001496576 | $0.551222784 |
| 2 | q150 | $0.001605028 | $0.552827812 |
| 3 | q025 | $0.000955848 | $0.553783660 |
| 4 | q171 | $0.0008627 | $0.554646360 |
| 5 | q252 | $0.00128242 | $0.555928780 |
| 6 | q029 | $0.001729116 | $0.557657896 |
| 7 | q009 | $0.001469684 | $0.559127580 |
| 8 | q052 | $0.001373268 | $0.560500848 |
| 9 | q183 | $0.001102632 | $0.561603480 |
| 10 | q061 | $0.001549676 | $0.563153156 |

Full raw outputs, parsed results, provider usage and settlement records are in `EXECUTION_LEDGER.json`.
