# Offline validation and decision

**144 tests passed in 1.30 seconds** across the new page-recovery tests and
existing native production, source selection, evidence selection, scientific,
scientific policy, answer serialization, submission and budget tests.
Command and complete result:

```bash
.venv/bin/python -m pytest tests/test_question_page_recovery.py tests/test_kohaku_production.py tests/test_evidence_selection.py tests/test_source_selection.py tests/test_scientific.py tests/test_scientific_policy.py tests/test_answer_serialization.py tests/test_submission.py tests/test_api_budget.py -q
```

[offline_tests.log](./offline_tests.log) preserves the output. Initial narrower run
passed 40 tests. Native-source probing then exposed a genuine schema detail:
native section metadata lacks a PDF hash although document roots and paragraphs
carry it. The implementation now permits hashless sections only under an already
hash-verified document root; explicitly conflicting section hashes fail closed.
A dedicated regression test covers this contract. This was a source-fidelity
compatibility repair, not adjustment of ranking/bounds to diagnostic answers.

## Source-only exposed diagnostics

| Diagnostic | Before / after observation | Added prompt bytes | Read-only probe seconds |
|---|---|---:|---:|
| q243 | Dodge eligible; 6.1 parameter passage absent before, present in newly selected original packets | 18158 | 0.2183 |
| q222 | Gao not eligible; its 1247.61 table evidence remains absent | 11976 | 0.1761 |
| q133 | Requested rate passage already present in preserved proof/recovery context; not duplicated | 13598 | 0.2417 |

Initial/final rendered source-prompt UTF-8 bytes: q243 145573/163731;
q222 112303/124279; q133 260444/274042. All additions remain below the fixed
32768-byte cap. Full production request byte/token validation is wired and tested;
this source-only probe is **not** an actual remote request or billed-token estimate.
Its SQLite/native-decoder timing excludes embedding lookup, async native vector
store overhead and LLM generation. Do not present it as production end-to-end runtime.

q133 contexts may already include prior recovery; its observation is not a new
accuracy win. q243 demonstrates candidate passage coverage only, not a newly
generated correct answer. q222 remains an explicit source-document recall gap.
No fresh official Score, value correctness or citation F1 was measured here.
The three known diagnostics must not be counted as independent generalization.

## Preservation

[OFFLINE_RESULTS.json](./OFFLINE_RESULTS.json) verifies:

- Original submitted CSV hash unchanged:
  `b78ce23e0d508b392356c5898154007f3ad30081bea433fcc73b1b8fb99e60f8`.
- All 317 original checkpoint hashes unchanged; frozen protocol unchanged.
- 2689 archived files match current bytes, excluding only the two explicitly
  edited experimental source files. This includes historical ledgers and policy.
- Other pinned source/index/dataset hashes unchanged; Score.py unchanged.
- Native DB SHA-256 unchanged before/after read-only probe:
  `3ce039bb8c166f3aa5c306135197d10b2b5dd277b651976801b20ff3e54edc14`.
- Zero paid inference calls, new clones, installs or model downloads.

Editor diagnostics found no problems in the two modified source files or new
test file. Existing Git changes are preserved; no reset/clean/commit/push.

## Handoff

Keep the experimental flag off. Historical source-hash policies intentionally
fail closed against edited sources; no frozen receipt was repinned. Prepare a
separate experimental receipt and paired permitted-development evaluation under
future explicit inference authorization. Do not promote on these source-only
observations or broaden the first intervention to compensate for q222.
