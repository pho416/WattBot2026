# Quantity-aware locality on original score-aware C

**Decision: HOLD — quantitative relationships cannot be identified reliably with the existing capabilities used by this frozen rule.** The rule found no qualifying groups in any of the six structurally valid contexts, so every C-QL request is byte-identical to C. It neither reproduces the q009 C-plus-denominator adjacency nor the successful q029 targeted promotion. This is a failure to demonstrate a useful new locality mechanism, not proof that all deterministic quantity methods must fail. No 59-question paid evaluation is proposed.

The [rule](FROZEN_RULE.md) was frozen before inspecting these arrangements. It conservatively requires an exact repeated, question-related line containing an explicit quantitative relationship and at least two recognized dimensions, occurring in exactly two unambiguous blocks. The earliest C occurrence anchors the pair. Identical units, generic percentages, common source identity, or numeric equality alone never create a group; different units are not automatically unrelated. Numeric strings and scope wording are retained. This identifies repeated explicit statements, not complementary measurements expressed in different statements; no claim is made that duplicate statements are both useful to promote. The cases motivating the rule were already exposed, so the rule is not independently discovered.

The existing operand extractor supplies a lexical number/unit regex and existing unit canonicalizer; its labels do not verify operand roles or scope compatibility. Line-boundary matching and exact matching are intentionally restrictive. No new semantic model, metadata framework, question-specific exception, score, grouping threshold, or downstream outcome entered the rule. It is not suitable for production.

## Actual groups and signatures

There are **zero groups** and zero blocks containing a qualifying statement under the frozen predicate in each of q009, q025, q052, q176, q029 and q004. This is not evidence that those contexts have no quantitative relationships; the predicate fails to identify the needed cross-passage ones. q150 has no admissible original C transformation and is fail-closed before grouping. The full lexical matches for the annotated diagnostic blocks are in [target signatures](TARGET_SIGNATURES.json); they are individual token matches, not verified measurements or groups. Representative matches and unresolved relationships:

- **q009:** occurrence 32 contains `1,287 megawatt-hours` (energy); occurrence 29 contains `35,000 U.S. residential households` and `377,685 MWh` (household count and energy), among other values. The model-visible Jegham denominator occurs in a GPT-4o inference comparison; using it to convert a GPT-3 training numerator is a derived relationship across different statements. The frozen exact-statement rule cannot verify that pairing, so it makes no move. It also does not equate the WPF single-family range or Shehabi's average-household benchmark with this denominator.
- **q029:** AWS occurrences 3/4 contain `0.18 liters of water per kilowatt-hour` and `0.19 L/kWh` (water-per-energy); Li occurrence 61 has `3.1 L/kWh` and other values. The table at occurrence 99 yields no number-unit matches under the existing regex because its values and units are serialized separately. A shared dimension does not establish that on-site WUE and broader EWIF have the same scope. No related pair qualifies; Li/AWS grouping remains unresolved.
- **q025:** Luccioni occurrence 1 and Wu occurrences 15/16 contain `30%`, but percent is unknown for the rule's two-dimension requirement and the full statements concern PPA share versus renewable capacity. No group is formed, even though the same number appears.
- **q052:** the source prose includes `2.9 kWh` and the competing passage `11.49 kWh`; common energy units do not establish equivalence or complementary roles. The extractor alone cannot establish which statistic or precision is requested.
- **q004:** the necessary Strubell block's lexical matches include percentages and `27 years`, but the needed comparison operands and scope are not reliably bound by the rule. **q176:** its main Ebert passages do not yield a qualifying pair, while the decisive protected supplemental passage is untouched.

## Request and placement results

Positions are A / original continuous C / C-QL. Token-start distances are the prior regex word/punctuation blockwise proxy, not native model tokens. The original factorial cohort is q009, q025, q052 and q176; q029, q004 and q150 are separate historical controls.

| Question | Selected occurrence positions and result |
|---|---|
| q009 | Jegham training numerator 32 **32/3/3**, household denominator 29 **29/39/39**; separation **3/36/36 blocks**, **1,359/11,180/11,180** proxy-token starts. WPF competitor 43 remains **43/49/49**. C-QL does not reproduce the tested C-plus-denominator positions 3/4. |
| q025 | Luccioni 1/2 at **1/1/1**, **2/3/3**; Wu 15/16 at **15/2/2**, **16/4/4**. No additional interleaving is introduced, but C's observed citation regression is not corrected. |
| q052 | Support 10/6 at **10/1/1**, **6/2/2**; related 11.49 passage 24 at **24/3/3**. C's support and competing-statistic placement both remain. |
| q176 | Main Ebert 4/5/6 at **4/6/6**, **5/3/3**, **6/4/4**; decisive protected supplemental evidence is byte-identical. |
| q029 | Li table 99 at **99/16/16**; AWS long 4 at **4/2/2**, short 3 at **3/3/3**; Li definitions 61 at **61/12/12**; competing Han 53 at **53/9/9**. Existing targeted L and LW promoted Li to 1; they are distinct requests with different placements. C-QL does not reproduce them or establish new Li/AWS grouping. |
| q004 | Direct Luccioni 1 **1/1/1**, Strubell operand 39 **39/42/42**, topical 31 **31/4/4**. No correction; historical regression remains unwaived. |
| q150 | Original C output fails strict parsing, so **C-QL is unavailable and fail-closed**. No parser relaxation or fabricated C permutation. |

All six emitted bodies are exact no-ops relative to authenticated C and pass strict output reparsing, evidence bytes and occurrence multiplicity, source syntax, fixed separator slots, instructions, supplemental regions, and generation/provider configuration. The [request archive](C_QL_REQUESTS.jsonl.gz) and [offline results](OFFLINE_RESULTS.json) include the complete canonical and wire hashes for every request, all positions and structural checks. No additional authenticated multi-block groups existed in frozen C; the absence of a known violation does not establish unrestricted cross-block semantic dependency closure.

## Exact response replay

Because all four factorial C-QL bodies are byte-identical to their own C bodies, including configuration and canonical/wire hashes, the original C responses and complete chronological E5 streams are the **same observations**, not new samples or independent demonstrations of improvement:

| Q | Original C and identical C-QL first-three native official / accuracy | Completed E5 official | Reuse status |
|---|---|---:|---|
| q009 | .333333 / 1 of 3 | .05 | Exact C responses; k=4, [117,129] wins exact consensus |
| q025 | .933333 / 3 of 3 | .933333 | Exact C responses; k=3, extra Wu citation persists |
| q052 | 1 / 3 of 3 | 1 | Exact C responses; k=3 |
| q176 | .75 / 2 of 3 | 1 | Exact C responses; k=4 |

The original factorial response details and citations are in [factorial results](../qwen_three_arm_staged_20261129/OFFLINE_EVALUATION_RESULTS.json). q029/q004 C-QL is also exact C, but no matched downstream original-C outcomes for those specific request bodies are established in the existing audit; utility there remains unmeasured. No successful targeted q029 or q009 C-plus response is reused for a different body.

Three focused tests passed: an explicit two-occurrence relationship groups at the earliest C anchor; percentage/scope differences and three-way ambiguity do not group; and the six no-op request hashes and q150 fail-closed status are intact. An exact-repeat synthetic example shows the grouping implementation is operational, but does not establish real-world selection quality.

Since this rule produces no new intervention, the conditional 59-question matched-evaluation preparation is not triggered: such a study would merely resample C where it remains a no-op, without testing improved locality. No paid calls or new model inference occurred. Committed expenditure remains **USD 0.345948620**, including q057 once. Frozen CP, C, E5, q004's unwaived regression, q150's fail-closed status, and all failed gates remain unchanged.
