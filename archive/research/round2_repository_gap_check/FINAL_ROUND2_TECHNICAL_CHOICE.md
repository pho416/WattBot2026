# First intervention: native question-directed page complement

**EXISTING REPOS SUFFICIENT.** Implemented behind
`question_page_recovery=false` by default. Enabling requires Boolean true,
`controlled_experiment=true`, `source_bound_scientific`, and an existing source
or evidence-selection head. It cannot be silently promoted to production.

## Exact change

1. `wattbot/kohaku_recovery.py::recover_question_pages` walks original
   document/section children from already selected native context documents.
   Rank paragraph candidates by question numeric/alphanumeric anchors, question
   token overlap, then missing-description overlap; stable doc/node ties.
   This is navigation only, not a new scientific entailment policy.
2. Keep paragraph and depth-one parent context as original packets; authenticate
   document, PDF hash and original page; deduplicate IDs and identical text/page.
   Never truncate evidence or invent source offsets. Skip oversize packets.
3. Bound documents=8, hierarchy visits=2048 total, new packets=6, additional
   rendered prompt bytes=32768. Runtime also applies the existing full
   `ModelLimit.request` byte/context/output contract to every proposed addition.
   Exact settings were fixed before observing diagnostic outcomes.
4. `recover_incomplete` preserves native proof-planned retrieval, exact-rate
   recovery and targeted table cache, then appends the complement **only** when
   the flag is enabled. Documents returned by legitimate native recovery become
   eligible; no gold source IDs, question-ID rules, answer values or risk flags.
5. `KohakuWattBot.refine_native` passes the flag/rendered prompt/request validator
   through the existing recovery callback before the second proof. Accepted
   first proofs do not invoke it. Record enabled flag and detailed recovery trace.

No serializer, calculation, proof schema, backbone, model/provider, index or
abstention policy change is bundled into the experiment.

## Deterministic tests and source-only diagnostics

[test_question_page_recovery.py](../../../tests/test_question_page_recovery.py)
covers exact original text/spans/page/hash, stable ties, question-ID invariance,
unretrieved-document exclusion, empty/unrelated candidates, invalid identities,
parent authentication, byte/packet/document/node caps, cycles, unchanged flag-off
behavior, strict policy, full asynchronous callback and two-proof ceiling,
accepted-proof non-recovery. Existing rate/table/scientific/serialization tests
are also run unchanged; counts and limitations are in OFFLINE_VALIDATION.md.

[check_offline.py](./check_offline.py) reads only historical exposed diagnostic
inputs/contexts plus original native records in SQLite mode=ro; it does not invoke
embeddings, vector retrieval, model inference, grading labels or the budget API.
Target IDs/markers occur **only in diagnostic measurement**, never in runtime.
[OFFLINE_RESULTS.json](./OFFLINE_RESULTS.json) records candidate coverage, exact
source packets, prompt bytes/runtime and baseline preservation. This is not fresh
end-to-end accuracy or independent validation. q222's source-exclusion limitation
must be reported, not fixed with oracle document injection.

## Frozen source policy and rollback

The original production policy and trial protocol remain byte-identical. Their
source hashes intentionally reject the two edited experimental source files.
Do not silently repin historical receipts or claim the frozen runner accepts this
new code. An explicit separate experimental source/config receipt is needed for a
future paired run; a new retention measurement is required before promotion.
The original source and 317 predictions remain in the preserved baseline archive.
Rollback uses that source snapshot in a separate reviewed environment, not Git
reset/clean or rewriting the submission. Flag-off recovery behavior is tested.

## Next permitted measurement

One paired baseline-versus-complement development experiment, with unchanged
model/provider/decoding/native inputs and scorer. Select and seal eligible IDs
before inference; exclude the 64 locked development and 49 frozen validation.
Do not use q243/q222/q133 as independent accuracy evidence. Trace initial versus
final candidate and source/operand recall, grade value correctness and official
Score, citation precision/recall/F1, false abstentions and all regressions.
Compare runtime/token distributions and request bounds. Fresh inference requires
separate budget approval; current task authorizes **zero** paid calls.

Keep off if inconclusive or regressing. No >=0.960 guarantee, new submission,
full 317-question inference or architecture replacement follows from these tests.
