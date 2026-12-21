# Regression tests — PASS

Final full suite: **504 passed, zero failures, three existing warnings in 58.61 seconds**. This includes all 462 previously passing tests and 42 new adapter checks. Final focused adapter run: **42 passed in 17.94 seconds**.

```bash
OPENROUTER_API_KEY='' OPENAI_API_KEY='' MODELAPI_API_KEY='' MODEL_API_KEY='' ANTHROPIC_API_KEY='' HF_TOKEN='' HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 .venv/bin/python -m pytest -q tests/test_table_geometry.py
OPENROUTER_API_KEY='' OPENAI_API_KEY='' MODELAPI_API_KEY='' MODEL_API_KEY='' ANTHROPIC_API_KEY='' HF_TOKEN='' HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 .venv/bin/python -m pytest -q
.venv/bin/python outputs/research/round2e2_table_geometry_adapter/validate.py
```

[geometry_tests.log](./geometry_tests.log), [full_tests.log](./full_tests.log), [validation.log](./validation.log) contain final outputs. Existing warnings come from the original scorer's deprecated pandas join arguments; the scorer was not edited.

| Gate | Result |
| --- | --- |
| Pinned PDF boundary, caption/header separation, source bands/keys | PASS |
| Source superscript and exact table-local definition | PASS |
| Complete q222 correct source proof | ACCEPT |
| Historical wrong-model q222 proof | REJECT |
| Multiline/merged headers and explicit ambiguous-header rejection | PASS |
| Nearby-table isolation; absent/duplicate/incompatible notes | PASS |
| Scientific notation; model/citation/unit suffix protection | PASS |
| Wrong metric column, missing units, orphan spans, inconsistent bands | PASS |
| Generic cross-document geometry comparison | PASS |
| Caption/header/cell/note/page/hash tamper rejection | PASS |
| Exclusive scope and note-excluded metric rejection | PASS |
| Full optional head with deterministic offline completions | PASS |
| A follow-up, packet/byte/request limits and source provenance | PASS |
| Active production experimental flags | OFF |

Six exposed saved-proof regressions were executed again on their unchanged A packets: q133, q135, q213, q243, q291 and q338. Every previous answer value and citation is unchanged; every packet is unchanged. q243 remains `6100000000` parameters, cited to dodge2022. q133 retains its H100 assertion and griggs2024 citation. See [SAVED_PROOF_REGRESSIONS.json](./SAVED_PROOF_REGRESSIONS.json).

## Resolved failures during implementation

The initial focused run had four failures (99 passed): a test incorrectly omitted a preserved trailing header space; a frozen Question fixture was mutated; citation `53[1]` could still pass generic numeric matching; and page navigation inspected unrelated pages before the retrieved table page. The first two were fixture corrections. The adapter now requires a complete geometry-cell numeric token, and page navigation prioritizes retrieved table-caption candidates before source geometry verification.

A later full-suite invocation through `pytest.main` from stdin caused one multiprocessing test to fail with `FileNotFoundError: .../<stdin>` (499 passed). Running the normal `python -m pytest` entry point fixed the invocation; transport code was untouched.

The first optional-head fixture used a 120,000-byte default request cap, which rejected the already larger saved A context. The fixture was corrected to the existing configured 512,000-byte request and 1,048,576 context limits. Production configuration was not increased or modified. A real full-six-packet recovery fixture then established that the same-page empty navigation marker must yield its recovery slot to the verified table; the generic opt-in packer implements that bounded replacement.

No remaining test failures. Unsupported source structures still explicitly reject, including Cottier page 17's unsupported column ruling proposal. There was no need to run a learned extraction alternative for the successful Gao page.
