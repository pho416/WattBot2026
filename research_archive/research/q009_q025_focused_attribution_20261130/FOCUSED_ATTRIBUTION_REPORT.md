# Focused q009 and q025 attribution

**Finding:** q009 B and L were different effective requests. B moved a separately reported GPT-3 training-energy occurrence to the front; L was byte-identical to original CP. LW instead moved a household-denominator occurrence forward. B produced two scorer-accepted 119.3 answers, while two LW responses selected a competing single-family-home benchmark. The saved evidence cannot distinguish a placement effect from generation variation or the choice among plausible household measurement scopes. q025's latest four arms were all byte-identical to original CP and reused its first two answers **with the extra Wu citation**: they preserved answer correctness, not perfect citation F1.

All figures below are offline descriptions of existing artifacts. [FOCUSED_ATTRIBUTION.json](FOCUSED_ATTRIBUTION.json) contains the exact request and wire hashes, each moved q009 occurrence, full promoted-block text, proxy-token positions, and saved chronological response explanations. No new request, inference, threshold or E5 continuation was created.

## q009: exact bodies and evidence positions

The question asks for GPT-3 training electricity in U.S. household-years. No single promoted passage directly states the requested quotient. Blocks 1 and 32 provide training-energy operands; block 29 provides a residential-household annual denominator. They are all visible in every compared context. A source passage is not an entailment probability, and the question does not name a unique household benchmark.

| Arm | Complete effective-request SHA-256 | Promoted original occurrences | Saved chronological responses |
|---|---|---|---|
| B, prior whole-block | `402f47db4c88381865300fe751f46a6787412cd7be0f372fa3ccd465090d88a8` | 1, 32 | 123; 119.3; 119.3 — three fresh broad-evaluation responses |
| L / LD | `d60bf18837f6a9adcefc72e7952ed79c138ffbff07ae5e677b6dba0802c60b48` | 1, already first | [117,129]; 123 — the first two original-CP historical observations, shared by L and LD |
| LW / LDW | `00f0880590e3a393e724d4e27e5baba7a4ff3d037402d3d7124098968c17a02d` | 1, 29 | [117,129]; [117,129] — two new targeted-diagnostic responses, shared by LW and LDW |

The original A body is exactly L/LD. The historical A stream contains five chronological values: **[117,129], 123, 123.5, 123, [117,129]**. They are prior observations, not five newly matched L calls. B's three responses are one earlier interleaved broad stream; LW's two came later. These sample counts and acquisition times limit causal comparisons.

| Occurrence, source and meaning | Original / L position | B position | LW position | Scope or interpretation |
|---|---:|---:|---:|---|
| 1, `chen2025grid`: GPT-3 training 1.29 GWh | 1 | 1 | 1 | Direct training numerator; already at the front in all arms |
| 32, `jegham2025`: GPT-3 training 1,287 MWh | 32 | **2**, actively promoted | 32 | Same training-energy role, reported more precisely; B promotes it, L and LW do not |
| 29, `jegham2025`: 377,685 MWh/year for 35,000 residential households | 29 | 30, indirectly displaced | **2**, actively promoted | Annual residential denominator, embedded in a GPT-4o inference comparison; its use for GPT-3 is a derived cross-context conversion |
| 26, `shehabi2024`: ~70 billion kWh comparable to ~6.7 million households | 26 | 27 | 27 | Approximate 2014 average-household benchmark, a competing denominator |
| 43, `wpf2026`: 10,000–11,000 kWh/year | 43 | 43 | 43 | Single-family-home benchmark, a narrower competing population |
| 33, `jegham2025`: longer training passage | 33 | 33 | 33 | Context for the 1,287 MWh report; not actively promoted |

Block 1's full text states that GPT-3 training consumed an estimated 1.29 GWh. Block 32's full text states that GPT-3 training consumed an estimated 1,287 MWh and also reports its emissions and cooling water. Block 29's full, longer source text and every displaced occurrence are preserved in the JSON. B explicitly promotes blocks 1 and 32; block 1 was already first, while 32 moves 32→2 and original blocks 2–31 shift back one position. L promotes only already-first block 1 and displaces **zero** occurrences. LW promotes 1 and 29, moving 29→2 and shifting original blocks 2–28 back one; it does not delete or demote the competing sources.

Relative start-position distances use the prior blockwise regex-token proxy, not native M1 tokens or an attention metric. For Chen numerator 1 versus household denominator 29, L/B/LW distances are **8,899 / 8,970 / 30** proxy tokens. For Jegham numerator 32 versus denominator 29, they are **1,359 / 8,940 / 10,228**. Thus LW makes Chen's numerator and the Jegham denominator adjacent, while B makes the Jegham numerator prominent but leaves its same-paper denominator much farther away. This is evidence of different organization, not proof that proximity caused an answer.

B response 1 uses Chen's 1.29 GWh and the approximate Shehabi household denominator, yielding scorer-rejected 123. B responses 2 and 3 explicitly divide Jegham's **1,287 MWh** by **377,685/35,000 MWh per household-year**, yielding scorer-accepted **119.3**. Their citations are respectively `jegham2025, chen2025grid, abera2026` and `jegham2025`. Both LW explanations instead use Chen and WPF's **10,000–11,000 kWh/year single-family** interval, yielding [117,129]. Original A explanations alternate between that interval and Shehabi's approximate average-household comparison.

B therefore promoted a useful **training operand** omitted from L's active set; LW promoted the complementary **household denominator** instead. In these observations B's accepted answer is associated with choosing Jegham for both numeric roles, while LW's samples choose WPF despite the promoted Jegham denominator. This is consistent with differences in evidence selection, relative placement, competing scope or generation variance; the samples cannot isolate any of them. The official scorer rejects the WPF/Shehabi-derived values, but the [source-grounded selection audit](../factorial_evidence_selection_audit_20261130/EVIDENCE_GROUNDED_SELECTION_REPORT.md) documents plausible alternative household populations and approximate denominators. It is not scientifically sound to label those computations false solely from scorer rejection.

## q025: answer correctness versus citation quality

The direct Luccioni passage says the four companies accounted for almost 30% of corporate **PPAs**. Wu says they accounted for 30% of cumulative corporate renewable-energy **capacity**. The prior [targeted passage authentication](../e5_answer_conditioned_citation_audit_20261128/TARGETED_PASSAGE_AUTHENTICATION.json) verifies both source assets and matching claim spans; the two statistics have different measurement scope. Wu's benchmark reference mismatch and scope mismatch for this PPA claim do not mean the Wu source is scientifically false.

All responses below give answer value **30** and are scorer-correct. `L` means `luccioni2025a`; `W` means `wu2021b`.

| Saved stream | Chronological citations | Citation P / R / F1; official scores |
|---|---|---|
| Original CP A, five historical samples | L+W, L+W, L, L, L+W | L+W = .5/1/.667 and .933333; L = 1/1/1 and 1.000 |
| Prior hierarchical S1 B and C, three logical samples each | L+W, L+W, L | **Exactly the same request and same first three A observations**; no independent intervention or citation-preservation evidence |
| Latest L/LW/LD/LDW, two logical samples each | L+W, L+W | **Exactly the same request and first two A observations**; each .5/1/.667 and .933333 |
| Prior S2 whole-block B, three fresh samples | L, L, L | all 1/1/1 and 1.000 |
| Prior S2 contextualized C, three fresh samples | L+W, L+W, L+W | all .5/1/.667 and .933333 |

S2 is the separately annotated Wu-competitor stress case; its B and C requests are distinct from S1 and each other. Their fresh C−B result is a citation-F1 difference of −.333333, but the source placement change is not an isolated proof of why Wu was cited. The latest four arms did **not** change the q025 request and cannot demonstrate an improvement in citation selection; they preserved the two historical extra-citation responses.

## Five-question comparison

Equal question weighting; A and previous whole-block B use **three** observations per question, while L/LW/LD/LDW use **two**. A observations are historical; B contains fresh promoted-body observations except q025 S1, which shares A. The latest arms mix exact historical/broad reuse with new targeted calls. These are descriptive aggregates, not a matched estimate of causal change. The comparison uses q025 and q052 S1, with distinct S2 stress cases kept separate.

| Arm | Samples per Q | Answer accuracy | Official score | Citation F1 | Exact-answer consistency | Distinct request bodies | Shared observations with A / B |
|---|---:|---:|---:|---:|---:|---:|---|
| Historical A | 3 | .466667 | .531111 | .655556 | .800000 | 5 | 15 / 3 |
| Prior whole-block B | 3 | .933333 | .915333 | .826667 | .933333 | 5 | 3 / 15 |
| L | 2 | .800000 | .796667 | .733333 | .900000 | 5 | 6 / 4 |
| LW | 2 | .800000 | .796667 | .733333 | 1.000000 | 5 | 2 / 6 |
| LD | 2 | .800000 | .796667 | .733333 | .900000 | 5 | 6 / 2 |
| LDW | 2 | .800000 | .796667 | .733333 | 1.000000 | 5 | 2 / 4 |

“Shared observations” counts identical response records on identical complete bodies among the reported prefixes, not independent observations or matches in time. It is possible for an observation to be shared with both columns; these counts must not be added. Among latest arms, q004 L=LD and LW=LDW; all four q025 arms are identical; q052 L=LW and LD=LDW; q009 L=LD and LW=LDW. q029's four bodies are distinct and all return 17.46 in the two reported samples. The equal aggregate accuracy/score/F1 is therefore partly due to shared requests, partly due to distinct requests yielding the same scored outcomes, and partly uninformative at these sample sizes. It does **not** demonstrate equivalence of all interventions. q176 remains blocked because its direct passage is in the protected supplemental region and no equivalent direct movable passage was authenticated.

## Recommendation

The most directly evidenced unresolved bottleneck is **competing measurement discrimination**: the question leaves household population and benchmark underspecified, and different plausible choices lead to different official scores. Selection and placement may also matter, but B versus LW is confounded by which training passage is promoted, which denominator is moved, and sampling time; the current evidence cannot rank evidence organization against generation consistency as the primary cause.

One concrete next step is an **independent, gold-blind source-scope adjudication of the q009 question and the three already-visible household benchmarks**, recording whether the wording establishes a unique population, denominator and precision before comparing that adjudication with the benchmark. This uses existing evidence only and is a recommendation, not an initiated experiment. Preserve frozen CP + Exact Adaptive E5, all failed gates, q004's unwaived regression and q150's fail-closed status. The committed expenditure remains $0.341334648; this audit adds $0.
