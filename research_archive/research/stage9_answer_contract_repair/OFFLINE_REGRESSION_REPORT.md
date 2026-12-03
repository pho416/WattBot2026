# Offline regression report

Environment: `.step5-local-env\Scripts\python.exe` (project-local Python). No network/provider dispatch, inference, label access or scorer execution occurred.

Archived-response replay command:

```powershell
Set-Location E:\GPU154_Export\WattBot2026
$env:PYTHONDONTWRITEBYTECODE = '1'
.\.step5-local-env\Scripts\python.exe repro\stage9\replay_archived_answer_contract.py
```

Result: exit 0; 11 frozen response records authenticated by file and raw-response SHA-256; raw JSON `answer_value` matched parsed native answer on all 11; citation and explanation fields remained identical during deterministic serialization. Two explicit Boolean records changed only in answer slot: q469 `False`→`0`, q393 `True`→`1`. Eight `is_blank` values stayed blank, including q355-A. This is archived formatting replay, not new answer generation or accuracy evidence.

Focused test command:

```powershell
Set-Location E:\GPU154_Export\WattBot2026
$env:PYTHONDONTWRITEBYTECODE = '1'
.\.step5-local-env\Scripts\python.exe -m pytest -q tests\test_answer_serialization.py tests\test_canonical_inference.py tests\test_kohaku_production.py tests\test_native_evidence_first.py tests\test_stage9_answer_contract.py
```

Result: exit 0, **81 passed**. Coverage includes prompt suffix isolation, unchanged evidence and user prompt in mocked native execution, profile isolation, exact Boolean cases, answer-unit distinction, genuine abstention preservation, citations and explanations, existing production behavior and Stage 8A routing regression.

Prompt validation verifies only the emitted instruction string; it does not establish that a future model will follow it. No exposed question was used to tune a question-specific rule.
