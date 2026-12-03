# Reader–Reasoner pilot results

The pilot failed its acceptance gates. All 12 Readers completed; six outputs failed exact source-quote validation, so their dependent Reasoner calls were blocked. Six Reasoners completed. All six blocked questions count as challenger failures below. The run made 18 paid requests for $0.029039260, under the separate $0.08 cap; no retries. q057’s separate $0.008842312 reservation remains untouched.

Baseline is all 43 compatible exact pinned-body native CP responses, averaged within question and then equally across 12 questions. One challenger response per completed question is compared with that question’s distribution. No identical-request, contemporaneous baseline was generated for this pilot.

| Question | Baseline correct frequency | Challenger | Baseline mean score | Challenger score |
|---|---:|---|---:|---:|
| q009 | 0.000 | blocked_reader | 0.050 | 0.000 |
| q029 | 0.000 | blocked_reader | 0.117 | 0.000 |
| q052 | 0.250 | 2.907 (wrong) | 0.438 | 0.250 |
| q183 | 0.750 | 2.9 (wrong) | 0.812 | 0.250 |
| q176 | 0.333 | blocked_reader | 0.500 | 0.000 |
| q190 | 1.000 | CodeCarbon (correct) | 0.878 | 0.867 |
| q004 | 1.000 | blocked_reader | 1.000 | 0.000 |
| q061 | 1.000 | is_blank (correct) | 1.000 | 1.000 |
| q112 | 1.000 | blocked_reader | 1.000 | 0.000 |
| q150 | 1.000 | [304,360] (correct) | 0.870 | 0.900 |
| q264 | 1.000 | 4 (correct) | 1.000 | 1.000 |
| q252 | 0.667 | blocked_reader | 0.617 | 0.000 |

Blocked cases have no official scored answer: for primary comparison they are explicitly assigned score 0, citation metrics 0, and incorrect-answer status. That is a conservative failure penalty, not an official scorer output. No fabricated abstention is assigned. q112 was blocked, so the genuine-NA gate fails regardless of q061 remaining correctly blank.

## Distribution-weighted flip metrics

Each question has equal weight. For a question with native empirical correctness p and challenger correctness c, positive flip weight is (1-p)c and negative weight is p(1-c). PFR = total positive / total native-wrong weight; NFR = total negative / total native-correct weight; Net Recovery = (positive − negative)/12; Baseline Preservation = 1 − NFR. With blocked cases counted as failures:

- Positive Flip Rate: **0%** (0 / 4 native-wrong weight).
- Negative Flip Rate: **50%** (4 / 8 native-correct weight).
- Net Recovery: **−33.33 percentage points**.
- Baseline Preservation: **50%**.

Baseline macro official score: **0.6901**. Challenger penalized macro: **0.3556** (delta -0.3345). Baseline citation P/R/F1: **0.7479 / 0.7743 / 0.7515**. Challenger penalized P/R/F1: **0.4167 / 0.4583 / 0.4306**. Citation agreement with scorer references is not proof of source support.

As a clearly labeled diagnostic only, among the six completed Reasoner cases, baseline mean score is 0.8330 and challenger mean is 0.7111. This conditioned subset omits all six blocked cases and is not the primary analysis. There were no new answer recoveries. q150’s 0.9 citation-based score exceeded its observed native scores (0.8667–0.88), while its answer `[304,360]` was already present in all native responses. Its additional references may support the operands; scorer improvement alone does not establish semantic improvement. q052 and q183 chose scorer-wrong alternative representations that already occurred in native exact-body samples.

## Reader note review

Six notes passed the frozen exact-quote/source-boundary check: q052, q183, q190, q061, q150 and q264. Six failed: q009, q029, q176, q004, q112 and q252. In five failures, at least one failed quote matched a same-source passage after whitespace normalization; the frozen rule required byte-exact quotes, so these remained failures. q176’s quote collapsed source line-break hyphenation (for example `con-\nsumption`), which is not repaired by whitespace normalization alone. These observations do not prove every blocked note was semantically faithful.

| Question | Note assessment and potential anchoring |
|---|---|
| q009 | Blocked. Notes offered several training-energy estimates and household benchmarks, including Jegham and Shehabi, but two excerpts changed whitespace. Competing quantities were represented; no downstream effect can be measured. |
| q029 | Blocked. Notes included 1.8, 3.1/3.14, 4.52 and AWS 0.18 with relevant scope, but one Li excerpt changed whitespace. No downstream effect can be measured. |
| q052 | Valid. Notes contained both the prose range endpoint 2.9 and table row 2.907/3.31 plus caption; the row’s exact column binding depends on original context. Reasoner chose 2.907, an existing native outcome. |
| q183 | Valid. Notes included table and rounded prose, plus unrelated or differently scoped values. The isolated row omitted its column heading; the unchanged original evidence retained it. Reasoner chose 2.9, an existing native outcome. |
| q176 | Blocked. One excerpt attempted to preserve transparency/accountability and downstream oversight but normalized hyphenation; completeness and effect were not tested downstream. |
| q190 | Valid. Notes included CodeCarbon and alternative tools from distinct studies, supporting competing evidence coverage. Reasoner chose CodeCarbon with two references, both previously observed together. |
| q004 | Blocked. Notes included 284 tons, 11,390 tons and reported over 40x plus related sources; one table excerpt changed whitespace. Mandatory guard fails due to blocked output; no new q004 answer exists. |
| q061 | Valid. Notes retained differing general PUE figures and cooling-type ranges without claiming they were AI-dedicated global averages. Reasoner correctly abstained. |
| q112 | Blocked. The single Reader excerpt was only a broad AI-energy statement, lacked a useful specific source passage, and was whitespace-normalized. Both exact fidelity and meaningful coverage were unmet. |
| q150 | Valid. Notes retained both projected GPT-4o range and GPT-3 training value, with multiple supporting sources; the isolated Patterson sentence relies on nearby context for the GPT-3 entity, which remains in original CP. Reasoner matched the native answer but cited an expanded set. |
| q264 | Valid. All three excerpts were from existing visual observations and included a verbatim statement of the final count. This creates a strong possible anchor even though the count was already in the original visual evidence; the reasoner returned the same count as all native observations. |
| q252 | Blocked. Notes distinguished a four-year GPU estimate, internal assumption, theoretical five years and server lifetimes; one AWS quote changed whitespace. No downstream effect can be measured. |

Reader notes can anchor attention toward selected passages and omit counterevidence even when every included quote is authentic. The pilot has no independent causal test of anchoring, and one selected quote (q264) directly states the final count. Completeness is not guaranteed by structural validation; above judgments apply to the reviewed excerpts, not all possible relevant passages.

## Gate decision and resources

Positive score, complete pairs, control preservation, severe-regression and citation-recall gates fail. q004 and q112 have blocked outputs, and q183 regressed relative to its native distribution. The observed q252 abstention count cannot be compared as a Reasoner rate because its dependency was blocked; failure accounting is included in the primary score and flips. No promotion or subsequent experiment is authorized by this outcome.

Reader cost $0.025305336 and Reasoner cost $0.003733924; total $0.029039260. Reader usage: 374,370 input tokens, 23,676 output tokens including 19,318 reasoning tokens. Reasoner usage: 203,423 input tokens, 3,258 output tokens including 2,447 reasoning tokens. Actual output was higher than the assumed Reader output estimate. The raw outputs, dynamically frozen Reasoner bodies/hashes, usage and ledger remain alongside this report. No CP alteration, router, selector, stronger model or Stage 19.
