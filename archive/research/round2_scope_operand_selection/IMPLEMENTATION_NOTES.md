# Implementation and offline outcome

New `scope_operand_selection` flag defaults false. It requires strict Boolean,
controlled_experiment=true and the existing question_page_recovery experiment
(which itself requires the scientific source-selection head). Actual policy and
317 submission protocol remain byte-identical; frozen source hashes intentionally
fail closed against experimental edits. No promotion or historical receipt repin.

The new ScopeSelector derives clause-local entity/year/scenario/metric roles,
uses original source acronym declarations for aliases, and observes quantities
without treating a year alone as an operand. Source-local table views join original
header/row/footnote text only for navigation. Packets, lines, offsets and citations
remain the original native text. Unknown aliases, units and semantic scope are not
certified. Source membership/lexical coverage is never called scientific proof.

Greedy selection prioritizes **new compatible role coverage** over generic token
overlap. Explicit different-year/rate observations are downranked; comparison arms
are independent, not an all-entities-in-every-passage filter. Source-valid conflicting
quantity/polarity variants for a selected named-entity role can be retained within
the same six slots and flagged as possible disagreement, not automatically reconciled.
Coverage is updated only after byte/full-request checks accept a packet. Unknown
role schemas fall back to previous bounded ordering. No extra LLM or new weights.

Baseline broad anonymous metric mentions are not treated as completed missing
operands. Initial experiments incorrectly pre-covered q243 and returned no passage;
INITIAL_OFFLINE_ABLATION_RESULTS.csv preserves that regression. The corrected
coverage rule preserves q243; a dedicated regression test covers it. No ranking
limit or context size was increased to make the diagnostic pass.

## Final measured evidence-only A/B/C

| Case | A marker / additions | B marker / additions | C marker / additions | Interpretation |
|---|---|---|---|---|
| q243 | absent/0 | present/6 | present/1 | C preserves recovered operand passage with150179 rendered bytes vs B163731. |
| q222 | absent/0 | absent/6 | absent/0 | Missing required document persists; C avoids11976 additional unhelpful bytes. No answer inferred. |
| q133 | present/0 | present/6 | present/1 | Existing rate passage preserved; C264834 bytes vs B274042. Not a new accuracy repair. |
| Synthetic saturation | absent/0 | absent/6 distractors | present/1,0 distractors | Correct entity operand reservation fixes measured slot saturation at same budget. |
| Synthetic two operands | absent/0 | both/3,1 distractor | both/2,0 distractors | Both entity/year arms retained; no hard cross-paper/entity filter. |
| Synthetic rate | absent/0 | present/2,1 wrong scenario | present/1,0 wrong scenario | Scope selection preserves correct rate; final rate proof guard unchanged. |

Canonical OFFLINE_ABLATION_RESULTS.csv has18 rows. `wrong_entity_added` counts
nonrequired synthetic passages (including wrong-year/rate), not confirmed dev/test
errors. Exposed diagnostic wrong-entity counts and actual token/answer correctness
remain not_measured. B/C candidate IDs match exactly in every ablation; A has no
new complement. Byte sizes are not API billed tokens; timings are SQLite source
probes, not native vector/LLM end-to-end latency.

**174 focused offline tests PASS** (1.46s). Includes the original154 cases plus
scope saturation, aliases, cross-document operands, years, accounting boundaries,
rate, header/footnote text, missing numeric operands, contradiction flags,
byte-budget rejection, ID invariance, strict flag and real proof callback wiring.
Completion fixtures are deterministic; no paid answer-correctness claim.

Initial comparison-entity fixture failures exposed planner grouping of "Compare
Cedar"; strip generic prefix words in the new selector only, not the native planner.
An initial artifact-output path error was corrected in the offline script. Earlier
logs/probes remain preserved. Final traces/receipts are under verified_probe/.

Next status: eligible for a small controlled **functional** paid pilot only after
explicit budget approval; not accepted as stronger production or ready for ROUND3.
