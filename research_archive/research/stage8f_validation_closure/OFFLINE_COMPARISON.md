# Offline evidence comparison

## Scope and method

The corrected run used real local Jina embeddings, canonical dense retrieval, FTS5 BM25 candidates, authenticated source completion, atomic continuation groups, Stage 8F selection, and actual serialized context assembly. It processed the frozen ten-question development split and built 150 contexts (A_native plus A-G in P/O). No provider, native-answer, proof, or scoring calls occurred. The original question text was used as query; no frozen planner-query trace existed for these development IDs. The 11-question holdout was not inspected.

Independent evaluation checks literal source-anchored cue visibility from six source-verified annotations (17 cue phrases total). This is a reproducible evidence-presence proxy, not semantic entailment, a full sufficient-set proof, or answer accuracy. Four UNKNOWN questions are excluded. No independent distractor annotations exist, so distractor precision/rate is UNKNOWN.

## Aggregate results on six evaluable questions

| Arm | Cue coverage | Complete cue sets | P baseline ID retention | P mean supplemental IDs | P total exact duplicate texts | P mean request bytes | O baseline ID retention | O mean request bytes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A_native / A_P | 17/17 | 6/6 | 153/153 (100%) | 0.00 | 22 total | 70,472 | A_O: 135/153 (88.24%) | 52,974 |
| B (bounded BM25) | 17/17 | 6/6 | 153/153 (100%) | 10.17 | 22 total | 90,119 | 129/153 (84.31%) | 66,936 |
| C (completion) | 17/17 | 6/6 | 153/153 (100%) | 6.00 | 22 total | 73,606 | 135/153 (88.24%) | 56,108 |
| D (bounded union + completion) | 17/17 | 6/6 | 153/153 (100%) | 16.17 | 22 total | 93,253 | 128/153 (83.66%) | 69,465 |
| E (D + set selection) | 17/17 | 6/6 | 153/153 (100%) | 15.00 | 1 total | 72,006 | 126/153 (82.35%) | 69,310 |
| F (D + tables) | 17/17 | 6/6 | 153/153 (100%) | 16.17 | 22 total | 93,253 | 128/153 (83.66%) | 69,465 |
| G (E + tables) | 17/17 | 6/6 | 153/153 (100%) | 15.00 | 1 total | 72,006 | 126/153 (82.35%) | 69,310 |

B and C also had 17/17 cue visibility and 6/6 cue-complete sets; the full A-G P/O rows are in `EVIDENCE_EVALUATION.csv`. P retains the baseline by design. E/G reduced exact duplicated text and request bytes versus D/F while preserving all measured cues, but did not expose additional annotated requirements. O retained the annotated cue bundle in all six questions while displacing baseline IDs; these cue annotations do not prove every displaced passage was redundant or unnecessary.

Exact model token counts are unavailable. Request bytes are not token counts. Assembly timing is recorded as cumulative question-run elapsed time, not a clean per-arm latency comparison. The evaluation verifies document identity and source hashes; document-level provenance is not claim-level support.

## Per-question P comparison (A/D/E/F/G)

For each verified question, cue counts were identical across A/D/E/F/G: q032 4/4, q045 2/2, q097 3/3, q489 2/2, q529 2/2, q538 4/4. UNKNOWN questions q029, q072, q424 and q429 remain unscored. The table below gives supplemental unique IDs in D/E/F/G, mean context bytes for A/D/E/F/G, and P baseline ID retention. Full per-arm hashes and fields are in the CSV.

| Question | Annotation | A cue set | D/E/F/G supplements | A/D/E/F/G request bytes | P baseline retention |
|---|---|---:|---|---|---:|
| q029 | UNKNOWN | n/a | 16 / 14 / 16 / 12 | 82,502 / 106,995 / 85,636 / 106,995 / 85,618 | 27/27 |
| q032 | verified | 4/4 | 21 / 20 / 21 / 20 | 56,404 / 80,485 / 66,955 / 80,485 / 66,955 | 26/26 |
| q045 | verified | 2/2 | 15 / 14 / 15 / 14 | 69,049 / 92,675 / 80,607 / 92,675 / 80,607 | 30/30 |
| q072 | UNKNOWN | n/a | 23 / 17 / 23 / 17 | 61,629 / 85,458 / 71,217 / 85,458 / 71,217 | 22/22 |
| q097 | verified | 3/3 | 21 / 20 / 21 / 20 | 64,855 / 86,952 / 56,764 / 86,952 / 56,764 | 23/23 |
| q424 | UNKNOWN | n/a | 23 / 19 / 23 / 19 | 70,676 / 95,519 / 79,039 / 95,519 / 79,039 | 29/29 |
| q429 | UNKNOWN | n/a | 12 / 11 / 12 / 11 | 90,617 / 113,860 / 95,624 / 113,860 / 95,624 | 30/30 |
| q489 | verified | 2/2 | 14 / 11 / 14 / 11 | 94,855 / 118,784 / 90,190 / 118,784 / 90,190 | 28/28 |
| q529 | verified | 2/2 | 16 / 15 / 16 / 15 | 81,416 / 104,467 / 81,939 / 104,467 / 81,939 | 25/25 |
| q538 | verified | 4/4 | 10 / 10 / 10 / 10 | 56,256 / 76,154 / 55,582 / 76,154 / 55,582 | 21/21 |

(F column is D plus verified table retrieval; G is E plus tables. No table was selected for the six source-verified questions, so F=D and G=E on their measured cue outcomes and contexts.)

## Interpretation

- **Required evidence:** No measured cue gain over A; every annotated cue was already present in A. Complete-cue proxy stayed 6/6 for D/E/F/G.
- **Set selection:** E reduced duplication and bytes relative to D, with the same cue coverage and all baseline IDs retained in P. This is an efficiency/relevance hypothesis, not a demonstrated completeness improvement or answer-quality gain.
- **Tables:** No independently evaluable table gain. q029's verified table is outside the six verified requirement questions.
- **Completion:** Atomic continuation relations were assembled where available, but these six annotations did not expose a missing cue that completion repaired. This cohort cannot establish continuation benefit.
- **Atomicity:** The 34 authenticated boundary-pair records identified across the ten questions were present as complete pairs in D/E/F/G contexts (34/34 per arm, 0 partial pairs); none appeared in A contexts. This verifies intact assembly of these relations, not that all were relevant to the questions.
- **Optimization:** O displaced baseline evidence (16.34%-17.65% for D/E/F/G) despite cue preservation; no evidence supports using O for native evaluation.
- **Source integrity:** Local source identities/hashes passed. The annotation evaluator does not verify semantic support of every retrieved passage.

## Decision

No challenger demonstrates a source-verified evidence-completeness improvement over A on this independent cohort. E/G are smaller and less duplicate-heavy than D/F in P, but the measured cue set was already complete in A and no distractor annotations or answer generations establish a quality benefit. Retain A as baseline; no challenger is justified for paid native A/B from this evidence alone.

