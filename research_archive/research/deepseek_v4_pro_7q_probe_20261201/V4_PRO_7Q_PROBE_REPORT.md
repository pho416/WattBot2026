# DeepSeek V4 Pro seven-question probe

**Verdict: STOP_DEEPSEEK_FAMILY.** Pro returned 10 on q029, missed q009’s expected range, and returned 2.9 rather than 2.907 on the q183 guard. It preserved q252 and q061. The 1% gate would also treat q183’s 2.9 as agreeing with Flash’s 2.907, despite the official-score regression. This is a seven-question single-sample observation, not a general model ranking.

## Phase 1 and live preflight

All **5/5** isolated policy and harness tests passed after the input-sizing update. Historical 1% tolerance replay reproduced **0 wins / 59 ties / 0 losses**. `119.5` and `119.3` cluster; `[117,129]` remains separate; complete-link blocks chaining. At 1% the 2.9/2.907 pair is `STOP_AGREED`; at 0.1% it is `ESCALATE_PRO_MAJORITY`. The host Layer 2 trigger requires a nonblank answer and at least two distinct grounded citation IDs. No Layer 2 or extra Flash calls were made.

Live read-only preflight verified `deepseek/deepseek-v4-pro-0813` via `wafer/us` (Wafer), status 0, context 1,048,576, maximum completion 943,718, with temperature, reasoning/reasoning_effort and max_tokens advertised. Pricing per million: input **$0.111**, cached input **$0.097**, output **$4.44**, no per-request fee. For 65,536 input and 8,192 output the reservation is **$0.043646976**. The seven-call estimate at 1,024 output tokens and uncached input was **$0.055920246**.

The 65,536 input ceiling was checked using the local M1 tokenizer plus 2,048 framing tokens, not enforced by the provider as an input-token limit; actual provider usage was checked after each settlement. This preflight estimate is not a formal model-independent token bound.

## Comparison

Cells show **answer value / citations / citation F1 / official score**. Flash is the saved v2 single sample; E5 is the saved historical selected response. Different runs are not matched-budget evidence.

| QID | Pro v2 | Flash v2 | Historical E5 | Δ vs E5 | Output tokens | Cost | Finish |
|---|---|---|---|---:|---:|---:|---|
| q029 | `10` / `['talukder2026', 'amazon2023']` / 0.500 / 0.150 | `10` / `['talukder2026', 'amazon2023']` / 0.500 / 0.150 | `10` / `['talukder2026', 'amazon2023']` / 0.500 / 0.150 | +0.000 | 1384 | $0.010816284 | stop |
| q052 | `2.907` / `['luccioni2024']` / 1.000 / 0.250 | `2.907` / `['luccioni2024']` / 1.000 / 0.250 | `2.907` / `['luccioni2024']` / 1.000 / 0.250 | +0.000 | 906 | $0.007643016 | stop |
| q009 | `123.5` / `['chen2025grid', 'shehabi2024']` / 0.000 / 0.050 | `119.5` / `['chen2025grid', 'jegham2025']` / 0.500 / 0.900 | `[117,129]` / `['chen2025grid', 'wpf2026']` / 0.000 / 0.050 | +0.000 | 2891 | $0.015767994 | stop |
| q252 | `4` / `['gao2025', 'morrison2025']` / 0.667 / 0.933 | `4` / `['gao2025']` / 1.000 / 1.000 | `4` / `['gao2025', 'morrison2025']` / 0.667 / 0.933 | +0.000 | 2012 | $0.012002208 | stop |
| q183 | `2.9` / `['luccioni2024']` / 1.000 / 0.250 | `2.907` / `['luccioni2024']` / 1.000 / 1.000 | `2.907` / `['luccioni2024']` / 1.000 / 1.000 | -0.750 | 1368 | $0.008989335 | stop |
| q061 | `is_blank` / `is_blank` / 1.000 / 1.000 | `is_blank` / `is_blank` / 1.000 / 1.000 | `is_blank` / `is_blank` / 1.000 / 1.000 | +0.000 | 1521 | $0.010972461 | stop |
| q176 | `potential for public oversight and market responses` / `['ebert2024']` / 1.000 / 0.250 | `public oversight and market responses` / `['ebert2024']` / 1.000 / 0.250 | `transparency and accountability` / `['ebert2024']` / 1.000 / 1.000 | -0.750 | 249 | $0.003837159 | stop |

## Verbatim Pro explanations

### q029

```
The context reports U.S. electricity generation consumes 1.8 L/kWh off-site (excluding hydroelectricity), while Amazon reports an AWS data center WUE of 0.18 L/kWh on-site. Dividing 1.8 by 0.18 gives 10, so the off-site electricity water consumption is 10 times the on-site data center use. Since the requested unit is a multiplier, the answer is expressed as the unitless ratio 10.
```

### q052

```
The Luccioni et al. table reports mean energy per 1,000 queries for ten tasks, and image generation has the highest mean at 2.907 kWh. Since the requested answer_unit is kWh and the source already reports kWh per 1,000 inferences, no unit conversion is needed.
```

### q009

```
The context states training GPT-3 consumed 1.29 GWh (1,290,000 kWh). It also indicates 70 billion kWh is comparable to about 6.7 million average U.S. households, giving roughly 10,448 kWh per household-year. Dividing 1,290,000 kWh by 10,448 kWh/household-year yields about 123.5 household-years.
```

### q252

```
The context includes an industry expert estimate that a GPU's lifetime is 4 years, and an internal study also assumes a 4-year GPU lifespan. Since the requested unit is years and the estimates are already in years, no conversion is needed.
```

### q183

```
The Luccioni et al. context directly reports the mean energy consumption for image generation as 2.9 kWh per 1,000 inferences (Table 2 gives 2.907 kWh). Since the requested answer_unit is kWh and the source already reports the value in kWh per 1,000 inferences, no unit conversion is needed.
```

### q176

```
The ebert2024 passage states that the limited availability of energy-reporting data 'significantly reduces transparency and accountability, thereby weakening the potential for public oversight and market responses.' Since the answer_unit is 'is_blank', no unit conversion applies.
```

## Offline Pro + Flash gate

| QID | Pro answer | Flash answer | Decision |
|---|---|---|---|
| q029 | `10` | `10` | STOP_AGREED |
| q052 | `2.907` | `2.907` | STOP_AGREED |
| q009 | `123.5` | `119.5` | ESCALATE_PRO_MAJORITY |
| q252 | `4` | `4` | STOP_AGREED |
| q183 | `2.9` | `2.907` | STOP_AGREED |
| q061 | `is_blank` | `is_blank` | STOP_AGREED |
| q176 | `potential for public oversight and market responses` | `public oversight and market responses` | ESCALATE_PRO_MAJORITY |

Observed **5 STOP_AGREED / 2 ESCALATE_PRO_MAJORITY**. This is offline pairwise comparison only. At q052 both models selected 2.907; at q183 tolerance merges 2.9 with Flash’s 2.907, potentially masking a precision-sensitive distinction. No escalations were dispatched.

## Cost and scaling

Actual probe spend **$0.070028457**; cumulative committed **$0.641726817**; remaining under $0.750 **$0.108273183**. All seven calls settled; no uncertain reservations remain. q057 was counted once. Each call checked committed + $0.043646976 ≤ $0.750 before dispatch.
Illustrative full-59 gate cost: **$1.012000 incremental**. This assumes one Pro plus one Flash call on all 59; both additional Pro calls on the observed 2/7 divergence fraction; mean observed Pro completion **1475.86** tokens and matching saved Flash completion **510.00** tokens per call; 1,850,585/59 local M1 input tokens per call; live Pro rates and previously recorded Flash input $0.036/million, output $0.50/million; no cache discount. This is a scenario, not a statistically reliable prediction or a verified 59-question route/price quote. Early consensus could reduce escalation calls, and alternative tokenization, output lengths, caching or price changes could alter cost.

Full raw outputs, usage, requests, parsed results, and settled costs are in `EXECUTION_LEDGER.json`; the parameter and pricing evidence is in `LIVE_PREFLIGHT.json`.
