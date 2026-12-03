# Lean M1-Scope screen: Original A and three Original-C probes

**Selected competition path: PATH C — pivot to investigation of an answer-locked citation pass.** M1-Scope on A did not recover q029 or q052, and had scorer-visible answer regressions on q004, q176 and q293. The Original-C probe recovered q029, but still abstained on q252 and retained Wu on q025, so it did not meet the three-part combo criterion. Do not promote the prompt or combo from this single-sample screen. An API-backed citation verifier would require separate authorization and validation; an enforced answer lock can preserve answer fields, but cannot guarantee citation quality, overall score, or parser success.

## Frozen scope and execution

Stage 0's predeclared 22-question cohort did **not** include q009, contrary to the initial screen instruction. The user explicitly resolved the conflict by authorizing q009 as a 23rd A question and increasing the physical-call maximum to **26**, while retaining all original 22 and the $0.550 cap. Nine priority A calls ran first, then C probes q029/q252/q025, then the other 14 A calls in sorted order. This was predeclared in [SCREEN_MANIFEST.json](SCREEN_MANIFEST.json) before call 1. All requested questions are within the authenticated 59 exposed questions. q150 was only evaluated on original A; its C fail-closed status is unchanged.

Scope prompt code and outputs match their frozen implementation hashes. Original CP, original C, the official scorer, frozen E5 and parser source identities were checked against historical manifests; each scoped request changes only the opt-in system instruction and retains its chosen A or C context, evidence multiset, fixed regions, provider/generation configuration and output contract. Original C bodies for the three probes were separately authenticated. These are exploratory single samples compared with historical E5 or historical S1/S2, **not matched E5 comparisons or independent generalization evidence**. No historical failed gate is waived.

All **26/26** calls returned unique provider IDs, `stop`, and strictly parseable schema; there were **zero malformed outputs**, zero retries and no E5 continuation. All three `is_blank` responses were well-formed: A q061/q112 were genuine-NA controls, and C q252 is a benchmark false abstention. That label is a benchmark result: the source's exact 2024 population scope was previously found uncertain, so an abstention is not automatically scientifically invalid. There were no A false abstentions.

## A single-sample results against historical baseline E5

Equal-question averages are descriptive; the comparison uses one new response against historical adaptive E5, so differences combine prompt, sampling and aggregation. Groups overlap where a question has multiple roles. The original 22-question cohort and the explicitly expanded 23-question cohort are reported separately.

| Stratum | n | Scope A official / accuracy / citation P / R / F1 | Historical E5 official / accuracy / citation P / R / F1 | Scope vs E5 key results |
|---|---:|---|---|---|
| Original frozen 22 | 22 | .7962 / .7727 / .8333 / .8333 / .8333 | .8900 / .9091 / .7606 / .8561 / .7911 | 0 incorrect→correct, 3 correct→incorrect; citation F1 up/down/tie 3/1/18 |
| Expanded A cohort | 23 | .8007 / .7826 / .8188 / .8188 / .8188 | .8535 / .8696 / .7275 / .8188 / .7567 | 1 incorrect→correct, 3 correct→incorrect; F1 4/1/18 |
| Answer targets q029/q052/q009 | 3 | .4333 / .3333 / .6667 / .6667 / .6667 | .1500 / 0 / .5000 / .5000 / .5000 | q009 scorer recovery; q029 and q052 unchanged and scorer-rejected |
| Eight citation-loss questions | 8 | .9208 / 1 / .6042 / .6042 / .6042 | .8976 / 1 / .4042 / .6667 / .4881 | Citation F1 up/down/tie **3/1/4**; net citation **+.185714 question-points**, no answer change in correctness |
| Six mandatory guards | 6 | .8750 / .8333 / 1 / 1 / 1 | .9778 / 1 / .8333 / 1 / .8889 | q004 scorer regression; q025/q252 citation F1 improved |
| Remaining controls, excluding targets/citation/guards | 8 | .8125 / .7500 / 1 / 1 / 1 | 1 / 1 / 1 / 1 / 1 | q176 and q293 scorer regressions |

The eight-question +.185714 is a sum of official citation components for these selected development questions, not percentage points or a validated 59-question improvement. Baseline candidate explanations and source validity remain relevant when interpreting benchmark reference changes. On the 17 questions with saved historical S1 A single-sample results, new scope A versus historical S1 A averages were official **.7363/.7667**, accuracy **.7059/.7647**, and citation F1 **.7843/.7157**. Those samples were collected at different times and are not fresh matched pairs. The other six A questions do not have that saved S1 pair.

## Core mechanism checks

| Q | New A result and mechanism | C probe where authorized |
|---|---|---|
| q029 | `10`, Talukder + Amazon, **.15**, scorer-rejected. Explanation uses 1.8/0.18; it does not cite or state the Li 3.1 figure. It does not show that M1 explicitly reviewed and rejected Li. | `17.22`, Li + Amazon, **1.0**, scorer-accepted; consistent with the original-C historical recovery, but one new sample. |
| q052 / q183 | Both `2.907`, Luccioni. q052 **.25** (scorer-rejected), q183 **1.0**. The range-endpoint instruction did not distinguish them here. The source contains both rounded prose and table figures; do not infer universal precision equivalence. | Not probed. |
| q252 | `4`, Gao only, **1.0**; valid answer and citation F1 1 versus historical E5 F1 .667. | `is_blank`, no citations, **.05**; benchmark false abstention persists. Explanation mentions several differently scoped estimates and lack of a clearly supported 2024-specific value; ordering is an association, not proven cause. |
| q025 | `30`, Luccioni only, **1.0**, F1 1. | `30`, Luccioni + Wu, **.9333**, F1 .667: Wu citation persists. Wu's capacity statistic differs from the requested PPA share; the source is not thereby scientifically false. |
| q009 | `119.5`, Chen + Jegham, **.90**, scorer-accepted; explanation divides 1.29 GWh by Jegham's residential household denominator. The question does not specify a unique benchmark, so other source-grounded household scopes are not automatically scientifically invalid. | Not probed. |
| q004 | `40.1`, Luccioni, **.25**, scorer-rejected versus historical E5 `40`. Explanation derives approximately 40.1 from the reported operands; this is a precision/serialization regression, not necessarily arithmetic falsehood. | Not probed. |
| q061 / q112 | Both well-formed `is_blank`, **1.0** each; genuine NA preserved in these samples. | Not probed. |
| q176 / q293 | q176's extended supported causal-chain phrasing and q293's `income effect` each score **.25** versus E5 **1.0**. These are benchmark exact-form regressions; scorer rejection does not independently prove the underlying concepts scientifically false. | Not probed. |

## Citation-only eight: exact changes vs baseline E5

| Q | Added / removed reference IDs | F1 E5 → scope A | Interpretation |
|---|---|---:|---|
| q025 | removed `wu2021b` | .667 → 1 | Gold FP pruning; distinct capacity vs PPA measurement. |
| q086 | none | 0 → 0 | No recovered FN; support of the answer remains unresolved. |
| q138 | none | .333 → .333 | No recovered missing gold source. |
| q150 | removed `chen2025grid`, `li2025b`, `patterson2021` | .571 → .500 | Pruned two non-gold IDs but also lost gold Patterson; Hybridcluster can support an operand, and gold matching is not itself entailment. |
| q156 | none | .500 → .500 | Missing gold Strubell is bibliography-only in the frozen context; no assumed supporting citation. |
| q171 | removed `glc2025` | .667 → 1 | Gold FP pruning; prior source audit distinguishes reporting trigger from registration capacity. |
| q190 | none | .500 → .500 | Gold Luccioni tag absent; Morrison may corroborate, so not automatically unsupported. |
| q252 | removed `morrison2025` | .667 → 1 | Gold FP pruning. The new A explanation states only Gao's claim, whereas the historical E5 explanation also stated Morrison's separate assumption; this is not proof that a locked-explanation citation pass could safely remove it. |

No FN gold citation was recovered in these eight. Full chronological raw responses, frozen-parser outputs, official metrics, baseline E5 and available S1/S2 reference records are in [SCREEN_RESULTS.json](SCREEN_RESULTS.json) and [CSV](SCREEN_RESULTS.csv). Citation transition labels use gold only for offline scoring, not runtime decisions.

## Cost and decision limits

Starting committed **$0.431103080**, including q057 once; 26 calls settled **$0.038177432**, final committed **$0.469280512**, below the **$0.550** cap. The unchanged **$0.041844736** reservation was checked before every call, then released against actual cost before the next. All 26 provider response IDs are unique. [EXECUTION_LEDGER.json](EXECUTION_LEDGER.json) records every reservation, response, status, cost and cumulative settlement; zero uncertain calls.

The original 22 cohort shows three answer-level scorer regressions and no answer recovery; the added q009 makes the expanded cohort's answer transitions 1 improvement / 3 regressions. Citation improvements do not offset these regressions in the single-sample score comparison. This is enough to choose PATH C under the requested decision rule, not to prove that every possible scope prompt fails. Keep Frozen CP + Exact Adaptive E5 as canonical; original C and M1-Scope remain unpromoted research artifacts. No API citation verifier was invoked and no follow-up calls are authorized or started.
