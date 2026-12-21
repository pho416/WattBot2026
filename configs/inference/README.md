# KohakuRAG answer-head profiles

These profiles configure the KohakuRAG backbone runners in `src/wattbot/native/`. The final pipeline
(`configs/pipeline.json`) does not choose among them: its request builder pins `candidate.json` by hash. The other
profiles are the ablations measured during development; they are loaded by name by `wattbot.native.submission_run`
and by the research-era command `python -m wattbot_research.cli inference` (see `archive/README.md`).

The original description follows. It uses the KohakuRAG retrieval and source-bound answer path. **`candidate` is the submitted Kohaku baseline.** `semantic_candidate` is an opt-in extension of that exact initial path.

| Profile | Purpose | Initial behavior | Optional semantic operations |
| --- | --- | --- | --- |
| [baseline](./baseline.json) | Feature-off canonical Kohaku profile | Kohaku source native | OFF |
| [control](./control.json) | Paid pilot A-control configuration | Kohaku source native | OFF |
| [candidate](./candidate.json) | Submitted Kohaku baseline / paid pilot candidate | Kohaku source native | OFF |
| [semantic_candidate](./semantic_candidate.json) | Experimental baseline-first evidence enrichment | Same initial profile contract as candidate | Post-failure only |
| [native_first_proof_on_abstention](./native_first_proof_on_abstention.json) | Opt-in selective answer-head policy | Preserve valid native answer; proof after native abstention | Proof only on abstention |
| [native_evidence_v1](./native_evidence_v1.json) | Stage 8B evidence-locator ablation | Native-first plus source locators | Proof only on abstention |
| [native_evidence_prompt_v1](./native_evidence_prompt_v1.json) | Stage 8B locators and question-aware prompt | Native-first plus locators and prompt guidance | Proof only on abstention |

The `candidate` and `semantic_candidate` profiles share their backbone, answer head, model/provider, request limits, retrieval feature flags, evidence ordering, native attempt count and baseline proof attempt count. In semantic mode STEP01 is deferred until after an unsuccessful baseline result; query expansion and semantic proof integration remain OFF. An accepted initial answer returns without semantic processing. Only a recoverable evidence failure can invoke the existing bounded semantic assessment/recovery path and one extra answer retry. The retry uses the same source-bound scientific validation, citation/source checks and operand verification. The feature-off candidate path is unchanged.

The semantic profile is experimental and opt-in. It is not the production default and does not authorize spending. Run-specific protocols preserve the shared budget, request identity, checkpoints and retry bound.

The CLI default remains `candidate`. Stage 8B A/B/C measured native-only
generation and explicitly omitted Scientific Proof; its A result is not the
complete canonical candidate output. Stage 8B B/C profiles are opt-in and use
the separate native-first routing contract. Their 12-question measurements did
not beat A, so neither is promoted.
