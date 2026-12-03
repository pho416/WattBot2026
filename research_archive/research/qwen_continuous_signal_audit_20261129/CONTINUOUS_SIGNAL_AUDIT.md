# Continuous Qwen relevance signal: offline audit

**Decision: HOLD.** Continuous scores carry additional within-positive ordering information, and C puts several independently annotated supporting blocks earlier than V2. However, dependency closure remains unverified for both policies, q150 fails output reparsing under both, and the pointwise scorer also ranks q004's underlying operand poorly. This is a research-readiness decision, not evidence of downstream improvement. The prepared 30-call evaluation is held and unchanged. No calls, inference or downloads occurred.

## Scope and method

We reused the exact cached Qwen Generic whole-block logits, checkpoint `4bd860ac4f15ad1897a214615cccc700f8f71818`, instruction and >0 eligibility: 165 blocks from development q029/q004 and 447 from the six-question cohort, 612/612 valid and untruncated. Each cached evidence hash was checked against the exact block plus original following separator; question and instruction bindings were checked against the frozen inputs. Full ranks, scores, positions and prior annotations are in [results](CONTINUOUS_SIGNAL_RESULTS.json). Unannotated blocks remain unlabelled. Existing role annotations are source-grounded but some were developed with exposed references; they are descriptive only and never affect C.

A is original CP. B uses the frozen positive stable partition. C takes exactly the same positive units and stably sorts them descending by the existing score, ties by original occurrence; negative/unscored units retain their order. Both use the existing max-member atomic-group score and protections, with no new threshold or grouping. Only the output-reparse fail-closed fix was added to an isolated research copy; a failed output returns the original request. The five valid B messages match the previously prepared bytes. q150 is unchanged under both B and C because moving the unterminated last block makes the output fail the existing parser. No eligibility or serialization was modified to force movement.

For each context the JSON gives every score and full eligible-set rank, the distribution and boundary/top margins, original/B/C positions, positive-partition inversions, and every matched existing role annotation, including hard negatives and plausible competing evidence. Numerical ranks and positions below are **one-based**. Tokens below are regex word/punctuation tokens, a transparent proxy rather than model billing tokens.

| Cohort | Q | positive / total | Positive rank inversions in B | B→C changed occurrences; Kendall pairs | B→C mean / max token displacement | B / C Kendall vs A | Outcome |
|---|---|---:|---:|---:|---:|---:|---|
| dev | q029 | 30/100 | 129 | 25; 129 | 1,010 / 8,700 | .175 / .201 | changed |
| dev | q004 | 11/65 | 20 | 9; 20 | 24 / 401 | .096 / .105 | changed |
| val | q009 | 16/82 | 48 | 15; 48 | 434 / 5,354 | .117 / .132 | changed |
| val | q176 | 10/68 | 24 | 10; 24 | 218 / 3,524 | .043 / .054 | changed |
| val | q052 | 18/87 | 65 | 16; 65 | 232 / 2,352 | .057 / .075 | changed |
| val | q183 | 15/61 | 49 | 15; 49 | 110 / 1,218 | .054 / .080 | changed |
| val | q150 | 15/81 | 36 | 0; 0 | 0 / 0 | 0 / 0 | both fail closed |
| val | q025 | 4/68 | 1 | 2; 1 | 17 / 1,087 | .011 / .011 | changed |

Changed occurrences count positions occupied by a different source block occurrence. Pair distances measure permutation inversions, not semantic disruption. The predeclared >50%-positive movement gate is not triggered; no new perturbation threshold has been fitted. Neither that gate nor a successful reparse proves dependency closure.

## Signal and placement

In q029 the Li US-average table has score rank **16**, and A/B/C positions **99/30/16**; the AWS 0.18 long operand rank **2**, positions **4/3/2**; AWS short rank **3**, positions **3/2/3**; Li long prose rank **12**, positions **61/24/12**; Li short rank **30**, positions **60/23/30**. The Talukder hydro-excluded 1.8 measurements are ranks **73 and 52**, positions **30/53/53 and 92/93/93**. The Han different-scope measurement is rank 9 and moves 53/22/9; Bolaos topical hard negative is rank 85 and moves 26/50/50. C brings the Li table closer to the AWS long operand (95 positions apart in A, 27 in B, 14 in C); it also moves a plausible competing measurement earlier. Competing measurements are not labelled scientifically wrong.

In the separate validation cohort, q009's annotated 1,287 MWh operand is rank 3 and moves 32/7/3 while a topical inference hard negative, rank 6, moves 49/11/6. q052's direct short prose and long table are ranks 1 and 2, positions 10/9/1 and 6/6/2; q183's corresponding evidence is ranks 1 and 2, positions 5/4/1 and 4/3/2. C places each pair adjacent, while B leaves q052's pair three positions apart and q183's already adjacent. The competing 11.49 kWh statistic also moves to position 3 in both questions. q176 has no matching prior role annotations here; q150 fails closed; the q025 matched competing measurement moves 15/3/2 and its direct-support annotation did not match a full scored block exactly, so no direct-support claim is made for it. The annotated q052 and q183 share source material, so they are not independent demonstrations across two sources.

On q004, the direct statement remains rank 1 and position 1, but the Strubell NAS operand is rank 37 and moves 39/42/42, below a rank-4 topical hard negative, which moves 31/7/4. No positive-only sort can fix an operand with a negative score. q004's historical regression remains unwaived. The evidence therefore supports (1) genuinely unused relative ordering within the positive set, (2) an independent pointwise scoring miss, and (3) some complementary evidence proximity gains, alongside earlier competitors and negatives. It does not establish that any placement causes answer improvements or that C improves a complete evidence chain.

## Integrity and tests

The 612 cached evidence bindings match. For every emitted request, full block byte multiset and multiplicity, source tags, separator slots, fixed prefix and instruction/post-instruction regions, request configuration and output reparsing were verified. Default-off returns the original object. Focused tests passed (3): tie ordering, max-score grouped movement and protected blocks; reparsing failure on both B and C; and mismatched score binding. The contexts used no caller-supplied groups or protected main-region occurrences; the synthetic checks do not prove real dependency closure. q150's failure is not counted as a successful changed request. Frozen artifacts, requests and 30-call schedule were not rewritten.

## Future experiment, not authorization to dispatch

The five changed validation contexts permit a shared-baseline comparison; q150 is a no-op in both arms and should not generate duplicate identical calls. q029/q004 remain development diagnostics. Use identical provider, model and request settings, predeclare an interleaved schedule, and save each response in chronological order as a possible E5 prefix. The following figures extrapolate the existing 12-call screen mean and the previously calculated per-request hard ceilings; actual costs may differ with context and caching.

| Design on 5 changed validation questions | Fixed native replicates | Calls | Expected incremental cost | Sum of per-call hard reservations | Information |
|---|---:|---:|---:|---:|---|
| A/B | 3 | 30 | ~$0.0304 | $0.2472 | Tests frozen V2; no C comparison |
| A/C | 3 | 30 | ~$0.0304 | $0.2472 | Tests the additional score-aware proposal; no direct B/C comparison |
| Shared A/B/C | 3 | 45 | ~$0.0456 | $0.3708 | Separates B and C with one common A baseline |
| A/C | 5 | 50 | ~$0.0506 | $0.4120 | Native means plus complete chronological E5 replay and candidate oracle |
| Shared A/B/C | 5 | 75 | ~$0.0760 | $0.6179 | Full three-way native/E5 interaction, with common A baseline |

The 3-replicate variants only supply partial E5 prefixes: they can establish an E5 decision where three identical answers have arrived, but cannot apply the five-response fallback or report a complete E5 result for the rest. The smallest complete candidate-stream comparison is **A/C, five samples per changed question (50 calls)**, if the structural hold is resolved and a future validation is separately authorized. It tests whether the score-aware ordering has any downstream value versus original CP and uses one baseline. A shared A/B/C design provides the stronger direct test of whether C adds value over V2, but costs 25 more calls; no second experiment is proposed now. Report native scores and complete unchanged chronological E5 replay, per-context candidate oracle, selection loss and interactions; neither oracle nor development-set observations justify gold-conditioned decisions.

The current historical committed amount is $0.266164148, including q057's $0.008842312 liability exactly once. The retained $0.350 cap leaves $0.083835852. Expected values above are not guarantees: every full-batch sum of conservative per-call reservations exceeds the remaining cap. A future capped sequential schedule must reserve the relevant hard ceiling before each call, settle actual costs, stop before the cap, and report incomplete cells rather than assume completion. A 50-call A/C schedule's peak after its first reservation is about $0.275365; its full worst-case completion is not guaranteed within the cap. No cap increase, paid dispatch, Stage 19 access, or production integration is authorized by this report.
