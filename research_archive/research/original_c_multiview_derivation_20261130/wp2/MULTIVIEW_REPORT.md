# Historical multi-view E5 replay

**Decision: INCONCLUSIVE DUE TO LIMITED OR INCOMPLETE STREAMS.** On the four completely comparable factorial cases, the predeclared A1, C1, A2, C2, C3 maximum schedule reproduces the original A-E5 aggregate score (.762500), ahead of original C-E5 (.745833), but still selects the scorer-rejected household range on q009. The benefit versus C comes entirely from q025 selecting the first A candidate's citations. The exposed sample contains no NA or q004 original-C guard. This is retrospective replay of previously collected observations, not independent prospective validation.

The [schedule](FROZEN_SCHEDULE.json) was fixed before replay; source request hashes, saved outputs and original factorial E5 results were authenticated. Original A and original C request configurations are identical except evidence arrangement. All historical candidate IDs are distinct; chronological order within each arm is preserved. Existing original E5 checks exact answer strings and stops as soon as an answer has three votes; the representative is the first consumed response with the winning answer and retains its own citation set. At five without consensus it chooses the first response. No aggregate condition or gold score influences voting. No incomplete cases exist among these four, but q004 and NA checks remain **UNMEASURED**, not passed.

## Per-question mixed consumed prefixes

Citation labels: L=`luccioni2025a`, W=`wu2021b`, Chen=`chen2025grid`, Jegham=`jegham2025`, WPF=`wpf2026`, Ebert=`ebert2024`, LC=`luccioni2024`. Gold-assisted oracle is the best intact candidate within the prefix, not a deployable selector. Full response IDs, per-candidate scorer metrics, decisions and source hashes are in [replay results](MIXED_E5_RESULTS.json).

| Q | Consumed chronological candidates `arm: answer [citations]` | Vote counts; selected intact response; official / citation P / R / F1 | Prefix oracle; selection loss | A-E5 / C-E5 official; calls used A / C / AC |
|---|---|---|---|---|
| q009 | A1: `[117,129]` [Chen,WPF]; C1: `119.5` [Chen,Jegham]; A2: `[117,129]` [Chen,WPF]; C2: `[117,129]` [Chen,WPF] | range 3, 119.5 1; A1 range; **.05 / 0 / 0 / 0**; scorer-rejected | .90; .85 | .05 / .05; 4 / 4 / 4 |
| q176 | A1: `transparency and accountability` [Ebert]; C1 same [Ebert]; A2: `transparency and accountability; public oversight and market responses` [Ebert]; C2: short phrase [Ebert] | short 3, extended 1; A1; **1 / 1 / 1 / 1**, scorer-accepted | 1; 0 | 1 / 1; 5 / 4 / 4 |
| q052 | A1: `2.9` [LC]; C1 same [LC]; A2 same [LC] | 2.9 3; A1; **1 / 1 / 1 / 1**, scorer-accepted | 1; 0 | 1 / 1; 3 / 3 / 3 |
| q025 | A1: `30` [L]; C1: `30` [L,W]; A2: `30` [L] | 30 3; A1; **1 / 1 / 1 / 1**, scorer-accepted | 1; 0 | 1 / .933333; 3 / 3 / 3 |

C's q009 C1 yields an accepted candidate unavailable in original A's actually consumed prefix, but the two A range answers and C2 range form three exact votes; the first A range is selected. WPF's single-family household benchmark is a defensible narrower source-grounded interpretation despite benchmark rejection; the question does not uniquely establish a household benchmark. q176's extended form also expresses concepts in a source-supported causal chain, so scorer rejection is not a scientific invalidity finding. q025's answer consensus hides citation differences. The first response has Luccioni alone and is selected by the **unchanged** earliest-representative rule, not by citation selection; if the schedule or outputs differed, this outcome would not be guaranteed.

## Comparable aggregate

| Complete-case mean or total | A-E5 | C-E5 | Mixed AC-E5 |
|---|---:|---:|---:|
| Official | .762500 | .745833 | .762500 |
| Answer accuracy | .750000 | .750000 | .750000 |
| Citation P / R / F1 | .750 / .750 / .750 | .625 / .750 / .667 | .750 / .750 / .750 |
| Answerability; false abstentions | 1; 0 | 1; 0 | 1; 0 |
| Consumed-prefix oracle | .762500 | .958333 | .975000 |
| Mean selection loss | 0 | .212500 | .212500 |
| Total consumed responses | 15 | 14 | 14 |

The mixed oracle is higher because it combines q009's C candidate with q025's A citation set; the q009 selection loss remains .85. The mixed selected scores tie A on all four questions and beat C only on q025 by .066667. On q176 mixed requires one fewer response than A (4 vs 5). A/C/AC consumption totals reflect counterfactual prefix decisions, not actual experimental acquisition cost: all 45 original factorial responses were physically collected, and future context diversification may require Qwen scoring and context preparation as well as paid M1 responses. Zero new paid expenditure or model inference occurred during this replay.

**Limits:** cohort consists of four repeatedly exposed development questions; samples were generated in an earlier experiment rather than under the mixed schedule. q004 and NA guard streams were not authenticated and cannot be marked passed. The four comparable results do not establish distributional gains, generalization, regression protection, or independence of the samples. Existing q004 unwaived regression, q150 fail-closed status, frozen CP and exact E5 remain in force. Two focused tests passed for stopping/fallback, first representative and q025 actual prefix. No new candidate-selection rule or production modification was made.
