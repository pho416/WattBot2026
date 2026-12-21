# M1-Scope v2: seven-call stability and regression check

**Verdict: PARTIAL_SIGNAL_HOLD.** q009 produced two scorer-correct estimates in three samples, but all three answer values differ, so Exact Adaptive E5 has no third exact vote and would request samples 4–5. q176 also repeated an answer regression against E5; q293 recovered. No follow-up calls were dispatched.

Completed **7/7** calls; status `completed`. Each call was sequential and passed the $0.041844736 reservation guard. Frozen prompt diff, manifest, user context, generation settings and parser hashes passed preflight. This is an exploratory sample, not a matched E5 experiment.

## q009: three-sample exact E5 audit

| Sample | Answer value | Citations | Official score | Scorer-correct |
|---:|---|---|---:|---|
| 1 | `119.5` | `['chen2025grid', 'jegham2025']` | 0.900 | True |
| 2 | `119.3` | `['jegham2025']` | 0.933 | True |
| 3 | `[117,129]` | `['chen2025grid', 'wpf2026']` | 0.050 | False |

Unchanged E5 A0 counts **exact answer strings**, stops when a value reaches three votes, and uses the earliest response with that value; at five without a three-vote value it falls back to sample 1.
At three, there is **no exact three-vote consensus**, so E5 would request samples 4–5; no final selection is yet determined. Two answers are scorer-correct, but `119.5` and `119.3` are different exact votes. If no value reaches three votes by five, E5 falls back to sample 1.

All three explanations are shown because their answers differ:

**Sample 1**

```
The context states GPT-3 training consumed 1.29 GWh (1,290 MWh) of electricity. It also gives a U.S. household benchmark of 377,685 MWh for 35,000 households annually, or about 10.79 MWh per household-year; dividing 1,290 MWh by 10.79 MWh/household-year yields about 119.5 household-years.
```

**Sample 2**

```
The context reports GPT-3 training electricity use as 1,287 MWh. It also gives 35,000 U.S. residential households using 377,685 MWh annually, so one household-year is about 10.791 MWh; dividing 1,287 MWh by this yields about 119.3 household-years.
```

**Sample 3**

```
The context states GPT-3 training consumed 1.29 GWh of electricity, and another snippet gives average single-family home use as 10,000–11,000 kWh per year. Dividing 1.29 GWh by that annual household range yields about 117–129 household-years, where a household-year is one average U.S. household’s annual electricity consumption.
```

Freshness: separate paid responses have distinct provider IDs: `['gen-1796066878-DYmZ9cLLCncc6o8NzWR6', 'gen-1796067474-vCTGea16uZox83vAbqUT', 'gen-1796067487-3hfx8xHtjwPTMikEgF2z']`. New response usage reports **26,240 cached prompt tokens** each: this is input-prefix caching, not proof of cached complete responses. Identical temperature-zero requests and distinct IDs do not establish statistical independence of outputs.

## Per-call comparison

| QID | Sample | Answer value | Citations | Citation F1 | Official score | Δ vs E5 | Δ vs v1 | Finish |
|---|---:|---|---|---:|---:|---:|---:|---|
| q009 | 2 | `119.3` | `['jegham2025']` | 0.667 | 0.933 | +0.883 | +0.033 | stop |
| q009 | 3 | `[117,129]` | `['chen2025grid', 'wpf2026']` | 0.000 | 0.050 | +0.000 | -0.850 | stop |
| q176 | 1 | `public oversight and market responses` | `['ebert2024']` | 1.000 | 0.250 | -0.750 | +0.000 | stop |
| q293 | 1 | `real income effect` | `['luccioni2025a']` | 1.000 | 1.000 | +0.000 | +0.750 | stop |
| q086 | 1 | `0` | `['guidiburden2024', 'gao2025']` | 0.000 | 0.800 | +0.000 | +0.000 | stop |
| q138 | 1 | `electricity generation` | `['li2025b', 'morrison2025', 'guidi2026']` | 0.333 | 0.867 | +0.000 | +0.000 | stop |
| q190 | 1 | `CodeCarbon` | `['zschache2025', 'morrison2025']` | 0.500 | 0.900 | +0.000 | +0.000 | stop |

### Verbatim explanations when answer or citations differ from E5

**q009 sample 2**

```
The context reports GPT-3 training electricity use as 1,287 MWh. It also gives 35,000 U.S. residential households using 377,685 MWh annually, so one household-year is about 10.791 MWh; dividing 1,287 MWh by this yields about 119.3 household-years.
```

**q009 sample 3**

```
The context states GPT-3 training consumed 1.29 GWh of electricity, and another snippet gives average single-family home use as 10,000–11,000 kWh per year. Dividing 1.29 GWh by that annual household range yields about 117–129 household-years, where a household-year is one average U.S. household’s annual electricity consumption.
```

**q176 sample 1**

```
The context states that limited availability of energy-reporting data reduces transparency and accountability, thereby weakening the potential for public oversight and market responses. The answer_unit is "is_blank", so no measurement unit applies and the answer is a categorical phrase.
```

**q293 sample 1**

```
The context states that this kind of rebound effect is also known as a real income effect because the reduced price of one product leaves consumers with more income to spend on other products and services. The answer_unit is "is_blank", so no measurement unit applies; the answer is the categorical economic term itself.
```

**q086 sample 1**

```
The context reports data center power capacities ranging from 0.04 to 325 MW with a mean of 13.75 MW and median of 4.5 MW, indicating wide variation rather than roughly comparable power use. The answer_unit is "is_blank", so no measurement unit applies and the answer is categorical.
```

**q138 sample 1**

```
The context states that closed-loop cooling can have zero on-site evaporative water use, but its remaining water footprint is associated with off-site water consumed for electricity generation/power production. Because answer_unit is "is_blank", no measurement unit applies; the answer is a unitless noun phrase.
```

**q190 sample 1**

```
The context directly states that the CodeCarbon package measured energy consumption and runtime during the inference phase, and another passage says CodeCarbon tracking was used to measure cumulative energy consumption in inference experiments. The answer_unit is "is_blank", so no measurement unit applies; the answer is a categorical software package name.
```

## Regression and citation rollup

- **q176:** No. v2 returned `public oversight and market responses` (0.250), whereas E5 returned `transparency and accountability` (1.000). The explanation mentions the expected phrase, but the answer field selects the consequence instead.
- **q293:** Yes. v2 returned `real income effect` (1.000), restoring E5’s answer; v1 returned `income effect` (0.250).

Across 7/7 available citation-loss questions (q025, q150, q171, q252, q086, q138, q190), macro citation precision/recall/F1 was **0.3905/0.6905/0.4864** for historical E5 versus **0.5476/0.6190/0.5714** for v2 single samples. Citation metrics do not establish semantic support.

q171 still cites `glc2025` in the v2 sample. In the prior Screen B replay, the unmodified Layer 2 removed `glc2025` from the **Baseline E5** q171 response while preserving `agl2025`; the actual v2 response was not passed through Layer 2, so its behavior on that response is unverified. q150 also lost gold `patterson2021`, and q086/q138/q190 retained the same multi-citation sets as E5.

The descriptive score sum across Screen A’s ten single samples plus the five newly sampled non-q009 questions is **+0.219048 vs historical E5**, counting q009 once as Screen A sample 1. It is not an E5-voted result and samples have different chronology. The exact-vote q009 outcome remains unresolved.

## Cost

This pass settled **$0.008545204** across 7 completed calls; starting committed **$0.563153156**, cumulative committed **$0.571698360**, remaining below $0.615 **$0.043301640**. No uncertain reservations remain. q057 is included once.

| Order | QID | Sample | Cost | Committed after |
|---:|---|---:|---:|---:|
| 1 | q009 | 2 | $0.001036756 | $0.564189912 |
| 2 | q009 | 3 | $0.000793756 | $0.564983668 |
| 3 | q176 | 1 | $0.001073516 | $0.566057184 |
| 4 | q293 | 1 | $0.001205712 | $0.567262896 |
| 5 | q086 | 1 | $0.001060732 | $0.568323628 |
| 6 | q138 | 1 | $0.001304572 | $0.569628200 |
| 7 | q190 | 1 | $0.00207016 | $0.571698360 |

Raw responses, usage, provider IDs, parsed results and settlement records are in `EXECUTION_LEDGER.json`.
