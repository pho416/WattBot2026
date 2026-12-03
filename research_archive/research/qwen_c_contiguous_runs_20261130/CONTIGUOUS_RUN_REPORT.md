# Contiguous source-run reranking of original score-aware C

**Decision: REJECT this fixed run-preserving operator.** It keeps the q025 Luccioni and Wu runs intact, but that request is exactly the previously tested binary B, which retained the extra Wu citation. On q009 the numerator and denominator are in different original runs and remain 36 blocks apart; numerator placement also moves back from C position 3 to 5. On q029, the Li table moves from C position 16 to 32 as long promoted source runs carry other occurrences forward. These are actual offline placements and one exact replay, not proof of general causal effects or of downstream performance on novel bodies.

The [operator was frozen](FROZEN_RUN_RULE.md) before examining outputs: original CP is partitioned into maximal contiguous main-region runs with exactly the same authenticated serialized `ref_id`; each run's priority is the best original continuous-C position of a member. Sort runs by that priority and preserve original order inside each run. Noncontiguous occurrences from one source are not merged. Source-tag adjacency is an observed serialization property, **not** authenticated retrieval-run membership, semantic dependence or proof that a carried occurrence is unrelated. The original C policy supplied no protected main positions or additional authenticated multi-block groups in these contexts. The implementation fails closed if such protected main slots are supplied or a known atomic group crosses run boundaries; no constraint may be bought off by priority.

## Run inventory

The full [run results](RUN_RESULTS.json) list every exact boundary, source ID, occurrence count, blockwise proxy-token length, original run order, resulting run order, occurrence position and carried-forward occurrence. Counts below use only main evidence; lengths elsewhere in this report use regex word/punctuation tokens summed blockwise, **not** the provider tokenizer.

| Q | Blocks / runs | Run-size distribution: size × count | Max size of a run moved forward vs A | Original adjacent occurrence pairs preserved A / C / C-RUN |
|---|---:|---|---:|---:|
| q009 | 82 / 45 | 1×17, 2×24, 3×1, 4×2, 6×1 | 2 | 81 / 56 / 62 |
| q025 | 68 / 29 | 1×15, 2×10, 5×2, 8×1, 15×1 | 2 | 67 / 62 / 64 |
| q052 | 87 / 46 | 1×21, 2×18, 3×2, 4×3, 6×2 | 3 | 86 / 60 / 66 |
| q176 | 68 / 28 | 1×12, 2×9, 3×2, 4×2, 6×1, 8×1, 10×1 | 8 | 67 / 52 / 56 |
| q029, control | 100 / 56 | 1×27, 2×22, 3×2, 4×3, 5×1, 6×1 | 6 | 99 / 50 / 63 |
| q004, control | 65 / 34 | 1×14, 2×15, 3×1, 4×3, 6×1 | 6 | 64 / 45 / 47 |
| q150, control | 81 / 45 | 1×20, 2×20, 3×3, 4×1, 8×1 | unavailable | original C fails closed |

q009's Jegham denominator is in run **28–29**, 2 occurrences / 558 proxy tokens; Jiang run **30–31**, 2 / 825, separates it from the Jegham training-numerator run **32–33**, 2 / 708. Therefore they cannot form one original contiguous source run. q025's Luccioni **1–2**, 2 / 1,135, and Wu **15–16**, 2 / 1,196, are separate runs. q029's Li table is a single-block run **99–99**, 4,873 proxy tokens; AWS is a separate run **3–4**, 2 / 1,117. q052's long support 6 belongs to Luccioni run **5–7**, 3 / 817, while short support 10 is a separate single-block run; q004's Strubell operand 39 belongs to run **38–39**, 2 / 918. q176's decisive source material in the protected post-instruction region remains byte-identical.

## Placement evaluation

Positions are original CP A / score-aware C / C-RUN. Distances are absolute ordinal separations or differences between block start positions with the additive regex token proxy. Scientific significance of any same-source adjacency has not been assumed.

| Q | A / C / C-RUN placement | Finding |
|---|---|---|
| q009 | Jegham numerator 32: **32/3/5**; denominator 29: **29/39/41**; block separation **3/36/36**; token-start separation **1,359/11,180/9,730**. Competing WPF 43: **43/49/49**; topical Li 49: **49/6/10**. | The operator does not reduce block separation and weakens numerator prominence. It does not reproduce the separately tested C-plus-denominator positions 3/4. Two occurrences moved forward relative to A even though C had not moved them forward: IEA 35 →18 and Anthony 39 →14. |
| q025 | Luccioni 1/2: **1/1/1**, **2/3/2**; Wu 15/16: **15/2/3**, **16/4/4**. | Both source runs remain intact and Wu no longer interleaves between the two Luccioni blocks, but this body is exactly historical B. The previously observed additional Wu citation persists in its exact replay. |
| q052 | Short support 10: **10/1/1**; long support 6: **6/2/3**; related 11.49 statistic 24: **24/3/5**. | Both supports remain top three but are separated by original occurrence 5, carried with the long support's three-block run. The competing statistic also stays early. |
| q176 | Ebert 4/5/6: **4/6/7**, **5/3/8**, **6/4/9**; protected supplemental region unchanged. | The four-block Ebert run remains intact but its leading pieces precede the occurrences C had ranked 3 and 4. A separate eight-block IEA run is moved forward; 14 occurrences move forward versus A despite not being forward in C. Downstream effects unmeasured. |
| q029, control | Li table 99: **99/16/32**; AWS 4: **4/2/4** and 3: **3/3/3**; Li definitions 61: **61/12/28**; Han 53: **53/9/19**. Li–AWS long separation **95/14/28 blocks**. | The table still moves substantially forward versus A, but back 16 positions versus C. A six-block Talukder run 9–14 rises as a unit because occurrence 13 was fourth in C: occurrences 9–12 and 14 move ahead even though C placed them later than A. Source identity alone does not establish whether each carried block is useful or harmful. C itself has no matched q029 downstream output. |
| q004, control | Direct Luccioni 1 **1/1/1**; Strubell operand 39 **39/42/42**; topical Luccioni 31 **31/4/7**. | Operand is not worsened relative to C, but remains below original position. Historical q004 regression remains unwaived. |
| q150, control | Original C fails strict output reparse. | **Fail closed:** no new admissible C-RUN body is asserted, and no parser relaxation is made. |

## Exact historical replay and integrity

Six requests pass strict reparsing, source-tag syntax, exact block bytes and occurrence multiplicity, fixed separator slots, unchanged instructions and protected supplemental bytes, and identical generation/provider configuration. Original C and all Qwen bindings were authenticated using existing cached artifacts; no scoring was recomputed. Cross-block semantic dependency closure remains unverified, and source-run adjacency does not certify it. The [request archive](C_RUN_REQUESTS.jsonl.gz) and [run results](RUN_RESULTS.json) give canonical and wire hashes for each request.

A scan of **71 compressed historical request archives** recomputed **302 relevant complete-request canonical hashes**; matching wire bytes were also verified. Uncompressed hash-reference search was performed as well. q025 C-RUN exactly matches the earlier **binary B** request and its three completed factorial ledger records, including generation configuration. The same chronological answers are **30, 30, 30**, each citing `luccioni2025a` and `wu2021b`, each official **.933333** and citation F1 **.666667**. The unchanged E5 stops at 3 and selects the first identical answer/citation set. This is the same set of observations, not three new samples; original A cited only Luccioni and scored 1.0. The added Wu reference is a benchmark mismatch and concerns capacity rather than the directly requested PPA share, not a finding that Wu's source is scientifically false.

No exact match was found in the searched archives for q009, q052, q176, q029 or q004. Their C-RUN downstream native and E5 utility is **UNMEASURED**. Matching a C-RUN request to a similar historical order would not be valid replay.

Three focused tests passed for maximal contiguous partition and C-priority ordering, fail-closed protected/atomic conflicts, and saved-request hashes, strict parsing and intact run order. No paid calls or new inference were made. Committed expenditure remains **USD 0.345948620**, including q057 once. Frozen CP, original C, Exact Adaptive E5, q004's unwaived regression, q150's fail-closed status and all previous failed gates remain unchanged. No new experiment is initiated.
