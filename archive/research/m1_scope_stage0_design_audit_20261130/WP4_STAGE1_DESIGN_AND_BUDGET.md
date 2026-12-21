# Stage 1 design — proposal only, no execution

## Recommendation: staged Option C, then Option B

First study a **citation pass applied to a locked existing answer and explanation**; separately test a single integrated answer-scope prompt against fresh baseline A using the same cohort. This partitions citation changes from answer generation while allowing overlapping evidence-scope research. Do not claim a common root cause: the eight citation cases include competing scope, corroboration, missing gold tags, bibliography-only tags and unresolved support. Some may share discrimination failures with answer reasoning, but others reflect reference conventions or evidence absence.

An answer-locked pass can guarantee no *answer-field* change only if a future host implementation preserves the original answer, `answer_value`, answerability and explanation bytes by construction, validates them and falls back on any mismatch. A prompt alone cannot guarantee this. A pass can still worsen citation precision/recall, remove support for the unchanged explanation, violate visible-ID grounding, fail parsing, produce cost/latency or create unsupported attribution. Such a design cannot guarantee zero overall score regression. No implementation, endpoint call or architecture is introduced here.

## Draft domain-general instruction additions

The following is a design specification for future review, **not an edited frozen prompt or evidence that M1 followed it**. Append to a copy of the existing system/user instruction while retaining the exact original four output keys and citation grounding rules:

```text
Before deciding, identify from the question the requested subject, measured property, statistical role, population, timeframe, conditions, exclusions and output unit when stated. Compare relevant evidence against those requirements, including later passages in the supplied context and relevant qualifiers. Do not treat a different subject, measured property, population, timeframe, or stated exclusion as a contradiction unless it actually addresses the same claim and scope. Combine compatible facts only when the context supports their relationship; distinguish what a source reports from a value you derive.

Use the reported statistic, precision and format requested by the question. If the question does not determine a unique interpretation or a necessary fact is not supported, acknowledge that limitation; use the existing is_blank output only if the substantive answer cannot be supported. Do not infer abstention solely from an is_blank answer_unit: that field can indicate a supported unitless answer.

Cite the visible source identifiers that directly support the facts or operands actually used in the answer and explanation. Do not cite a source solely because it is topically related or repeats a number with a different scope. Treat independently supporting sources and co-references according to what the supplied passages actually establish; do not invent an unseen source identifier. Preserve the original JSON schema and unit and range serialization contract.
```

The scope instruction asks for a full review; it cannot guarantee exhaustive attention or suppress false abstentions. The E5 parser can still collapse missing/malformed and explicit abstention into `is_blank`; without parser changes, only raw-response auditing, validity checks and explicit nonblank output instructions can reduce ambiguity, not eliminate it. Do not require a model to choose an arbitrary interpretation when source scope or precision is genuinely unresolved.

For the **answer-locked attribution-pass candidate**, feed the exact frozen question, allowed context, and the already generated answer and explanation; use the same four-key JSON shape. Host-enforced behavior is: copy and hash-lock the original explanation, answer and parsed value, require exact equality, accept only grounded `ref_id` changes, and reject/fallback on malformed output, mismatch, hidden or non-visible source IDs, unsupported co-reference, or missing evidence. The intended instruction additions are:

```text
The supplied answer and explanation are fixed. Reproduce them exactly and do not change the answer value. Review the visible evidence identifiers against each factual assertion and operand already stated. Cite identifiers whose visible passages support those statements; distinguish direct support, qualified corroboration and a related statement about a different property or scope. Do not add an identifier merely because it is named within another source. If the supplied evidence does not permit a confident citation revision, retain the original citation list. Return the existing JSON object with its original fields and answer value.
```

The wrapper is an unimplemented hypothetical; requiring unchanged `explanation` avoids dropping support for facts still present. Citation-only lock does not apply to answer-scope M1, which must be evaluated independently. No reference to question IDs, gold labels, source identities, fixed answer values, or domain-specific keywords appears in these drafted instructions. This does not resolve inherently underspecified questions.

## Frozen pilot selection and design

Universe: authenticated frozen 59 exposed questions, excluding q057; no strict zero-touch questions. Mandatory unique IDs: q029 (answer recovery hypothesis); q052 (range endpoint versus mean ambiguity control, not a guaranteed-correct target); all eight citation-only q025, q086, q138, q150, q156, q171, q190, q252; guards q004, q025, q061, q112, q150, q183, q252; split-pool negative controls q137, q176, q293, q515. q009 is excluded as an answer-target because the question does not specify a unique household benchmark; this is an evidence-based eligibility decision, not a rule inserted into a prompt. Randomly sample **four** additional stable successes with `random.Random(20261130).sample(sorted(eligible),4)`; eligibility: 5 available frozen baseline responses, all the same exact value, selected E5 score 1, and not already mandatory. Selected q027, q108, q272, q541. Total **22 questions**, explicit list and input conditions in [JSON](WP4_STAGE1_DESIGN_AND_BUDGET.json). Random controls are predeclared for any future dispatch but are development data, not a holdout. q150 is valid original CP A; its historical C parser failure is recorded, and no original C order is used.

For each fresh A response, generate one answer-locked citation-pass response tied to that exact A, and independently generate one answer-scope candidate from the same Frozen CP evidence and generation configuration. Interleave fresh A and scope-candidate order by a deterministic question/replicate rotation; run the citation pass only after its paired A exists. Answers and citations of A are historical-independent fresh controls; historical data are separately labelled, never counted as contemporaneous pairs.

- **One-sample exploratory screen:** 22 fresh A + 22 attribution-pass + 22 scope-candidate = **66 physical calls**. A citation-pass requires its associated A; no citation pass for an explicit abstention unless a pre-frozen abstention contract and visible support justify it. Counts assume all 22 run; skipping abstention passes can reduce actual calls, not silently replace them. No E5 or consistency claim is made from one sample.
- **Three-sample matched confirmation:** fresh independent 3 × 22 for each of A, scope candidate and paired citation pass = **198 physical calls**, with no reuse of S1 if the confirmation cohort or design is selected using S1 outcomes. If the same full cohort is frozen and S1 observations are reused, add **132** calls to the 66 initial, but this is S1-inclusive exploratory replication, not independent confirmation. E5 would require up to two extra generation responses per unfinished A or scope arm (**0–88 additional generation calls**) and, if evaluating citations for each new A, up to **44 corresponding post-pass calls**. Thus full three-sample plus adaptive E5 has maximum **330 calls**, conditional on the locked-pass protocol and stopping. No selective continuation based on correctness.

### Predeclared go/no-go gates

S1 is diagnostic only; it cannot approve promotion. Before prospective confirmation, freeze all requests, randomized/interleaved schedule, parser checks, raw/parsed outputs, actual call/cost ledger and source visibility. Require:

1. All request integrity, parser, protected-region and answer-lock assertions pass; no response classified as explicit abstention solely because of malformed or missing fields. Track these separately rather than treating them as successful NA.
2. Across the 22 questions, predeclare an aggregate paired official-score improvement and at least one answer-level recovery in the target while reporting every negative transition. No q004 or q183 answer regression against its fresh matched baseline in the sampled pairs. q052 is reported as a precision/metric ambiguity, not used to tune rounding.
3. No new false abstentions on answerable cases, and all genuine NA q061/q112 responses preserve NA; q252's source/time uncertainty is reviewed rather than automatically called false.
4. For the locked citation pass, exact answer/explanation lock and valid visible source IDs are hard requirements; aggregate citation F1 must improve, no citation F1 loss on q025/q150 or other preservation guards, and each changed citation must be reviewed against claim/operand support. A gold-reference gain alone is not scientific entailment.
5. Report three-sample native accuracy, official, citation P/R/F1, candidate oracle and exact consistency; complete E5 metrics only where observed streams finish. Any incomplete stream or failed guard is not a pass. This small exposed, nonindependent cohort cannot by itself certify production or full-59 generalization.

## Budget

Reconciled historical ledger prior **$0.408360176** + 32 completed S2 calls **$0.022742904** = **$0.431103080**, including q057 once. No current new-spend authorization. Historical expected mean **$0.001357 per physical call** is an illustrative observation, not a ceiling; attribution-pass input size, caching, output length and route may differ. For any future dispatch, revalidate pinned provider pricing/context/output limits and preserve the existing **$0.041844736** conservative reservation for each sequential call, settling actual cost before the next.

| Design | Calls | Expected incremental at historical mean | Estimated cumulative peak before last reservation | Worst-case cumulative cap to guarantee every call |
|---|---:|---:|---:|---:|
| Citation-first exploratory: A + locked pass | 44 | $0.059708 | $0.531298816 | $2.272271464 |
| Both tracks, one-sample: A + pass + scope | 66 | $0.089562 | $0.561152816 | $3.192855656 |
| Citation-first, independent 3-sample | 132 | $0.179124 | $0.650714816 | $5.954608232 |
| Both tracks, independent 3-sample | 198 | $0.268686 | $0.740276816 | $8.716360808 |
| Both tracks, 3-sample plus maximum E5 continuation and paired pass | 330 | $0.447810 | $0.919400816 | $14.239865960 |

These are separate alternatives from today's balance, not cumulative duplicate experiments. Estimated peak is `prior + (calls−1)×mean + reservation`; actual settlement could exceed it and halt work. Worst-case ceiling is `prior + calls×reservation`; it is a guarantee under the per-call bound, not a simultaneous reservation or recommended expenditure. Verify 330-call arithmetic in [JSON](WP4_STAGE1_DESIGN_AND_BUDGET.json). The **minimum cap for the first call is $0.472947816**, which does not guarantee completion. No cap increase or dispatch is requested implicitly by this design; a future authorization must specify scope, limit and desired completion risk.
