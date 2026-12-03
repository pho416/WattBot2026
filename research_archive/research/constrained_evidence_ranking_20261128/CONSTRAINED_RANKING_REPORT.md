# Constrained final-evidence ranking — offline research result

No paid inference, CP wiring, promotion, retrieval change, E5 change or protected-question access. The user-requested A/B/C implementation exists as a default-off experimental module, but **no paid challenger is eligible** under the predeclared criteria. The reason is a concrete structural evidence gap, not failure to load Jina or a claim that ranking cannot help.

## Predeclared policy and safety

Before the 59-question analysis, `PREREGISTERED_POLICY.json` fixed: A = exact CP; B = existing `_salience_score`; C = existing Jina v3 `text-matching` cosine; stable relevance-descending sorting only within contiguous verified independent movable regions; deterministic original-index tie break. Choose B first if it passes all gates, otherwise C, with 100% integrity, >=10 changed exposed questions, >=90% score completeness of eligible units and practical execution. Gold, outcome, QID and the q029 permutation play no role.

`repro/post_oracle/constrained_evidence_ordering.py` supplies shared opt-in logic. A producer-supplied receipt must bind to the exact request SHA and occurrence hash, source ID, segment and authenticated source/node identity, explicitly certify complete atomic grouping and dependency closure including no external dependencies, and supply consistent contiguous group membership. Multi-occurrence groups move intact; protected, incomplete, inconsistent, cross-segment or externally dependent units remain fixed. Invalid/nonfinite/failed scoring preserves the entire region. Source-tag boundaries or matching text alone never make a unit eligible. Both rankers receive the same eligible units, and there is no evidence filtering. A synthetic test demonstrates that one independently attested region can move even when a separate visual structure lacks metadata and remains protected.

**Trust boundary:** The receipt schema is currently a strict declaration contract for a trusted emission-site producer, not a cryptographic authentication or independent verification service. No current CP emission path issues complete atomic/dependency attestations. The observer's exact recovery-node receipt links verify identity, not absence of dependencies or table/visual atomicity. Synthetic attestations exercise the algorithm and must never be used to authorize real movement. This module is deliberately not connected to CP; adding a trustworthy producer, verifying source identities and both inbound/outbound dependency closure at actual emission, and proving noninterference are unresolved prerequisites. Do not infer closure from `producer_authenticated` or other caller-supplied booleans.

The existing salience function is lexical pointwise relevance, not entailment, relational sufficiency or reasoning utility. C scores each same eligible unit against the original question; the local Jina text-matching adapter is likewise a similarity model, not entailment. Historical retrieval/reranker scores are not reused or combined.

## 59 exposed frozen bodies

| Metric | A: frozen CP | B: salience | C: Jina |
|---|---:|---:|---:|
| Questions | 59 | 59 | 59 |
| Candidate occurrences detected | 4,417 | 4,417 | 4,417 |
| Certified movable occurrences | — | 0 | 0 |
| Protected occurrences | — | 4,417 | 4,417 |
| Occurrences actually scored | — | 0 | 0 |
| Questions with nontrivial reorderable regions | — | 0 | 0 |
| Changed requests | — | 0/59 | 0/59 |
| Unchanged bytes, tags, evidence and positions | baseline | 59/59 | 59/59 |

Every B/C body is byte-for-byte identical to A, with identical canonical and wire SHA-256 and size. Before/after occurrence-level message UTF-8 offsets are in `CONSTRAINED_59_OFFLINE_RESULTS.json`; all offsets are unchanged. Token offsets are not measured because no input changes; byte equality is stronger than a token-count equality claim. Two offline replays per request were identical. The approximate summed measured analysis time was 0.13 seconds per arm for all 59 on this host, **excluding Jina load and inference**, which were not invoked with zero eligible units. No difference in B vs C rankings or effectiveness can be measured: 0 scored units is not evidence of equality between scorers. No official-score improvement can be inferred.

q029 / q052 / q183 / q004 had respectively 103 / 88 / 63 / 68 detected occurrences; all remained protected and unchanged, including known recovery, table, visual and scope-bearing content. The output wire sizes were 172,745 / 141,802 / 109,814 / 127,971 bytes, unchanged. These retrospective counts did not guide rule construction.

## Jina CPU and test scope

The already-present authenticated Jina v3 snapshot (`ab036b023d30b4d1138c4c3bfa9f0c445ab455d6`) loaded on CPU with the existing text-matching adapter. A synthetic question with two candidate strings produced cosine similarities 0.7306009808830396 and 0.037696390915241934 in two exactly identical in-process runs; wall time including model load was 23.51 seconds. The existing tokenizer emitted a regex warning; the adapter verifies token length including the task prefix and refuses over-limit inputs rather than truncating. This tiny smoke test does not establish global scoring determinism, model relevance accuracy, or fresh GPU behavior. No evidence units were scored with Jina.

Focused tests cover default-off equality, missing metadata, certified regions, multi-occurrence groups, source and segment identity, duplicate occurrences, protected visual blocks, dependency barriers, invalid/nonfinite scores, deterministic ties, observer and assembly contracts: 69 passed in the directly relevant suite. `git diff --check` passes. No GPU execution was attempted; this is not fresh GPU runtime verification.

## Matched evaluation and budget gate

The preregistered >=10 changed-question gate is not met by B or C; score coverage is undefined (0 eligible units), not 100%. Therefore neither can be selected and no meaningful matched paid request manifest exists. Dispatching identical A/B/C bodies would measure ordinary native variability, not evidence ranking. `PAID_EVALUATION_GATE.json` records zero newly prepared calls and $0 new expenditure. The existing committed amount is $0.207324700, including q057's $0.008842312 liability exactly once, under the prior $0.275 cap; this does not authorize or justify a paid study.

A future study requires direct-emission structural metadata with evidence that atomic-group and inbound/outbound dependency coverage is complete for at least some independent units, while preserving unknown regions. That is an unresolved data/producer boundary, not a reason to relax safeguards. The predeclared selection rule should be revisited and frozen anew before any subsequent evidence-driven policy changes. Frozen CP and Exact Adaptive E5 remain the controls, q004 remains unwaived.
