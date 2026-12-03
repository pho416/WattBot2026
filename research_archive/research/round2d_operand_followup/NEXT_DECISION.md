# ROUND2D: retention PASS; overall HOLD, no paid pilot yet

## Direct answers

1. **Retrieved Gao? Yes.** The generic question-only helper produces two queries;
   fresh local search on the frozen index finds its footnote at raw rank14.
   These are new observations, not the unknown historical candidate list.
2. **Retained? Yes with A alone, C OFF.** Expanded table position40 becomes first
   added slot and full-context packet45. Six added packets/20551 added prompt
   bytes; no full-pool append or larger context limit.
3. **Both operands/source retained? Yes, as evidence available to the proof:**
   Gao page21 original table includes Gemma2 1247.61/BLOOM50.5 tCO2e, headers,
   dates and footnotes. No new LLM operand selection/calculation has been run.
4. **Variants differ?** B/C still lack Gao/required operands; A/A+C retain them.
   C is not necessary for retention. A+C adds more off-scope paragraph tails and
   context than A; no accuracy advantage demonstrated.
5. **Diagnostic regressions?** A versus B leaves6/7 source contexts byte-identical:
   q243,q133,q338,q135,q213,q291. Previously correct q243/q133 evidence preserved.
   q338's historical wrong benchmark answer remains unresolved, not repaired.
6. **Costs?**0 paid calls/$0;2 fresh CPU native searches,2.878s warm retrieval;
   other comparisons replay saved results. A q222 request has132895 prompt bytes,
  157231 guarded input tokens (not actual billed usage), hypothetical reserve
   $0.010070778. No model/weights/dependency/index change.
7. **Failed gate?** No final test fails (**425 PASS**). Retrieval/retention and
   software/provenance/budget gates pass. **Full scope-cleanliness remains HOLD:**
   old wrong-model paragraphs at full-context11/12 precede Gao45, and A adds2
   unrelated inference/reference paragraph tails. Accepted-proof skip is preserved,
   but no universal source-sufficiency detector prevents every needless follow-up.
8. **Ready for paid pilot? Not under all requested acceptance gates.** Do not
   dispatch or request spending approval solely on this retention success.
9. **Accuracy/Score?** No new answer correctness, citation F1, abstention or official
   WattBot Score measured. B/C pilot remains2/3/.683333/.666667; frozen Kaggle
   baseline remains0.843. These are different cohorts and not comparable scores.

## What to do next — plan only

The missing source is now demonstrably accessible and retained. Remaining risk
is **complete-context semantic operand/source prioritization**, not another broad
retrieval framework or index rebuild. Review whether existing source-bound role/
operand verification can distinguish the old Gemma2B+9B table and unrelated
inference quantities from the newly available reported-training chain. A+C's
quantity-signature alternatives already show why keyword/number diversity is not
enough. Do not automatically implement a new selector, critic, prompt or verifier.

Any revision must be a separately documented controlled intervention, use generic
question/source bindings rather than q222 rules, preserve legitimate cross-source
alternatives, and pass fixed-budget wrong-model/year/scenario/operand regressions.
Do not remove original baseline artifacts or invent an answer to make a gate pass.
The current A is a reusable **retention prototype**, not accepted production.

If scope gates later pass, the deferred paired design is baseline B versus A
(C OFF in both), shared native/first-proof inputs on three exposed diagnostics,
fresh second proofs:6 calls plus at most2 bounded retries. Proposed$0.25 total,
$0.20 working/$0.05 reserve,≤8 physical requests; distinct new authorization and
canonical guards required. No A+C combination mislabeled as A, no protected
validation exposure, and no full317 rerun/next Kaggle submission authorization.

## Preserved state and implementation receipts

[SOURCE_CHANGE_MANIFEST.json](./SOURCE_CHANGE_MANIFEST.json) records the two
production-source edits/new tests and before/after hashes. Original CSV/all317
checkpoint hashes,130 pinned source/data/index/scorer files, ledger hashes and
actual production policy match preserved receipts; all experimental flags OFF.
No budget entries changed; old uncertainty/retry/reserve history intact.

Detailed [implementation](./IMPLEMENTATION_NOTES.md),
[retention metrics](./BOUNDED_RETENTION_RESULTS.csv),
[controlled comparisons](./OFFLINE_VARIANT_COMPARISON.csv),
[regression gates](./REGRESSION_TEST_RESULTS.md),
[context/cost analysis](./CONTEXT_COST_ANALYSIS.md).
