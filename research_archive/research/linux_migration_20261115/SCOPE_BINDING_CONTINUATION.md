# WattBot continuation: same-group table grounding and live ownership gate

## Actual execution and preservation

This continuation runs in the authorized Linux workspace on `gpu154-4029GPTRT2`, branch `main`, HEAD `fc986c19a2c3853b58e331f41a86af065518977c`. The master mission and latest attachment were read directly from the server. The attachment was initially unavailable in the restricted execution view and was successfully read through approved server execution; no instructions were inferred from an inaccessible file.

Existing source changes, deletions, untracked files, native indexes, historical predictions and accounting remain preserved. No reset, clean, commit, push, scorer edit, protected-label read, index rebuild or GPU allocation occurs. The prior [Step 7 report](./STEP7_CONTINUATION.md) remains historical evidence, not an overwritten receipt.

The actual OpenRouter key remains Git-ignored with owner-only permissions `600`. Python and the spawned HTTP worker report availability. The existing authentication receipt records HTTP 200. This continuation performs **zero new metadata HTTP requests and zero paid inference calls**. Source recovery archives are checked against the actual credential without printing it; the credential is not present.

The existing dedicated Python environment and prior successful native CPU/index reload checks remain relevant. No CUDA result is claimed; shared RTX 2080 Ti allocation permission remains unknown. Windows content parity and Windows worker shutdown remain unverified.

## Step 6: completed comparison remains unchanged

The original 24 predictions and 54 confirmation predictions were authenticated in the prior continuation and are already scored. This continuation neither retries them nor overwrites their scores.

| Candidate | Confirmation correctness | Official score | Citation F1 | False abstentions |
|---|---:|---:|---:|---:|
| Repaired WattBot | 4/18 | 0.283333 | 0.333333 | 12 |
| Native PaperQA | 10/18 | 0.594074 | 0.637037 | 2 |
| Native Kohaku | 10/18 | 0.594074 | 0.637037 | 3 |

Kohaku remains the **provisional engineering backbone**, with tied measured correctness and lower historical cost/latency. No statistically established accuracy winner is claimed. PaperQA's smaller false-abstention count remains relevant; its step-limit truncation is not called a wall-clock timeout. Native controls are preserved rather than fused into an unmeasured hybrid.

The saved 26-question corrected replay remains 16/26, official score 0.658718. These exposed-development results are not independent accuracy estimates, fresh inference, or achievement of the 90% research target.

## Step 7: demonstrated original-source error and implementation

### Repeated table header groups

The original Shumba PDF, page 4, contains a table whose header is `Country | PUE | Country | PUE`. Its first data row is `Algeria | 2.3 | Namibia | 2.1`. Before this change, selecting column 3 correctly copied `2.1` but silently associated it with the first-column country **Algeria**. The incorrect label and unit anchor were reproduced on the actual PDF and retained in [before evidence](./scope_binding_failure.before.json). No gold answers were used.

[scientific.py](../../../wattbot/scientific.py) now accepts an explicit zero-based `row_label_column` in native-table cell references. Repeated first-header occurrences identify structural group boundaries; selecting a value requires an explicit row label in the same group. These boundaries are not claimed to prove scientific scope. Missing or cross-group bindings fail closed. Ordinary single-group tables retain the first-column default; non-native table contracts retain their original first-column semantics.

The proof now preserves the selected row-label text, header, text span and PDF bounds in addition to the existing selected value/header coordinates and source hash. On the original PDF, column 3 now binds to **Namibia** and retains `2.1`, the original direct-text method, and the separate detector text `21\n.`. No question-specific numeric repair, new retrieval, re-embedding, OCR estimate or index mutation is introduced.

### Native-table binding cannot be bypassed

Native original-PDF table facts require explicit cells; a whole-row quote cannot borrow a different column's unit while bypassing cell binding. Categorical facts now pass the collapsed-row alignment gate before returning, rather than skipping a check previously limited to numeric leaves.

[pdf_tables.py](../../../wattbot/pdf_tables.py) validates the extractor-created packet fingerprint and its source/page identity, serialized source spans, table geometry and modality. A changed cell/header/label geometry, page, source hash, or injected caption/footnote cannot produce a checked proof. This is post-extraction integrity checking, not protection against an adversary constructing and rehashing an entirely new packet. Actual PDF identity is authenticated by extraction as before.

New prompt metadata describes the cell-reference contract **only for opt-in original-PDF table packets**. The global answer-head system prompt and all 26 native-control evidence prompts remain byte-for-byte unchanged. Table recovery remains **off by default**, and the prepared answer-contract-only experiment is not confounded with new table evidence.

These changes extend the existing PyMuPDF source-coordinate integration, not a claimed full TableRAG, MinerU, or multimodal reproduction. Captions, footnotes, merged/multi-level headers, semantic year/scenario selection, exact chart values, equations and multi-document sufficiency still require separate source-grounded work and measured ablations.

## Live single-writer gate implemented

Previously, Windows shutdown was an operator-level blocker but was not independently enforced at the central live transport. [SharedBudget](../../../wattbot/api_budget.py) now requires an immutable single-writer confirmation before any real HTTP dispatch, in addition to the existing fidelity, pricing, credential and reservation checks.

The receipt must bind to the canonical workspace and current hostname, explicitly state both that Windows workers have stopped and that they will not resume concurrently, and identify an explicit user confirmation with nonempty confirmation text. Linux process observations or string-valued booleans do not qualify. Changed, deleted, wrong-host or rejected confirmations invalidate authorization. Noncanonical ledgers cannot authorize live execution. Every successful physical request still reserves through the existing shared journal.

**No passing real confirmation is manufactured or installed.** The actual canonical budget currently returns `WINDOWS_SINGLE_WRITER_NOT_CONFIRMED`. Test receipts are synthetic and confined to test temporary directories. This gate records an operator declaration; it does not remotely inspect Windows or create a cross-filesystem lock between two independent ledger copies.

After trustworthy user confirmation, create the ownership receipt from that exact confirmation and call `budget.authorize_single_writer(receipt)` on the same canonical budget instance used by the experiment. Its JSON fields are `schema:1`, `workspace`, `hostname`, `windows_workers_stopped:true`, `windows_workers_will_not_resume_concurrently:true`, `confirmation_source:"explicit_user_confirmation"`, and `confirmation`. This alone does not authorize inference: fresh source/protocol and provider gates must also pass.

## Focused verification and limitations

- [Table/scientific/budget focused run](./pytest_scope_binding.log): **65 passed**.
- The subsequent budget/PaperQA/HTTP run records **45 passed, one existing IPC test timeout** at its unchanged five-second spawn deadline. [Original log](./pytest_single_writer_gate.log).
- [Focused follow-up](./pytest_single_writer_gate_focused_retry.log): **40 passed**, including the previously timed-out IPC test and the new authorization-revocation case. The timeout is disclosed; unrelated transport code and deadlines are not changed. Counts overlap and are not added into a new full-suite claim.
- [Source validation](./scope_binding_validation.json) reproduces the corrected original-PDF binding, blocks five unsafe original-PDF cases, authenticates the historical checkpoints, and reproduces **all 26 saved submissions and native prompts unchanged**. Eight saved outcomes obtain checked proofs; unsupported outcomes retain the native fallback.
- Ten protected evaluation files are checked by metadata only; their contents are not read. Scorer and canonical ledger hashes remain unchanged. Editor diagnostics report no errors in changed files.
- The previously recorded full-suite result of 169 passed is historical. No redundant full-suite, broad corpus re-audit, new native indexing job, or paid experiment is run.

This validates original-PDF extraction → source cell/row/header association → deterministic proof and serialization, plus saved native-evidence replay. It is **not fresh model-evaluated PDF-to-answer accuracy**, independently scored table performance, or validated semantic selection across all tables.

## Budget and remaining execution gates

| Accounted item | USD |
|---|---:|
| Preserved completed actuals | 0.250566942 |
| Preserved conservative legacy liability | 0.192560432 |
| Total accounted liability | 0.443127374 |
| Remaining working allowance | **1.356872626** |
| Working / hard ceiling | 1.80 / 2.00 |
| Safety reserve | 0.20 |
| New paid inference | **0.00** |

The transferred 1,751-entry canonical ledger and all legacy hashes are preserved. Its historical `new_*` field names are not new Linux spending. q565 and previous uncertain liabilities remain carried; no charged work is repeated and no reservations are erased.

The configured model remains `deepseek/deepseek-v4.1-flash-1017`. Existing provider metadata identifies Particle AI and Wafer within the unchanged approved price ceilings. The original 52-call worst quota is $1.240891392 and fits the remaining allowance conditionally. General catalog prices do not authorize higher price caps. Native text/tool requests preserve serialized byte and output/context caps; every production planner, evidence/summary, synthesis, retry and fallback uses the canonical adapter, while the old local-only live generator remains disabled.

Remaining blockers are precise:

1. **Ownership:** explicit trustworthy Windows shutdown/nonconcurrency confirmation is still missing; now enforced at live dispatch.
2. **Current live fidelity authorization:** the historical protocol hash still matches, but 11 of its 44 source files differ after migration/implementation. All 44 old paths can be rebased for inspection; 33 hashes match. Do not simply bless the old Windows authorization or revert valid Linux improvements to match it. A reviewed current-source receipt with usable Linux paths is required.
3. **Provider contract:** absent per-request fee fields, actual capped routing behavior and quantization/fidelity implications are not yet conclusively verified. The `pricing_verified` argument is not substituted for actual provider review. No model call is used to test around this blocker.
4. **GPU acceleration, separate from paid ownership:** needs an authorized device and compatible CUDA/FP16 runtime; no allocation is inferred from free memory.

Once these live gates pass, continue the prepared **26-question answer-contract-only** experiment with its unchanged native evidence, two-attempt/52-call bound, denominator, no-regression retention rule, freeze-before-grading, and table recovery off. Resume only genuinely missing new work. A separate predeclared table ablation comes afterwards; locked 64-development and frozen 49-validation material remains untouched.

## Recovery and restart

[Before scope snapshot](./source_before_scope_binding.zip), [after scope snapshot](./source_after_scope_binding.zip), [scope-only patch](./scope_binding_implementation.patch), and [before ownership snapshot](./source_before_single_writer_gate.zip) preserve the sequential changes separately from pre-existing Git edits. The final [execution-gate receipt](./execution_gate_validation.json), [final source recovery archive](./source_after_execution_gates.zip), and [combined implementation-only patch](./execution_gates_implementation.patch) capture the final state. Review recovery files in a separate directory; never restore over the authoritative checkout or use Git reset/clean.

To repeat focused tests without modifying historical outputs:

```bash
CUDA_VISIBLE_DEVICES='' LITELLM_LOCAL_MODEL_COST_MAP=True \
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 .venv/bin/python -m pytest -q \
tests/test_pdf_tables.py tests/test_scientific.py tests/test_api_budget.py tests/test_paperqa_agent.py
```

[verify_scope_binding.py](./verify_scope_binding.py) refuses existing receipt/archive names. Its completed receipt must not be overwritten; use new scratch names for any justified repeated check. There is no persistent inference worker and no claim that execution continues after this agent turn ends.
