# Implementation status: one candidate, no duplicate mechanism

The preceding gap-check task already implemented the candidate. This task inspected
and retained it rather than add another recovery module or rewrite it to claim
new implementation. `SOURCE_CHANGE_MANIFEST.json` records its two source files
against the submitted source snapshot, verifies they remain unchanged since the
gap check, and identifies the additional tests written in this task.

## Runtime candidate already wired

- `kohaku_recovery.recover_question_pages`: bounded breadth-first native hierarchy
  reads, original paragraphs and depth-one section context, deterministic lexical
  ordering, document/node/page/PDF checks, ID/text deduplication and trace.
- `recover_incomplete`: keep original native query, exact-rate and original-page
  table recovery. The experimental complement runs only inside this existing
  callback, before the second proof, not for an accepted first proof.
- `KohakuWattBot.__init__`: strict Boolean flag, defaults false; enabling requires
  true controlled-experiment policy and an existing scientific selection head.
- `refine_native`: passes the actual prompt builder/issues and existing complete
  request validator into recovery; `answer` records the enabled experimental flag.

Limits remain eight eligible documents, 2048 hierarchy visits total, six new
packets (at most six distinct new document/pages), 32768 additional rendered prompt
UTF-8 bytes. `ModelLimit.request` also bounds total serialized request bytes and
conservative tokens; no character-to-token average is used as a spending guarantee.
The source-only probe does not run that full request or establish billed tokens.
Ancestor/context reads are additional bounded native reads, not counted as new
hierarchy visits. No index writes/new retrieval model or paid planner added.

Native section metadata may omit source_sha256: it inherits only under an already
verified document root; an explicit mismatch fails closed. Paragraph and document
hashes remain required. Original text is never truncated to fit. Parent context
can include semantically irrelevant text; source identity is not source relevance.

## New implementation work in this task

Extended `tests/test_question_page_recovery.py` by ten parametrized test cases:

1. Full production asynchronous recovery callback with real `source_prompt`,
   `evaluate_source_bound`, source-coordinate handling and Decimal proof; injected
   deterministic completion only, no provider call or mocked-success evaluator.
2. Reject a numeric value bound to the wrong original page packet.
3. Use the actual `ModelLimit.request` to reject context overflow; base intact.
4. Preserve unresolved contradictory packets and explicit scientific insufficiency;
   do not manufacture a new answer or fake completion.
5. Missing denominator remains an invalid proof; recovery cannot invent operands.
6. Recovered/distractor document does not automatically enter citations: unused
   valid source facts are excluded from the used-fact chain.
7. Deliberate adversarial same-year distractors saturate six slots and omit the
   target entity. This is a **known limitation assertion**, not a safety success.
8–9. Source-valid wrong-year and wrong-entity facts can pass existing semantic
   scope checks. These tests explicitly document the model-assessed boundary.
10. A wrong table column with incompatible unit remains rejected.

No scientific verifier, unit logic, abstention/serialization or citation policy was
changed to make tests pass. Initial new-test failures were duplicate keyword
arguments in fixture construction; only those fixtures were corrected. Preserve
both initial and final logs for transparency.

## Production remains off/fail-closed

Original selection policy and trial protocol are unchanged and have no enabled
recovery flag. Their source hashes intentionally reject modified experimental
source. No historical receipt was repinned; this is not an executable promoted
release or successful frozen-runner startup. The submitted source snapshot is
still preserved for a separate, reviewed baseline environment. Future paired
inference needs separate experiment receipts and budget, not rewriting history.

No native index rebuild, paid inference, credentials access, provider/model change,
Kaggle activity, new clone/installation/weights, Git reset/clean/commit/push.
